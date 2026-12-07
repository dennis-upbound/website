"""Auto mode proof of life: an Anthropic Messages proxy that routes `model: auto`.

Requests that name a model pass through to the fleet gateway. For `model: auto` the proxy asks a
decision model (System One) whether a small model is enough, then rewrites the model to the cheap
or the strong ModelService and forwards to the fleet gateway, which serves both. The choice is pinned
per conversation (system prompt + first user message), so a subagent keeps one model, a router error
included. A conversation too long for the cheap model goes to the strong one without asking. The rule
is UNTRAINED: P(frontier) from the direct choice against a threshold. The bench fits the real router;
this only proves the path works. decide.py holds the input rule and request shape the bench uses.

env: SYSTEMONE_URL (decision model, e.g. port-forwarded), SYSTEMONE_MODEL, FLEET_URL, FLEET_TOKEN_FILE,
     CHEAP_MODEL, STRONG_MODEL, CHEAP_MAX_TOKENS (the cheap model's --max-model-len), THRESHOLD, PORT
"""
import hashlib, http.server, json, os, sys, time, urllib.request
from pathlib import Path
from decide import DIRECT, router_input, systemone_body

E = os.environ.get
SYSTEMONE_URL = E("SYSTEMONE_URL", "http://127.0.0.1:18000/v1/systemone")
SYSTEMONE_MODEL = E("SYSTEMONE_MODEL", "ml-team/otel-decision-26b-a4b")
FLEET_URL = os.environ["FLEET_URL"]  # the fleet gateway's Anthropic endpoint
FLEET_TOKEN = Path(os.environ["FLEET_TOKEN_FILE"]).expanduser().read_text().strip()
CHEAP, STRONG = E("CHEAP_MODEL", "ml-team/mimo"), E("STRONG_MODEL", "ml-team/opus")
THRESHOLD = float(E("THRESHOLD", "0.5"))
CHEAP_MAX_TOKENS = int(E("CHEAP_MAX_TOKENS", "262144"))  # MiMo-V2.6-Flash's --max-model-len
PINS: dict[str, tuple[str, float | None, str]] = {}  # conversation -> (model, P(frontier), why)
ROUTER_LOG = E("ROUTER_LOG", "")  # optional JSONL of exactly what the router saw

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

def decide(body: dict) -> tuple[str, float | None, str, bool]:
    """(model, P(frontier) or None, why, pinned). Every outcome is pinned to the conversation."""
    key, first = conversation(body)
    if key in PINS: return (*PINS[key], True)
    seen, p = router_input(first), None
    if too_long_for_cheap(body):
        PINS[key] = (STRONG, None, "too long for the cheap model")
    else:
        try:
            r = urllib.request.urlopen(urllib.request.Request(SYSTEMONE_URL, json.dumps(
                systemone_body(SYSTEMONE_MODEL, seen, {"route": DIRECT})).encode(), {"Content-Type": "application/json"}), timeout=5)
            p = json.load(r)["answers"]["route"]["probabilities"]["frontier"]
            PINS[key] = (STRONG if p >= THRESHOLD else CHEAP, p, "decided")
        except Exception as e:  # router down or slow: the strong model for the whole conversation
            print(f"router error, fallback to {STRONG}: {e}", file=sys.stderr)
            PINS[key] = (STRONG, None, "router error")
    if ROUTER_LOG:
        with open(ROUTER_LOG, "a") as f:
            f.write(json.dumps({"t": time.time(), "p_frontier": p, "model": PINS[key][0], "why": PINS[key][2], "input": seen}) + "\n")
    return (*PINS[key], False)

class H(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        body = json.loads(raw or b"{}")
        hdr = {"Content-Type": "application/json", "anthropic-version": self.headers.get("anthropic-version", "2023-06-01")}
        if b := self.headers.get("anthropic-beta"): hdr["anthropic-beta"] = b
        routed, note, extra = body.get("model"), "named", {}
        if body.get("model") == "auto" and self.path.split("?")[0] == "/v1/messages":
            t0 = time.perf_counter(); routed, p, why, pinned = decide(body); ms = 1000 * (time.perf_counter() - t0)
            when = "pinned" if pinned else f"in {ms:.0f}ms"
            if p is None:
                note, extra = f"auto, fallback ({why}), {when}", {"x-auto-fallback": why}
            else:
                note = f"auto, P(frontier)={p:.2f}, {when}"
                extra = {"x-auto-p-frontier": f"{p:.4f}", "x-auto-decision-ms": "0" if pinned else f"{ms:.0f}"}
            body["model"] = routed
        elif body.get("model") == "auto":  # count_tokens and the like: the conversation's model if pinned
            pin = PINS.get(conversation(body)[0])
            routed = body["model"] = pin[0] if pin else CHEAP
            note = "auto, pinned model" if pin else "auto, no decision for this path"
        url, hdr["Authorization"] = FLEET_URL + self.path, f"Bearer {FLEET_TOKEN}"
        print(f"{time.strftime('%H:%M:%S')} {self.path.split('?')[0]} -> {routed:<14} ({note})", file=sys.stderr, flush=True)
        try: up = urllib.request.urlopen(urllib.request.Request(url, json.dumps(body).encode(), hdr), timeout=600)
        except urllib.error.HTTPError as e: up = e
        self.send_response(up.status if hasattr(up, "status") else up.code)
        for k, v in up.headers.items():
            if k.lower() in ("content-type", "request-id"): self.send_header(k, v)
        for k, v in extra.items(): self.send_header(k, v)
        self.send_header("x-auto-model", routed); self.send_header("Transfer-Encoding", "chunked"); self.end_headers()
        while chunk := up.read1(65536) if hasattr(up, "read1") else up.read(65536):
            self.wfile.write(b"%x\r\n%s\r\n" % (len(chunk), chunk)); self.wfile.flush()
        self.wfile.write(b"0\r\n\r\n")
    def log_message(self, *a): pass

if __name__ == "__main__":
    http.server.ThreadingHTTPServer(("127.0.0.1", int(E("PORT", "8787"))), H).serve_forever()
