# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml", "numpy", "scipy", "scikit-learn", "xgboost==3.1.2"]
# ///
"""100 real requests for the post's routing concept figure (exploratory illustration, not a result).

BENCH_DIR=<9,095-item bench> uv run waffle.py     # -> results/waffle.json

A fixed-seed sample of 100 test-split items, stratified so its cheap-model pass share matches the whole test
split's (arenahard out, as in nines). Per item: the labels, the costs, and where three routers send it at 90%
kept, from the same out-of-fold routes nines.py pools: Random, the best learned router (the XGBoost stack, else
Semantic Router) and the perfect router (strong only where the cheap model fails and the strong one passes).
"""
import json, os

import numpy as np

import nines
from fit import CFG, HERE, rnd

SEED, N = 20261207, 100


def main():
    (name, opts), = nines.RUNS.items()
    D, X, folds, Xf, extra = nines.setup(opts)
    best = "stack/xgb" if "stack/xgb" in X else "sr"
    strong = {"random": nines.routes(D, X, folds, Xf, "random", 0.1), "best": nines.routes(D, X, folds, Xf, best, 0.1),
              "perfect": (D["qs"] - D["qc"]) / np.maximum(D["cs"] - D["cc"], 1e-12) > 0}
    test = np.flatnonzero(D["split"] == "test")
    rng = np.random.default_rng(SEED)
    k = round(N * (D["qc"][test] == 1).mean())  # cheap passes in the sample, matching the test split
    pick = np.sort(np.r_[rng.choice(test[D["qc"][test] == 1], k, replace=False),
                         rng.choice(test[D["qc"][test] != 1], N - k, replace=False)])
    out = {"seed": SEED, "n": N, "pair": opts.get("pair", CFG["pair"]), "best": best, "best_label": (extra.get(best) or nines.describe(best))["label"],
           "test_items": len(test), "test_cheap_pass_share": float((D["qc"][test] == 1).mean()),
           "items": [{"id": D["ids"][i], "cheap": float(D["qc"][i]), "strong": float(D["qs"][i]),
                      "cost_cheap": float(D["cc"][i]), "cost_strong": float(D["cs"][i]),
                      **{r: bool(m[i]) for r, m in strong.items()}} for i in pick]}
    open(os.path.join(HERE, "results", "waffle.json"), "w").write(json.dumps(rnd(out), indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
