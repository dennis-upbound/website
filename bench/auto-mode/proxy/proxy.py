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

Every replica reaches the same choice for a conversation without shared state: the same key, input and
request bytes, and an integer threshold compare (decide.py). PINS is only a cache; PIN_STORE adds a shared
one (pinstore.py). GET /metrics serves counters in Prometheus text; POST /v1/auto/outcome takes
{key, model, passed}. Fallback spend cap and shadow sample: meter.py. Auto responses carry x-auto-key.

env: SYSTEMONE_URL (decision model, e.g. port-forwarded; required), SYSTEMONE_MODEL, FLEET_URL (required),
     FLEET_TOKEN_FILE (required), PIN_STORE (optional SQLite file shared by replicas), meter.py's env, x-auto-task header,
     CHEAP_MODEL, STRONG_MODEL, CHEAP_MAX_TOKENS (the cheap model's --max-model-len), THRESHOLD, PORT,
     ROUTER_LOG, PIN_MAX (conversations kept pinned, least recently used dropped first),
     ROUTER_RULE (optional JSON file with a fitted rule; without it, P(frontier) >= THRESHOLD as above):
       {"questions": {name: System One question}, "features": [[question, label], ...],
        "mean": [...], "scale": [...], "weights": [...], "bias": b, "threshold": t}
       score = sigmoid(b + sum w_i (logit P(label_i) - mean_i) / scale_i); strong when score >= t.
     DIRECT_MODEL, DIRECT_URL, DIRECT_AS, DIRECT_KEY_FILE (optional): requests routed to DIRECT_MODEL go to
       DIRECT_URL as model DIRECT_AS with the x-api-key from DIRECT_KEY_FILE, not to the fleet gateway.
     OPUS_VIA: key (default) uses DIRECT_KEY_FILE as above; caller sends those requests to DIRECT_URL with
       the caller's own Authorization header passed through unchanged. The header is never stored or logged.
"""
import hashlib, http.server, json, os, sys, threading, time, urllib.request
from collections import OrderedDict
from pathlib import Path
import meter
from decide import DIRECT, ask, router_input, rule_score, strong
from pinstore import PinStore

E = os.environ.get
SYSTEMONE_URL = os.environ["SYSTEMONE_URL"]
SYSTEMONE_MODEL = E("SYSTEMONE_MODEL", "ml-team/otel-decision-26b-a4b")
FLEET_URL = os.environ["FLEET_URL"]
FLEET_TOKEN = Path(os.environ["FLEET_TOKEN_FILE"]).expanduser().read_text().strip()
CHEAP, STRONG = E("CHEAP_MODEL", "ml-team/mimo"), E("STRONG_MODEL", "ml-team/opus")
THRESHOLD = float(E("THRESHOLD", "0.5"))
DIRECT_MODEL, DIRECT_URL, DIRECT_AS = E("DIRECT_MODEL"), E("DIRECT_URL", "https://api.anthropic.com"), E("DIRECT_AS")
OPUS_VIA = E("OPUS_VIA", "key")
assert OPUS_VIA in ("key", "caller"), "OPUS_VIA is key or caller"
DIRECT_KEY = Path(E("DIRECT_KEY_FILE", "")).expanduser().read_text().strip() if E("DIRECT_KEY_FILE") else None
RULE = json.loads(Path(E("ROUTER_RULE")).read_text()) if E("ROUTER_RULE") else None
CHEAP_MAX_TOKENS = int(E("CHEAP_MAX_TOKENS", "262144"))  # MiMo-V2.6-Flash's --max-model-len
PIN_MAX = int(E("PIN_MAX", "100000"))
PINS: OrderedDict[str, tuple[str, float | None, str]] = OrderedDict()  # conversation -> (model, P(frontier), why), LRU
ROUTER_LOG = E("ROUTER_LOG", "")  # optional JSONL: decisions, moves, and per-request usage
STORE = PinStore(E("PIN_STORE")) if E("PIN_STORE") else None
if meter.CAP < float("inf") and STRONG not in meter.PRICES:
    sys.exit(f"FALLBACK_CAP_USD_PER_HOUR needs a price for {STRONG} in model_price_usd_per_m")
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

def decide(body: dict, run_id: str | None = None) -> tuple[str, float | None, str, bool]:
    """(model, P(frontier) or None, why, pinned). Every outcome is pinned to the conversation."""
    key, first = conversation(body)
    if (old := pin(key)) is None and STORE and (old := STORE.get(key)) is not None:
        pin(key, old)  # another replica decided this conversation
    if old is not None:
        if old[0] == CHEAP != STRONG and too_long_for_cheap(body):  # outgrew the cheap model: strong from now on
            pin(key, (STRONG, old[1], "outgrew the cheap model"))
            if STORE: STORE.put(key, pin(key))
            log({"kind": "move", "run_id": run_id, "conv": key[:12], "from": CHEAP, "model": STRONG})
        return (*pin(key), True)
    seen, p, new = router_input(first), None, None
    if too_long_for_cheap(body):
        new = (STRONG, None, "too long for the cheap model")
    else:
        try:
            p = rule_score(ask(SYSTEMONE_URL, SYSTEMONE_MODEL, seen, RULE["questions"] if RULE else {"route": DIRECT}), RULE)
            new = (STRONG if strong(p, RULE["threshold"] if RULE else THRESHOLD) else CHEAP, p, "decided")
        except Exception as e:  # router down or slow: the strong model for the whole conversation, under the cap
            capped = meter.over_cap()
            new = (CHEAP, None, "router error, over the fallback cap") if capped else (STRONG, None, "router error")
            print(f"{new[2]}, fallback to {new[0]}: {e}", file=sys.stderr)
            meter.count("automode_fallbacks_total", model=new[0])
            if capped: meter.count("automode_fallback_cap_hits_total")
    if STORE: new = STORE.claim(key, new)
    pin(key, new)
    meter.count("automode_decisions_total", model=new[0], why=new[2])
    log({"kind": "decision", "run_id": run_id, "conv": key[:12], "p_frontier": p, "model": new[0], "why": new[2], "input": seen})
    return (*new, False)

class H(http.server.BaseHTTPRequestHandler):
    def reply(self, status: int, out: bytes, ctype="application/json"):
        self.send_response(status); self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)
    def do_GET(self):
        if self.path.split("?")[0] != "/metrics": return self.send_error(501)
        self.reply(200, meter.metrics().encode(), "text/plain; version=0.0.4")
    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        body = json.loads(raw or b"{}")
        if self.path.split("?")[0] == "/v1/auto/outcome":
            status, out = meter.outcome(body)
            return self.reply(status, json.dumps(out).encode())
        hdr = {"Content-Type": "application/json", "anthropic-version": self.headers.get("anthropic-version", "2023-06-01")}
        if b := self.headers.get("anthropic-beta"): hdr["anthropic-beta"] = b
        routed, note, extra, run_id, asked = body.get("model"), "named", {}, self.headers.get("x-run-id"), body.get("model")
        why = None
        if body.get("model") == "auto" and self.path.split("?")[0] == "/v1/messages":
            t0 = time.perf_counter(); routed, p, why, pinned = decide(body, run_id); ms = 1000 * (time.perf_counter() - t0)
            key = conversation(body)[0]
            if routed == CHEAP and why == "decided" and meter.shadowed(key):
                if not pinned and meter.SHADOW_LOG:
                    meter.write({"kind": "shadow", "key": key, "model": CHEAP, "strong": STRONG, "p_frontier": p,
                                 "run_id": run_id, "task": self.headers.get("x-auto-task")})
                    meter.count("automode_shadowed_total")
            when = "pinned" if pinned else f"in {ms:.0f}ms"
            if p is None:
                note, extra = f"auto, fallback ({why}), {when}", {"x-auto-fallback": why}
            else:
                note = f"auto, P(frontier)={p:.2f}, {when}"
                extra = {"x-auto-p-frontier": f"{p:.4f}", "x-auto-decision-ms": "0" if pinned else f"{ms:.0f}"}
            extra["x-auto-key"] = key
            body["model"] = routed
        elif body.get("model") == "auto":  # count_tokens and the like: the conversation's model if pinned
            got = pin(conversation(body)[0])
            routed = body["model"] = got[0] if got else CHEAP
            why = got[2] if got else None
            note = "auto, pinned model" if got else "auto, no decision for this path"
        if DIRECT_MODEL and routed == DIRECT_MODEL:
            url, body["model"] = DIRECT_URL + self.path, DIRECT_AS or routed
            if OPUS_VIA == "caller":
                hdr["Authorization"] = self.headers.get("Authorization", "")
            else:
                hdr["x-api-key"] = DIRECT_KEY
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
        finally:  # a client that hangs up mid-stream still spent what the gateway sent: log it
            u = usage(bytes(seen))
            if why == "router error": meter.fallback_spent(routed, u)
            self.log_usage(body, run_id, asked, routed, up, u)
        self.wfile.write(b"0\r\n\r\n")  # after the log and spend, so a client that sees the end sees them too
    def log_usage(self, body, run_id, asked, routed, up, u):
        log({"kind": "request", "run_id": run_id, "path": self.path.split("?")[0], "conv": conversation(body)[0][:12],
             "asked": asked, "model": routed, "tools": len(body.get("tools") or []),
             "via": OPUS_VIA if DIRECT_MODEL and routed == DIRECT_MODEL else "fleet",
             "status": getattr(up, "status", None) or up.code, "usage": u})
    def log_message(self, *a): pass

if __name__ == "__main__":
    http.server.ThreadingHTTPServer(("127.0.0.1", int(E("PORT", "8787"))), H).serve_forever()
