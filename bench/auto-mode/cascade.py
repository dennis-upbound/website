# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml", "numpy", "scipy", "scikit-learn"]
# ///
"""Router plus checker (PREREG 2026-12-07, exploratory): Semantic Router at its 90%-kept cut, then a decision
model checks each answer kept on cheap and escalates when P(correct) is under a threshold picked per target
with the nines rule (CP 95% upper bound on inner-validation regression under the target). Nesting, folds and
refit bootstrap as nines.py. Cost: stage-1 items pay strong; kept items pay cheap, plus strong if escalated.

BENCH_DIR=DIR uv run checker/cascade.py   # reads DIR/checker/<checker>.jsonl, writes DIR/results/checker.json
"""
import json, os, sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy.stats import beta

for d in (os.path.dirname(os.path.dirname(os.path.abspath(__file__))), os.path.dirname(os.path.abspath(__file__))):
    sys.path.insert(0, d)  # the private repo's routing/ (checker/cascade.py), or the public copy's root (cascade.py)
import fit
import nines
from cv import INNER_VAL, K, REFIT_DRAWS, WORKERS, strat
from fit import CFG, HERE, rnd
from nines import GRID, TARGETS

ROUTER = "sr"
CHECKERS = {"otel-26b": "OTel-Decision 26B", "karpo-4b": "karpo 4B"}
D = fit.load(exclude=("arenahard",))
n = len(D["ids"])
feats, _ = fit.feature_sets(D)
x = next(v for (rid, s, _), v in feats.items() if rid == ROUTER)
P = {}
for c in CHECKERS:
    path = os.path.join(HERE, "checker", f"{c}.jsonl")
    got = {r["id"]: r["correct"] for r in map(json.loads, open(path)) if r.get("correct") is not None} if os.path.exists(path) else {}
    if set(D["ids"]) <= set(got):
        P[c] = np.array([got[i] for i in D["ids"]], float)
    else:
        print(f"{c}: {len(set(D['ids']) - set(got))} items without an answer, skipped")
sp_all, bad_all = D["qs"] == 1, (D["qc"] == 0) & (D["qs"] == 1)


def checker_usd(c):
    """The checker's own $ per request: its measured mean latency in checker/<c>.jsonl as GPU time, shared by the
    registry's concurrency, at the GPU's list price and the bench's router utilization (fit.router_cost's)."""
    dm = {d["id"]: d for d in fit.REGISTRY}[c]
    ms = [r["ms"] for r in map(json.loads, open(os.path.join(HERE, "checker", f"{c}.jsonl"))) if r.get("ms")]
    if not ms:  # the public copy of the main pair's checker answers carries no timings
        return None
    return CFG["gpu_price_per_hour"][dm["gpu"]] / 3600 * float(np.mean(ms)) / 1000 / dm["concurrency"] / CFG["router_utilization"]


def theta(p, r1, va, t):
    """Escalate kept items with P(correct) <= theta: the cheapest (fewest escalated) meeting the bound on va."""
    kept = va[~r1[va]]
    sp = int(sp_all[va].sum())
    o = kept[np.lexsort((D["ids"][kept], p[kept]))]
    bad = bad_all[o]
    k_reg = bad.sum() - np.r_[0, np.cumsum(bad)]
    ub = np.where(k_reg >= sp, 1.0, beta.ppf(0.95, k_reg + 1, np.maximum(sp - k_reg, 1)))
    ok = np.flatnonzero(ub < t)
    j = int(ok[0]) if len(ok) else len(o)
    return -np.inf if j == 0 else (np.inf if j == len(o) else p[o[j - 1]]), j == len(o)


def fit_policy(fit_idx, score_idx, seed):
    """Stage-1 routes and, per checker and target, the escalation mask and whether it escalates all."""
    inner = strat(fit_idx, D, np.random.default_rng(seed), round(1 / INNER_VAL)) == 0
    va = fit_idx[inner]
    _, routes = nines.fit_cut(x, D, fit_idx, score_idx, seed)
    r1 = routes[0.1][0]
    out = {}
    for c, p in P.items():
        for t in TARGETS:
            th, all_up = theta(p, r1, va, t)
            out[(c, t)] = (~r1 & (p <= th), all_up)
    return r1, out


def at(r1, esc, idx):
    qc, qs, cc, cs = (D[k][idx] for k in ("qc", "qs", "cc", "cs"))
    a, e = r1[idx], esc[idx]
    final, sp = a | e, qs == 1
    return {"regression": float(((qc == 0) & ~final & sp).sum() / max(sp.sum(), 1)),
            "saving": float(1 - np.where(a, cs, cc + e * cs).sum() / cs.sum()),
            "net": float(np.where(final, qs, qc).sum() / qs.sum()), "share_escalated": float(e[~a].mean()) if (~a).any() else 0.0,
            "n_strong_pass": int(sp.sum())}


def draw(b):
    rng = np.random.default_rng(CFG["seed"] + 2000 + b)
    bag = np.zeros(n, bool)
    for d in sorted(set(D["dataset"])):
        loc = np.flatnonzero(D["dataset"] == d)
        bag[loc[rng.integers(0, len(loc), len(loc))]] = True
    fit_idx, oob = np.flatnonzero(bag), np.flatnonzero(~bag)
    r1, pol = fit_policy(fit_idx, oob, CFG["seed"] + b)
    return {k: at(r1, e, oob) for k, (e, _) in pol.items()}


def curve(r1, p, idx):
    """Escalating the j lowest-P kept items, j = 0..m (pooled out-of-fold stage 1): regression and net on GRID."""
    kept = idx[~r1[idx]]
    o = kept[np.lexsort((D["ids"][kept], p[kept]))]
    qc, qs, cc, cs = (D[k] for k in ("qc", "qs", "cc", "cs"))
    base = np.where(r1[idx], cs[idx], cc[idx]).sum()
    cost = (base + np.r_[0, np.cumsum(cs[o])]) / cs[idx].sum()
    reg = (bad_all[o].sum() - np.r_[0, np.cumsum(bad_all[o])]) / sp_all[idx].sum()
    net = (np.where(r1[idx], qs[idx], qc[idx]).sum() + np.r_[0, np.cumsum(qs[o] - qc[o])]) / qs[idx].sum()
    g_reg, g_net = [], []
    for g in GRID:
        ok = np.flatnonzero(cost <= g + 1e-12)
        g_reg.append(float(reg[ok].min()) if len(ok) else np.nan)
        g_net.append(float(net[ok].max()) if len(ok) else np.nan)
    return [g_reg, g_net]


def main():
    folds = strat(np.arange(n), D, np.random.default_rng(CFG["seed"]), K)
    r1 = np.zeros(n, bool)
    esc = {k: np.zeros(n, bool) for k in ((c, t) for c in P for t in TARGETS)}
    flags = {k: 0 for k in esc}
    for f in range(K):
        te = np.flatnonzero(folds == f)
        r, pol = fit_policy(np.flatnonzero(folds != f), te, CFG["seed"] + 1 + f)
        r1[te] = r[te]
        for k, (e, all_up) in pol.items():
            esc[k][te] = e[te]
            flags[k] += all_up
    with ProcessPoolExecutor(WORKERS) as ex:
        draws = list(ex.map(draw, range(REFIT_DRAWS)))
    idx = np.arange(n)
    rows = {}
    for c, p in P.items():
        tg = {}
        for t in TARGETS:
            v = at(r1, esc[(c, t)], idx)
            d = {m: np.array([dr[(c, t)][m] for dr in draws]) for m in ("regression", "saving", "net")}
            v.update({f"{m}_ci90": list(np.percentile(a, [5, 95])) for m, a in d.items()})
            v["meets_target_share"] = float((d["regression"] <= t).mean())
            # the saving above counts model calls only; the checker's own GPU time on every kept request, against it
            if checker_usd(c) is not None:
                chk = checker_usd(c) * (~r1).sum()
                v["checker_cost_share_of_saving"] = float(chk / (v["saving"] * D["cs"].sum())) if v["saving"] > 0 else None
                v["saving_net_of_checker"] = float(v["saving"] - chk / D["cs"].sum())
            v["status"] = ("not resolvable" if v["n_strong_pass"] < 3 / t else "not reached" if flags[(c, t)] == K else
                           "unresolved" if v["regression_ci90"][0] <= t < v["regression_ci90"][1] else "ok")
            tg[str(t)] = v
        b = np.minimum((p * 10).astype(int), 9)
        ece = sum(abs(p[b == j].mean() - D["qc"][b == j].mean()) * (b == j).mean() for j in range(10) if (b == j).any())
        fails = ~r1 & (D["qc"] == 0)
        rows[f"{ROUTER}+{c}"] = {"label": f"Semantic Router + {CHECKERS[c]} checker", "family": "router + checker",
                                 "targets": tg, "grid": curve(r1, p, idx), "checker_ece": float(ece),
                                 "checker_miss_rate_99": float((fails & ~esc[(c, 0.01)]).sum() / max(fails.sum(), 1)),
                                 "checker_miss_rate_95": float((fails & ~esc[(c, 0.05)]).sum() / max(fails.sum(), 1)),
                                 "escalates_all_99": flags[(c, 0.01)] == K,
                                 "n_cheap_fail_kept": int(fails.sum()),
                                 "checker_usd_per_request": checker_usd(c), "saving_is_net_of_checker": False}
    out = {"pair": CFG["pair"], "n": n, "router": ROUTER, "stage1_share_to_strong": float(r1.mean()),
           "cascade": nines.cascade(idx, D), "rows": rows,
           # the bound for this design: the same stage 1, then a perfect checker on what it keeps (no regressions)
           "perfect_checker": at(r1, ~r1 & (D["qc"] < 1), idx)}
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    json.dump(rnd(out), open(os.path.join(HERE, "results", "checker.json"), "w"), indent=1, sort_keys=True)
    for k, r in rows.items():
        print(r["label"], {t: (round(v["saving"], 3), [round(z, 3) for z in v["saving_ci90"]], v["status"]) for t, v in r["targets"].items()},
              "ECE", round(r["checker_ece"], 3), "miss", round(r["checker_miss_rate_99"], 3))
    print("cascade bound", round(out["cascade"]["saving"], 3), "router + perfect checker", round(out["perfect_checker"]["saving"], 3))


if __name__ == "__main__":
    main()
