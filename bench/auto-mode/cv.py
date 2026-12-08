# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml", "numpy", "scikit-learn"]
# ///
"""Rank routers by nested cross-validation over every bench item (exploratory; PREREG.md deviations).

uv run cv.py        # writes results/cv.json and results/cv.md; idempotent

Runs: the frozen pair on all items, the same without arenahard, and a second pair (SECOND_PAIR) on the
items both its models answered. Each run: outer 5-fold CV stratified by dataset (config seed); inside each
outer-train part a stratified 75/25 split picks the L2s (fit.fit_scores) and the 80%-gap threshold
(fit.threshold), so nothing tuned sees the outer fold. Metrics come from the out-of-fold scores:
CPT(80%) saving vs always-strong (headline), the saving and gap recovered at each fold's threshold,
the gain head's ROC AUC per dataset. Intervals: 90% within-dataset bootstrap of the out-of-fold
predictions; for the preregistered rows, a refit bootstrap (fit on in-bag items, scored on out-of-bag
items) also carries fit and threshold variance, and gives the paired differences vs SR and vs random,
Holm-corrected over the preregistered rows. bert-ft is left out: its fine-tune saw the frozen train
labels, which outer folds would leak (it is reported on the test split in results/table.md).
"""
import json, os
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from sklearn.metrics import roc_auc_score

import fit
from fit import CFG, HERE, curve, cpt, interval, order, rnd, threshold, weights

K, INNER_VAL, REFIT_DRAWS = 5, 0.25, 200
WORKERS = int(os.environ.get("BENCH_WORKERS", "2"))  # local processes for the bootstrap; results do not depend on it
SECOND_PAIR = {"cheap": "deepseek-v3.1-terminus", "strong": "gpt-5"}  # open, 0.1% at cap (pair-candidates.md)
PREREG = [f"{d['id']}/{d['sets'][0]}" for d in fit.REGISTRY if d.get("prereg")] + ["sr", "bge", "features"]
RUNS = {"frozen pair": {}, "frozen pair, no arenahard": {"exclude": ("arenahard",)},
        "second pair": {"pair": SECOND_PAIR}}
if fit.CFG["pair"] == SECOND_PAIR:  # a BENCH_DIR built for the second pair: it is the config pair there
    RUNS = {"second pair": {}}


def strat(idx, D, rng, k):
    """Fold label 0..k-1 for each index in idx, stratified by dataset."""
    f = np.empty(len(idx), int)
    ds = D["dataset"][idx]
    for d in sorted(set(ds)):
        loc = np.flatnonzero(ds == d)
        f[rng.permutation(loc)] = np.arange(len(loc)) % k
    return f


def fit_route(x, D, fit_idx, score_idx, seed):
    """Fit on fit_idx (inner 75/25 split for L2 and threshold); score and route score_idx."""
    n = len(D["ids"])
    inner = strat(fit_idx, D, np.random.default_rng(seed), round(1 / INNER_VAL)) == 0
    tr, va = np.zeros(n, bool), np.zeros(n, bool)
    tr[fit_idx[~inner]], va[fit_idx[inner]] = True, True
    sc, gain, _ = fit.fit_scores(x, D, tr, va)
    thr = threshold(sc, np.flatnonzero(va), D)
    return sc[score_idx], gain[score_idx], sc[score_idx] >= thr


def nested(x, D, seed):
    n = len(D["ids"])
    folds = strat(np.arange(n), D, np.random.default_rng(seed), K)
    sc, gain, routed = np.zeros(n), np.zeros(n), np.zeros(n, bool)
    for f in range(K):
        te = np.flatnonzero(folds == f)
        sc[te], gain[te], routed[te] = fit_route(x, D, np.flatnonzero(folds != f), te, seed + 1 + f)
    return sc, gain, routed


def cpt80(sc, idx, D, M):
    o = order(sc, idx, D)
    gap, C, *_ = curve(o, D, M[:, np.searchsorted(idx, o)])
    return cpt(gap, C, CFG["targets"][0]) / (M @ D["cs"][idx])


def point_curve(sc, idx, D, points=41):
    """The out-of-fold curve as [cost share of always-strong, gap recovered], cost ascending, plus its area."""
    o = order(sc, idx, D)
    gap, C, Qc, Qs, Cc, Cs = curve(o, D, np.full((1, len(idx)), 1 / len(idx)))
    x, y = C[0] / Cs[0], gap[0]
    area = fit.auc(gap, C, Cc, Cs)[0]
    keep = np.unique(np.linspace(0, len(x) - 1, points).round().astype(int))
    return [[x[i], y[i]] for i in keep], area


LABELS = {**{d["id"]: d["label"] for d in CFG["decision_models"] + CFG["cpu_routers"]},
          "dataset": "Dataset only", "random-features": "Random features (self-check)"}


def describe(k):
    base, plus = k.replace(" +dataset", ""), k.endswith(" +dataset")
    rid = base.split("/")[0]
    fam = {"dataset": "cpu", "random-features": "reference"}.get(rid) or next(
        d["family"] for d in CFG["decision_models"] + CFG["cpu_routers"] if d["id"] == rid)
    return {"label": LABELS[rid] + (" + dataset" if plus else ""), "family": fam}


def at_routed(routed, idx, D, M):
    q, c = D["qc"] + routed * (D["qs"] - D["qc"]), D["cc"] + routed * (D["cs"] - D["cc"])
    Qc, Qs, Cs = M @ D["qc"][idx], M @ D["qs"][idx], M @ D["cs"][idx]
    return 1 - (M @ c[idx]) / Cs, (M @ q[idx] - Qc) / (Qs - Qc)


def roc(gain, idx, D):
    g = ((1 - D["qc"]) * D["qs"])[idx]
    if g.sum() == 0 or (1 - g).sum() == 0:
        return None
    return roc_auc_score(np.r_[np.ones(len(idx)), np.zeros(len(idx))], np.r_[gain[idx], gain[idx]],
                         sample_weight=np.r_[g, 1 - g])


_W = {}


def _init(X, D):
    _W.update(X=X, D=D)


def refit_draw(b):
    """One refit-bootstrap draw: in-bag fit (inner split inside), CPT(80%) on out-of-bag items."""
    X, D = _W["X"], _W["D"]
    rng = np.random.default_rng(CFG["seed"] + 1000 + b)
    bag = np.zeros(len(D["ids"]), bool)
    for d in sorted(set(D["dataset"])):
        loc = np.flatnonzero(D["dataset"] == d)
        bag[loc[rng.integers(0, len(loc), len(loc))]] = True
    fit_idx, oob = np.flatnonzero(bag), np.flatnonzero(~bag)
    out = {}
    for k, x in X.items():
        sc = np.zeros(len(D["ids"]))
        sc[oob] = fit_route(x, D, fit_idx, oob, CFG["seed"] + b)[0]
        out[k] = cpt80(sc, oob, D, np.full((1, len(oob)), 1 / len(oob)))[0]
    perm = np.zeros(len(D["ids"]))
    perm[oob] = rng.permutation(len(oob))
    out["random"] = cpt80(perm, oob, D, np.full((1, len(oob)), 1 / len(oob)))[0]
    return out


def holm(p):
    """Holm-adjusted p-values, dict in, dict out."""
    ks = sorted(p, key=lambda k: (p[k], k))
    adj, run_max = {}, 0.0
    for i, k in enumerate(ks):
        run_max = max(run_max, min(1.0, (len(ks) - i) * p[k]))
        adj[k] = run_max
    return adj


def run_one(name, opts):
    D = fit.load(**opts)
    n, idx = len(D["ids"]), np.arange(len(D["ids"]))
    feats, skipped = fit.feature_sets(D)
    onehot = np.array([[d == u for u in sorted(set(D["dataset"]))] for d in D["dataset"]], float)
    X = {"dataset": onehot}
    for (rid, s, fam), x in sorted(feats.items()):
        key = f"{rid}/{s}" if s != "-" else rid
        if key in PREREG:
            X[key], X[key + " +dataset"] = x, np.hstack([x, onehot])
    X["random-features"] = np.random.default_rng(CFG["seed"] + 1).normal(size=(n, 8))
    M = weights(idx, D, CFG["bootstrap_draws"], np.random.default_rng(CFG["seed"]))
    Cs, Cc = M @ D["cs"], M @ D["cc"]
    rand = fit.random_router(idx, D, M, Cs, Cc)(CFG["targets"][0])
    per, rows = {}, {}
    for k, x in X.items():
        sc, gain, routed = nested(x, D, CFG["seed"])
        per[k] = cpt80(sc, idx, D, M)
        save, gap = at_routed(routed, idx, D, M)
        crv, area = point_curve(sc, idx, D)
        rows[k] = {**describe(k), "curve": crv, "cost_curve_area": area,
                   "cpt80_saving": interval(1 - per[k]), "saving_at_threshold": interval(save),
                   "gap_at_threshold": interval(gap), "gain_roc_auc": roc(gain, idx, D),
                   "gain_roc_auc_by_dataset": {d: roc(gain, idx[D["dataset"] == d], D) for d in sorted(set(D["dataset"]))},
                   "minus_random": interval(per[k] - rand)}
    for k in X:  # paired: what each router adds beyond dataset identity (negative = cheaper at 80%)
        rows[k]["cpt80_minus_dataset"] = interval(per[k] - per["dataset"])
        if "sr" in per:
            rows[k]["cpt80_minus_sr"] = interval(per[k] - per["sr"])
    # refit bootstrap for the preregistered rows (+ dataset), paired vs SR and random, Holm over prereg rows
    head = [k for k in PREREG + ["dataset"] if k in X]
    with ProcessPoolExecutor(WORKERS, initializer=_init, initargs=({k: X[k] for k in head}, D)) as ex:
        draws = list(ex.map(refit_draw, range(REFIT_DRAWS)))
    pv = {"sr": {}, "random": {}}
    for k in head:
        v = np.array([d[k] for d in draws])
        r = rows[k]["refit"] = {"cpt80_saving_ci90": list(np.percentile(1 - v, [5, 95]))}
        for ref in pv:
            if ref in draws[0] and ref != k:
                diff = v - np.array([d[ref] for d in draws])
                r[f"minus_{ref}_ci90"] = list(np.percentile(diff, [5, 95]))
                if k in PREREG:
                    pv[ref][k] = min(1.0, 2 * min((diff <= 0).mean(), (diff >= 0).mean()))
    for ref, p in pv.items():
        for k, a in holm(p).items():
            rows[k]["refit"][f"minus_{ref}_holm_p"] = a
    oracle = (D["qs"] - D["qc"]) / np.maximum(D["cs"] - D["cc"], 1e-12)  # knows every outcome
    ocrv, oarea = point_curve(oracle, idx, D)
    reference = {"oracle": {"label": "Oracle", "family": "reference", "curve": ocrv, "cost_curve_area": oarea,
                            "cpt80_saving": interval(1 - cpt80(oracle, idx, D, M))}}
    return {"n": n, "datasets": sorted(set(D["dataset"])), "pair": opts.get("pair", CFG["pair"]), "reference": reference,
            "always_cheap_quality": float(D["qc"].mean()), "always_strong_quality": float(D["qs"].mean()),
            "always_cheap_cost_vs_strong": float(D["cc"].sum() / D["cs"].sum()),
            "random_cpt80_saving": interval(1 - rand), "skipped": skipped, "rows": rows}


def table(res):
    pct = lambda v: "—" if v is None or v["est"] is None else f"{100 * v['est']:.1f}% [{100 * v['ci90'][0]:.1f}, {100 * v['ci90'][1]:.1f}]"
    ci = lambda c: f"[{100 * c[0]:.1f}, {100 * c[1]:.1f}]"
    L = ["# Nested-CV ranking (exploratory; PREREG.md deviations)", "",
         "Out-of-fold scores, outer 5-fold CV stratified by dataset, L2 and threshold chosen inside each outer-train "
         "part. Savings are cost saved vs always-strong; differences are CPT(80%) cost / always-strong cost "
         "(negative = cheaper). 90% intervals: within-dataset bootstrap; \"refit\" intervals refit on in-bag "
         f"items and score out-of-bag ({REFIT_DRAWS} draws); p-values Holm-corrected over the preregistered rows. "
         "bert-ft is not in the CV: its fine-tune saw the frozen train labels; its test-split row is in table.md. "
         "A dataset-only router's per-dataset ROC AUC is meaningless (its score is constant within a dataset).", ""]
    for name, r in res.items():
        L += [f"## {name}: {r['pair']['cheap']} -> {r['pair']['strong']}, n={r['n']}", "",
              f"Always-cheap quality {r['always_cheap_quality']:.3f}, always-strong {r['always_strong_quality']:.3f}, "
              f"always-cheap cost {100 * r['always_cheap_cost_vs_strong']:.1f}% of always-strong. "
              f"Random CPT(80%) saving {pct(r['random_cpt80_saving'])}.", "",
              "| router | CPT(80%) saving | refit 90% | vs SR (refit, Holm p) | vs random (refit, Holm p) | vs dataset-only | saving at threshold | gap there | gain ROC AUC |",
              "|---|---|---|---|---|---|---|---|---|"]
        for k, v in sorted(r["rows"].items(), key=lambda kv: -kv[1]["cpt80_saving"]["est"]):
            f = v.get("refit", {})
            vs = lambda ref: (f"{ci(f[f'minus_{ref}_ci90'])} p={f[f'minus_{ref}_holm_p']:.3f}" if f"minus_{ref}_holm_p" in f
                              else (ci(f[f"minus_{ref}_ci90"]) if f"minus_{ref}_ci90" in f else "—"))
            L.append(f"| {k} | {pct(v['cpt80_saving'])} | {ci(f['cpt80_saving_ci90']) if f else '—'} | {vs('sr')} | {vs('random')} | "
                     f"{pct(v['cpt80_minus_dataset'])} | {pct(v['saving_at_threshold'])} | {pct(v['gap_at_threshold'])} | "
                     f"{v['gain_roc_auc']:.3f} |")
        L += ["", "Gain-head ROC AUC by dataset: " + "; ".join(
            f"{k}: " + ", ".join(f"{d} {a:.2f}" for d, a in v["gain_roc_auc_by_dataset"].items() if a is not None)
            for k, v in sorted(r["rows"].items()) if k in PREREG + ["dataset"]), ""]
    return "\n".join(L) + "\n"


def main():
    res = rnd({name: run_one(name, opts) for name, opts in RUNS.items()})
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    open(os.path.join(HERE, "results", "cv.json"), "w").write(json.dumps(res, indent=1, sort_keys=True) + "\n")
    open(os.path.join(HERE, "results", "cv.md"), "w").write(table(res))
    print(table(res))


if __name__ == "__main__":
    main()
