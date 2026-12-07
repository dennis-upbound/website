"""Per-run tokens, cost and checks: Inspect eval logs joined with the proxy logs on x-run-id.

    python cost.py logs/inspect/*.eval [--proxy-logs 'logs/proxy-*.jsonl']

A run's proxy records are those with its x-run-id inside the sample's start and end time. The main
conversation is the first one with tools; other conversations with tools are subagents; tool-less
requests are small-fast calls. `usd` is the run's total, `sub_usd` its subagents' part, and
`sub_token_share` the subagents' share of its tokens. Tokens are priced at the model the proxy sent each request to, from
../prices.yaml, and again as if every request went to ml-team/opus. Checks, per run:
  ids        every request in the window carries an x-run-id
  isolation  main asks for `main`; subagents ask for the arm's model (auto: one decision each, routed
             to the cheap or strong model); small-fast calls ask for ml-team/mimo
  subagents  at least one subagent conversation reached the proxy
  tokens     every 200 response logged its input and output tokens, totals equal their sum, and every
             routed model has a price
"""
import argparse, glob, json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import yaml
from inspect_ai.log import read_eval_log

from auto_mode_swe import ARMS

HERE = Path(__file__).parent
PRICES = yaml.safe_load((HERE.parent / "prices.yaml").read_text())["model_price_usd_per_m"]
KINDS = {"input_tokens": "input", "output_tokens": "output", "cache_read_input_tokens": "cache_read", "cache_creation_input_tokens": "cache_write"}
FAST = "ml-team/mimo"


def dollars(usage: dict, model: str) -> float:
    return sum(usage.get(k, 0) * PRICES[model][v] for k, v in KINDS.items()) / 1e6


def stamp(t) -> float:
    return (t if isinstance(t, datetime) else datetime.fromisoformat(t)).timestamp()


def run(sample, arm: str, main: str, recs: list[dict]) -> dict:
    rid = sample.metadata.get("run_id")
    t0, t1 = (stamp(sample.started_at), stamp(sample.completed_at)) if sample.started_at else (0, 1e12)
    window = [r for r in recs if t0 - 5 <= r["t"] <= t1 + 5]
    mine = [r for r in window if r.get("run_id") == rid]
    reqs = [r for r in mine if r["kind"] == "request" and r["path"] == "/v1/messages"]
    tooled = [r for r in reqs if r["tools"]]
    main_conv = tooled[0]["conv"] if tooled else None
    subs = {r["conv"] for r in tooled if r["conv"] != main_conv}
    decisions = defaultdict(int)
    for r in mine:
        if r["kind"] == "decision": decisions[r["conv"]] += 1
    want = ARMS[arm]
    bad = [r for r in reqs if (r["asked"] != main if r["conv"] == main_conv else
                               r["asked"] != want if r["conv"] in subs else r["asked"] != FAST)]
    if want == "auto":
        bad += [r for r in reqs if r["conv"] in subs and r["model"] == "auto"]
        isolation = not bad and all(decisions[c] == 1 for c in subs)
    else:
        isolation = not bad and all(r["model"] == r["asked"] for r in reqs)
    tokens, cost, sub_cost, opus = defaultdict(int), 0.0, 0.0, 0.0
    for r in reqs:
        for k, v in r["usage"].items(): tokens[k] += v
        usd = dollars(r["usage"], r["model"]) if r["model"] in PRICES else 0.0
        cost += usd
        sub_cost += usd if r["conv"] in subs else 0.0
        opus += dollars(r["usage"], "ml-team/opus")
    logged = sum(sum(r["usage"].values()) for r in reqs)
    sub_tokens = sum(sum(r["usage"].values()) for r in reqs if r["conv"] in subs)
    by_role = {role: defaultdict(int) for role in ("main", "sub", "fast")}
    for r in reqs:
        role = "main" if r["conv"] == main_conv else "sub" if r["conv"] in subs else "fast"
        for k, v in r["usage"].items(): by_role[role][KINDS[k]] += v
    score = next(iter(sample.scores.values())).value if sample.scores else None
    return {"run_id": rid, "score": score, "cc_exit": sample.metadata.get("cc_exit"), "requests": len(reqs), "subagent_convs": len(subs),
            "spawned": sample.metadata.get("subagents_spawned"),
            "spawned_models": sample.metadata.get("subagent_models"), "decisions": sum(decisions.values()),
            "sub_routed": dict(Counter(r["model"] for r in reqs if r["conv"] in subs)),
            "sub_convs_to_opus": len({r["conv"] for r in reqs if r["conv"] in subs and r["model"] == "ml-team/opus"}),
            **{KINDS[k]: tokens[k] for k in KINDS}, "sub_token_share": round(sub_tokens / logged, 3) if logged else 0.0,
            "by_role": {k: dict(v) for k, v in by_role.items()}, "usd": round(cost, 4), "sub_usd": round(sub_cost, 4), "usd_if_opus": round(opus, 4),
            "checks": {"ids": not any(r.get("run_id") is None for r in window if r["kind"] == "request"),
                       "isolation": isolation, "subagents": bool(subs),
                       "tokens": sum(tokens.values()) == logged and all(r["model"] in PRICES for r in reqs)
                                 and all({"input_tokens", "output_tokens"} <= r["usage"].keys() for r in reqs if r["status"] == 200)}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("evals", nargs="+")
    ap.add_argument("--proxy-logs", default=str(HERE / "logs" / "proxy-*.jsonl"))
    a = ap.parse_args()
    recs = [r for f in glob.glob(a.proxy_logs) for r in map(json.loads, open(f)) if "kind" in r]
    rows = []
    for path in a.evals:
        log = read_eval_log(path)
        arm, main_model = log.eval.task_args.get("arm", "sub-mimo"), log.eval.task_args.get("main", "ml-team/mimo")
        if arm not in ARMS: continue
        for s in log.samples or []:
            rows.append(row := run(s, arm, main_model, recs))
            print(json.dumps(row))
    by = defaultdict(list)
    for r in rows: by[r["run_id"].rsplit("/", 1)[1] if r["run_id"] else "?"].append(r)
    for arm, rs in by.items():
        print(f"{arm}: n={len(rs)} pass={sum(r['score'] == 1 for r in rs)} usd={sum(r['usd'] for r in rs):.4f} "
              f"sub_usd={sum(r['sub_usd'] for r in rs):.4f} no_subagents={sum(not r['checks']['subagents'] for r in rs)} "
              f"opus_share={sum(r['sub_convs_to_opus'] for r in rs) / max(sum(r['subagent_convs'] for r in rs), 1):.3f} "
              f"usd_if_opus={sum(r['usd_if_opus'] for r in rs):.4f} all_checks={all(all(r['checks'].values()) for r in rs)}")


if __name__ == "__main__":
    main()
