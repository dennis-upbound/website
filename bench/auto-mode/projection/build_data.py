# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Write the measured inputs under data/ from our own logs. project.py only reads data/.

    uv run build_data.py workload [--days 30]                 # Claude Code transcripts -> workload.json
    uv run build_data.py speeds --proxy-logs 'LOGS/host-*.jsonl'   # timed proxy records -> speeds.json
    uv run build_data.py decisions --err-logs 'LOGS/*.err'    # router stderr lines -> decision_overhead.jsonl
    uv run build_data.py routing                              # ../results/nines.json -> routing.json

workload reads usage counts only, never prompt or response text, and writes shares and ratios only: no
absolute volumes, ids or text. speeds updates the measured entries of speeds.json and keeps the
published ones. Each file carries its source, date and units. To use your own workload, write
workload.json in the same shape (see README) and rerun `make projection`.
"""
import argparse, glob, json, os, re, time
from collections import Counter
from pathlib import Path
from statistics import median

DATA = Path(__file__).parent / "data"
KINDS = {"input_tokens": "input", "cache_read_input_tokens": "cache_read",
         "cache_creation_input_tokens": "cache_write", "output_tokens": "output"}
TODAY = time.strftime("%Y-%m-%d")


def write(name, obj):
    (DATA / name).write_text(json.dumps(obj, indent=1, sort_keys=True) + "\n")


def workload(days):
    since, seen = time.time() - days * 86400, set()
    tot = {c: Counter() for c in ("main", "subagent")}
    convs = {c: set() for c in tot}
    for f in glob.glob(os.path.expanduser("~/.claude/projects/**/*.jsonl"), recursive=True):
        if os.path.getmtime(f) < since: continue
        cls = "subagent" if "/subagents/" in f else "main"
        for line in open(f, errors="ignore"):
            if '"usage"' not in line: continue
            try: m = json.loads(line).get("message") or {}
            except json.JSONDecodeError: continue
            u, mid = m.get("usage"), m.get("id")
            if not isinstance(u, dict) or not mid or mid in seen or m.get("model") in (None, "<synthetic>"): continue
            seen.add(mid); convs[cls].add(f); tot[cls]["requests"] += 1
            for k, v in KINDS.items(): tot[cls][v] += int(u.get(k) or 0)
    all_tokens = sum(t[k] for t in tot.values() for k in KINDS.values())
    sub = tot["subagent"]
    write("workload.json", {
        "source": f"our Claude Code transcripts, usage fields only, {days} days to {TODAY}",
        "units": "token_share: share of all tokens (every class and kind sums to 1); ratios are per request or per conversation",
        "token_share": {c: {k: round(t[k] / all_tokens, 6) for k in KINDS.values()} for c, t in tot.items()},
        "subagent_requests_per_conversation": round(sub["requests"] / max(len(convs["subagent"]), 1), 3),
        "subagent_output_tokens_per_request": round(sub["output"] / max(sub["requests"], 1), 1)})


def speeds(pattern):
    by, check = {}, []
    for f in glob.glob(pattern):
        for r in map(json.loads, open(f)):
            if r.get("kind") != "request" or "ms" not in r or r.get("status") != 200: continue
            o, decode = r["usage"].get("output_tokens", 0), (r["ms"] - r.get("ttft_ms", r["ms"])) / 1000
            if r.get("run_id") == "host/speed-check": check.append(o / (r["ms"] / 1000))
            elif o >= 50 and decode >= 1:
                by.setdefault(r["model"], ([], []))[0].append(r["ttft_ms"] / 1000)
                by[r["model"]][1].append(o / decode)
    s = json.loads((DATA / "speeds.json").read_text())
    src = f"our proxy logs ({pattern}), timed requests, read {TODAY}"
    o = by["ml-team/opus"]
    s["opus_measured"] = {"ttft_s": round(median(o[0]), 2), "tok_s": round(median(o[1]), 1), "n": len(o[0]),
                          "how": "median over streamed requests with >= 50 output tokens and >= 1 s of decode", "source": src}
    m = by.get("ml-team/mimo")
    s["mimo_rtx_pro_6000_measured"] = (
        {"ttft_s": round(median(m[0]), 2), "tok_s": round(median(m[1]), 1), "n": len(m[0]), "how": "as for Opus", "source": src}
        if m else {"ttft_s": 0.0, "tok_s": round(median(check), 1), "n": len(check), "source": src,
                   "how": "median of 400-token speed checks, whole request time (first byte included, so conservative)"})
    s["units"] = "ttft_s: seconds to first byte; tok_s: output tokens per second per stream"
    write("speeds.json", s)


def decisions(pattern):
    rows = [{"seconds": int(ms) / 1000, "source": f"router stderr, {Path(f).name}, read {TODAY}"}
            for f in sorted(glob.glob(pattern))
            for ms in re.findall(r"P\(frontier\)=[0-9.]+, in ([0-9]+)ms", open(f, errors="ignore").read())]
    (DATA / "decision_overhead.jsonl").write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))


def routing():
    t = json.loads((Path(__file__).parent.parent / "results" / "nines.json").read_text())["frozen pair"]["rows"]["karpo-4b/nine"]["targets"]["0.1"]
    write("routing.json", {
        "cheap_share_low_mid_high": [round(1 - t["share_ci90"][1], 4), round(1 - t["share"], 4), round(1 - t["share_ci90"][0], 4)],
        "units": "share of subagent conversations routed to the cheap model, at a 10% regression target (90% kept)",
        "source": "benchmark operating point, not our traffic: karpo-decision 4B at target 0.1 on the frozen pair "
                  "(Qwen2.5-Coder-7B -> gpt-5-chat), ../results/nines.json, 1 - share to strong, 90% interval. "
                  "Replace with the traffic rule's validation share once it is frozen.",
        "date": TODAY})


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("workload").add_argument("--days", type=int, default=30)
    sp.add_parser("speeds").add_argument("--proxy-logs", required=True)
    sp.add_parser("decisions").add_argument("--err-logs", required=True)
    sp.add_parser("routing")
    a = ap.parse_args()
    {"workload": lambda: workload(a.days), "speeds": lambda: speeds(a.proxy_logs),
     "decisions": lambda: decisions(a.err_logs), "routing": routing}[a.cmd]()
