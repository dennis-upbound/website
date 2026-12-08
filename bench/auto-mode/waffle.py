# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml", "numpy", "scipy", "scikit-learn", "xgboost==3.1.2"]
# ///
"""The post's routing concept figure, from the test split of the main pair (arenahard out, as in nines).

[BENCH_DIR=DIR] uv run waffle.py     # -> results/waffle.json, on the run's first pair

Where three routers send each test request at 90% kept, from the same out-of-fold routes nines.py pools: Random,
the best learned router (the XGBoost stack, else Semantic Router) and the perfect router (strong only where the
cheap model fails and the strong one passes). Per router, the count of test requests in each state and the same
as 100 squares by largest remainder, so each panel has exactly 100.
  cheap   sent to the cheap model, nothing lost (it passes, or neither model does)
  lost    sent to the cheap model, which fails where the strong model passes
  strong  sent to the strong model
The figure weights by spend instead: at a fixed kept share every router loses about the same count of requests, so
counts cannot show what a better router buys. Per router, "spend" has the test split's saving against sending every
request to the strong model (nines.at, so the same sum nines reports), its share of the perfect router's saving, the
lost tasks over the strong model's passes, and 100 squares of always-strong spend split into saved and paid.
"""
import json, os

import numpy as np

import nines
from fit import CFG, HERE, rnd

STATES = ("cheap", "lost", "strong", "saved", "paid")


def squares(counts, total=100):
    """Largest-remainder rounding of counts to shares that sum to exactly total."""
    q = {k: v * total / sum(counts.values()) for k, v in counts.items()}
    out = {k: int(v) for k, v in q.items()}
    for k in sorted(q, key=lambda k: (-(q[k] - out[k]), STATES.index(k)))[:total - sum(out.values())]:
        out[k] += 1
    return out


def main():
    name, opts = next(iter(nines.RUNS.items()))  # the main pair, or the bench dir's own pair
    D, X, folds, Xf, extra = nines.setup(opts)
    best = "stack/xgb" if "stack/xgb" in X else "sr"
    strong = {"random": nines.routes(D, X, folds, Xf, "random", 0.1), "best": nines.routes(D, X, folds, Xf, best, 0.1),
              "perfect": (D["qs"] - D["qc"]) / np.maximum(D["cs"] - D["cc"], 1e-12) > 0}
    test = D["split"] == "test"
    lost = (D["qc"] < 1) & (D["qs"] == 1)
    panels = {}
    for r, m in strong.items():
        counts = {"cheap": int((test & ~m & ~lost).sum()), "lost": int((test & ~m & lost).sum()), "strong": int((test & m).sum())}
        a = nines.at(m, np.flatnonzero(test), D)
        saved = {"saved": max(a["saving"], 0.0), "paid": 1 - max(a["saving"], 0.0)}
        panels[r] = {"counts": counts, "squares": squares(counts),
                     "spend": {"saving": a["saving"], "lost": counts["lost"], "strong_pass": a["n_strong_pass"],
                               "squares": squares(saved)}}
    for p in panels.values():
        p["spend"]["share_of_possible"] = p["spend"]["saving"] / panels["perfect"]["spend"]["saving"]
    out = {"pair": opts.get("pair", CFG["pair"]), "test_items": int(test.sum()), "best": best,
           "best_label": (extra.get(best) or nines.describe(best))["label"], "panels": panels}
    open(os.path.join(HERE, "results", "waffle.json"), "w").write(json.dumps(rnd(out), indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
