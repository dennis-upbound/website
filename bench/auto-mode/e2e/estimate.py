"""Opus cost estimate for a run size, from measured per-run token usage (cost.py's per-role split).

    python estimate.py results/plumbing-2026-12-07/rows.jsonl [--tasks 50 --epochs 3]
    python estimate.py logs/.../*.eval --proxy-logs 'logs/.../proxy-*.jsonl'   # or from raw logs

Takes the mean main, subagent and small-fast tokens per run over every Claude Code run given, and prices
each arm's run with main = ml-team/opus: subagent tokens go to Opus at the arm's share (sub-opus 100%,
sub-mimo 0%, sub-auto-low 30%, sub-auto-high 50%, the targets) and to MiMo otherwise. Small-fast calls
stay on MiMo. The usage comes from runs with MiMo as main, through a gateway that reports no prompt
caching, so Opus input is priced two ways: all uncached (upper) and all as cache reads (lower).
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
        if path.endswith(".jsonl"):  # cost.py's rows, as committed under results/
            rows += [json.loads(line) for line in open(path)]
            continue
        log = read_eval_log(path)
        arm = log.eval.task_args.get("arm", "sub-mimo")
        if arm in ARMS:
            rows += [run(s, arm, log.eval.task_args.get("main", MIMO), recs) for s in log.samples or []]
    per = {role: defaultdict(float) for role in ("main", "sub", "fast")}
    for r in rows:
        for role, toks in r["by_role"].items():
            for k, v in toks.items(): per[role][k] += v / len(rows)
    n = a.tasks * a.epochs
    cached = lambda t: {**t, "cache_read": t.get("cache_read", 0) + t.get("input", 0), "input": 0}
    print(f"runs measured={len(rows)} timed_out={sum(r['cc_exit'] == 124 for r in rows)} "
          f"with_subagents={sum(r['subagent_convs'] > 0 for r in rows)}")
    print("mean tokens per run: " + "; ".join(f"{role} in={t['input']:.0f} out={t['output']:.0f}" for role, t in per.items() if t))
    print(f"size {a.tasks} tasks x {a.epochs} epochs = {n} runs per arm, main = {OPUS}; "
          f"$ uncached (upper) .. every input token a cache read (lower)")
    total = [0.0, 0.0]
    for arm, share in (("sub-opus", 1.0), ("sub-mimo", 0.0), ("sub-auto-low", 0.3), ("sub-auto-high", 0.5)):
        lo_hi = []
        for f in (cached, lambda t: t):
            sub = share * usd(f(per["sub"]), OPUS) + (1 - share) * usd(per["sub"], MIMO)
            lo_hi.append((usd(f(per["main"]), OPUS) + usd(per["fast"], MIMO) + sub) * n)
        total = [total[0] + lo_hi[0], total[1] + lo_hi[1]]
        print(f"  {arm} (subagents {share:.0%} Opus): ${lo_hi[0]:.0f} .. ${lo_hi[1]:.0f}")
    print(f"  all four arms: ${total[0]:.0f} .. ${total[1]:.0f}")

if __name__ == "__main__":
    main()
