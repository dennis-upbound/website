"""Reruns shadowed conversations' tasks on the strong model and reports both outcomes. SPENDS OPUS.

    python3 shadow_run.py SHADOW_LOG [--tasks tasks.json]                          # dry run: lists what would rerun
    e2e/.venv/bin/python shadow_run.py SHADOW_LOG --proxy http://127.0.0.1:8790 --run [--tasks tasks.json]

Nothing calls it, and without --run it spends nothing. A shadowed conversation is rerunnable when:
- its x-run-id is auto_mode_swe/<sample>/<epoch>/<arm>: the sample reruns as the e2e harness's sub-opus arm
  (Inspect, needs e2e's venv and the proxy setup in e2e/README.md), passed when the task's tests pass; or
- its x-auto-task id is in --tasks, a JSON file the operator writes, {id: {"cwd", "run", "check"}}: `run`
  runs with ANTHROPIC_BASE_URL at --proxy and the strong model for main and subagents, then `check` passes
  on exit 0. Commands come only from that file, never from the log, which callers can write to.
Opus goes only through --proxy, the existing Opus path. Each rerun's outcome is posted to the proxy's
/v1/auto/outcome, so the monitor (meter.py) counts it. The cheap outcome is the latest one posted.
"""
import argparse, glob, json, os, re, subprocess, tempfile, urllib.request
from pathlib import Path

from meter import read

E2E = Path(__file__).resolve().parent.parent / "e2e"
SWE = re.compile(r"^auto_mode_swe/(?P<sample>[^/]+)/")


def e2e_rerun(sample: str, strong: str) -> bool:
    from inspect_ai.log import read_eval_log  # e2e's venv only
    d = tempfile.mkdtemp(prefix="shadow-")
    subprocess.run([str(E2E / ".venv" / "bin" / "inspect"), "eval", "auto_mode_swe.py", "-T", "arm=sub-opus",
                    "-T", f"main={strong}", "-T", "n=100", "--sample-id", sample, "--log-dir", d], cwd=E2E, check=True)
    s = (read_eval_log(glob.glob(f"{d}/*.eval")[0]).samples or [None])[0]
    return bool(s and s.scores and next(iter(s.scores.values())).value == 1)


def task_rerun(task: dict, proxy: str, strong: str, key: str, timeout: int) -> bool:
    env = {**os.environ, "ANTHROPIC_BASE_URL": proxy, "ANTHROPIC_MODEL": strong, "CLAUDE_CODE_SUBAGENT_MODEL": strong,
           "ANTHROPIC_CUSTOM_HEADERS": f"x-run-id: shadow/{key[:12]}"}
    subprocess.run(task["run"], shell=True, cwd=task.get("cwd"), env=env, timeout=timeout)
    return subprocess.run(task["check"], shell=True, cwd=task.get("cwd"), timeout=timeout).returncode == 0


def main(argv=None) -> list[dict]:
    ap = argparse.ArgumentParser()
    ap.add_argument("shadow_log")
    ap.add_argument("--tasks", help="JSON {task id: {cwd, run, check}}")
    ap.add_argument("--proxy", help="the proxy the strong model goes through; outcomes are posted to it")
    ap.add_argument("--run", action="store_true", help="really rerun on the strong model (spends Opus)")
    ap.add_argument("--timeout", type=int, default=1800)
    a = ap.parse_args(argv)
    if a.run and not a.proxy:
        ap.error("--run needs --proxy")
    recs = read(a.shadow_log)
    tasks = json.load(open(a.tasks)) if a.tasks else {}
    got = {(r["key"], r["model"]): r["passed"] for r in recs if r.get("kind") == "outcome"}
    rows = []
    for key, s in {r["key"]: r for r in recs if r.get("kind") == "shadow"}.items():
        if (key, s["strong"]) in got:
            continue
        m = SWE.match(s.get("run_id") or "")
        how = f"e2e sample {m['sample']}" if m else f"task {s['task']}" if s.get("task") in tasks else None
        row = {"key": key, "how": how or "not rerunnable", "cheap": s["model"], "cheap_passed": got.get((key, s["model"])),
               "strong": s["strong"], "strong_passed": None}
        if a.run and how:
            row["strong_passed"] = (e2e_rerun(m["sample"], s["strong"]) if m
                                    else task_rerun(tasks[s["task"]], a.proxy, s["strong"], key, a.timeout))
            urllib.request.urlopen(urllib.request.Request(a.proxy.rstrip("/") + "/v1/auto/outcome", json.dumps(
                {"key": key, "model": s["strong"], "passed": row["strong_passed"]}).encode(),
                {"Content-Type": "application/json"}), timeout=30).read()
        rows.append(row)
        print(json.dumps(row), flush=True)
    return rows


if __name__ == "__main__":
    main()
