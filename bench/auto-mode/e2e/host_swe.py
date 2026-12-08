"""Host harness: Claude Code on this Mac, signed in with its owner's own login, solves SWE-bench Verified
tasks in git worktrees; the official swebench harness grades each patch in Docker (no model calls).

    python host_swe.py --arm sub-opus --n 60 --epochs 2 --jobs 3
    python host_swe.py --arm gold --n 60 --jobs 3      # scorer check: gold and empty make no model calls

Every arm gets the same prompt, tools and timeout; main is ml-team/opus, and only CLAUDE_CODE_SUBAGENT_MODEL
differs (auto_mode_swe.ARMS). Claude Code talks to the proxy on the arm's port (auto_mode_swe.PORTS),
which must run with OPUS_VIA=caller, so Opus is billed to the login and every request record says `via`.
ANTHROPIC_API_KEY, ANTHROPIC_AUTH_TOKEN and every other ANTHROPIC_* and CLAUDE_CODE_* variable are
stripped, so Claude Code uses the Keychain login. --safe-mode and --strict-mcp-config keep the owner's
CLAUDE.md, plugins, hooks and MCP servers out of the agent.

Appends one row per run to logs/host/<arm>.jsonl (patches in logs/host/patches/); runs already there
are skipped, so the command resumes. Arms with MiMo subagents start a run only while MiMo decodes at
30 tok/s or more on a 400-token request; a timeout while it is slower is recorded as infra_timeout and
rerun on resume (the analysis ignores those rows). A run that hits a rate or usage limit is not written: every worker
waits (10, 20, 40 ... min, capped at 2 h) and the run is retried.
"""
import argparse, concurrent.futures as cf, json, os, signal, subprocess, sys, tempfile, threading, time
from datetime import datetime, timezone
from pathlib import Path

from auto_mode_swe import ARMS, HINT, PORTS, TIMEOUT

HERE = Path(__file__).parent
REPOS = Path("~/.cache/auto-mode-swe/repos").expanduser()  # blobless clones, outside any working repo
OUT = HERE / "logs" / "host"
MAIN = "ml-team/opus"
# The Inspect harness's prompt plus the subagent hint, the same in every arm (PREREG, Changes): without it
# Opus spawned no subagent in its first 5 host runs, so the arms would not differ.
PROMPT = "Please solve the following coding issue:\n\n{issue_text}\n\n" + HINT + "\n"
TOOLS = "Read,Edit,Write,Grep,Glob,Bash(git:*),Bash(python3:*),Bash(pytest:*),Bash(ls:*)"
LIMITED = ("rate limit", "usage limit", "429", "overloaded")
LOCK, PAUSE = threading.Lock(), threading.Event()
PAUSE.set()  # set = workers may start runs


def instances(n: int) -> list[dict]:
    from swebench.harness.utils import load_swebench_dataset
    ids = (HERE / "samples.txt").read_text().split()[:n]
    by = {i["instance_id"]: i for i in load_swebench_dataset("princeton-nlp/SWE-bench_Verified", "test", ids)}
    return [by[i] for i in ids]


PORT = {}  # --port: one proxy for this arm, else auto_mode_swe.PORTS


MIN_TOK_S = 30.0  # MiMo decode speed below this measures our own load, not MiMo
SPEED = {"t": 0.0, "tok_s": 0.0}


def mimo_tok_s(port: int) -> float:
    """MiMo's decode speed on a plain 400-token request through the proxy (cached for 5 minutes)."""
    import urllib.request
    with LOCK:
        if time.time() - SPEED["t"] < 300: return SPEED["tok_s"]
        body = {"model": "ml-team/mimo", "max_tokens": 400, "stream": False,
                "messages": [{"role": "user", "content": "Write 300 words about rivers."}]}
        t0 = time.time()
        try:
            r = json.load(urllib.request.urlopen(urllib.request.Request(
                f"http://127.0.0.1:{port}/v1/messages", json.dumps(body).encode(),
                {"Content-Type": "application/json", "x-run-id": "host/speed-check"}), timeout=300))
            SPEED.update(t=time.time(), tok_s=r["usage"]["output_tokens"] / (time.time() - t0))
        except Exception:
            SPEED.update(t=time.time(), tok_s=0.0)
        return SPEED["tok_s"]


def mimo_ok(arm: str) -> bool:
    return arm in ("gold", "empty", "sub-opus") or mimo_tok_s(PORT.get(arm) or PORTS.get(arm, 8790)) >= MIN_TOK_S


def env_for(arm: str, run_id: str) -> dict:
    e = {k: v for k, v in os.environ.items() if not k.startswith(("ANTHROPIC_", "CLAUDE_CODE_"))}
    e.update(ANTHROPIC_BASE_URL=f"http://127.0.0.1:{PORT.get(arm) or PORTS.get(arm, 8790)}", ANTHROPIC_MODEL=MAIN,
             ANTHROPIC_SMALL_FAST_MODEL="ml-team/mimo", CLAUDE_CODE_SUBAGENT_MODEL=ARMS[arm],
             ANTHROPIC_CUSTOM_HEADERS=f"x-run-id: {run_id}", DISABLE_TELEMETRY="1", DISABLE_AUTOUPDATER="1",
             CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS="0")  # -p would stop background subagents after 10 min
    return e


def agent(inst: dict, arm: str, run_id: str, wt: str, row: dict) -> str | None:
    """Runs Claude Code in the worktree; returns 'limited' if a rate or usage limit stopped it."""
    p = subprocess.Popen(["claude", "-p", "--model", MAIN, "--output-format", "json", "--safe-mode",
                          "--strict-mcp-config", "--permission-mode", "default", "--allowedTools", TOOLS],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                         cwd=wt, env=env_for(arm, run_id), start_new_session=True)
    try:
        out, err = p.communicate(PROMPT.format(issue_text=inst["problem_statement"]), timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL); p.communicate()
        SPEED["t"] = 0.0  # a timeout while MiMo is slow measures our load: rerun it once speed recovers
        row.update(cc_exit=124, error="timeout" if mimo_ok(arm) else "infra_timeout"); return None
    try: res = json.loads(out or "{}")
    except json.JSONDecodeError: res = {}
    row.update(cc_exit=p.returncode, cc_turns=res.get("num_turns"), cc_usd=res.get("total_cost_usd"),
               cc_stderr=err[-2000:], error="agent" if p.returncode or res.get("is_error") else None)
    text = f"{res.get('result', '')} {err}".lower() if row["error"] else ""
    return "limited" if any(s in text for s in LIMITED) else None


def grade(inst: dict, arm: str, epoch: int, patch: str, retry: bool = False) -> float | None:
    """1.0 or 0.0 from the official harness's report; None if it produced none."""
    if not patch.strip(): return 0.0  # the harness skips an empty patch and counts it unresolved
    rid = f"host-{arm}-e{epoch}-{inst['instance_id']}" + ("-regrade" if retry else "")
    d = OUT / "grade"; d.mkdir(parents=True, exist_ok=True)
    preds = d / f"{rid}.json"
    preds.write_text(json.dumps([{"instance_id": inst["instance_id"], "model_name_or_path": arm, "model_patch": patch}]))
    subprocess.run([sys.executable, str(HERE / "grade.py"), str(preds), rid, inst["instance_id"]], cwd=d,
                   capture_output=True, timeout=3600)
    report = d / "logs" / "run_evaluation" / rid / arm / inst["instance_id"] / "report.json"
    if not report.exists(): return None
    return float(json.loads(report.read_text())[inst["instance_id"]]["resolved"])


def run_one(inst: dict, arm: str, epoch: int) -> dict | None:
    iid = inst["instance_id"]
    run_id = f"host/{iid}/{epoch}/{arm}"
    row = {"run_id": run_id, "id": iid, "arm": arm, "main": MAIN, "epoch": epoch, "score": None,
           "opus_via": "caller", "started_at": datetime.now(timezone.utc).isoformat(), "error": None,
           "mimo_tok_s": round(SPEED["tok_s"], 1),  # MiMo's speed at the last check before this run: load
           "fleet_note": os.environ.get("HOST_FLEET_NOTE")}  # a fleet change in effect for this run, if any
    t0 = time.time()
    if arm == "gold": patch = inst["patch"]
    elif arm == "empty": patch = ""
    else:
        repo = REPOS / inst["repo"].split("/")[1]
        with tempfile.TemporaryDirectory(prefix="host-swe-") as tmp:
            wt = os.path.join(tmp, "wt")
            subprocess.run(["git", "-C", repo, "worktree", "add", "--detach", wt, inst["base_commit"]],
                           check=True, capture_output=True)
            try:
                row["cc_version"] = subprocess.run(["claude", "--version"], capture_output=True, text=True).stdout.strip()
                if agent(inst, arm, run_id, wt, row) == "limited": return None
                subprocess.run(["git", "add", "-A"], cwd=wt, check=True, capture_output=True)
                patch = subprocess.run(["git", "diff", "--cached", "--binary", inst["base_commit"]], cwd=wt,
                                       check=True, capture_output=True, text=True).stdout
            finally:
                subprocess.run(["git", "-C", repo, "worktree", "remove", "--force", wt], capture_output=True)
    row.update(completed_at=datetime.now(timezone.utc).isoformat(), seconds=round(time.time() - t0, 1))
    pf = OUT / "patches" / arm / f"{iid}-e{epoch}.diff"; pf.parent.mkdir(parents=True, exist_ok=True); pf.write_text(patch)
    row.update(patch_lines=patch.count("\n"), score=grade(inst, arm, epoch, patch))
    return row


def regrade(arm: str, n: int):
    """Rows with no score had a grading error (e.g. a Docker timeout), not a result: grade their saved patch."""
    out = OUT / f"{arm}.jsonl"
    rows, by = [json.loads(l) for l in open(out)], {i["instance_id"]: i for i in instances(n)}
    for r in rows:
        if r["score"] is None and r["error"] != "infra_timeout" and r["id"] in by:
            patch = (OUT / "patches" / arm / f"{r['id']}-e{r['epoch']}.diff").read_text()
            r["score"] = grade(by[r["id"]], arm, r["epoch"], patch, retry=True)
            print(f"{arm} {r['id']} e{r['epoch']}: regraded score={r['score']}", flush=True)
    out.write_text("".join(json.dumps(r) + "\n" for r in rows))


def mark_infra(arm: str, start: str, end: str):
    """An outage of the fleet (an engine restart, say) measures the fleet, not the arm: mark overlapping runs."""
    out, t = OUT / f"{arm}.jsonl", lambda x: datetime.fromisoformat(x).timestamp()
    rows, s0, s1 = [json.loads(l) for l in open(out)], t(start), t(end)
    for r in rows:
        if r.get("completed_at") and t(r["started_at"]) <= s1 and t(r["completed_at"]) >= s0 and r["error"] != "infra_timeout":
            r["error"], r["infra_note"] = "infra_timeout", f"overlapped the outage {start} to {end}"
            print(f"{arm} {r['id']} e{r['epoch']}: infra_timeout", flush=True)
    out.write_text("".join(json.dumps(r) + "\n" for r in rows))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", required=True, choices=[*ARMS, "gold", "empty"])
    ap.add_argument("--n", type=int, default=60)
    ap.add_argument("--epochs", type=int, default=2)
    ap.add_argument("--jobs", type=int, default=3)
    ap.add_argument("--port", type=int, help="the proxy's port (default: auto_mode_swe.PORTS)")
    ap.add_argument("--mark-infra", nargs=2, metavar=("START", "END"),
                    help="ISO UTC times of an infra outage: rows whose run overlaps it become infra_timeout (rerun, never scored)")
    ap.add_argument("--regrade", action="store_true", help="grade again every row with no score (a harness error), from its saved patch")
    a = ap.parse_args()
    PORT[a.arm] = a.port
    if a.regrade: return regrade(a.arm, a.n)
    if a.mark_infra: return mark_infra(a.arm, *a.mark_infra)
    OUT.mkdir(parents=True, exist_ok=True)
    out = OUT / f"{a.arm}.jsonl"
    done = {(r["id"], r["epoch"]) for r in map(json.loads, open(out)) if r["error"] != "infra_timeout"} if out.exists() else set()
    todo = [(i, e) for e in range(a.epochs) for i in instances(a.n) if (i["instance_id"], e) not in done]
    print(f"{a.arm}: {len(todo)} runs to do, {len(done)} done", flush=True)

    def job(ie):
        wait = 600
        while True:
            PAUSE.wait()
            while not mimo_ok(a.arm):
                print(f"{a.arm}: MiMo at {SPEED['tok_s']:.0f} tok/s (< {MIN_TOK_S:.0f}), waiting 5 min", flush=True)
                time.sleep(300)
            if (row := run_one(ie[0], a.arm, ie[1])) is not None: break
            print(f"{a.arm} {ie[0]['instance_id']} e{ie[1]}: limited, all workers wait {wait // 60} min", flush=True)
            PAUSE.clear(); time.sleep(wait); PAUSE.set(); wait = min(2 * wait, 7200)
        with LOCK, open(out, "a") as f: f.write(json.dumps(row) + "\n")
        print(f"{a.arm} {row['id']} e{row['epoch']}: score={row['score']} err={row['error']}", flush=True)

    with cf.ThreadPoolExecutor(a.jobs) as ex: list(ex.map(job, todo))


if __name__ == "__main__":
    main()
