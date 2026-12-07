"""How many decisions flip when the decision model answers the same first requests in a different batch mix.

    SYSTEMONE_URL=... SYSTEMONE_MODEL=... [ROUTER_RULE=rule.json] [THRESHOLD=0.5] \\
        python3 flips.py ROUTER_LOG.jsonl [more.jsonl ...] [--n 200] [--concurrency 32]

Replays the first N recorded first requests (the trimmed `input` of ROUTER_LOG decision lines, deduplicated)
through the decision model twice, with the proxy's own request and threshold compare (decide.py): once one
at a time, once concurrently in shuffled order, so each request shares its batch with different requests.
Prints one JSON line: requests, choices that flip, answers that differ at all, and the largest P(frontier)
change. On vLLM, VLLM_BATCH_INVARIANT=1 should bring both to zero
(https://docs.vllm.ai/en/stable/features/batch_invariance/). It sends 2N decision calls and no model calls.
"""
import argparse, json, os, random
from concurrent.futures import ThreadPoolExecutor

from decide import DIRECT, ask, rule_score, strong


def main(argv=None) -> dict:
    ap = argparse.ArgumentParser()
    ap.add_argument("logs", nargs="+")
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--concurrency", type=int, default=32)
    a = ap.parse_args(argv)
    url, model = os.environ["SYSTEMONE_URL"], os.environ.get("SYSTEMONE_MODEL", "ml-team/otel-decision-26b-a4b")
    rule = json.load(open(os.environ["ROUTER_RULE"])) if os.environ.get("ROUTER_RULE") else None
    threshold = rule["threshold"] if rule else float(os.environ.get("THRESHOLD", "0.5"))
    questions = rule["questions"] if rule else {"route": DIRECT}
    inputs = list(dict.fromkeys(r["input"] for f in a.logs for r in map(json.loads, open(f))
                                if r.get("kind") == "decision" and r.get("input")))[:a.n]
    score = lambda text: rule_score(ask(url, model, text, questions, timeout=60), rule)
    serial = [score(t) for t in inputs]
    order = list(range(len(inputs)))
    random.Random(0).shuffle(order)
    with ThreadPoolExecutor(a.concurrency) as pool:
        mixed = dict(zip(order, pool.map(lambda i: score(inputs[i]), order)))
    together = [mixed[i] for i in range(len(inputs))]
    out = {"requests": len(inputs), "flips": sum(strong(p, threshold) != strong(q, threshold) for p, q in zip(serial, together)),
           "answers_differ": sum(p != q for p, q in zip(serial, together)),
           "max_abs_dp": max((abs(p - q) for p, q in zip(serial, together)), default=0.0), "threshold": threshold}
    print(json.dumps(out))
    return out


if __name__ == "__main__":
    main()
