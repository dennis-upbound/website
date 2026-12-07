"""Per-arm pass rate and cost, and each arm against sub-opus, paired by task.

    python paired.py --arm sub-opus 'logs/real-sub-opus/*.eval' --arm sub-mimo 'logs/real-sub-mimo/*.eval' \\
        --arm sub-auto-low '...' --arm sub-auto-high '...' [--proxy-logs 'logs/proxy-*.jsonl']

Per arm: pass rate over all runs, and total cost (main + subagents + small-fast, cache-priced, cost.py's
`usd`). Against sub-opus, per task, d = the arm's pass rate minus sub-opus's, each averaged over its
epochs; the estimate is the mean d over tasks run in both. Intervals come from a cluster bootstrap that
resamples tasks (10,000 draws, seed 0), so a task's epochs move together. Non-inferiority: the one-sided
95% lower bound (the 5th percentile) is above -margin, with the margin read from PREREG.md; with no
margin committed there, no verdict is printed. A sample with no score counts as a fail.
"""
import argparse, glob, json, random, re
from collections import defaultdict
from statistics import mean

from inspect_ai.log import read_eval_log

from cost import HERE, run

BASE = "sub-opus"


def margin() -> float | None:
    m = re.search(r"^margin:\s*([0-9.]+)", (HERE / "PREREG.md").read_text(), re.M)
    return float(m.group(1)) if m else None


def arm_runs(pattern: str, recs: list[dict]) -> tuple[dict[str, list[float]], list[float]]:
    by, usd = defaultdict(list), []
    for p in sorted(glob.glob(pattern)):
        log = read_eval_log(p)
        for s in log.samples or []:
            v = next(iter(s.scores.values())).value if s.scores else 0.0
            by[str(s.id)].append(float(v == 1))
            usd.append(run(s, log.eval.task_args["arm"], log.eval.task_args.get("main", "ml-team/opus"), recs)["usd"])
    return by, usd


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", nargs=2, action="append", metavar=("NAME", "GLOB"), required=True)
    ap.add_argument("--proxy-logs", default=str(HERE / "logs" / "proxy-*.jsonl"))
    ap.add_argument("--draws", type=int, default=10_000)
    a = ap.parse_args()
    recs = [r for f in glob.glob(a.proxy_logs) for r in map(json.loads, open(f)) if "kind" in r]
    arms = {name: arm_runs(g, recs) for name, g in a.arm}
    for name, (by, usd) in arms.items():
        runs = [v for vs in by.values() for v in vs]
        print(f"{name}: tasks={len(by)} runs={len(runs)} pass={mean(runs):.3f} usd_total={sum(usd):.2f} usd_per_run={mean(usd):.4f}")
    m = margin()
    if BASE not in arms:
        return
    base = arms[BASE][0]
    for name, (by, _) in arms.items():
        if name == BASE:
            continue
        tasks = sorted(set(base) & set(by))
        d = [mean(by[t]) - mean(base[t]) for t in tasks]
        rng = random.Random(0)
        boot = sorted(mean(rng.choices(d, k=len(d))) for _ in range(a.draws))
        q = lambda f: boot[min(int(f * a.draws), a.draws - 1)]
        verdict = "no margin in PREREG.md" if m is None else f"non-inferior at -{m}: {q(0.05) > -m}"
        print(f"{name} - {BASE}: tasks={len(tasks)} diff={mean(d):+.3f} 95% CI [{q(0.025):+.3f}, {q(0.975):+.3f}] "
              f"lower95={q(0.05):+.3f} ({verdict})")


if __name__ == "__main__":
    main()
