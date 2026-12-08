# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml", "tiktoken"]
# ///
"""Decision-model features for one decision_models.yaml entry, on a BENCH_DIR item set.

BENCH_DIR=DIR uv run features.py MODEL [--limit N]     # make features MODEL=<id> runs it on both pairs

One request per item and question set (systemone), or per item and question (openai), every model seeing the
same router input (decide.router_input). Resumable from DIR/features/MODEL.jsonl; throttled by the entry's
throttle. Rows match features_dm.py's, so fit.py reads every entry the same way.
"""
import argparse, concurrent.futures as cf, itertools, json, math, os, threading, time, urllib.request

import yaml

import features_dm  # noqa: E402  (load_sets, ask_systemone, post; not edited)
from decide import router_input  # features_dm put automode/ on sys.path

DIR = os.environ.get("BENCH_DIR") or features_dm.HERE
REGISTRY = yaml.safe_load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "decision_models.yaml")))["models"]
PARSERS = {"yes_no": "noul", "score": "score", "classify": "choice"}  # parser -> the question type it reads
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def first_token_probs(url, model, content):
    """The first answer token's distribution (top 20 logprobs), merged by stripped, case-folded token."""
    r = features_dm.post(url.rstrip("/") + "/chat/completions", {
        "model": model, "messages": [{"role": "user", "content": content}], "max_tokens": 1, "temperature": 0,
        "logprobs": True, "top_logprobs": 20}, {})
    p = {}
    for t in r["choices"][0]["logprobs"]["content"][0]["top_logprobs"]:
        k = t["token"].strip().lower()
        p[k] = p.get(k, 0.0) + math.exp(t["logprob"])
    return p, r.get("usage", {})


def ask_openai(url, model, text, qs, parser):
    """Each question of the set as its own chat request, read by the entry's parser. Returns System One's shape."""
    answers, usage = {}, {"input_tokens": 0, "output_tokens": 0}
    for k, (_, ins, opts) in qs.items():
        if parser == "yes_no":
            p, u = first_token_probs(url, model, f"Request:\n{text}\n\nQuestion: {ins} Answer yes or no.")
            y, n = p.get("yes", 0.0), p.get("no", 0.0)
            answers[k] = {"noul": y / (y + n) if y + n else 0.5, "probs": {}, "score": None}
        else:
            labels = list(opts)
            listed = "\n".join(f"{LETTERS[i] if parser == 'classify' else i} {l}" + (f": {opts[l]}" if isinstance(opts, dict) else "")
                               for i, l in enumerate(labels))
            keys = [LETTERS[i].lower() if parser == "classify" else str(i) for i in range(len(labels))]
            p, u = first_token_probs(url, model, f"Request:\n{text}\n\nQuestion: {ins}\n{listed}\n"
                                                  f"Answer with the {'letter' if parser == 'classify' else 'number'} only.")
            mass = sum(p.get(c, 0.0) for c in keys) or 1.0
            probs = {l: p.get(c, 0.0) / mass for l, c in zip(labels, keys)}
            answers[k] = {"noul": None, "probs": probs,
                          "score": sum(i * v for i, v in enumerate(probs.values())) if parser == "score" else None}
        usage["input_tokens"] += u.get("prompt_tokens", 0)
        usage["output_tokens"] += u.get("completion_tokens", 0)
    return answers, usage, {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("model"); ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    dm = next(d for d in REGISTRY if d["id"] == a.model)
    call, parser, th = dm["call"], dm.get("parser", "native"), dm.get("throttle", {})
    all_sets = features_dm.load_sets()
    sets = {s: all_sets[s] for s in dm["sets"]}
    if call["api"] == "openai":
        assert parser in PARSERS, f"{a.model}: parser must be one of {sorted(PARSERS)}"
    items = sorted(map(json.loads, open(os.path.join(DIR, "data", "items.jsonl"))), key=lambda it: it["id"])
    items = items[:a.limit] if a.limit else items
    prompts = {r["prompt_sha"]: r["prompt"] for r in map(json.loads, open(os.path.join(DIR, "data", "prompts.jsonl")))}
    out_path = os.path.join(DIR, "features", f"{a.model}.jsonl")
    done = set()
    if os.path.exists(out_path):
        done = {(r["id"], r["set"]) for r in map(json.loads, open(out_path)) if "error" not in r}
    jobs = [(it, s) for it in items for s in sets if (it["id"], s) not in done]
    urls = call["urls"]
    models = {}
    for u in urls:
        try:
            models[u] = call.get("model") or json.load(urllib.request.urlopen(u.replace("/v1/systemone", "/v1/models"), timeout=10))["data"][0]["id"]
        except Exception:
            models[u] = "decision"
    print(f"{a.model} in {DIR}: {len(jobs)} requests to go ({len(done)} done), {len(urls)} urls", flush=True)
    lock, n, t0, cycle = threading.Lock(), [0], time.time(), itertools.cycle(urls)
    gap, next_at = 1 / th["rps"] if th.get("rps") else 0.0, [time.time()]
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    out = open(out_path, "a")

    def one(job):
        it, s = job
        with lock:
            url = next(cycle)
            wait, next_at[0] = next_at[0] - time.time(), max(next_at[0], time.time()) + gap
        time.sleep(max(wait, 0))
        text, st, err = router_input(prompts[it["prompt_sha"]]), time.time(), ""
        for attempt in range(3):
            try:
                if call["api"] == "openai":
                    ans, usage, mass = ask_openai(url, models[url], text, sets[s], parser)
                else:
                    ans, usage, mass = features_dm.ask_systemone(url, models[url], text, sets[s])
                break
            except Exception as e:
                err = (e.read().decode()[:300] if hasattr(e, "read") else str(e))[:300]
                time.sleep(2 * (attempt + 1))
        else:
            ans = None
        row = {"id": it["id"], "set": s, "ms": round((time.time() - st) * 1000), "url": url}
        row.update({"error": err} if ans is None else {"answers": ans, "usage": usage, "label_mass": mass})
        with lock:
            out.write(json.dumps(row) + "\n"); out.flush()
            n[0] += 1
            if n[0] % 250 == 0:
                rate = n[0] / (time.time() - t0)
                print(f"{a.model}: {n[0]}/{len(jobs)} {rate:.1f}/s eta {(len(jobs) - n[0]) / rate / 60:.0f}m", flush=True)
        return ans is not None

    with cf.ThreadPoolExecutor(th.get("workers") or len(urls)) as ex:
        ok = list(ex.map(one, jobs))
    print(f"{a.model}: done {sum(ok)} ok, {len(ok) - sum(ok)} errors in {(time.time() - t0) / 60:.1f} min", flush=True)
    if len(ok) > sum(ok):
        raise SystemExit(f"{a.model}: {len(ok) - sum(ok)} requests failed; rerun to retry them")


if __name__ == "__main__":
    main()
