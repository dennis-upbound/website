"""Auto mode proof of life: an Anthropic Messages proxy that routes `model: auto`.

Requests that name a model pass through to the fleet gateway. For `model: auto` the proxy asks a
decision model (System One) whether a small model is enough, then rewrites the model to the cheap
or the strong ModelService and forwards to the fleet gateway, which serves both. The choice is pinned per conversation (system prompt + first user
message), so a subagent keeps one model. The rule is UNTRAINED: P(frontier) from the direct choice
against a threshold. The bench fits the real router; this only proves the path works.

env: SYSTEMONE_URL (decision model, e.g. port-forwarded), SYSTEMONE_MODEL, FLEET_URL, FLEET_TOKEN_FILE,
     CHEAP_MODEL, STRONG_MODEL, THRESHOLD, PORT
"""
import hashlib, http.server, json, os, sys, time, urllib.request
from pathlib import Path

E = os.environ.get
SYSTEMONE_URL = E("SYSTEMONE_URL", "http://127.0.0.1:18000/v1/systemone")
SYSTEMONE_MODEL = E("SYSTEMONE_MODEL", "ml-team/otel-decision-26b-a4b")
FLEET_URL = os.environ["FLEET_URL"]  # the fleet gateway's Anthropic endpoint
FLEET_TOKEN = Path(os.environ["FLEET_TOKEN_FILE"]).expanduser().read_text().strip()
CHEAP, STRONG = E("CHEAP_MODEL", "ml-team/mimo"), E("STRONG_MODEL", "ml-team/opus")
THRESHOLD = float(E("THRESHOLD", "0.5"))
PINS: dict[str, tuple[str, float]] = {}

def text(content) -> str:
    if isinstance(content, str): return content
    return "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")

def decide(body: dict) -> tuple[str, float, bool]:
    first = next((text(m["content"]) for m in body.get("messages", []) if m.get("role") == "user"), "")
    key = hashlib.sha256((json.dumps(body.get("system", ""), sort_keys=True) + "\0" + first).encode()).hexdigest()
    if key in PINS: return (*PINS[key], True)
    q = {"model": SYSTEMONE_MODEL, "state": {"request": first[-24000:]},
         "questions": {"route": {"type": "choice", "instructions": "Which model should answer this request?",
                       "criteria": {"small": "a small, fast model that handles routine requests well",
                                    "frontier": "a frontier model for hard, multi-step or specialist requests"}}},
         "chat_template_kwargs": {"enable_thinking": False}}
    try:
        r = urllib.request.urlopen(urllib.request.Request(SYSTEMONE_URL, json.dumps(q).encode(),
                                   {"Content-Type": "application/json"}), timeout=5)
        p = json.load(r)["answers"]["route"]["probabilities"]["frontier"]
    except Exception as e:  # router down or slow: fall back to the strong model
        print(f"router error, falling back to {STRONG}: {e}", file=sys.stderr); p = 1.0
    PINS[key] = (STRONG if p >= THRESHOLD else CHEAP, p)
    return (*PINS[key], False)

class H(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        body = json.loads(raw or b"{}")
        hdr = {"Content-Type": "application/json", "anthropic-version": self.headers.get("anthropic-version", "2023-06-01")}
        if b := self.headers.get("anthropic-beta"): hdr["anthropic-beta"] = b
        routed, note, extra = body.get("model"), "named", {}
        if body.get("model") == "auto" and self.path.startswith("/v1/messages"):
            t0 = time.perf_counter(); routed, p, pinned = decide(body)
            note = f"auto, P(frontier)={p:.2f}, " + ("pinned" if pinned else f"decided in {1000*(time.perf_counter()-t0):.0f}ms")
            extra = {"x-auto-p-frontier": f"{p:.4f}", "x-auto-decision-ms": f"{1000*(time.perf_counter()-t0):.0f}" if not pinned else "0"}
            body["model"] = routed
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
