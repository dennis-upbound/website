"""Per-run tokens, cost and checks: Inspect eval logs joined with the proxy logs on x-run-id.

    python cost.py logs/inspect/*.eval [--proxy-logs 'logs/proxy-*.jsonl']
    python cost.py logs/host/sub-opus.jsonl --proxy-logs 'logs/host-*.jsonl'    (host_swe.py rows)

A run's proxy records are those with its x-run-id inside the sample's start and end time. The main
conversation is the one with the most tools; conversations with fewer tools are subagents; tool-less
requests are small-fast calls. Latency per run: `seconds` (wall clock), `decision_ms` (router calls,
the auto overhead), and per subagent its first request's `ttft_ms` and its `seconds` from first byte in
to last byte out; `mimo_tok_s` is MiMo's decode speed checked before the run (host rows only). `usd` is the run's total, `sub_usd` its subagents' part, and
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
from types import SimpleNamespace

import yaml
from inspect_ai.log import read_eval_log

from auto_mode_swe import ARMS

HERE = Path(__file__).parent
PRICES = yaml.safe_load((HERE.parent / "prices.yaml").read_text())["model_price_usd_per_m"]
KINDS = {"input_tokens": "input", "output_tokens": "output", "cache_read_input_tokens": "cache_read", "cache_creation_input_tokens": "cache_write"}
FAST = "ml-team/mimo"


def dollars(usage: dict, model: str) -> float:
    return sum(usage.get(k, 0) * PRICES[model][v] for k, v in KINDS.items()) / 1e6


def opus_spent(pattern: str) -> float:
    """Opus dollars so far over the proxy logs matching pattern: what the routing-bench key is billed
    (requests sent on the caller's own login are not)."""
    return sum(dollars(r["usage"], r["model"]) for f in glob.glob(pattern) for r in map(json.loads, open(f))
               if r.get("kind") == "request" and r.get("model") == "ml-team/opus" and r.get("via") != "caller")


def samples(path: str):
    """(sample, arm, main) for each run in an Inspect .eval log or a host_swe.py .jsonl of rows."""
    if path.endswith(".jsonl"):
        for r in map(json.loads, open(path)):
            if r["error"] == "infra_timeout": continue  # our own load, not the arm: rerun, never scored
            yield SimpleNamespace(id=r["id"], started_at=r["started_at"], completed_at=r["completed_at"], metadata=r,
                                  scores={} if r["score"] is None else {"swe": SimpleNamespace(value=r["score"])}), r["arm"], r["main"]
        return
    log = read_eval_log(path)
    for s in log.samples or []:
        yield s, log.eval.task_args.get("arm", "sub-mimo"), log.eval.task_args.get("main", "ml-team/mimo")


def stamp(t) -> float:
    return (t if isinstance(t, datetime) else datetime.fromisoformat(t)).timestamp()


def run(sample, arm: str, main: str, recs: list[dict]) -> dict:
    rid = sample.metadata.get("run_id")
    t0, t1 = (stamp(sample.started_at), stamp(sample.completed_at)) if sample.started_at else (0, 1e12)
    window = [r for r in recs if t0 - 5 <= r["t"] <= t1 + 5]
    mine = [r for r in window if r.get("run_id") == rid]
    reqs = [r for r in mine if r["kind"] == "request" and r["path"] == "/v1/messages"]
    tooled = [r for r in reqs if r["tools"]]
    # Claude Code can split its main conversation over more than one key; subagents get fewer tools than main
    most = max((r["tools"] for r in tooled), default=0)
    main_conv = next((r["conv"] for r in tooled if r["tools"] == most), None)
    subs = {r["conv"] for r in tooled if r["tools"] < most}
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
    timed = [r for r in reqs if "ms" in r]  # proxies before the timing fields log none
    span = lambda rs: round(max(r["t"] for r in rs) - min(r["t"] - r["ms"] / 1000 for r in rs), 1)
    sub_time = [{"conv": c, "ttft_ms": rs[0].get("ttft_ms"), "seconds": span(rs)}
                for c in sorted(subs) if (rs := [r for r in timed if r["conv"] == c])]
    return {"run_id": rid, "score": score, "cc_exit": sample.metadata.get("cc_exit"), "requests": len(reqs),
            "via": sorted({r.get("via", "unlogged") for r in reqs}),  # proxies before the via field: unlogged
            "subagent_convs": len(subs),
            "seconds": round(t1 - t0, 1) if sample.started_at else None, "mimo_tok_s": sample.metadata.get("mimo_tok_s"),
            "decision_ms": round(sum(r.get("decision_ms", 0) for r in timed), 1), "subagent_time": sub_time,
            "spawned": sample.metadata.get("subagents_spawned"),
            "spawned_models": sample.metadata.get("subagent_models"), "decisions": sum(decisions.values()),
            "sub_routed": dict(Counter(r["model"] for r in reqs if r["conv"] in subs)),
            "sub_convs_to_opus": len({r["conv"] for r in reqs if r["conv"] in subs and r["model"] == "ml-team/opus"}),
            **{KINDS[k]: tokens[k] for k in KINDS}, "sub_token_share": round(sub_tokens / logged, 3) if logged else 0.0,
            "by_role": {k: dict(v) for k, v in by_role.items()}, "usd": round(cost, 4), "sub_usd": round(sub_cost, 4), "usd_if_opus": round(opus, 4),
            "checks": {"ids": not any(r.get("run_id") is None for r in window if r["kind"] == "request"),
                       "isolation": isolation, "subagents": bool(subs),
                       # Opus billed the way the run asked: the key, or the caller's own login (E2E_OPUS_VIA)
                       "via": all(r.get("via", "key") == sample.metadata.get("opus_via", "key")
                                  for r in reqs if r["model"] == "ml-team/opus"),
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
        for s, arm, main_model in samples(path):
            if arm not in ARMS: continue
            rows.append(row := run(s, arm, main_model, recs))
            print(json.dumps(row))
    by = defaultdict(list)
    for r in rows: by[r["run_id"].rsplit("/", 1)[1] if r["run_id"] else "?"].append(r)
    for arm, rs in by.items():
        print(f"{arm}: n={len(rs)} pass={sum(r['score'] == 1 for r in rs)} usd={sum(r['usd'] for r in rs):.4f} "
              f"sub_usd={sum(r['sub_usd'] for r in rs):.4f} no_subagents={sum(not r['checks']['subagents'] for r in rs)} "
              f"opus_share={sum(r['sub_convs_to_opus'] for r in rs) / max(sum(r['subagent_convs'] for r in rs), 1):.3f} "
              f"usd_if_opus={sum(r['usd_if_opus'] for r in rs):.4f} all_checks={all(all(r['checks'].values()) for r in rs)}")
        secs = sorted(r["seconds"] for r in rs if r["seconds"] is not None)
        dec = sorted(r["decision_ms"] / 1000 for r in rs if r["seconds"] is not None)
        if secs:
            q = lambda xs, f: xs[min(int(f * len(xs)), len(xs) - 1)]
            print(f"{arm}: wall seconds median={q(secs, .5):.0f} p90={q(secs, .9):.0f}; "
                  f"of which decision calls median={q(dec, .5):.1f} p90={q(dec, .9):.1f}")


if __name__ == "__main__":
    main()
