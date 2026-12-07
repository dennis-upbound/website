"""Opus cost estimate for a run size, from measured per-run token usage (cost.py's per-role split).

    python estimate.py runs/2026-12-07/*.eval --proxy-logs 'runs/2026-12-07/proxy-*.jsonl' [--tasks 50 --epochs 3]

Takes the mean main, subagent and small-fast tokens per run over every Claude Code run given, and prices
one arm's run with main = ml-team/opus: `opus` puts subagents on Opus, `mimo` on MiMo, and `auto` lies
between them (all subagents on MiMo, all on Opus). Small-fast calls stay on MiMo. The usage comes from
runs with MiMo as main, through a gateway that reports no prompt caching, so input is priced uncached.
"""
import argparse, glob, json
from collections import defaultdict
from statistics import mean

from inspect_ai.log import read_eval_log

from auto_mode_swe import ARMS
from cost import HERE, PRICES, run

OPUS, MIMO = "ml-team/opus", "ml-team/mimo"


def usd(tokens: dict, model: str) -> float:
    return sum(tokens.get(k, 0) * PRICES[model][k] for k in PRICES[model]) / 1e6


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("evals", nargs="+")
    ap.add_argument("--proxy-logs", default=str(HERE / "logs" / "proxy-*.jsonl"))
    ap.add_argument("--tasks", type=int, default=50)
    ap.add_argument("--epochs", type=int, default=3)
    a = ap.parse_args()
    recs = [r for f in glob.glob(a.proxy_logs) for r in map(json.loads, open(f)) if "kind" in r]
    rows = []
    for path in a.evals:
        log = read_eval_log(path)
        arm = log.eval.task_args.get("arm", "sub-mimo")
        if arm in ARMS:
            rows += [run(s, arm, log.eval.task_args.get("main", MIMO), recs) for s in log.samples or []]
    per = {role: defaultdict(float) for role in ("main", "sub", "fast")}
    for r in rows:
        for role, toks in r["by_role"].items():
            for k, v in toks.items(): per[role][k] += v / len(rows)
    n = a.tasks * a.epochs
    base = usd(per["main"], OPUS) + usd(per["fast"], MIMO)
    arms = {"opus": base + usd(per["sub"], OPUS), "mimo": base + usd(per["sub"], MIMO)}
    print(f"runs measured={len(rows)} timed_out={sum(r['cc_exit'] == 124 for r in rows)}")
    print("mean tokens per run: " + "; ".join(f"{role} in={t['input']:.0f} out={t['output']:.0f}" for role, t in per.items() if t))
    print(f"size {a.tasks} tasks x {a.epochs} epochs = {n} runs per arm, main = {OPUS}")
    for arm, c in arms.items():
        print(f"  {arm}: ${c:.3f}/run, ${c * n:.0f} per arm")
    print(f"  auto: ${arms['mimo'] * n:.0f} to ${arms['opus'] * n:.0f} per arm (subagents all MiMo .. all Opus)")


if __name__ == "__main__":
    main()
