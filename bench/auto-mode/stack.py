# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml", "numpy", "scipy", "scikit-learn", "xgboost==3.1.2", "matplotlib"]
# ///
"""Stacked routers on stored signals (PREREG 2026-12-07, "stacked XGBoost router"). Used by nines.py.

BENCH_DIR=<9,095-item bench> uv run stack.py [--chart]  # learning curve -> results/learning-curve.{json,svg}

parts(D, X) -> the stack's inputs, or None when a signal is missing for this run
scores(kind, dm, P, D, tr, va) -> (cost-aware score, calibrated P, gain per signal or None)
"""
import numpy as np
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.preprocessing import StandardScaler

import fit

KNN = 20
XGB = dict(objective="binary:logistic", n_estimators=200, max_depth=3, learning_rate=0.05, min_child_weight=5,
           reg_lambda=1.0, subsample=1.0, colsample_bytree=1.0, tree_method="hist", n_jobs=1, random_state=0)
DM = sorted((d.get("short", d["id"]), f"{d['id']}/{d['sets'][0]}") for d in fit.REGISTRY if d.get("sets"))  # (signal, row)
ROWS = {"stack/xgb": ("xgb", True, "XGBoost stack"),
        "stack/xgb-nodm": ("xgb", False, "XGBoost stack, no decision models"),
        "stack/logreg": ("logreg", True, "Logistic stack")}


def parts(D, X):
    """The stack's signals: every registered decision model with features in this run, plus the shared ones."""
    if any(k not in X for k in ("sr", "features", "bge", "dataset")) or not any(k in X for _, k in DM):
        return None
    e = X["bge"] / np.linalg.norm(X["bge"], axis=1, keepdims=True)
    return {**{g: X[k] for g, k in DM if k in X}, "sr": X["sr"][:, :14],
            "length": X["features"][:, :1], "dataset": X["dataset"], "emb": e}


def prior(P, D, tr):
    """Cheap pass rate among the KNN nearest fit-part items; leave-one-out for fit-part items."""
    t = np.flatnonzero(tr)
    S = P["emb"] @ P["emb"][t].T
    S[t, np.arange(len(t))] = -np.inf  # an item is not its own neighbour
    nn = np.argpartition(-S, KNN, axis=1)[:, :KNN]
    return D["qc"][t][nn].mean(1, keepdims=True)


def features(dm, P, D, tr):
    """The stack's input matrix (decision models if dm, Semantic Router, length, dataset, history prior) and
    each column's signal name."""
    groups = ([g for g, _ in DM if g in P] if dm else []) + ["sr", "length", "dataset"]
    names = sum(([g] * P[g].shape[1] for g in groups), []) + ["prior"]
    return np.hstack([P[g] for g in groups] + [prior(P, D, tr)]), names


def calibrated(F, y, tr, va):
    """XGBoost on the fit part, Platt-calibrated on the validation part: P(y) for every item, and the model."""
    import xgboost
    m = xgboost.XGBClassifier(**XGB).fit(F[tr], y[tr])
    q = np.clip(m.predict_proba(F)[:, 1], 1e-9, 1 - 1e-9)
    z = np.log(q / (1 - q))
    yb = y[va] >= 0.5
    platt = LogisticRegression(C=1e6, max_iter=5000).fit(z[va][:, None], yb) if 0 < yb.sum() < len(yb) else None
    return (platt.predict_proba(z[:, None])[:, 1] if platt else 1 / (1 + np.exp(-z))), m


def regressed(F, c, tr, va):
    """Ridge on standardized F for target c, the L2 from config picked on the validation part: predictions."""
    Z = np.nan_to_num(StandardScaler().fit(F[tr]).transform(F))
    best = min(((float(np.mean((r.predict(Z[va]) - c[va]) ** 2)), l2, r) for l2 in fit.CFG["l2_grid"]
                for r in [Ridge(alpha=l2).fit(Z[tr], c[tr])]), key=lambda t: (t[0], t[1]))
    return best[2].predict(Z)


def scores(kind, dm, P, D, tr, va):
    F, names = features(dm, P, D, tr)
    if kind == "logreg":
        sc, gain, _ = fit.fit_scores(F, D, tr, va)
        return sc, gain, None
    p, m = calibrated(F, (1 - D["qc"]) * D["qs"], tr, va)
    c = regressed(F, np.log(np.maximum(D["cs"] - D["cc"], 1e-9)), tr, va)
    g = m.get_booster().get_score(importance_type="total_gain")
    imp = {}
    for j, nm in enumerate(names):
        imp[nm] = imp.get(nm, 0.0) + g.get(f"f{j}", 0.0)
    return p / np.exp(c), p, imp


def ece(p, y):
    b = np.minimum((p * 10).astype(int), 9)
    return float(sum(abs(p[b == j].mean() - y[b == j].mean()) * (b == j).mean() for j in range(10) if (b == j).any()))


FRACS, SEEDS, BOOT = (0.1, 0.25, 0.5, 1.0), (0, 1, 2), 1000


def learning_curve():
    """Both XGBoost rows with the fit part subsampled (stratified by dataset); validation and test parts fixed.
    Saving at 90% kept on the pooled outer test folds, 90% item bootstrap within dataset."""
    import json, os
    import nines
    from cv import K, strat
    (name, opts), = nines.RUNS.items()
    D = fit.load(**opts)
    n = len(D["ids"])
    feats, _ = fit.feature_sets(D)
    X = {(f"{rid}/{s}" if s != "-" else rid): x for (rid, s, _), x in feats.items()}
    X["dataset"] = np.array([[d == u for u in sorted(set(D["dataset"]))] for d in D["dataset"]], float)
    P = parts(D, X)
    folds = strat(np.arange(n), D, np.random.default_rng(fit.CFG["seed"]), K)
    rng = np.random.default_rng(fit.CFG["seed"] + 3000)
    boot = []
    for _ in range(BOOT):
        boot.append(np.concatenate([rng.choice(loc, len(loc)) for d in sorted(set(D["dataset"]))
                                    for loc in [np.flatnonzero(D["dataset"] == d)]]))
    out = {"n": n, "pair": opts.get("pair", fit.CFG["pair"]), "target": 0.1, "rows": {}}
    for k in ("stack/xgb", "stack/xgb-nodm"):
        kind, dm, label = ROWS[k]
        pts = []
        for frac in FRACS:
            for seed in SEEDS:
                routed = np.zeros(n, bool)
                n_fit = 0
                for f in range(K):
                    tr, va = nines.inner_split(D, np.flatnonzero(folds != f), fit.CFG["seed"] + 1 + f)
                    if frac < 1:
                        idx = np.flatnonzero(tr)
                        keep = strat(idx, D, np.random.default_rng([seed, f]), round(1 / frac)) == 0
                        tr = np.zeros(n, bool)
                        tr[idx[keep]] = True
                    n_fit += int(tr.sum())
                    sc = scores(kind, dm, P, D, tr, va)[0]
                    thr, _ = nines.cuts(sc, np.flatnonzero(va), D)[0.1]
                    te = folds == f
                    routed[te] = (sc >= thr)[te]
                s = nines.at(routed, np.arange(n), D)
                b = np.array([[nines.at(routed, i, D)[m] for m in ("saving", "regression")] for i in boot])
                pts.append({"frac": frac, "seed": seed, "fit_items": n_fit // K, "saving": s["saving"],
                            "regression": s["regression"], "saving_ci90": list(np.percentile(b[:, 0], [5, 95])),
                            "regression_ci90": list(np.percentile(b[:, 1], [5, 95]))})
                if frac == 1:
                    break  # the full fit part is the same for every seed
        out["rows"][k] = {"label": label, "points": pts}
    ref = json.load(open(os.path.join(fit.HERE, "results", "nines.json")))[name]["rows"]["sr"]["targets"]["0.1"]
    out["sr"] = {"label": "Semantic Router", "saving": ref["saving"], "saving_ci90": ref["saving_ci90"]}
    out = fit.rnd(out)
    open(os.path.join(fit.HERE, "results", "learning-curve.json"), "w").write(json.dumps(out, indent=1, sort_keys=True) + "\n")
    chart(out, os.path.join(fit.HERE, "results", "learning-curve.svg"))


def chart(r, path):
    import matplotlib
    matplotlib.use("svg")
    import matplotlib.pyplot as plt
    plt.rcParams["svg.hashsalt"] = "learning-curve"
    fig, ax = plt.subplots(figsize=(6, 3.6))
    for (k, v), c in zip(r["rows"].items(), ("#1f5fa8", "#d08a2c")):
        fr = sorted({p["frac"] for p in v["points"]})
        by = {f: [p for p in v["points"] if p["frac"] == f] for f in fr}
        x = [np.mean([p["fit_items"] for p in by[f]]) for f in fr]
        ax.plot(x, [100 * np.mean([p["saving"] for p in by[f]]) for f in fr], "o-", color=c, label=v["label"])
        ax.fill_between(x, [100 * min(p["saving_ci90"][0] for p in by[f]) for f in fr],
                        [100 * max(p["saving_ci90"][1] for p in by[f]) for f in fr], color=c, alpha=0.15, lw=0)
    s = r["sr"]
    ax.axhline(100 * s["saving"], color="#555", ls="--", lw=1, label=f"{s['label']}, all training items")
    ax.axhspan(100 * s["saving_ci90"][0], 100 * s["saving_ci90"][1], color="#555", alpha=0.08, lw=0)
    ax.set_xscale("log")
    ax.set_xticks(x, [f"{v:,.0f}" for v in x])
    ax.minorticks_off()
    ax.set_xlabel("Training items per fold (fit part)")
    ax.set_ylabel("Saving at 90% kept (%)")
    ax.set_title(f"Learning curve, {r['pair']['cheap']} to {r['pair']['strong']}, n={r['n']}", fontsize=10)
    ax.legend(fontsize=8, frameon=False)
    fig.tight_layout()
    fig.savefig(path, metadata={"Date": None})


if __name__ == "__main__":
    import json, os, sys
    if "--chart" in sys.argv:  # redraw from the stored curve
        d = os.path.join(fit.HERE, "results")
        chart(json.load(open(os.path.join(d, "learning-curve.json"))), os.path.join(d, "learning-curve.svg"))
    else:
        learning_curve()
