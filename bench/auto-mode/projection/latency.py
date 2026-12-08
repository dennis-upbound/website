"""Latency per arm from host_swe.py rows and the proxy logs (no new runs).

    python latency.py --ref-tok-s 60 LOGS/host/sub-*.jsonl --proxy-logs 'LOGS/host-*.jsonl'   (from e2e's venv)

Per arm:
  tokens     hardware-independent: turns, input and output tokens per task and per subagent (medians)
  measured   median and p90 wall-clock seconds, the decision calls' share, and MiMo's decode speed
             checked before each run (runs under 30 tok/s and infra_timeout rows are left out)
  projection the same runs with each MiMo request's decode at --ref-tok-s, MiMo's speed when idle (the
             same 400-token check, taken at a quiet moment): a MiMo request then takes its measured time
             to first byte plus output_tokens / ref. It assumes every MiMo request is on the critical
             path, so it is an upper bound on the saving. Requests logged before the proxy timed them
             are left as measured.
"""
import argparse, glob, json, sys
from pathlib import Path
from collections import defaultdict
from statistics import median

sys.path.insert(0, str(Path(__file__).parent.parent / "e2e"))
from auto_mode_swe import ARMS  # noqa: E402
from cost import run, samples  # noqa: E402

MIN_TOK_S = json.loads((Path(__file__).parent / "data" / "speeds.json").read_text())["slow_mimo_tok_s"]["tok_s"]


def q(xs, f):
    xs = sorted(xs)
    return xs[min(int(f * len(xs)), len(xs) - 1)] if xs else float("nan")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rows", nargs="+")
    ap.add_argument("--proxy-logs", default="logs/host-*.jsonl")
    ap.add_argument("--ref-tok-s", type=float, required=True, help="MiMo decode speed when idle (tok/s)")
    a = ap.parse_args()
    recs = [r for f in glob.glob(a.proxy_logs) for r in map(json.loads, open(f)) if "kind" in r]
    by = defaultdict(list)
    for path in a.rows:
        for s, arm, main_model in samples(path):
            if arm not in ARMS: continue  # gold and empty make no model calls
            tok_s = s.metadata.get("mimo_tok_s")
            if tok_s is not None and 0 < tok_s < MIN_TOK_S and arm != "sub-opus": continue  # our load, not the arm
            row = run(s, arm, main_model, recs)
            reqs = [r for r in recs if r.get("run_id") == row["run_id"] and r["kind"] == "request"
                    and r["path"] == "/v1/messages"]
            saved = sum(r["ms"] - r.get("ttft_ms", 0) - 1000 * r["usage"].get("output_tokens", 0) / a.ref_tok_s
                        for r in reqs if r["model"] == "ml-team/mimo" and "ms" in r) / 1000
            main_conv = next((r["conv"] for r in reqs if r["tools"]), None)
            subs = defaultdict(lambda: [0, 0, 0])  # subagent conversation -> requests, input, output tokens
            for r in reqs:
                if r["tools"] and r["conv"] != main_conv:
                    u, c = r["usage"], subs[r["conv"]]
                    c[0] += 1; c[2] += u.get("output_tokens", 0)
                    c[1] += u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0) + u.get("cache_creation_input_tokens", 0)
            by[arm].append(dict(row, turns=s.metadata.get("cc_turns"), requests=len(reqs), saved=max(saved, 0.0),
                                sub_stats=list(subs.values()), tok_s=tok_s))
    for arm, rs in by.items():
        tin = [r["input"] + r["cache_read"] + r["cache_write"] for r in rs]
        subs = [c for r in rs for c in r["sub_stats"]]
        secs = [r["seconds"] for r in rs if r["seconds"] is not None]
        dec = [r["decision_ms"] / 1000 for r in rs if r["seconds"] is not None]
        proj = [r["seconds"] - r["saved"] for r in rs if r["seconds"] is not None]
        speeds = [r["tok_s"] for r in rs if r["tok_s"]]
        print(f"{arm} tokens: runs={len(rs)} turns/task={median([r['turns'] or 0 for r in rs]):.0f} "
              f"requests/task={median([r['requests'] for r in rs]):.0f} input/task={median(tin):.0f} "
              f"output/task={median([r['output'] for r in rs]):.0f} subagents={len(subs)} "
              f"requests/sub={median([c[0] for c in subs]) if subs else 0:.0f} "
              f"input/sub={median([c[1] for c in subs]) if subs else 0:.0f} output/sub={median([c[2] for c in subs]) if subs else 0:.0f}")
        print(f"{arm} measured: wall median={q(secs, .5):.0f}s p90={q(secs, .9):.0f}s; decision calls "
              f"median={q(dec, .5):.1f}s p90={q(dec, .9):.1f}s; MiMo tok/s at start median={median(speeds) if speeds else float('nan'):.0f} "
              f"(min {min(speeds) if speeds else float('nan'):.0f})")
        print(f"{arm} projection at {a.ref_tok_s:.0f} tok/s (not measured): wall median={q(proj, .5):.0f}s p90={q(proj, .9):.0f}s")


if __name__ == "__main__":
    main()
