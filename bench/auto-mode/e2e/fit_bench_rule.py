"""The auto arms' router rules, fitted on the public benchmark (not our traffic; PREREG, Changes).

    ../routing/.venv/bin/python fit_bench_rule.py     (or any env with numpy, scikit-learn, pyyaml, tiktoken)

One logistic head on karpo-decision 4B's nine noul answers (logit P(yes), standardized), fitted on the
benchmark's train split for the label "the cheap model fails" (1 - cheap_correct), the L2 picked by
validation log loss from config.yaml's grid. The score is that probability; a subagent goes to Opus when
it is at or above the threshold. The thresholds send about 30% (auto-low) and 50% (auto-high) of the
train items to Opus: train-set quantiles, since our subagents' own score distribution is not known before
the run (cost.py reports the realized share). Writes rule-auto-low.json and rule-auto-high.json in the
proxy's ROUTER_RULE format, plus each file's sha256.
"""
import hashlib, json, math, sys
from pathlib import Path

import numpy as np
import yaml
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

HERE = Path(__file__).parent
ROUTING = HERE.parent / "routing"
sys.path.insert(0, str(ROUTING))
import fit  # noqa: E402  (the benchmark's own loader, split and feature encoding)

TARGETS = {"auto-low": 0.30, "auto-high": 0.50}  # share of train items sent to Opus


def main():
    D = fit.load()
    qs = yaml.safe_load((ROUTING / "questions.yaml").read_text())["questions"]
    names = sorted(qs)  # fit.dm_vec encodes noul answers in sorted key order
    rows = {}
    for r in fit.jl(ROUTING / "features" / "karpo-4b.jsonl"):
        if r.get("set") == "nine" and "error" not in r:
            rows.setdefault(r["id"], r["answers"])
    X = np.array([[fit.logit(rows[i][k]["noul"]) for k in names] for i in D["ids"]])
    tr, va = D["split"] == "train", D["split"] == "validation"
    y = 1 - D["qc"]  # the cheap model fails (fractional for ties)
    sc = StandardScaler().fit(X[tr])
    Z = sc.transform(X)

    def fit_l2(l2):
        Xt, yt = np.vstack([Z[tr], Z[tr]]), np.r_[np.ones(tr.sum()), np.zeros(tr.sum())]
        wt = np.r_[y[tr], 1 - y[tr]]
        return LogisticRegression(C=1 / l2, max_iter=5000).fit(Xt[wt > 0], yt[wt > 0], sample_weight=wt[wt > 0])

    def logloss(m):
        p = np.clip(m.predict_proba(Z[va])[:, 1], 1e-9, 1 - 1e-9)
        return -np.mean(y[va] * np.log(p) + (1 - y[va]) * np.log(1 - p))

    l2, m = min(((l2, fit_l2(l2)) for l2 in fit.CFG["l2_grid"]), key=lambda t: (logloss(t[1]), t[0]))
    score = m.predict_proba(Z[tr])[:, 1]
    base = {"questions": {k: {"type": "noul", "instructions": qs[k]} for k in names},
            "features": [[k, "noul"] for k in names],
            "mean": [round(float(v), 6) for v in sc.mean_], "scale": [round(float(v), 6) for v in sc.scale_],
            "weights": [round(float(v), 6) for v in m.coef_[0]], "bias": round(float(m.intercept_[0]), 6),
            "fitted_on": "public benchmark (frozen pair), train split; karpo-decision 4B, nine noul questions; "
                         f"label: cheap model fails; L2 {l2} by validation log loss", "system_one_model": "karpo"}
    for arm, share in TARGETS.items():
        thr = round(float(np.quantile(score, 1 - share)), 6)
        rule = {**base, "threshold": thr, "target_opus_share": share,
                "train_opus_share": round(float(np.mean(score >= thr)), 4)}
        f = HERE / f"rule-{arm}.json"
        f.write_text(json.dumps(rule, indent=1, sort_keys=True) + "\n")
        print(f"{f.name} threshold={thr} train_share={rule['train_opus_share']} sha256={hashlib.sha256(f.read_bytes()).hexdigest()}")
    assert math.isfinite(base["bias"])


if __name__ == "__main__":
    main()
