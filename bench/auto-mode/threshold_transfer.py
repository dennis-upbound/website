# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml", "numpy", "scikit-learn"]
# ///
"""Does a threshold carry over? Offline, from stored features (exploratory).

uv run threshold_transfer.py     # writes results/threshold-transfer.json and .md; idempotent

For karpo, OTel, SR and BGE, three ways to set the cut, each set on one source and scored on another:
  raw      P(frontier) >= 0.5 on the direct question, unfitted (decision models only)
  fitted   the fitted cost-aware score, threshold that recovers 80% of the gap on the fit source
  quantile the top q of the fitted score goes to strong, q = the strong share `fitted` sent on the fit source
Cross-dataset: every split of the six datasets into two halves of three, each half fitting and the other
scoring (20 directions). The fit half's items (all splits) train the heads with an inner 75/25 split for L2
and the threshold, as in cv.py. Per method: saving vs always-strong, gap recovered, and the realized
strong share on the scoring half against the target (the share on the fit half). The traffic source
(threshold set on traffic train, scored on the benchmark and back) joins when that dataset lands.
"""
import itertools, json, os

import numpy as np

import fit
from cv import fit_route, strat
from fit import CFG, HERE, rnd

ROUTERS = ["karpo-4b/nine", "otel-26b/nine", "sr", "bge"]
RAW = {"karpo-4b/nine": "karpo-4b", "otel-26b/nine": "otel-26b"}  # direct_choice P(frontier)


def raw_pfrontier(D):
    out = {}
    for key, rid in RAW.items():
        p = np.full(len(D["ids"]), np.nan)
        for r in fit.jl(os.path.join(HERE, "features", f"{rid}.jsonl")):
            if "error" not in r and r["set"] == "direct_choice" and r["id"] in D["pos"]:
                p[D["pos"][r["id"]]] = fit.probs_dict(r["answers"]["direct"]["probs"]).get("frontier", 0)
        out[key] = p
    return out


def outcome(routed, idx, D):
    """Saving vs always-strong, gap recovered and strong share when `routed` items go to strong."""
    r = routed[idx]
    qc, qs, cc, cs = (D[k][idx] for k in ("qc", "qs", "cc", "cs"))
    q, c = (qc + r * (qs - qc)).mean(), (cc + r * (cs - cc)).mean()
    return {"saving": 1 - c / cs.mean(), "gap": (q - qc.mean()) / (qs.mean() - qc.mean()), "share": r.mean()}


def main():
    D = fit.load()
    feats, _ = fit.feature_sets(D)
    X = {(f"{rid}/{s}" if s != "-" else rid): x for (rid, s, _), x in feats.items()}
    raw = raw_pfrontier(D)
    ds = sorted(set(D["dataset"]))
    rows = {k: {m: [] for m in ("raw", "fitted", "quantile")} for k in ROUTERS}
    for half in itertools.combinations(ds, len(ds) // 2):
        A = np.flatnonzero(np.isin(D["dataset"], half))
        B = np.flatnonzero(~np.isin(D["dataset"], half))
        both = np.r_[A, B]
        for k in ROUTERS:
            sc = np.zeros(len(D["ids"]))
            sc[both], _, routed = fit_route(X[k], D, A, both, CFG["seed"])
            on = np.zeros(len(D["ids"]), bool)
            on[both] = routed
            fa, fb = outcome(on, A, D), outcome(on, B, D)
            rows[k]["fitted"].append({"fit": list(half), "target_share": fa["share"], **fb})
            cut = np.quantile(sc[B], 1 - fa["share"])  # the top q of the scoring half
            rows[k]["quantile"].append({"fit": list(half), "target_share": fa["share"], **outcome(sc >= cut, B, D)})
            if k in raw and not np.isnan(raw[k]).any():  # the direct question only where every item has it
                r = raw[k] >= 0.5
                rows[k]["raw"].append({"fit": list(half), "target_share": outcome(r, A, D)["share"], **outcome(r, B, D)})
    summary = {}
    for k, ms in rows.items():
        summary[k] = {}
        for m, runs in ms.items():
            if not runs:
                continue
            g = lambda f: [r[f] for r in runs]
            miss = np.array(g("share")) - np.array(g("target_share"))
            summary[k][m] = {"directions": len(runs), "saving_mean": np.mean(g("saving")), "saving_range": [min(g("saving")), max(g("saving"))],
                             "gap_mean": np.mean(g("gap")), "gap_range": [min(g("gap")), max(g("gap"))],
                             "share_minus_target_mean": miss.mean(), "share_minus_target_abs_max": np.abs(miss).max()}
    res = rnd({"label": "exploratory", "design": f"cross-dataset: fit on {len(ds) // 2} datasets, score on the other {len(ds) - len(ds) // 2}, "
                                                    f"all {len(list(itertools.combinations(ds, len(ds) // 2)))} directions",
               "datasets": ds, "summary": summary, "runs": rows, "traffic": "pending: the traffic dataset has not landed"})
    open(os.path.join(HERE, "results", "threshold-transfer.json"), "w").write(json.dumps(res, indent=1, sort_keys=True) + "\n")
    L = ["# Threshold transfer (exploratory)", "",
         "Each cut is set on three datasets and scored on the other three, over all 20 directions. "
         "`raw`: P(frontier) >= 0.5 on the direct question, unfitted. `fitted`: the cost-aware score's threshold that "
         "recovers 80% of the gap on the fit half. `quantile`: the same strong share as `fitted` on the fit half, taken "
         "as the top q of the scoring half's scores. Target share: the strong share on the fit half. Range: min to max "
         "over directions. The traffic source is pending.", "",
         "| router | method | saving vs always-strong, mean (range) | gap recovered, mean (range) | realized − target strong share, mean (max abs) |",
         "|---|---|---|---|---|"]
    rg = lambda v, r: f"{100 * v:.0f}% ({100 * r[0]:.0f} to {100 * r[1]:.0f})"
    for k, ms in res["summary"].items():
        for m, s in ms.items():
            L.append(f"| {k} | {m} | {rg(s['saving_mean'], s['saving_range'])} | {rg(s['gap_mean'], s['gap_range'])} | "
                     f"{100 * s['share_minus_target_mean']:+.0f} pts ({100 * s['share_minus_target_abs_max']:.0f}) |")
    open(os.path.join(HERE, "results", "threshold-transfer.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
