"""Per-arm pass rate and cost, and each arm against sub-opus, paired by task (docs/experiments.md,
"Quality targets").

    python paired.py --arm sub-opus 'logs/real-sub-opus/*.eval' --arm sub-mimo 'logs/real-sub-mimo/*.eval' \\
        --arm sub-auto-low '...' --arm sub-auto-high '...' [--proxy-logs 'logs/proxy-*.jsonl']
An arm's GLOB matches Inspect .eval logs or host_swe.py rows (logs/host/<arm>.jsonl).

Per arm: pass rate over all runs, and total cost (main + subagents + small-fast, cache-priced, cost.py's
`usd`). Primary, against sub-opus: the regression rate. Over every (task, opus epoch, arm epoch) where
the opus epoch passes, it is the share where the arm's epoch fails. The noise floor is the same over
pairs of different opus epochs. The bar is one nine, a regression rate under 10%, tested two ways: the
upper 90% bound from a bootstrap over tasks, and an exact binomial (Clopper-Pearson) 95% upper bound with
tasks as trials (n = tasks with a passing opus epoch, k = the sum of their per-task regression rates,
rounded up), which does not treat a task's epoch pairs as independent. Secondary, per task, d = the arm's pass rate minus sub-opus's, each averaged over its
epochs; the estimate is the mean d over tasks run in both. Intervals come from a cluster bootstrap that
resamples tasks (10,000 draws, seed 0), so a task's epochs move together. Non-inferiority: the one-sided
95% lower bound (the 5th percentile) is above -margin, with the margin read from PREREG.md; with no
margin committed there, no verdict is printed. A sample with no score counts as a fail.
"""
import argparse, glob, json, math, random, re
from collections import defaultdict
from statistics import mean


from auto_mode_swe import ARMS
from bounds import cp_upper
from cost import HERE, run, samples

BASE = "sub-opus"
BAR = 0.10  # one nine


def regressions(base: dict, arm: dict, t: str, same: bool) -> tuple[int, int]:
    """(regressions, pairs) on task t: base epochs that pass against arm epochs (other epochs if same)."""
    pairs = [(i, j) for i, b in enumerate(base[t]) if b for j in range(len(arm[t])) if not (same and i == j)]
    return sum(arm[t][j] == 0 for _, j in pairs), len(pairs)


def rate(tasks: list[str], base: dict, arm: dict, same: bool, draws: int) -> tuple[float, float, int]:
    """Pooled regression rate, its upper 90% bound from a bootstrap over tasks, and the pair count."""
    per = [regressions(base, arm, t, same) for t in tasks]
    ratio = lambda xs: sum(r for r, _ in xs) / max(sum(n for _, n in xs), 1)
    rng = random.Random(0)
    boot = sorted(ratio(rng.choices(per, k=len(per))) for _ in range(draws))
    return ratio(per), boot[min(int(0.9 * draws), draws - 1)], sum(n for _, n in per)


def task_cp_upper(tasks: list[str], base: dict, arm: dict) -> float:
    """Clopper-Pearson 95% upper bound with tasks as trials: k = ceil(sum of per-task regression rates)."""
    per = [r / n for r, n in (regressions(base, arm, t, False) for t in tasks) if n]
    return cp_upper(math.ceil(sum(per) - 1e-9), len(per))


def margin() -> float | None:
    m = re.search(r"^margin:\s*([0-9.]+)", (HERE / "PREREG.md").read_text(), re.M)
    return float(m.group(1)) if m else None


def arm_runs(pattern: str, recs: list[dict]) -> tuple[dict[str, list[float]], list[float]]:
    by, usd = defaultdict(list), []
    for p in sorted(glob.glob(pattern)):
        for s, arm, main in samples(p):
            v = next(iter(s.scores.values())).value if s.scores else 0.0
            by[str(s.id)].append(float(v == 1))
            usd.append(run(s, arm, main, recs)["usd"] if arm in ARMS else 0.0)  # gold and empty: no model calls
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
    floor, floor_hi, floor_n = rate(sorted(base), base, base, True, a.draws)
    print(f"noise floor ({BASE} vs its other epochs): {floor:.3f} (upper 90% {floor_hi:.3f}, pairs={floor_n})")
    for name, (by, _) in arms.items():
        if name == BASE:
            continue
        tasks = sorted(set(base) & set(by))
        d = [mean(by[t]) - mean(base[t]) for t in tasks]
        rng = random.Random(0)
        boot = sorted(mean(rng.choices(d, k=len(d))) for _ in range(a.draws))
        q = lambda f: boot[min(int(f * a.draws), a.draws - 1)]
        reg, hi, n = rate(tasks, base, by, False, a.draws)
        cp = task_cp_upper(tasks, base, by)
        print(f"{name} vs {BASE}: regression={reg:.3f} upper90={hi:.3f} cp95_tasks={cp:.3f} pairs={n} "
              f"noise_floor={floor:.3f} one_nine bootstrap={'pass' if n and hi < BAR else 'fail'} "
              f"exact={'pass' if cp < BAR else 'fail'}")
        verdict = "no margin in PREREG.md" if m is None else f"non-inferior at -{m}: {q(0.05) > -m}"
        print(f"  net pass diff={mean(d):+.3f} 95% CI [{q(0.025):+.3f}, {q(0.975):+.3f}] "
              f"lower95={q(0.05):+.3f} ({verdict})")


if __name__ == "__main__":
    main()
