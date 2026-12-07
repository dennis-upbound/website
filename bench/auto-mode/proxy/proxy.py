"""Auto mode proof of life: an Anthropic Messages proxy that routes `model: auto`.

Requests that name a model pass through to the fleet gateway. For `model: auto` the proxy asks a
decision model (System One) whether a small model is enough, then rewrites the model to the cheap
or the strong ModelService and forwards to the fleet gateway, which serves both. The choice is pinned
per conversation (system prompt + first user message), so a subagent keeps one model, a router error
included. A conversation too long for the cheap model goes to the strong one without asking. The rule
is UNTRAINED: P(frontier) from the direct choice against a threshold. The bench fits the real router;
this only proves the path works. decide.py holds the input rule and request shape the bench uses.

A conversation pinned to the cheap model moves to the strong one, for good, once it outgrows the cheap
model's context. ROUTER_LOG gets one JSONL line per decision or move, and one per request with the
x-run-id header and the response's usage (input, output, cache read/write tokens).

env: SYSTEMONE_URL (decision model, e.g. port-forwarded), SYSTEMONE_MODEL, FLEET_URL, FLEET_TOKEN_FILE,
     CHEAP_MODEL, STRONG_MODEL, CHEAP_MAX_TOKENS (the cheap model's --max-model-len), THRESHOLD, PORT,
     ROUTER_LOG, PIN_MAX (conversations kept pinned, least recently used dropped first),
     ROUTER_RULE (optional JSON file with a fitted rule; without it, P(frontier) >= THRESHOLD as above):
       {"questions": {name: System One question}, "features": [[question, label], ...],
        "mean": [...], "scale": [...], "weights": [...], "bias": b, "threshold": t}
       score = sigmoid(b + sum w_i (logit P(label_i) - mean_i) / scale_i); strong when score >= t.
     DIRECT_MODEL, DIRECT_URL, DIRECT_AS, DIRECT_KEY_FILE (optional): requests routed to DIRECT_MODEL go to
       DIRECT_URL as model DIRECT_AS with the x-api-key from DIRECT_KEY_FILE, not to the fleet gateway.
"""
import hashlib, http.server, json, math, os, sys, threading, time, urllib.request
from collections import OrderedDict
from pathlib import Path
from decide import DIRECT, router_input, systemone_body

E = os.environ.get
SYSTEMONE_URL = E("SYSTEMONE_URL", "http://127.0.0.1:18000/v1/systemone")
SYSTEMONE_MODEL = E("SYSTEMONE_MODEL", "ml-team/otel-decision-26b-a4b")
FLEET_URL = os.environ["FLEET_URL"]  # the fleet gateway's Anthropic endpoint
FLEET_TOKEN = Path(os.environ["FLEET_TOKEN_FILE"]).expanduser().read_text().strip()
CHEAP, STRONG = E("CHEAP_MODEL", "ml-team/mimo"), E("STRONG_MODEL", "ml-team/opus")
THRESHOLD = float(E("THRESHOLD", "0.5"))
DIRECT_MODEL, DIRECT_URL, DIRECT_AS = E("DIRECT_MODEL"), E("DIRECT_URL", "https://api.anthropic.com"), E("DIRECT_AS")
DIRECT_KEY = Path(E("DIRECT_KEY_FILE", "")).expanduser().read_text().strip() if E("DIRECT_KEY_FILE") else None
RULE = json.loads(Path(E("ROUTER_RULE")).read_text()) if E("ROUTER_RULE") else None
CHEAP_MAX_TOKENS = int(E("CHEAP_MAX_TOKENS", "262144"))  # MiMo-V2.6-Flash's --max-model-len
PIN_MAX = int(E("PIN_MAX", "100000"))
PINS: OrderedDict[str, tuple[str, float | None, str]] = OrderedDict()  # conversation -> (model, P(frontier), why), LRU
ROUTER_LOG = E("ROUTER_LOG", "")  # optional JSONL: decisions, moves, and per-request usage
_lock = threading.Lock()

def log(rec: dict):
    if ROUTER_LOG:
        with _lock, open(ROUTER_LOG, "a") as f:
            f.write(json.dumps({"t": time.time(), **rec}) + "\n")

def pin(key: str, value=None):
    """Get (and refresh) or set a conversation's pin; the least recently used pin goes past PIN_MAX."""
    with _lock:
        if value is not None:
            PINS[key] = value
        elif key not in PINS:
            return None
        PINS.move_to_end(key)
        while len(PINS) > PIN_MAX:
            PINS.popitem(last=False)
        return PINS[key]

def usage(raw: bytes) -> dict:
    """Token usage from a Messages response, JSON or SSE (message_start, then message_delta)."""
    u: dict = {}
    try:
        u.update(json.loads(raw).get("usage") or {})
    except ValueError:
        for line in raw.splitlines():
            if not line.startswith(b"data:"): continue
            try: ev = json.loads(line[5:])
            except ValueError: continue
            u.update({k: v for k, v in ((ev.get("message") or {}).get("usage") or ev.get("usage") or {}).items() if v is not None})
    keys = ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")
    return {k: u[k] for k in keys if isinstance(u.get(k), int)}

def text(content) -> str:
    if isinstance(content, str): return content
    return "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")

def conversation(body: dict) -> tuple[str, str]:
    first = next((text(m["content"]) for m in body.get("messages", []) if m.get("role") == "user"), "")
    return hashlib.sha256((json.dumps(body.get("system", ""), sort_keys=True) + "\0" + first).encode()).hexdigest(), first

def too_long_for_cheap(body: dict) -> bool:
    # ~3 characters per token overestimates the prompt, so a borderline conversation goes strong.
    size = len(json.dumps([body.get("system"), body.get("messages"), body.get("tools")])) / 3
    return size + body.get("max_tokens", 0) > CHEAP_MAX_TOKENS

def logit(p: float) -> float:
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))

def score(answers: dict) -> float:
    """P(frontier) on the direct question, or the fitted rule's score over the RULE's question set."""
    if not RULE: return answers["route"]["probabilities"]["frontier"]
    z = RULE["bias"] + sum(w * (logit(answers[q]["probabilities"][label]) - m) / sd for (q, label), m, sd, w
                           in zip(RULE["features"], RULE["mean"], RULE["scale"], RULE["weights"]))
    return 1 / (1 + math.exp(-z))

def decide(body: dict, run_id: str | None = None) -> tuple[str, float | None, str, bool]:
    """(model, P(frontier) or None, why, pinned). Every outcome is pinned to the conversation."""
    key, first = conversation(body)
    if (old := pin(key)) is not None:
        if old[0] == CHEAP != STRONG and too_long_for_cheap(body):  # outgrew the cheap model: strong from now on
            pin(key, (STRONG, old[1], "outgrew the cheap model"))
            log({"kind": "move", "run_id": run_id, "conv": key[:12], "from": CHEAP, "model": STRONG})
        return (*pin(key), True)
    seen, p, new = router_input(first), None, None
    if too_long_for_cheap(body):
        new = (STRONG, None, "too long for the cheap model")
    else:
        try:
            r = urllib.request.urlopen(urllib.request.Request(SYSTEMONE_URL, json.dumps(
                systemone_body(SYSTEMONE_MODEL, seen, RULE["questions"] if RULE else {"route": DIRECT})).encode(),
                {"Content-Type": "application/json"}), timeout=5)
            p = score(json.load(r)["answers"])
            new = (STRONG if p >= (RULE["threshold"] if RULE else THRESHOLD) else CHEAP, p, "decided")
        except Exception as e:  # router down or slow: the strong model for the whole conversation
            print(f"router error, fallback to {STRONG}: {e}", file=sys.stderr)
            new = (STRONG, None, "router error")
    pin(key, new)
    log({"kind": "decision", "run_id": run_id, "conv": key[:12], "p_frontier": p, "model": new[0], "why": new[2], "input": seen})
    return (*new, False)

class H(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        body = json.loads(raw or b"{}")
        hdr = {"Content-Type": "application/json", "anthropic-version": self.headers.get("anthropic-version", "2023-06-01")}
        if b := self.headers.get("anthropic-beta"): hdr["anthropic-beta"] = b
        routed, note, extra, run_id, asked = body.get("model"), "named", {}, self.headers.get("x-run-id"), body.get("model")
        if body.get("model") == "auto" and self.path.split("?")[0] == "/v1/messages":
            t0 = time.perf_counter(); routed, p, why, pinned = decide(body, run_id); ms = 1000 * (time.perf_counter() - t0)
            when = "pinned" if pinned else f"in {ms:.0f}ms"
            if p is None:
                note, extra = f"auto, fallback ({why}), {when}", {"x-auto-fallback": why}
            else:
                note = f"auto, P(frontier)={p:.2f}, {when}"
                extra = {"x-auto-p-frontier": f"{p:.4f}", "x-auto-decision-ms": "0" if pinned else f"{ms:.0f}"}
            body["model"] = routed
        elif body.get("model") == "auto":  # count_tokens and the like: the conversation's model if pinned
            got = pin(conversation(body)[0])
            routed = body["model"] = got[0] if got else CHEAP
            note = "auto, pinned model" if got else "auto, no decision for this path"
        if DIRECT_MODEL and routed == DIRECT_MODEL:
            url, hdr["x-api-key"], body["model"] = DIRECT_URL + self.path, DIRECT_KEY, DIRECT_AS or routed
        else:
            url, hdr["Authorization"] = FLEET_URL + self.path, f"Bearer {FLEET_TOKEN}"
        print(f"{time.strftime('%H:%M:%S')} {self.path.split('?')[0]} -> {routed:<14} ({note})", file=sys.stderr, flush=True)
        try: up = urllib.request.urlopen(urllib.request.Request(url, json.dumps(body).encode(), hdr), timeout=600)
        except urllib.error.HTTPError as e: up = e
        self.send_response(up.status if hasattr(up, "status") else up.code)
        for k, v in up.headers.items():
            if k.lower() in ("content-type", "request-id"): self.send_header(k, v)
        for k, v in extra.items(): self.send_header(k, v)
        self.send_header("x-auto-model", routed); self.send_header("Transfer-Encoding", "chunked"); self.end_headers()
        seen = bytearray()
        try:
            while chunk := up.read1(65536) if hasattr(up, "read1") else up.read(65536):
                seen += chunk
                self.wfile.write(b"%x\r\n%s\r\n" % (len(chunk), chunk)); self.wfile.flush()
            self.wfile.write(b"0\r\n\r\n")
        finally:  # a client that hangs up mid-stream still spent what the gateway sent: log it
            self.log_usage(body, run_id, asked, routed, up, bytes(seen))
    def log_usage(self, body, run_id, asked, routed, up, seen):
        log({"kind": "request", "run_id": run_id, "path": self.path.split("?")[0], "conv": conversation(body)[0][:12],
             "asked": asked, "model": routed, "tools": len(body.get("tools") or []),
             "status": getattr(up, "status", None) or up.code, "usage": usage(seen)})
    def log_message(self, *a): pass

if __name__ == "__main__":
    http.server.ThreadingHTTPServer(("127.0.0.1", int(E("PORT", "8787"))), H).serve_forever()
