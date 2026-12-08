# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml", "numpy", "scipy", "scikit-learn", "xgboost==3.1.2"]
# ///
"""What is in the lost 10%: the test requests the strong model solves that the best router (the XGBoost stack, else
Semantic Router) keeps on the cheap model at 90% kept, where the cheap model fails. Same out-of-fold routes as
nines.py and waffle.py, on the test split of the run's first pair (arenahard out).

[BENCH_DIR=DIR] uv run lost.py                       # -> results/lost.json, on the run's first pair
[BENCH_DIR=DIR] uv run lost.py --kinds TASKS.jsonl   # -> data/workload-kinds.jsonl (shares only)

lost.json has, per source benchmark (the dataset's own task category), the lost count as a share of all test
requests, of the category's requests and of the lost set; how the cheap answers in the lost set fail (scores are
0 or 1 here, so there is no partial credit; answer length, truncation at the model's output cap, empty answers,
abstentions and refusals; a complete answer is none of those); the share of our workload in each kind (data/workload-kinds.jsonl, shares only); and
verify-and-escalate on top: the karpo 4B checker reads each answer the router keeps on cheap and re-sends it to
the strong model under the 99%-kept threshold (the nines rule on the inner validation part, as checker/cascade.py).
"""
import argparse, json, os, re, sys
from collections import Counter

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "checker"))  # private repo layout
import fit
import nines
from fit import CFG, HERE, jl, rnd

CHECKER, TARGET = "karpo-4b", 0.01
REFUSAL = re.compile(r"\b(I can(?:'|no)t (?:help|assist|provide|answer|determine)|I'm (?:sorry|unable)|I am (?:sorry|unable)|"
                     r"I don't know|I do not know|unable to (?:determine|answer|find))", re.I)
# repo tasks are graded patches in a repository, the kind of work SWE-bench measures; other kinds do not map
KIND_MAP = {"repo-task": "swe-bench"}


def answers(D):
    """id -> how the cheap model's answer reads: empty, or abstained (SimpleQA's "not attempted" grade or a refusal
    phrase in the opening). Cached to data/answers-<cheap>.jsonl from the raw release."""
    cache = os.path.join(HERE, "data", f"answers-{CFG['pair']['cheap']}.jsonl")
    if got := jl(cache):
        return {r["id"]: r for r in got}
    import run  # the raw release is only on the bench machine; the cache travels with the data
    items = {it["prompt_sha"]: it for it in jl(os.path.join(HERE, "data", "items.jsonl"))}
    out = {}
    for (ds, split, m), path in sorted(run.index_files().items()):
        if m != CFG["pair"]["cheap"]:
            continue
        for r in run.read_records(path).values():
            it = items.get(run.prompt_sha(r["prompt"])) if r.get("prompt") else None
            if it and it["id"] not in out and it["dataset"] == ds:
                raw, pred = r.get("raw_output") or "", str(r.get("prediction") or "").strip()
                raw = (raw if isinstance(raw, str) else json.dumps(raw)).strip()  # agentic records keep a message list
                out[it["id"]] = {"id": it["id"], "empty": not raw,
                                 "abstain": (ds == "simpleqa" and pred == "C") or bool(REFUSAL.search(raw[:400]))}
    with open(cache, "w") as f:
        for k in sorted(out):
            f.write(json.dumps(out[k]) + "\n")
    return out


def kinds(path):
    """Our workload's share in each kind of task, from the kind field only (never prompt text)."""
    c = Counter(json.loads(l)["kind"] for l in open(path))
    n = sum(c.values())
    out = {"source": "our agent tasks (Claude Code subagent spawns, repository tasks with checks, headless jobs); kind field only",
           "n": n, "shares": {k: v / n for k, v in sorted(c.items())}, "maps_to": KIND_MAP}
    open(os.path.join(HERE, "data", "workload-kinds.jsonl"), "w").write(json.dumps(rnd(out), sort_keys=True) + "\n")


def recovery(D, X, folds, Xf, best, r1):
    """The checker on what the router keeps: per fold, the escalation threshold for TARGET on the inner validation
    part (cascade.theta), applied to the fold's held-out items. Returns the escalated mask."""
    import cascade
    assert list(cascade.D["ids"]) == list(D["ids"]), "checker and router items differ"
    p, esc = cascade.P[CHECKER], np.zeros(len(D["ids"]), bool)
    for f in range(nines.K):
        te, fit_idx = np.flatnonzero(folds == f), np.flatnonzero(folds != f)
        seed = CFG["seed"] + 1 + f
        _, va = nines.inner_split(D, fit_idx, seed)
        _, routes = nines.fit_cut(Xf[best][f] if best in Xf else X[best], D, fit_idx, np.arange(len(D["ids"])), seed)
        th, _ = cascade.theta(p, routes[0.1][0], np.flatnonzero(va), TARGET)
        esc[te] = ~r1[te] & (p[te] <= th)
    return esc


def main():
    name, opts = next(iter(nines.RUNS.items()))  # the main pair, or the bench dir's own pair
    D, X, folds, Xf, extra = nines.setup(opts)
    best = "stack/xgb" if "stack/xgb" in X else "sr"
    r1 = nines.routes(D, X, folds, Xf, best, 0.1)
    test, sp = D["split"] == "test", D["qs"] == 1
    lost = test & ~r1 & (D["qc"] < 1) & sp
    n, n_lost = int(test.sum()), int(lost.sum())
    by = {}
    for d in sorted(set(D["dataset"])):
        m = test & (D["dataset"] == d)
        by[d] = {"requests": int(m.sum()), "strong_pass": int((m & sp).sum()), "lost": int((m & lost).sum()),
                 "share_of_requests": float(m.sum() / n), "share_of_lost": float((m & lost).sum() / max(n_lost, 1)),
                 "lost_per_request": float((m & lost).sum() / m.sum()),
                 "lost_per_strong_pass": float((m & lost).sum() / max((m & sp).sum(), 1))}

    # how the cheap answers fail: the lost set against the requests kept on cheap that pass
    A = answers(D)
    ids = D["ids"]
    rel = fit.release_records([], CFG["pair"])  # the cached raw token counts
    ct, sct = (np.array([rel[i][m]["ct"] for i in ids]) for m in ("cheap", "strong"))
    cap = ct >= 0.9 * ct.max()

    def how(m):
        k = int(m.sum())
        flag = lambda f: float(sum(A[i][f] for i in ids[m]) / max(k, 1))
        plain = m & ~cap & ~np.array([A[i]["empty"] or A[i]["abstain"] for i in ids])
        return {"n": k, "empty": flag("empty"), "abstain": flag("abstain"), "truncated_at_cap": float(cap[m].mean()),
                "complete_answer": float(plain.sum() / max(k, 1)),
                "median_cheap_tokens": float(np.median(ct[m])), "median_strong_tokens": float(np.median(sct[m]))}

    esc = recovery(D, X, folds, Xf, best, r1)
    for d in by:
        by[d]["caught"] = int((lost & esc & (D["dataset"] == d)).sum())
    top = sorted(by, key=lambda d: -by[d]["lost"])
    qc, qs, cc, cs = D["qc"], D["qs"], D["cc"], D["cs"]
    before = np.where(r1, cs, cc)[test].sum()
    after = np.where(r1, cs, cc + esc * cs)[test].sum()
    total = cs[test].sum()
    rec = {"checker": CHECKER, "target": TARGET, "lost_caught": int((lost & esc).sum()),
           "lost_caught_share": float((lost & esc).sum() / max(n_lost, 1)),
           "escalated_share_of_kept": float(esc[test & ~r1].mean()),
           "saving_before": float(1 - before / total), "saving_after": float(1 - after / total),
           "escalation_cost_share_of_saving": float((after - before) / (total - before)),
           "regression_after": float((lost & ~esc).sum() / (test & sp).sum())}
    work = (jl(os.path.join(HERE, "data", "workload-kinds.jsonl")) or [None])[0]
    if work:
        work["lost_per_request"] = {k: by[d]["lost_per_request"] for k, d in work["maps_to"].items() if d in by}  # absent: not in this pair
    out = {"pair": opts.get("pair", CFG["pair"]), "test_items": n, "router": best,
           "router_label": (extra.get(best) or nines.describe(best))["label"], "target": 0.1,
           "strong_pass": int((test & sp).sum()), "lost": n_lost,
           "lost_share_of_strong_pass": float(n_lost / (test & sp).sum()), "lost_share_of_requests": float(n_lost / n),
           "partial_credit": sorted(set(np.r_[qc, qs].tolist())) != [0.0, 1.0],
           "top2_share_of_lost": float(sum(by[d]["share_of_lost"] for d in top[:2])), "by_dataset": by,
           "answers": {"lost": how(lost), "kept_pass": how(test & ~r1 & (qc == 1))},
           "recovery": rec, "workload": work}
    open(os.path.join(HERE, "results", "lost.json"), "w").write(json.dumps(rnd(out), indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--kinds")
    a = ap.parse_args()
    kinds(a.kinds) if a.kinds else main()
