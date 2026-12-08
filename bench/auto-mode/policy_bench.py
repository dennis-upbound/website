# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml", "numpy", "scipy", "scikit-learn", "xgboost==3.1.2"]
# ///
"""Replay the bench's stored estimates through the routing policy (automode/policy.py) for each policy in
policies.yaml, on the main pair, out of fold as nines.py pools it.

[BENCH_DIR=DIR] uv run policy_bench.py [NAME ...]     # -> results/policies.json (all policies, or update NAME)

  estimators  the decision models, as decision_models.yaml lists them (their stored answers)
  calibrator  the stack's signals refit per outer fold (stack.calibrated, stack.regressed): each candidate's
              P(pass) and expected output tokens
  policy      policy.choose(): the lowest price + latency_usd_per_s * latency_s + failure cost * (1 - p_pass)

A policy with `threshold: rule` is today's router: the XGBoost stack's score against its 90%-kept cut, chosen on
each fold's validation part with the nines rule. In the policy's terms the score is the frontier-need estimate on
a unit price gap and the failure weight is 1 / threshold, so it must route every request exactly as nines.py does
(checked here, and by verify against nines.json). Other policies price each candidate in dollars from the prompt's
tokens and the expected output tokens at the pair's list prices, and in seconds as time to first byte plus expected
output tokens over the measured tokens per second in projection/data/speeds.json (an assumption: those are MiMo's
and Opus's speeds today, not the stand-in pair's). `what_if_parity` repeats each latency-weighted policy with the
cheap model as fast per stream as the frontier one.
"""
import json, os, sys

import numpy as np

import fit
import nines
import stack
from fit import CFG, CODE, HERE, rnd

for d in (os.path.join(os.path.dirname(CODE), "automode"), CODE):  # the private repo's automode/, or the copy here
    sys.path.insert(0, d)
import policy as pol

POLICIES = next(p for p in (os.path.join(CODE, "policies.yaml"), os.path.join(os.path.dirname(CODE), "automode", "policies.yaml"))
                if os.path.exists(p))
SPEEDS = os.path.join(CODE, "projection", "data", "speeds.json")
SPEED_KEYS = {"cheap": "mimo_rtx_pro_6000_measured", "strong": "opus_measured"}  # today's deployment


def speeds():
    for path in (SPEEDS, os.path.join(os.path.dirname(CODE), "..", "mp-blog-routing", "bench", "auto-mode", "projection",
                                      "data", "speeds.json")):
        if os.path.exists(path):
            s = json.load(open(path))
            return {m: {"tok_s": s[k]["tok_s"], "ttft_s": s[k]["ttft_s"], "source": k} for m, k in SPEED_KEYS.items()}
    raise FileNotFoundError("projection/data/speeds.json")


def main(names):
    name, opts = next(iter(nines.RUNS.items()))  # the main pair
    D, X, folds, Xf, extra = nines.setup(opts)
    n = len(D["ids"])
    P = stack.parts(D, X)
    rel = fit.release_records([], CFG["pair"])
    pt = {m: np.array([rel[i][m]["pt"] for i in D["ids"]], float) for m in ("cheap", "strong")}
    ct = {m: np.array([rel[i][m]["ct"] for i in D["ids"]], float) for m in ("cheap", "strong")}
    pr = CFG["pair_price_usd_per_m"]
    sp = speeds()
    est = {k: np.zeros(n) for k in ("sc", "thr", "p_cheap", "p_strong", "tok_cheap", "tok_strong")}
    for f in range(nines.K):  # the calibrator, refit on each outer fold's fit part as nines.py does
        te, fit_idx = folds == f, np.flatnonzero(folds != f)
        tr, va = nines.inner_split(D, fit_idx, CFG["seed"] + 1 + f)
        sc = stack.scores("xgb", True, P, D, tr, va)[0]
        thr, all_strong = nines.cuts(sc, np.flatnonzero(va), D)[0.1]
        assert np.isfinite(thr) and not all_strong, "the rule's cut must be a threshold to be a policy"
        F, _ = stack.features(True, P, D, tr)
        cal = {"p_cheap": stack.calibrated(F, D["qc"], tr, va)[0], "p_strong": stack.calibrated(F, D["qs"], tr, va)[0],
               "tok_cheap": np.expm1(stack.regressed(F, np.log1p(ct["cheap"]), tr, va)),
               "tok_strong": np.expm1(stack.regressed(F, np.log1p(ct["strong"]), tr, va))}
        est["sc"][te], est["thr"][te] = sc[te], thr
        for k, v in cal.items():
            est[k][te] = v[te]
    top = nines.at((D["qs"] - D["qc"]) / np.maximum(D["cs"] - D["cc"], 1e-12) > 0, np.arange(n), D)["saving"]

    def replay(p, speed):
        routed = np.zeros(n, bool)
        for i in range(n):
            if p.threshold_rule:  # today's rule: unit price gap, frontier-need estimate = the stack's score
                cands = [pol.Candidate("cheap", 0.0, 1.0 - est["sc"][i], tier=0), pol.Candidate("frontier", 1.0, 1.0, tier=1)]
                choice = pol.choose(cands, pol.Policy.from_threshold(est["thr"][i], p.name))
            else:
                tok = {"cheap": max(est["tok_cheap"][i], 0.0), "strong": max(est["tok_strong"][i], 0.0)}
                usd = {m: (pt[m][i] * pr[m]["input"] + tok[m] * pr[m]["output"]) / 1e6 for m in tok}
                sec = {m: speed[m]["ttft_s"] + tok[m] / speed[m]["tok_s"] for m in tok}
                cands = [pol.Candidate("cheap", usd["cheap"], est["p_cheap"][i], sec["cheap"], tier=0),
                         pol.Candidate("frontier", usd["strong"], est["p_strong"][i], sec["strong"], tier=1)]
                choice = pol.choose(cands, p.policy)
            routed[i] = choice.chosen.model == "frontier"
        a = nines.at(routed, np.arange(n), D)
        return routed, {"saving": a["saving"], "share_of_possible_saving": a["saving"] / top, "loss_rate": a["regression"],
                        "share_to_cheap": 1 - a["share"]}

    out_path = os.path.join(HERE, "results", "policies.json")
    old = json.load(open(out_path)) if os.path.exists(out_path) and names else {"policies": {}}
    specs = load_specs()
    parity = {"cheap": dict(sp["strong"]), "strong": sp["strong"]}
    res = {}
    for nm, p in specs.items():
        if names and nm not in names:
            continue
        routed, r = replay(p, sp)
        r["weights"] = p.weights
        if p.threshold_rule:
            same = np.array_equal(routed, nines.routes(D, X, folds, Xf, "stack/xgb", 0.1))
            assert same, f"{nm}: the threshold policy must route exactly as the nines rule"
            r["routes_as_nines"] = same
        elif p.policy.latency_usd_per_s > 0:
            r["what_if_parity"] = replay(p, parity)[1]
        res[nm] = r
    out = {"pair": opts.get("pair", CFG["pair"]), "n": n, "possible_saving": top, "policies_file": "policies.yaml",
           "speeds": sp, "speeds_note": "today's measured MiMo (cheap) and Opus (frontier) per-stream speeds stand in "
           "for the pair's; what_if_parity sets the cheap model's to the frontier model's",
           "policies": {**old["policies"], **res}}
    open(out_path, "w").write(json.dumps(rnd(out), indent=1, sort_keys=True) + "\n")
    for nm, r in res.items():
        print(nm, {k: round(v, 3) for k, v in r.items() if isinstance(v, float)})


class Spec:
    def __init__(self, name, raw, threshold_rule):
        self.name, self.weights, self.threshold_rule = name, raw, threshold_rule
        self.policy = None if threshold_rule else pol.Policy(name, **raw)


def load_specs():
    """policies.yaml's entries; the threshold entry gets its threshold per fold, so it is kept as a marker."""
    import yaml
    raw = yaml.safe_load(open(POLICIES)) or {}
    return {k: Spec(k, dict(v or {}), (v or {}).get("threshold") == "rule") for k, v in raw.items()}


if __name__ == "__main__":
    main(sys.argv[1:])
