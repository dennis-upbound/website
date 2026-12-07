# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml", "tiktoken", "numpy", "torch", "transformers>=4.48", "sentence-transformers"]
# ///
"""CPU-router features for the public bench. Every router sees the same text as the decision models:
decide.router_input (reminders stripped, head 2,000 + tail 6,000 cl100k tokens). Encoders then
truncate at their own limit, recorded in ENCODER_MAX_TOKENS.

uv run cpu_features.py [ROUTER ...]     # default: every cpu_routers entry in config.yaml, in order

Writes features/<id>.jsonl, one row per item: {"id", "x": [floats]} (features, bge, sr) or
{"id", "p_strong"} (bert-ft). Resumable: items already written are skipped; bert-ft writes all rows
at once after training, so it is either done or not.
"""
import gzip, json, os, re, sys, time

import yaml

CODE = os.path.dirname(os.path.abspath(__file__))
HERE = os.environ.get("BENCH_DIR") or CODE  # data and features; BENCH_DIR points at another item set
for d in ("../automode", "proxy"):  # decide.py: the private repo's automode/, or the public copy's proxy/
    sys.path.insert(0, os.path.join(CODE, d))
from decide import router_input
ENCODER_MAX_TOKENS = 512  # BGE's limit; used for every encoder so they see the same window
SR_MODEL = "vllm-sr/category_classifier_modernbert-base_model"
SR_REVISION = "3b6eaf84449a4e8e23e27367466cac6a097297f1"  # recorded in PAIR.md
BATCH = 16


def texts():
    """[(id, split, text, gain)] for every item, in id order. gain = strong passes where cheap fails."""
    items = jl(os.path.join(HERE, "data", "items.jsonl"))
    split_of = {r["id"]: r["split"] for r in jl(os.path.join(HERE, "splits.jsonl"))}
    prompts = {r["prompt_sha"]: r["prompt"] for r in jl(os.path.join(HERE, "data", "prompts.jsonl"))}
    if not prompts:  # first run: build data/prompts.jsonl from the LLMRouterBench release
        import features_dm
        prompts = features_dm.prompts_by_sha(items)
    return [(it["id"], split_of[it["id"]], router_input(prompts[it["prompt_sha"]]),
             (1 - it["cheap_correct"]) * it["strong_correct"]) for it in sorted(items, key=lambda i: i["id"])]


def jl(path):
    """JSON lines from path or path + ".gz"."""
    if os.path.exists(path):
        return [json.loads(l) for l in open(path)]
    return [json.loads(l) for l in gzip.open(path + ".gz", "rt")] if os.path.exists(path + ".gz") else []


def done_ids(path):
    return {json.loads(l)["id"] for l in open(path)} if os.path.exists(path) else set()


def append_rows(path, rows, encode):
    """encode(list of texts) -> list of row dicts (without id); writes in batches, resumable."""
    todo = [r for r in rows if r[0] not in done_ids(path)]
    print(f"{os.path.basename(path)}: {len(todo)} to go", flush=True)
    with open(path, "a") as f:
        for i in range(0, len(todo), BATCH):
            chunk = todo[i:i + BATCH]
            for (iid, *_), out in zip(chunk, encode([t for _, _, t, _ in chunk])):
                f.write(json.dumps({"id": iid, **out}) + "\n")
            f.flush()


ENC = None
CODE_FENCE = re.compile(r"```")
TOOL = re.compile(r"\b(tool|tools|function|functions|api|call)\b", re.I)
TURN = re.compile(r"^\s*(user|assistant|human|system)\s*:", re.I | re.M)


def prompt_features(batch):
    global ENC
    if ENC is None:
        import tiktoken
        ENC = tiktoken.get_encoding("cl100k_base")
    import math
    return [{"x": [math.log1p(len(ENC.encode(t, disallowed_special=()))), len(CODE_FENCE.findall(t)) // 2,
                   len(TOOL.findall(t)), max(1, len(TURN.findall(t)))]} for t in batch]


def device():
    import torch
    return "mps" if torch.backends.mps.is_available() else "cpu"


def bge_encoder(model_id):
    from sentence_transformers import SentenceTransformer
    m = SentenceTransformer(model_id, device=device())
    m.max_seq_length = ENCODER_MAX_TOKENS
    return lambda batch: [{"x": [round(float(v), 6) for v in e]}
                          for e in m.encode(batch, normalize_embeddings=True, batch_size=BATCH)]


def sr_encoder():
    """Semantic Router's ModernBERT category classifier: 14 category probabilities + mean-pooled embedding."""
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(SR_MODEL, revision=SR_REVISION)
    m = AutoModelForSequenceClassification.from_pretrained(SR_MODEL, revision=SR_REVISION).to(device()).eval()

    def enc(batch):
        b = tok(batch, truncation=True, max_length=ENCODER_MAX_TOKENS, padding=True, return_tensors="pt").to(m.device)
        with torch.no_grad():
            out = m(**b, output_hidden_states=True)
        probs = torch.softmax(out.logits.float(), -1)
        mask = b["attention_mask"].unsqueeze(-1).float()
        pooled = (out.hidden_states[-1].float() * mask).sum(1) / mask.sum(1)
        return [{"x": [round(float(v), 6) for v in torch.cat([p, e]).tolist()]} for p, e in zip(probs, pooled)]
    return enc


def bert_ft(model_id, rows, path, grid=((2e-5, 3), (5e-5, 3))):
    """Fine-tune on train to predict the gain label (strong passes where cheap fails); pick learning rate
    and epoch by validation log loss; write P(gain) for every item from the best checkpoint."""
    import numpy as np, torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(model_id)
    dev = device()
    enc = tok([t for _, _, t, _ in rows], truncation=True, max_length=ENCODER_MAX_TOKENS)
    y = torch.tensor([g for *_, g in rows], dtype=torch.float32)
    idx = {s: [i for i, r in enumerate(rows) if r[1] == s] for s in ("train", "validation")}

    def batches(ix):
        for i in range(0, len(ix), BATCH):
            b = ix[i:i + BATCH]
            pad = tok.pad({"input_ids": [enc["input_ids"][j] for j in b],
                           "attention_mask": [enc["attention_mask"][j] for j in b]}, return_tensors="pt")
            yield b, {k: v.to(dev) for k, v in pad.items()}

    def predict(m):
        m.eval(); out = np.zeros(len(rows))
        with torch.no_grad():
            for b, x in batches(list(range(len(rows)))):
                out[b] = torch.sigmoid(m(**x).logits[:, 0].float()).cpu().numpy()
        return out

    best = (float("inf"), None, None)
    for lr, epochs in grid:
        torch.manual_seed(0)
        m = AutoModelForSequenceClassification.from_pretrained(model_id, num_labels=1).to(dev)
        opt = torch.optim.AdamW(m.parameters(), lr=lr, weight_decay=0.01)
        rng = np.random.default_rng(0)
        for ep in range(epochs):
            m.train(); t0 = time.time()
            for b, x in batches(list(rng.permutation(idx["train"]))):
                loss = torch.nn.functional.binary_cross_entropy_with_logits(m(**x).logits[:, 0].float(), y[b].to(dev))
                opt.zero_grad(); loss.backward(); opt.step()
            p = predict(m)
            v = np.clip(p[idx["validation"]], 1e-6, 1 - 1e-6); yv = y[idx["validation"]].numpy()
            ll = float(-(yv * np.log(v) + (1 - yv) * np.log(1 - v)).mean())
            print(f"bert-ft lr={lr} epoch={ep + 1} val_logloss={ll:.4f} ({time.time() - t0:.0f}s)", flush=True)
            if ll < best[0]:
                best = (ll, (lr, ep + 1), p)
    print(f"bert-ft best lr, epochs = {best[1]} (val log loss {best[0]:.4f})", flush=True)
    with open(path, "w") as f:
        for (iid, *_), p in zip(rows, best[2]):
            f.write(json.dumps({"id": iid, "p_strong": round(float(p), 6), "hp": list(best[1])}) + "\n")


def main():
    cfg = yaml.safe_load(open(os.path.join(HERE, "config.yaml")))
    want = sys.argv[1:] or [r["id"] for r in cfg["cpu_routers"]]
    rows = texts()
    os.makedirs(os.path.join(HERE, "features"), exist_ok=True)
    for r in cfg["cpu_routers"]:
        if r["id"] not in want:
            continue
        path = os.path.join(HERE, "features", f"{r['id']}.jsonl")
        t0 = time.time()
        if r["id"] == "bert-ft":
            if len(done_ids(path)) < len(rows):
                bert_ft(r["model"], rows, path)
        else:
            encode = {"features": lambda: prompt_features, "bge": lambda: bge_encoder(r["model"]),
                      "sr": sr_encoder}[r["id"]]
            append_rows(path, rows, encode())
        print(f"{r['id']}: {len(done_ids(path))}/{len(rows)} items, {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
