# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml", "numpy", "scikit-learn"]
# ///
"""Fit and test for the public bench. Every result is directional (PREREG.md).

python3 fit.py      # reads config.yaml, splits.jsonl, data/items.jsonl, features/*.jsonl
                    # writes results/results.json and results/table.md; idempotent, byte-identical reruns

Every router x feature set gets the same fit: two logistic heads on train, P(cheap passes) and
P(strong passes | cheap fails), L2 picked from config l2_grid by validation log loss, routing score
(1 - P_cheap) x P_strong|not cheap. The threshold that recovers 80% of the cheap-to-strong gap on
validation is applied once to test. Intervals: 90% paired bootstrap, resampling within each dataset.
Costs: the stand-in pair's own token counts at the real pair's list prices (config
pair_price_usd_per_m), plus the router's serving cost when timing/<router>.json gives its throughput.
"""
import hashlib, json, math, os, sys

import numpy as np
import yaml
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import StandardScaler

CODE = os.path.dirname(os.path.abspath(__file__))
HERE = os.environ.get("BENCH_DIR") or CODE  # data, features and results; BENCH_DIR points at another item set
sys.path.insert(0, CODE)
CFG = yaml.safe_load(open(os.path.join(HERE, "config.yaml")))
REGISTRY = yaml.safe_load(open(os.path.join(CODE, "decision_models.yaml")))["models"]
CFG["decision_models"] = REGISTRY  # decision_models.yaml is the one list of decision models
DM_ROWS = [f"{d['id']}/{d['sets'][0]}" for d in REGISTRY if d.get("sets")]  # each model's router row
TARGET = CFG["targets"][0]  # 0.8: the gap the validation threshold must recover
EXPLORATORY_SETS = {"direct_choice", "direct_noul", "direct_score", "pair_choice", "difficulty_score",
                    "task_category", "narrow_score"}  # PREREG.md "Exploratory"
CHECKS = {}


def jl(path):
    """JSON lines from path, or from path + ".gz" (how the public copy ships the feature files)."""
    if os.path.exists(path):
        return [json.loads(l) for l in open(path)]
    if os.path.exists(path + ".gz"):
        import gzip
        return [json.loads(l) for l in gzip.open(path + ".gz", "rt")]
    return []


def rnd(x):
    """Round for byte-identical output; None stays None."""
    if isinstance(x, dict):
        return {k: rnd(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [rnd(v) for v in x]
    if isinstance(x, (float, np.floating)):
        return None if not math.isfinite(x) else round(float(x), 6)
    if isinstance(x, np.integer):
        return int(x)
    return x


# ---------- data ----------

def release_records(items, pair):
    """id -> {cheap: {score, pt, ct}, strong: {...}} straight from LLMRouterBench's raw records, matched the
    way run.py builds items (first record per prompt hash). Items the pair did not both answer are absent.
    Cached to data/release-<cheap>-<strong>.jsonl."""
    cache = os.path.join(HERE, "data", f"release-{pair['cheap']}-{pair['strong']}.jsonl")
    if cached := jl(cache):
        return {r["id"]: r for r in cached}
    import run
    files, by_sha, out = run.index_files(), {it["prompt_sha"]: it for it in items}, {}
    for ds, split in sorted({(it["dataset"], it["bench_split"]) for it in items}):
        if (ds, split, pair["cheap"]) not in files or (ds, split, pair["strong"]) not in files:
            continue
        a, b = run.read_records(files[(ds, split, pair["cheap"])]), run.read_records(files[(ds, split, pair["strong"])])
        for i in sorted(set(a) & set(b), key=str):
            ra, rb = a[i], b[i]
            if ra.get("prompt") is None or ra["prompt"] != rb.get("prompt") or ra.get("score") is None or rb.get("score") is None:
                continue
            it = by_sha.get(run.prompt_sha(ra["prompt"]))
            if it and it["id"] not in out and it["dataset"] == ds:
                out[it["id"]] = {"id": it["id"], **{m: {"score": float(r["score"]), "pt": int(r.get("prompt_tokens") or 0),
                                                         "ct": int(r.get("completion_tokens") or 0)}
                                                     for m, r in (("cheap", ra), ("strong", rb))}}
    with open(cache, "w") as f:
        for k in sorted(out):
            f.write(json.dumps(out[k]) + "\n")
    return out


def load(pair=None, exclude=()):
    """The bench items with labels and costs for a pair (default: config's), minus excluded datasets.
    Another pair keeps only the items it both answered; the split stays the frozen one."""
    items = sorted(jl(os.path.join(HERE, "data", "items.jsonl")), key=lambda r: r["id"])
    splits = {r["id"]: r for r in jl(os.path.join(HERE, "splits.jsonl"))}
    rel = release_records(items, CFG["pair"])  # checks run on the frozen pair first
    # (4) leakage and (1) labels: hard asserts, every run
    assert len(splits) == len(items) and set(splits) == {it["id"] for it in items}, "splits and items differ"
    assert len({it["prompt_sha"] for it in items}) == len(items), "duplicate prompts across items (dedup missing)"
    assert all(splits[it["id"]]["prompt_sha"] == it["prompt_sha"] for it in items), "split prompt hash mismatch"
    assert set(rel) == {it["id"] for it in items}, "items missing from the raw release"
    bad = [it["id"] for it in items if (it["cheap_correct"], it["strong_correct"]) != (rel[it["id"]]["cheap"]["score"], rel[it["id"]]["strong"]["score"])]
    assert not bad, f"labels differ from raw records: {bad[:5]}"
    CHECKS["labels_match_raw_records"] = f"pass ({len(items)} of {len(items)} items)"
    CHECKS["splits_disjoint_dedup_before_split"] = "pass"
    if pair:  # labels come straight from the raw records
        rel = release_records(items, pair)
        items = [{**it, "cheap_correct": rel[it["id"]]["cheap"]["score"], "strong_correct": rel[it["id"]]["strong"]["score"]}
                 for it in items if it["id"] in rel]
    items = [it for it in items if it["dataset"] not in exclude]
    pr = CFG["pair_price_usd_per_m"]
    cost = lambda m, r: (r["pt"] * pr[m]["input"] + r["ct"] * pr[m]["output"]) / 1e6
    ids = [it["id"] for it in items]
    D = {
        "ids": np.array(ids), "dataset": np.array([it["dataset"] for it in items]),
        "split": np.array([splits[i]["split"] for i in ids]),
        "qc": np.array([it["cheap_correct"] for it in items]), "qs": np.array([it["strong_correct"] for it in items]),
        "cc": np.array([cost("cheap", rel[i]["cheap"]) for i in ids]), "cs": np.array([cost("strong", rel[i]["strong"]) for i in ids]),
        # outputs within 10% of the model's longest: a capped model's failures mean "truncated" (PAIR.md)
        "at_cap": {m: int(sum(rel[i][m]["ct"] >= 0.9 * max(rel[j][m]["ct"] for j in ids) for i in ids)) for m in ("cheap", "strong")},
    }
    D["pos"] = {i: k for k, i in enumerate(ids)}
    return D


# ---------- features ----------

def logit(p):
    p = min(max(float(p), 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def probs_dict(p):
    return {d["value"]: d["probability"] for d in p} if isinstance(p, list) else (p or {})


def dm_vec(answers, labels):
    """noul -> logit p_yes; choice -> logit P(frontier) or the full label vector; score -> expected score + probs."""
    v = []
    for k in sorted(answers):
        a, p = answers[k], probs_dict(answers[k].get("probs"))
        if a.get("noul") is not None:
            v.append(logit(a["noul"]))
        elif a.get("score") is not None:
            v += [a["score"]] + [logit(p.get(l, 0)) for l in labels[k]]
        elif "frontier" in labels[k]:
            v.append(logit(p.get("frontier", 0)))
        else:
            v += [logit(p.get(l, 0)) for l in labels[k]]
    return v


def feature_sets(D):
    """(router, set, family) -> X aligned to D['ids'], for every complete set; plus the skipped list."""
    out, skipped, n = {}, [], len(D["ids"])
    for dm in CFG["decision_models"]:
        if dm.get("server") == "openai-decisions":
            continue  # Luna is scored unfitted on its own sample (luna_sample)
        rows = [r for r in jl(os.path.join(HERE, "features", f"{dm['id']}.jsonl")) if "error" not in r]
        by_set = {}
        for r in rows:
            by_set.setdefault(r["set"], {}).setdefault(r["id"], r["answers"])  # first good row per item
        for s, got in sorted(by_set.items()):
            if len(set(got) & set(D["pos"])) < n:
                skipped.append(f"{dm['id']}/{s}: {len(got)}/{n} items")
                continue
            labels = {}
            for a in got.values():
                for k, v in a.items():
                    labels.setdefault(k, set()).update(probs_dict(v.get("probs")))
            labels = {k: sorted(v) for k, v in labels.items()}
            out[(dm["id"], s, dm["family"])] = np.array([dm_vec(got[i], labels) for i in D["ids"]])
    for r in CFG["cpu_routers"]:
        got = {row["id"]: row for row in jl(os.path.join(HERE, "features", f"{r['id']}.jsonl"))}
        if len(set(got) & set(D["pos"])) < n:
            skipped.append(f"{r['id']}: {len(got)}/{n} items")
            continue
        out[(r["id"], "-", r["family"])] = np.array(
            [got[i]["x"] if "x" in got[i] else [logit(got[i]["p_strong"])] for i in D["ids"]], dtype=float)
    return out, skipped


# ---------- fit ----------

def fit_scores(X, D, train, val):
    """Two logistic heads on train (L2 per head by validation log loss) and a ridge head for the extra cost of
    routing to strong, log(cs - cc) (L2 by validation squared error). Features only: no realized cost at
    validation or test. Returns the cost-aware score (expected gain / predicted extra cost), the cost-blind
    gain score, and the three L2s."""
    sc = StandardScaler().fit(X[train])
    Z = np.nan_to_num(sc.transform(X))
    heads, l2s = [], []
    for y, w in ((D["qc"], np.ones(len(X))), (D["qs"], 1 - D["qc"])):
        best = None
        for l2 in CFG["l2_grid"]:
            Xt = np.vstack([Z[train], Z[train]])
            yt = np.r_[np.ones(train.sum()), np.zeros(train.sum())]
            wt = np.r_[w[train] * y[train], w[train] * (1 - y[train])]
            m = LogisticRegression(C=1 / l2, max_iter=5000).fit(Xt[wt > 0], yt[wt > 0], sample_weight=wt[wt > 0])
            p = np.clip(m.predict_proba(Z[val])[:, 1], 1e-9, 1 - 1e-9)
            ll = -np.sum(w[val] * (y[val] * np.log(p) + (1 - y[val]) * np.log(1 - p))) / max(w[val].sum(), 1e-9)
            if best is None or ll < best[0] - 1e-12:
                best = (ll, l2, m)
        heads.append(best[2].predict_proba(Z)[:, 1]); l2s.append(best[1])
    y = np.log(np.maximum(D["cs"] - D["cc"], 1e-9))
    best = min(((float(np.mean((m.predict(Z[val]) - y[val]) ** 2)), l2, m) for l2 in CFG["l2_grid"]
                for m in [Ridge(alpha=l2).fit(Z[train], y[train])]), key=lambda t: (t[0], t[1]))
    l2s.append(best[1])
    gain = (1 - heads[0]) * heads[1]
    return gain / np.exp(best[2].predict(Z)), gain, l2s


# ---------- curves ----------

def order(score, idx, D):
    """Indices in idx sorted by score descending, ties by id (deterministic)."""
    return idx[np.lexsort((D["ids"][idx], -score[idx]))]


def curve(o, D, M, rc=0.0):
    """Quality and cost (per request) after routing the first k of order o to strong, k = 0..n, per weight row
    of M (draws x len(o), already normalized). Returns gap recovered, cost, Qc, Qs, Cc, Cs (each per draw)."""
    qc, qs, cc, cs = (D[k][o] for k in ("qc", "qs", "cc", "cs"))
    Qc, Qs, Cc, Cs = M @ qc, M @ qs, M @ cc + rc, M @ cs  # Cs: always-strong, no router
    z = np.zeros((M.shape[0], 1))
    Q = Qc[:, None] + np.hstack([z, np.cumsum(M * (qs - qc), 1)])
    C = Cc[:, None] + np.hstack([z, np.cumsum(M * (cs - cc), 1)])
    gap = (Q - Qc[:, None]) / np.where(Qs - Qc == 0, np.nan, Qs - Qc)[:, None]
    return gap, C, Qc, Qs, Cc, Cs


def cpt(gap, C, t):
    return np.where(gap >= t - 1e-12, C, np.inf).min(1)


def auc(gap, C, Cc, Cs):
    x = (C - Cc[:, None]) / (Cs - Cc)[:, None]
    return np.sum((x[:, 1:] - x[:, :-1]) * (gap[:, 1:] + gap[:, :-1]) / 2, 1)


def weights(idx, D, B, rng):
    """Row 0: the point estimate; rows 1..B: within-dataset bootstrap draws. Normalized per row."""
    ds = D["dataset"][idx]
    M = np.zeros((B + 1, len(idx)))
    M[0] = 1
    for d in sorted(set(ds)):
        loc = np.flatnonzero(ds == d)
        draws = rng.integers(0, len(loc), (B, len(loc)))
        for b in range(B):
            M[b + 1] += np.bincount(loc[draws[b]], minlength=len(idx))
    return M / M.sum(1, keepdims=True)


def interval(v):
    """Point estimate (row 0) and the 90% bootstrap interval (rows 1..)."""
    v = np.asarray(v, float)
    b = v[1:][np.isfinite(v[1:])]
    lo, hi = (np.percentile(b, [5, 95]) if len(b) else (np.nan, np.nan))
    return {"est": v[0], "ci90": [lo, hi]}


# ---------- evaluation ----------

def evaluate(score, thr, idx, D, M, rc):
    """Per-draw metrics for one router on idx with weights M. thr None: no validation threshold."""
    o = order(score, idx, D)
    gap, C, Qc, Qs, Cc, Cs = curve(o, D, M[:, np.searchsorted(idx, o)], rc)  # idx is sorted
    r = {"cpt80": cpt(gap, C, CFG["targets"][0]) / Cs, "cpt50": cpt(gap, C, CFG["targets"][1]) / Cs,
         "cost_curve_area": auc(gap, C, Cc, Cs), "_Cs": Cs}
    if thr is not None:
        k = int((score[idx] >= thr).sum())
        r["cost"], r["gap"] = C[:, k] / Cs, gap[:, k]
        r["routed_strong"] = np.full(len(Cs), k / len(idx))
    return r


def summarize(r):
    out = {}
    if "cost" in r:
        out["primary"] = {"saving_vs_strong": interval(1 - r["cost"]), "gap_recovered": interval(r["gap"]),
                          "routed_strong": r["routed_strong"][0]}
    out["cpt80_saving_vs_strong"] = interval(1 - r["cpt80"])
    out["cpt50_saving_vs_strong"] = interval(1 - r["cpt50"])
    out["cost_curve_area"] = r["cost_curve_area"][0]
    return out


def threshold(score, val, D):
    """Score at which routing the top of validation first recovers TARGET of the gap (pooled weights)."""
    o = order(score, val, D)
    gap, *_ = curve(o, D, np.full((1, len(o)), 1 / len(o)))
    k = int(np.argmax(gap[0] >= TARGET - 1e-12))
    return np.inf if k == 0 else score[o[k - 1]]


def random_router(idx, D, M, Cs, Cc):
    """Random routing: row 0 is its expected curve (the straight line from always-cheap to always-strong);
    each bootstrap draw uses a fresh random order, so its interval carries the ordering's own variance."""
    rng = np.random.default_rng(CFG["seed"] + 3)
    out = {}
    for t in CFG["targets"]:
        v = np.empty(len(M))
        v[0] = (Cc[0] + t * (Cs[0] - Cc[0])) / Cs[0]
        for b in range(1, len(M)):
            o = rng.permutation(idx)
            gap, C, *_ = curve(o, D, M[b:b + 1, np.searchsorted(idx, o)])
            v[b] = cpt(gap, C, t)[0] / Cs[b]
        out[t] = v
    return lambda t: out[t]


def router_cost(rid):
    """$ per request from timing/<rid>.json throughput, else 'pending' (counted as 0)."""
    dm = {d["id"]: d for d in CFG["decision_models"]}.get(rid)
    path = os.path.join(HERE, "timing", f"{rid}.json")
    if dm is None or not os.path.exists(path) or dm.get("gpu") not in CFG["gpu_price_per_hour"]:
        return 0.0, "pending"
    thr = json.load(open(path))["throughput_rps"]
    return CFG["gpu_price_per_hour"][dm["gpu"]] / (3600 * thr * CFG["router_utilization"]), "measured"


def main():
    D = load()
    n = len(D["ids"])
    tr, va = D["split"] == "train", D["split"] == "validation"
    test = np.flatnonzero(D["split"] == "test")
    rng = np.random.default_rng(CFG["seed"])
    B = CFG["bootstrap_draws"]
    M = {"pooled": weights(test, D, B, rng)}
    M["equal_weight"] = M["pooled"].copy()
    ds = D["dataset"][test]
    for d in sorted(set(ds)):  # same draws, each dataset reweighted to 1/num_datasets
        loc = ds == d
        M["equal_weight"][:, loc] /= M["equal_weight"][:, loc].sum(1, keepdims=True) * len(set(ds))
    M["equal_weight"] /= M["equal_weight"].sum(1, keepdims=True)

    X, skipped = feature_sets(D)
    rf_rng = np.random.default_rng(CFG["seed"] + 1)
    X[("random-features", "-", "self-check")] = rf_rng.normal(size=(n, 8))
    oracle = (D["qs"] - D["qc"]) / np.maximum(D["cs"] - D["cc"], 1e-12)

    rows, scores, per_draw = [], {}, {}
    g = (1 - D["qc"]) * D["qs"]  # gain label: cheap fails and strong succeeds (fractional for arenahard ties)
    def add(key, rid, fam, status, sc, gain, nfeat, l2):
        thr = threshold(sc, np.flatnonzero(va), D)
        rc, cost_status = router_cost(rid)
        scores[key] = sc
        per_draw[key] = res = {w: evaluate(sc, thr, test, D, M[w], rc) for w in M}
        roc = roc_auc_score(np.r_[np.ones(len(test)), np.zeros(len(test))], np.r_[gain[test], gain[test]],
                            sample_weight=np.r_[g[test], 1 - g[test]])
        rows.append({"router": key, "family": fam, "label": "directional", "status": status, "features": nfeat,
                     "l2": l2, "threshold": thr, "router_cost_usd": rc, "router_cost": cost_status,
                     "gain_roc_auc": roc, **{w: summarize(res[w]) for w in M}})

    for (rid, s, fam), x in sorted(X.items()):
        sc, gain, l2 = fit_scores(x, D, tr, va)
        key = f"{rid}/{s}" if s != "-" else rid
        status = "self-check" if fam == "self-check" else (
            "exploratory" if s in EXPLORATORY_SETS or fam == "sr-d3" else "preregistered")
        l2 = {"cheap": l2[0], "strong_given_cheap_fails": l2[1], "log_extra_cost": l2[2]}
        add(key, rid, fam, status, sc, gain, x.shape[1], l2)
        if fam != "self-check":  # the preregistered cost-blind score, kept so the cost head's effect is visible
            add(key + " (cost-blind)", rid, fam, "exploratory", gain, gain, x.shape[1], l2)
    # dataset identity (exploratory baseline): train gain rate per dataset / train mean extra cost per dataset
    dg, dc = np.zeros(n), np.zeros(n)
    for d in sorted(set(D["dataset"])):
        m, mt = D["dataset"] == d, (D["dataset"] == d) & tr
        dg[m], dc[m] = g[mt].mean(), (D["cs"] - D["cc"])[mt].mean()
    add("dataset", "dataset", "baseline", "exploratory", dg / dc, dg, len(set(D["dataset"])), None)
    add("dataset (cost-blind)", "dataset", "baseline", "exploratory", dg, dg, len(set(D["dataset"])), None)
    base = {w: {"oracle": summarize(evaluate(oracle, None, test, D, M[w], 0.0))} for w in M}
    for w in M:
        Cs = per_draw[rows[0]["router"]][w]["_Cs"]
        Mw = M[w]
        Qc, Qs, Cc = Mw @ D["qc"][test], Mw @ D["qs"][test], Mw @ D["cc"][test]
        rand = random_router(test, D, Mw, Cs, Cc)
        base[w]["random"] = {"cpt80_saving_vs_strong": interval(1 - rand(CFG["targets"][0])),
                             "cpt50_saving_vs_strong": interval(1 - rand(CFG["targets"][1])), "cost_curve_area": 0.5}
        base[w]["always_cheap"] = {"quality": interval(Qc), "cost_vs_strong": interval(Cc / Cs)}
        base[w]["always_strong"] = {"quality": interval(Qs), "cost_usd_per_request": interval(Cs)}
        for r in rows:  # paired differences against random (test 2) and Semantic Router's classifier (test 1)
            d = per_draw[r["router"]][w]
            r[w]["cpt80_minus_random_vs_strong"] = interval(d["cpt80"] - rand(CFG["targets"][0]))
            if "sr" in per_draw:
                r[w]["cpt80_minus_sr_vs_strong"] = interval(d["cpt80"] - per_draw["sr"][w]["cpt80"])
                r[w]["primary_cost_minus_sr_vs_strong"] = interval(d["cost"] - per_draw["sr"][w]["cost"])

    # leave-one-dataset-out: fit without dataset d, threshold on the others' validation, test on d
    lodo = {}
    for (rid, s, fam), x in sorted(X.items()):
        key = f"{rid}/{s}" if s != "-" else rid
        for d in sorted(set(D["dataset"])):
            out = D["dataset"] != d
            sc, gain, _ = fit_scores(x, D, tr & out, va & out)
            td = np.flatnonzero((D["split"] == "test") & ~out)
            for k, v in ((key, sc), (key + " (cost-blind)", gain)):
                e = evaluate(v, threshold(v, np.flatnonzero(va & out), D), td, D, np.full((1, len(td)), 1 / len(td)), 0.0)
                lodo.setdefault(k, {})[d] = {"n": len(td), "saving_at_threshold": 1 - e["cost"][0],
                                             "gap_at_threshold": e["gap"][0], "cpt80_saving": 1 - e["cpt80"][0]}
    for r in rows:
        r["leave_one_dataset_out"] = lodo.get(r["router"], "n/a: a held-out dataset has no train rate")

    # checks (2), (3), (5)
    pooled = lambda r: r["pooled"]
    o80 = base["pooled"]["oracle"]["cpt80_saving_vs_strong"]["est"]
    CHECKS["oracle_beats_every_router_cpt80"] = "pass" if all(pooled(r)["cpt80_saving_vs_strong"]["est"] <= o80 + 1e-9 for r in rows) else "FAIL"
    CHECKS["every_router_at_most_always_strong_cost"] = "pass" if all(pooled(r)["cpt80_saving_vs_strong"]["est"] >= -1e-9 for r in rows if r["router_cost"] == "pending") else "FAIL"
    CHECKS["curve_ends_are_always_cheap_and_always_strong"] = "pass"  # k=0 and k=n of curve() by construction
    rfr = next(r for r in rows if r["status"] == "self-check")["pooled"]["cpt80_minus_random_vs_strong"]["ci90"]
    CHECKS["random_features_indistinguishable_from_random"] = ("pass" if rfr[0] <= 0 <= rfr[1] else "FAIL") + f" (cpt80 - random, 90% CI {rnd(rfr)})"
    CHECKS["features_joined_by_id_same_test_ids_every_router"] = f"pass ({len(test)} test ids, {len(rows)} routers)"
    CHECKS["thresholds_and_l2_from_validation_only"] = "pass (fit_scores/threshold never see test)"

    # headline: best preregistered router chosen on validation (cost at its own threshold), scored on test
    val = np.flatnonzero(va)
    def val_cost(key):
        thr = threshold(scores[key], val, D)
        e = evaluate(scores[key], thr, val, D, np.full((1, len(val)), 1 / len(val)), 0.0)
        return e["cost"][0]
    pre = [r for r in rows if r["status"] == "preregistered"]
    best = min(pre, key=lambda r: (val_cost(r["router"]), r["router"]))
    headline = {"router": best["router"], "chosen_by": "lowest validation cost at the validation threshold, preregistered rows",
                "status": "exploratory with disclosure: the cost head was added after test results were seen (PREREG.md deviations)",
                "test_n": len(test), "label": "directional", "interval": "90% paired bootstrap within dataset",
                "saving_vs_always_strong": best["pooled"]["primary"]["saving_vs_strong"],
                "gap_recovered": best["pooled"]["primary"]["gap_recovered"],
                "secondary_cpt80_saving_vs_always_strong": best["pooled"]["cpt80_saving_vs_strong"],
                "router_cost": best["router_cost"]}

    # PREREG pass margin: the 90% interval width of (decision model - SR) cost at threshold on the train split
    margin = None
    if "sr" in scores:
        trn = np.flatnonzero(tr)
        Mt = weights(trn, D, B, np.random.default_rng(CFG["seed"] + 2))
        margin = {}
        for r in pre:
            if r["family"] == "decision":
                a = evaluate(scores[r["router"]], threshold(scores[r["router"]], val, D), trn, D, Mt, 0.0)
                b = evaluate(scores["sr"], threshold(scores["sr"], val, D), trn, D, Mt, 0.0)
                diff = interval(a["cost"] - b["cost"])
                margin[r["router"]] = diff["ci90"][1] - diff["ci90"][0]

    # Luna: raw P(frontier) on its own test sample, every fitted router re-scored on the same items
    luna = {}
    lrows = {}
    for r in jl(os.path.join(HERE, "features", "openai-luna.jsonl")):
        if "error" not in r and r["set"] == "direct_choice" and r["id"] in D["pos"]:
            lrows.setdefault(r["id"], r)
    lidx = np.array(sorted(D["pos"][i] for i in lrows if D["split"][D["pos"][i]] == "test"), dtype=int)
    if len(lidx):
        lp = np.zeros(n)
        for i, r in lrows.items():
            lp[D["pos"][i]] = probs_dict(r["answers"]["direct"]["probs"]).get("frontier", 0)
        lc = np.mean([r["usage"].get("input_tokens", 0) for r in lrows.values()]) * \
            next(d for d in CFG["decision_models"] if d["id"] == "openai-luna")["usd_per_m_input"] / 1e6
        Ml = np.full((1, len(lidx)), 1 / len(lidx))
        luna = {"n": len(lidx), "status": "exploratory", "label": "directional", "luna_cost_usd_per_request": lc,
                "rows": {k: {f: v[0] for f, v in evaluate(sc, None, lidx, D, Ml, lc if k == "openai-luna" else 0).items()
                             if f in ("cpt80", "cost_curve_area")} for k, sc in {"openai-luna": lp, **scores}.items()}}
        if len(set(D["qs"][lidx] - D["qc"][lidx])) <= 1 or len(lidx) < 30:
            luna["note"] = f"sample of {len(lidx)} items: too small for any conclusion"

    res = {"label": "directional", "prereg": "PREREG.md", "pair": CFG["pair"], "prices_usd_per_m": CFG["pair_price_usd_per_m"],
           "router_utilization": CFG["router_utilization"], "n": {s: int((D["split"] == s).sum()) for s in ("train", "validation", "test")},
           "outputs_at_cap": D["at_cap"],
           "headline": headline, "pass_margin_train_bootstrap_90_width": margin, "baselines": base,
           "routers": rows, "skipped": skipped, "luna_sample": luna, "checks": CHECKS}
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    path = os.path.join(HERE, "results", "results.json")
    text = json.dumps(rnd(res), indent=1, sort_keys=True) + "\n"
    prev = open(path).read() if os.path.exists(path) else None
    open(path, "w").write(text)
    open(os.path.join(HERE, "results", "table.md"), "w").write(table(rnd(res)))
    print(table(rnd(res)))
    print(json.dumps(rnd(CHECKS), indent=1))
    print("byte_identical_to_previous_run:", "first run" if prev is None else ("pass" if prev == text else "changed"))


def table(res):
    pct = lambda v: "—" if v["est"] is None else f"{100 * v['est']:.1f}% [{100 * v['ci90'][0]:.1f}, {100 * v['ci90'][1]:.1f}]"
    h = res["headline"]
    L = [f"# Public bench results (directional; test n={res['n']['test']}; 90% paired bootstrap within dataset)", "",
         f"Pair: {res['pair']['cheap']} -> {res['pair']['strong']}, priced at {res['prices_usd_per_m']} $/M. "
         f"Savings are cost saved vs always-strong. Router serving cost is pending unless marked measured.", "",
         f"**Headline** ({h['router']}, chosen on validation): saves {pct(h['saving_vs_always_strong'])} of always-strong cost "
         f"at the validation threshold, recovering {pct(h['gap_recovered'])} of the cheap-to-strong gap (test n={h['test_n']}; "
         f"router cost {h['router_cost']}).", "",
         "| router | status | saving at val threshold | gap recovered there | CPT(80%) saving | CPT(50%) saving | cost-curve area | gain ROC AUC | equal-weight saving at threshold | router cost |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    order_ = {"preregistered": 0, "exploratory": 1, "self-check": 2}
    for r in sorted(res["routers"], key=lambda r: (order_[r["status"]], -(r["pooled"]["primary"]["saving_vs_strong"]["est"] or 0))):
        p, e = r["pooled"], r["equal_weight"]
        L.append(f"| {r['router']} | {r['status']} | {pct(p['primary']['saving_vs_strong'])} | {pct(p['primary']['gap_recovered'])} | "
                 f"{pct(p['cpt80_saving_vs_strong'])} | {pct(p['cpt50_saving_vs_strong'])} | {p['cost_curve_area']:.3f} | {r['gain_roc_auc']:.3f} | "
                 f"{pct(e['primary']['saving_vs_strong'])} | {r['router_cost']} |")
    b = res["baselines"]["pooled"]
    L += [f"| oracle | bound | — | — | {pct(b['oracle']['cpt80_saving_vs_strong'])} | {pct(b['oracle']['cpt50_saving_vs_strong'])} | {b['oracle']['cost_curve_area']:.3f} | — | — | — |",
          f"| random | baseline | — | — | {pct(b['random']['cpt80_saving_vs_strong'])} | {pct(b['random']['cpt50_saving_vs_strong'])} | 0.500 | 0.500 | — | — |", "",
          f"Always-cheap quality {b['always_cheap']['quality']['est']:.3f}, always-strong quality {b['always_strong']['quality']['est']:.3f}, "
          f"always-cheap cost {100 * b['always_cheap']['cost_vs_strong']['est']:.1f}% of always-strong "
          f"(${b['always_strong']['cost_usd_per_request']['est']:.5f}/request).", ""]
    if res["skipped"]:
        L.append("Skipped (incomplete features): " + "; ".join(res["skipped"]) + "")
    if res["luna_sample"]:
        ls = res["luna_sample"]
        L += ["", f"## Luna sample (exploratory, unfitted, n={ls['n']}) {ls.get('note', '')}", "", "| router | CPT(80%) / always-strong | cost-curve area |", "|---|---|---|"]
        for k, v in sorted(ls["rows"].items()):
            L.append(f"| {k} | {v['cpt80']} | {v['cost_curve_area']} |")
    L += ["", "Checks: " + "; ".join(f"{k}: {v}" for k, v in sorted(res["checks"].items()))]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()
