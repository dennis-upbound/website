"""Counters for /metrics, the fallback spend cap, the shadow sample, and the regression monitor.

    python3 meter.py SHADOW_LOG [--target 0.10]     # the monitor: prints the regression rate and its bound

Fallback cap: spend on conversations sent to the strong model because the decision model failed, priced
from prices.yaml's model_price_usd_per_m and the usage in upstream responses, summed over a rolling
hour, per replica. Past FALLBACK_CAP_USD_PER_HOUR, a new conversation whose decision fails goes to the cheap model.

Shadow sample: a conversation decided for the cheap model is shadowed with probability SHADOW_RATE, by its
key's hash, so every replica shadows the same conversations. SHADOW_LOG gets one line per shadowed
conversation (key, models, P(frontier), x-run-id, x-auto-task) and one per outcome posted to
/v1/auto/outcome. The monitor: among shadowed conversations where the strong model passed, the share where
the cheap model failed, with its one-sided Clopper-Pearson 95% upper bound.
The bound is over TARGET_REGRESSION until enough pairs exist: about 30 with no regressions.

env: PRICES_FILE (default ../prices.yaml), FALLBACK_CAP_USD_PER_HOUR (unset: no cap), SHADOW_RATE
     (default 0), SHADOW_LOG, TARGET_REGRESSION (default 0.10)
"""
import argparse, json, math, os, sys, threading, time
from collections import deque
from pathlib import Path

import yaml

sys.path.append(str(Path(__file__).resolve().parent))
from bounds import cp_upper  # noqa: E402  the evals' bound, one copy

E = os.environ.get
PRICES = yaml.safe_load(Path(E("PRICES_FILE") or Path(__file__).parent.parent / "prices.yaml")
                        .read_text())["model_price_usd_per_m"]
KINDS = {"input_tokens": "input", "output_tokens": "output", "cache_read_input_tokens": "cache_read",
         "cache_creation_input_tokens": "cache_write"}
CAP = float(E("FALLBACK_CAP_USD_PER_HOUR") or "inf")
SHADOW_RATE = float(E("SHADOW_RATE", "0"))
SHADOW_LOG = E("SHADOW_LOG", "")
TARGET = float(E("TARGET_REGRESSION", "0.10"))
COUNTS: dict[tuple, float] = {}  # (metric, sorted labels) -> value
_spend: deque = deque()  # (time, usd) per fallback request in the last hour
_lock = threading.Lock()


def count(metric: str, by: float = 1, **labels):
    k = (metric, tuple(sorted(labels.items())))
    with _lock:
        COUNTS[k] = COUNTS.get(k, 0) + by


def usd(usage: dict, model: str) -> float:
    price = PRICES.get(model) or {}
    return sum(usage.get(k, 0) * price.get(v, 0) for k, v in KINDS.items()) / 1e6


def last_hour() -> float:
    with _lock:
        while _spend and _spend[0][0] < time.time() - 3600:
            _spend.popleft()
        return sum(u for _, u in _spend)


def fallback_spent(model: str, usage: dict):
    u = usd(usage, model)
    with _lock:
        _spend.append((time.time(), u))
    count("automode_fallback_spend_usd_total", u)


def over_cap() -> bool:
    return last_hour() >= CAP


def shadowed(key: str) -> bool:
    return int(key[:15], 16) / 16**15 < SHADOW_RATE


def write(rec: dict):
    with _lock, open(SHADOW_LOG, "a") as f:
        f.write(json.dumps({"t": time.time(), **rec}) + "\n")


def outcome(body: dict) -> tuple[int, dict]:
    """POST /v1/auto/outcome {key, model, passed}: (status, reply)."""
    if not SHADOW_LOG:
        return 503, {"error": "SHADOW_LOG is not set"}
    if not (isinstance(body.get("key"), str) and isinstance(body.get("model"), str)
            and isinstance(body.get("passed"), bool)):
        return 400, {"error": "want {key: str, model: str, passed: bool}"}
    write({"kind": "outcome", "key": body["key"], "model": body["model"], "passed": body["passed"]})
    count("automode_outcomes_total", model=body["model"])
    return 200, {"ok": True}


def regression(records: list[dict], target: float = TARGET) -> dict:
    """The regression rate on shadowed conversations; the latest outcome per (key, model) counts."""
    shadow = {r["key"]: r for r in records if r.get("kind") == "shadow"}
    got = {(r["key"], r["model"]): r["passed"] for r in records if r.get("kind") == "outcome" and r["key"] in shadow}
    pairs = [got[k, s["model"]] for k, s in shadow.items() if got.get((k, s["strong"])) and (k, s["model"]) in got]
    n, k = len(pairs), pairs.count(False)
    upper = cp_upper(k, n)
    return {"shadowed": len(shadow), "strong_passed": n, "regressions": k, "rate": k / n if n else None,
            "upper95": upper, "target": target, "over_target": upper > target}


def read(path: str) -> list[dict]:
    p = Path(path)
    return [json.loads(line) for line in p.read_text().splitlines() if line.strip()] if p.exists() else []


def metrics() -> str:
    """Every counter and gauge, in Prometheus text format."""
    gauges = {"automode_fallback_spend_usd_last_hour": last_hour()}
    if CAP < math.inf:
        gauges["automode_fallback_cap_usd_per_hour"] = CAP
    if SHADOW_LOG:
        r = regression(read(SHADOW_LOG))
        gauges.update(automode_shadowed=r["shadowed"], automode_shadow_strong_passed=r["strong_passed"],
                      automode_shadow_regressions=r["regressions"], automode_shadow_regression_upper95=r["upper95"],
                      automode_shadow_regression_target=r["target"], automode_shadow_over_target=int(r["over_target"]))
    with _lock:
        counts = dict(COUNTS)
    for name in ("automode_decisions_total", "automode_fallbacks_total", "automode_fallback_cap_hits_total",
                 "automode_fallback_spend_usd_total"):
        if not any(m == name for m, _ in counts):
            counts[name, ()] = 0
    out, typed = [], set()
    for (name, labels), v in sorted(counts.items()):
        if name not in typed:
            out.append(f"# TYPE {name} counter"); typed.add(name)
        lab = ",".join(f"{k}={json.dumps(str(x))}" for k, x in labels)  # JSON string escapes suit Prometheus labels
        out.append(f"{name}{{{lab}}} {v:g}" if lab else f"{name} {v:g}")
    for name, v in gauges.items():
        out += [f"# TYPE {name} gauge", f"{name} {v:g}"]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Regression rate on shadowed conversations, with its 95% bound.")
    ap.add_argument("shadow_log")
    ap.add_argument("--target", type=float, default=TARGET)
    a = ap.parse_args()
    r = regression(read(a.shadow_log), a.target)
    print(json.dumps(r))
    if r["over_target"]:
        print(f"FLAG: upper 95% bound {r['upper95']:.3f} is over the target {r['target']} "
              f"({r['regressions']} regressions in {r['strong_passed']} pairs)")
