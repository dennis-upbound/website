# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml", "numpy", "scipy", "scikit-learn", "xgboost==3.1.2"]
# ///
"""Quality targets in nines, offline from stored features (exploratory; docs/experiments.md "Quality targets").

uv run nines.py      # writes results/nines.json and results/nines.md; idempotent

Measure: the regression rate, of the items the strong model passes, the share that fail under the router.
Net quality relative to always-strong is reported beside it. Arenahard is left out: its labels are judge
ties (0.5), which have no clean "strong passes, router fails".

Threshold per target: on validation, the cheapest cut whose exact binomial (Clopper-Pearson) 95% upper
bound on the regression rate is under the target. Routers are fitted and cut by nested CV as in cv.py
(outer 5 folds; inside each outer-train part a 75/25 split fits the heads and picks the cut). Point
estimates pool the out-of-fold routes. Intervals (90%) and "how often the target holds" come from a
refit bootstrap: fit and cut on in-bag items, score out of bag. A target is
  "not reached"     when only sending everything to strong meets the bound on validation;
  "not resolvable"  when the scored sample has fewer than 3/target strong-passing items (rule of three);
  "unresolved"      when the 90% interval on the regression rate crosses the target.
Also writes, per router, the regression rate and net shortfall on a fixed cost grid (point and 90% band)
and the frontier across routers (RouterBench's non-decreasing convex hull) with a per-draw band, for the
Pareto chart.
"""
import json, os
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy.stats import beta

import fit
import stack
from cv import INNER_VAL, K, PREREG, REFIT_DRAWS, SECOND_PAIR, WORKERS, describe, strat
from fit import CFG, HERE, order, rnd

TARGETS = [0.1, 0.05, 0.01, 0.001]  # regression rate: one nine, 95%, two nines, three nines
GRID = np.round(np.linspace(0, 1, 51), 4)  # cost share of always-strong
RUNS = {"frozen pair": {"exclude": ("arenahard",)}, "second pair": {"pair": SECOND_PAIR, "exclude": ("arenahard",)}}
if CFG["pair"] == SECOND_PAIR:  # a BENCH_DIR built for the second pair: it is the config pair there
    RUNS = {"second pair": {"exclude": ("arenahard",)}}
ROUTERS = PREREG + ["dataset"]
# Trained rows (PREREG 2026-12-07): the probe is a frozen feature like the CPU encoders; a fine-tuned row has one
# network per outer fold (ft/train.py, nested by ft/jobs.py), so fold f is cut on its own model's logit, and the
# bootstrap draws use each item's logit from the fold model that did not train on it.
TRAINED = {"karpo-4b/probe": ("karpo-4b-probe.jsonl", "karpo 4B, probe"),
           "karpo-4b/ft": ("karpo-4b-ft.json", "karpo 4B, fine-tuned"),
           "qwen3-0.6b/ft": ("qwen3-0.6b-ft.json", "Qwen3-0.6B, trained on outcomes")}


def sweep(sc, idx, D):
    """Routing the top k of idx (by score) to strong, k = 0..n: cost share, regressions, net quality."""
    o = order(sc, idx, D)
    qc, qs, cc, cs = (D[k][o] for k in ("qc", "qs", "cc", "cs"))
    reg = (qs == 1) & (qc == 0)  # a regression unless this item goes to strong
    z = np.zeros(1)
    cost = (cc.sum() + np.r_[z, np.cumsum(cs - cc)]) / cs.sum()
    k_reg = reg.sum() - np.r_[z, np.cumsum(reg)]
    net = (qc.sum() + np.r_[z, np.cumsum(qs - qc)]) / qs.sum()
    return o, cost, k_reg, int((qs == 1).sum()), net


def cuts(sc, val, D):
    """Per target, the score threshold of the cheapest prefix whose CP upper bound is under the target."""
    o, cost, k_reg, n, _ = sweep(sc, val, D)
    ub = np.where(k_reg >= n, 1.0, beta.ppf(0.95, k_reg + 1, np.maximum(n - k_reg, 1)))
    out = {}
    for t in TARGETS:
        ok = np.flatnonzero(ub < t)
        k = int(ok[np.lexsort((ok, cost[ok]))[0]]) if len(ok) else len(o)  # cheapest, then fewest routed
        out[t] = (-np.inf if k == len(o) else (np.inf if k == 0 else sc[o[k - 1]]), k == len(o))
    return out


def at(routed, idx, D):
    qc, qs, cc, cs = (D[k][idx] for k in ("qc", "qs", "cc", "cs"))
    r = routed[idx]
    sp = qs == 1
    return {"regression": float(((qc == 0) & ~r & sp).sum() / max(sp.sum(), 1)),
            "saving": float(1 - (cc + r * (cs - cc)).sum() / cs.sum()),
            "net": float((qc + r * (qs - qc)).sum() / qs.sum()), "share": float(r.mean()), "n_strong_pass": int(sp.sum())}


def cascade(idx, D):
    """Try cheap, check with a perfect verifier (the stored outcome), escalate to strong when cheap fails.
    Cost: every cheap call plus the strong call on each escalation. No regressions by construction."""
    qc, qs, cc, cs = (D[k][idx] for k in ("qc", "qs", "cc", "cs"))
    up = qc < 1
    return {"regression": 0.0, "saving": float(1 - (cc + up * cs).sum() / cs.sum()),
            "net": float(np.where(up, qs, qc).sum() / qs.sum()), "share": float(up.mean()),
            "n_strong_pass": int((qs == 1).sum())}


def on_grid(sc, idx, D):
    """Regression rate and net shortfall at each grid cost (the cheapest prefix within that cost)."""
    _, cost, k_reg, n, net = sweep(sc, idx, D)
    j = np.searchsorted(cost, GRID, side="right") - 1
    ok = j >= 0
    reg = np.where(ok, k_reg[np.maximum(j, 0)] / max(n, 1), np.nan)
    return reg, np.where(ok, 1 - net[np.maximum(j, 0)], np.nan)


def hull(curves):
    """RouterBench's frontier: the lower convex hull of every router's (cost, regression) points, made
    non-increasing in cost, read on GRID. Mixing two routers at random reaches any point on it."""
    pts = sorted({(float(c), float(r)) for crv in curves for c, r in zip(GRID, crv) if np.isfinite(r)})
    lower = []
    for p in pts:
        while len(lower) >= 2 and (lower[-1][0] - lower[-2][0]) * (p[1] - lower[-2][1]) - (lower[-1][1] - lower[-2][1]) * (p[0] - lower[-2][0]) <= 0:
            lower.pop()
        lower.append(p)
    x, y = zip(*lower)
    v = np.interp(GRID, x, y, left=np.nan)
    return np.where(np.isnan(v), np.nan, np.fmin.accumulate(np.nan_to_num(v, nan=np.inf)))


def inner_split(D, fit_idx, seed):
    """The 75/25 split of an outer-train part: (fit part, validation part) as masks."""
    n = len(D["ids"])
    inner = strat(fit_idx, D, np.random.default_rng(seed), round(1 / INNER_VAL)) == 0
    tr, va = np.zeros(n, bool), np.zeros(n, bool)
    tr[fit_idx[~inner]], va[fit_idx[inner]] = True, True
    return tr, va


def fit_cut(x, D, fit_idx, score_idx, seed):
    """Fit on fit_idx with an inner split; return scores on score_idx and the routed mask per target."""
    n = len(D["ids"])
    tr, va = inner_split(D, fit_idx, seed)
    sc = (np.random.default_rng(seed).random(n) if x is None else stack.scores(*x[1:], D, tr, va)[0]
          if isinstance(x, tuple) else fit.fit_scores(x, D, tr, va)[0])
    c = cuts(sc, np.flatnonzero(va), D)
    return sc, {t: (sc >= thr, all_strong) for t, (thr, all_strong) in c.items()}


_W = {}


def _init(X, D):
    _W.update(X=X, D=D)


def draw(b):
    X, D = _W["X"], _W["D"]
    rng = np.random.default_rng(CFG["seed"] + 2000 + b)
    bag = np.zeros(len(D["ids"]), bool)
    for d in sorted(set(D["dataset"])):
        loc = np.flatnonzero(D["dataset"] == d)
        bag[loc[rng.integers(0, len(loc), len(loc))]] = True
    fit_idx, oob = np.flatnonzero(bag), np.flatnonzero(~bag)
    out = {}
    for k, x in X.items():
        sc, routes = fit_cut(x, D, fit_idx, oob, CFG["seed"] + b)
        out[k] = {"targets": {t: at(r, oob, D) for t, (r, _) in routes.items()}, "grid": on_grid(sc, oob, D)}
    return out


def setup(opts):
    """The run's items, every row's inputs, the outer folds, per-fold trained inputs and row info."""
    D = fit.load(**opts)
    n = len(D["ids"])
    feats, _ = fit.feature_sets(D)
    X = {(f"{rid}/{s}" if s != "-" else rid): x for (rid, s, _), x in feats.items()}
    X = {k: X[k] for k in PREREG + [k for k in fit.DM_ROWS if k not in PREREG] if k in X}  # registry rows too
    X["dataset"] = np.array([[d == u for u in sorted(set(D["dataset"]))] for d in D["dataset"]], float)
    for k in [k for k in PREREG if k in X]:  # exploratory: each router with the dataset one-hot added
        X[k + " +dataset"] = np.hstack([X[k], X["dataset"]])
    P = stack.parts(D, X)
    for k, (kind, dm, _) in stack.ROWS.items() if P else ():  # stacked rows (PREREG 2026-12-07)
        X[k] = ("stack", kind, dm, P)
    X["random"] = None  # a random score through the same cut
    folds = strat(np.arange(n), D, np.random.default_rng(CFG["seed"]), K)
    Xf, extra = trained(D, folds, X)
    extra.update({k: {"label": v[2], "family": "stack"} for k, v in stack.ROWS.items() if k in X})
    return D, X, folds, Xf, extra


def routes(D, X, folds, Xf, k, t):
    """Row k's out-of-fold routed-to-strong mask at target t, exactly as run_one pools it."""
    routed = np.zeros(len(D["ids"]), bool)
    for f in range(K):
        te = np.flatnonzero(folds == f)
        _, r = fit_cut(Xf[k][f] if k in Xf else X[k], D, np.flatnonzero(folds != f), te, CFG["seed"] + 1 + f)
        routed[te] = r[t][0][te]
    return routed


def run_one(opts):
    D, X, folds, Xf, extra = setup(opts)
    n = len(D["ids"])
    rows = {}
    for k, x in X.items():
        sc, routed, flags = np.zeros(n), {t: np.zeros(n, bool) for t in TARGETS}, {t: 0 for t in TARGETS}
        for f in range(K):
            te = np.flatnonzero(folds == f)
            s, routes = fit_cut(Xf[k][f] if k in Xf else x, D, np.flatnonzero(folds != f), te, CFG["seed"] + 1 + f)
            sc[te] = s[te]
            for t, (r, all_strong) in routes.items():
                routed[t][te] = r[te]
                flags[t] += all_strong
        idx = np.arange(n)
        rows[k] = {**({"label": "Random", "family": "reference"} if k == "random" else extra.get(k) or describe(k)),
                   "targets": {str(t): {**at(routed[t], idx, D), "folds_all_strong": flags[t]} for t in TARGETS},
                   "grid": [list(v) for v in on_grid(sc, idx, D)]}
    oracle = (D["qs"] - D["qc"]) / np.maximum(D["cs"] - D["cc"], 1e-12)
    rows["oracle"] = {"label": "Oracle", "family": "reference", "grid": [list(v) for v in on_grid(oracle, np.arange(n), D)],
                      "targets": {str(t): at(oracle > 0, np.arange(n), D) for t in TARGETS}}
    rows["cascade"] = {"label": "Cascade, upper bound: perfect verifier", "family": "reference",
                       "targets": {str(t): cascade(np.arange(n), D) for t in TARGETS}}
    with ProcessPoolExecutor(WORKERS, initializer=_init, initargs=(X, D)) as ex:
        draws = list(ex.map(draw, range(REFIT_DRAWS)))
    for k in X:
        for t in TARGETS:
            v = rows[k]["targets"][str(t)]
            d = {m: np.array([dr[k]["targets"][t][m] for dr in draws]) for m in ("regression", "saving", "net", "share")}
            v.update({f"{m}_ci90": list(np.percentile(a, [5, 95])) for m, a in d.items()})
            v["meets_target_share"] = float((d["regression"] <= t).mean())
            n_sp = v["n_strong_pass"]
            v["status"] = ("not resolvable" if n_sp < 3 / t else
                           "not reached" if v["folds_all_strong"] == K else
                           "unresolved" if v["regression_ci90"][0] <= t < v["regression_ci90"][1] else "ok")
        g = np.array([dr[k]["grid"][0] for dr in draws]), np.array([dr[k]["grid"][1] for dr in draws])
        rows[k]["grid_band"] = [np.nanpercentile(a, [5, 95], axis=0).tolist() for a in g]
    top = rows["oracle"]["targets"]["0.1"]["saving"]  # share of the possible saving, minus Dataset only's, paired by draw
    sv = {k: np.array([dr[k]["targets"][0.1]["saving"] for dr in draws]) for k in X}
    for k in [k for k in X if k not in ("dataset", "random")]:
        rows[k]["vs_dataset"] = {"share_gain": (rows[k]["targets"]["0.1"]["saving"] - rows["dataset"]["targets"]["0.1"]["saving"]) / top,
                                 "share_gain_ci90": list(np.percentile((sv[k] - sv["dataset"]) / top, [5, 95]))}
    base = [k for k in X if k in ROUTERS]  # the preregistered frontier
    fr = np.array([hull([dr[k]["grid"][0] for k in base]) for dr in draws])
    frontier_pt = hull([rows[k]["grid"][0] for k in base])
    for k in Xf:
        rows[k]["model_calibration"] = extra[k + "/cal"]  # the model's own P vs the label, outer test folds
    for k in [k for k in stack.ROWS if k in X]:  # calibrated P on the outer test folds, gain per signal
        p, imp = np.zeros(n), {}
        for f in range(K):
            te = folds == f
            _, pf, g = stack.scores(*X[k][1:], D, *inner_split(D, np.flatnonzero(~te), CFG["seed"] + 1 + f))
            p[te] = pf[te]
            for nm, v in (g or {}).items():
                imp[nm] = imp.get(nm, 0.0) + v / K
        rows[k]["model_calibration"] = {"ece": stack.ece(p, (1 - D["qc"]) * D["qs"])}
        if imp:
            rows[k]["importance_gain"] = {nm: v / sum(imp.values()) for nm, v in imp.items()}
    return {"n": n, "pair": opts.get("pair", CFG["pair"]), "excluded": list(opts["exclude"]),
            "n_strong_pass": int((D["qs"] == 1).sum()), "rows": rows, "grid": GRID.tolist(),
            "frontier": {"regression": frontier_pt.tolist(), "band": np.nanpercentile(fr, [5, 95], axis=0).tolist()},
            "always_cheap": at(np.zeros(n, bool), np.arange(n), D), "always_strong": at(np.ones(n, bool), np.arange(n), D)}


def trained(D, folds, X):
    """Add the trained rows whose files cover exactly this run's items. Returns per-fold features and row info."""
    Xf, extra, ids = {}, {}, list(D["ids"])
    for k, (fn, label) in TRAINED.items():
        path = os.path.join(HERE, "features", fn)
        if not (os.path.exists(path) or os.path.exists(path + ".gz")):
            continue
        if fn.endswith(".jsonl"):
            got = {r["id"]: r["x"] for r in fit.jl(path)}
            if not set(ids) <= set(got):
                continue
            X[k] = np.array([got[i] for i in ids], float)
        else:
            r = json.load(open(path))
            if r["ids"] != ids:
                continue
            assert r["folds"] == folds.tolist(), f"{fn}: trained on other folds"
            Z = np.array([r["models"][str(f)]["z"] for f in range(K)])  # fold model x item
            Xf[k] = {f: Z[f][:, None] for f in range(K)}
            oof = Z[folds, np.arange(len(ids))]
            X[k] = oof[:, None]
            p, yb, y = 1 / (1 + np.exp(-oof)), (1 - D["qc"]) * D["qs"] >= 0.5, (1 - D["qc"]) * D["qs"]
            b = np.minimum((p * 10).astype(int), 9)
            ece = sum(abs(p[b == j].mean() - y[b == j].mean()) * (b == j).mean() for j in range(10) if (b == j).any())
            from sklearn.metrics import roc_auc_score
            extra[k + "/cal"] = {"auc": float(roc_auc_score(yb, p)), "ece": float(ece)}
        extra[k] = {"label": label, "family": "trained"}
    return Xf, extra


def table(res):
    pct = lambda v, ci: f"{100 * v:.1f}% [{100 * ci[0]:.1f}, {100 * ci[1]:.1f}]"
    L = ["# Saving by quality target (exploratory)", "",
         "Regression rate: of the items the strong model passes, the share the router fails. Arenahard is left out "
         "(judge ties). Each cut is the cheapest whose Clopper-Pearson **95% upper bound** on validation regression is under "
         "the target; savings and regression rates carry **90% refit-bootstrap intervals**. \"Holds\": share of bootstrap "
         "draws whose out-of-bag regression rate meets the target. Statuses: not resolvable (fewer than 3/target "
         "strong-passing items), not reached (only all-to-strong meets the bound), unresolved (the 90% interval crosses "
         "the target).", ""]
    for name, r in res.items():
        L += [f"## {name}: {r['pair']['cheap']} -> {r['pair']['strong']}, n={r['n']}, strong passes {r['n_strong_pass']}", "",
              "| router | target regression | saving vs always-strong | regression rate | net quality vs strong | holds | status |",
              "|---|---|---|---|---|---|---|"]
        for k, v in r["rows"].items():
            for t, s in v["targets"].items():
                if "saving_ci90" not in s:
                    L.append(f"| {v['label']} | {float(t):.1%} | {100 * s['saving']:.1f}% | {100 * s['regression']:.1f}% | "
                             f"{100 * s['net']:.1f}% | — | bound |")
                    continue
                L.append(f"| {v['label']} | {float(t):.1%} | {pct(s['saving'], s['saving_ci90'])} | "
                         f"{pct(s['regression'], s['regression_ci90'])} | {pct(s['net'], s['net_ci90'])} | "
                         f"{100 * s['meets_target_share']:.0f}% | {s['status']} |")
        L.append("")
    return "\n".join(L) + "\n"


def main():
    res = rnd({name: run_one(opts) for name, opts in RUNS.items()})
    open(os.path.join(HERE, "results", "nines.json"), "w").write(json.dumps(res, indent=1, sort_keys=True) + "\n")
    open(os.path.join(HERE, "results", "nines.md"), "w").write(table(res))
    print(table(res))


if __name__ == "__main__":
    main()
