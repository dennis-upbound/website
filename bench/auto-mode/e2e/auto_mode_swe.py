"""Auto mode end to end: real Claude Code solves SWE-bench Verified tasks in Inspect sandboxes.

The main conversation is always `main`; only subagents differ by arm. Claude Code runs in the sample's
container on a network with no way out but a relay to the arm's proxy on the host (automode/proxy.py),
which logs every request with its x-run-id and usage for cost.py. inspect_evals' scorer runs the task's
FAIL_TO_PASS / PASS_TO_PASS tests. Arms `gold` and `empty` apply the reference patch or nothing, with no
model calls, to check the scorer on these samples.

    inspect eval auto_mode_swe.py -T arm=sub-mimo -T main=ml-team/mimo --limit 1
"""
import json, os, subprocess, sys
from pathlib import Path
from textwrap import dedent

from inspect_ai import task, task_with
from inspect_ai.solver import Generate, TaskState, solver
from inspect_ai.util import SandboxEnvironmentSpec, sandbox
from inspect_evals.swe_bench import swe_bench
from inspect_evals.swe_bench.solvers import swe_bench_oracle_solver

HERE = Path(__file__).parent
CC_VERSION = "2.1.337"
CC_DIR = HERE / ".cache" / "cc"  # npm install -g --prefix of @anthropic-ai/claude-code@CC_VERSION, linux-x64; see README
# sub-auto-low and sub-auto-high: the frozen fitted rule at two cutoffs (proxies on 8790 and 8791 with
# ROUTER_RULE=rule-auto-low.json / rule-auto-high.json). sub-auto-otel and sub-auto-karpo: the untrained
# 0.5 cut on OTel or karpo, for plumbing only.
ARMS = {"sub-opus": "ml-team/opus", "sub-mimo": "ml-team/mimo", "sub-auto-low": "auto", "sub-auto-high": "auto",
        "sub-auto-otel": "auto", "sub-auto-karpo": "auto"}
PORTS = {"sub-auto-high": 8791, "sub-auto-karpo": 8791}  # every other arm uses 8790 (named models skip the router)
TIMEOUT = 30 * 60
# Not --bare: under --bare Claude Code offers only Bash, Edit and Read, so no subagents. The sandbox has no
# settings or CLAUDE.md to skip anyway, and its network reaches only the proxy.
TOOLS = "Task,Bash,Edit,Read,Write"
# Hard Opus budget (E2E_BUDGET_USD) over the proxy logs that bill the routing-bench key (E2E_BUDGET_LOGS).
BUDGET_USD = float(os.environ.get("E2E_BUDGET_USD", "0"))
BUDGET_LOGS = os.environ.get("E2E_BUDGET_LOGS", str(HERE / "logs" / "real-*.jsonl"))
# E2E_OPUS_VIA=caller: Claude Code signs in with the OAuth token in E2E_OAUTH_TOKEN_FILE (from `claude
# setup-token`, run by its owner), mounted read-only. Never put it in exec env: Inspect logs that. The proxy
# must run with OPUS_VIA=caller; cost.py's via check fails any run whose Opus went another way.
OPUS_VIA = os.environ.get("E2E_OPUS_VIA", "key")
TOKEN_FILE = Path(os.environ.get("E2E_OAUTH_TOKEN_FILE", "~/.config/auto-mode-swe/cc-oauth.token")).expanduser()
assert OPUS_VIA in ("key", "caller"), "E2E_OPUS_VIA is key or caller"
if OPUS_VIA == "caller" and not TOKEN_FILE.is_file(): sys.exit(f"E2E_OPUS_VIA=caller needs {TOKEN_FILE}")
# Plumbing only (-T hint=true): it forces subagent use, so the real run leaves it off.
# subagent_type general-purpose: the built-in Explore agent ignores CLAUDE_CODE_SUBAGENT_MODEL (PREREG, Changes)
HINT = ("Before anything else, use the Task tool with subagent_type general-purpose to spawn a subagent that finds "
        "the code relevant to this issue. Run the tests before you finish.")
PATH = "/opt/cc/bin:/opt/miniconda3/envs/testbed/bin:/opt/miniconda3/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"


EGRESS = "auto-mode-swe-egress"  # one shared network out to the host: Docker has few address pools to spare


def sandbox_config(port: int):
    if subprocess.run(["docker", "network", "inspect", EGRESS], capture_output=True).returncode:
        subprocess.run(["docker", "network", "create", EGRESS], check=True, capture_output=True)

    def config(sandbox_type: str, sample) -> SandboxEnvironmentSpec:
        # The sample's container sits on an internal network; its only peer is `proxy`, a relay to the host.
        f = HERE / ".cache" / "compose" / f"{sample.id}-{port}-{OPUS_VIA}.yaml"
        token = f', "{TOKEN_FILE}:/run/cc-oauth:ro"' if OPUS_VIA == "caller" else ""
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(dedent(f"""\
            services:
              default:
                image: {sample.metadata["image_name"]}
                platform: linux/amd64
                command: sleep infinity
                working_dir: /testbed
                volumes: ["{CC_DIR}:/opt/cc:ro"{token}]
                networks: [sandbox]
              proxy:
                image: alpine/socat
                command: tcp-listen:8790,fork,reuseaddr tcp-connect:host.docker.internal:{port}
                networks: [sandbox, egress]
            networks:
              sandbox: {{internal: true}}
              egress: {{external: true, name: {EGRESS}}}
            """))
        return SandboxEnvironmentSpec(type="docker", config=str(f))
    return config

NET_CHECK = """
import socket, urllib.request, urllib.error
try: urllib.request.urlopen("http://proxy:8790/", timeout=10); print("proxy=ok")
except urllib.error.HTTPError: print("proxy=ok")
except Exception as e: print("proxy=down")
try: socket.create_connection(("1.1.1.1", 443), timeout=5); print("internet=open")
except Exception: print("internet=blocked")
"""


@solver
def claude_code(arm: str, main: str, hint: bool):
    async def solve(state: TaskState, generate: Generate) -> TaskState:
        if BUDGET_USD:  # hard Opus budget: no new run starts once the logged Opus spend reaches it
            sys.path.insert(0, str(HERE))  # inspect loads this file without its directory on the path
            from cost import opus_spent
            if (spent := opus_spent(BUDGET_LOGS)) >= BUDGET_USD:
                raise RuntimeError(f"Opus budget reached: ${spent:.2f} of ${BUDGET_USD:.2f}; run not started")
        sb = sandbox()
        run_id = f"auto_mode_swe/{state.sample_id}/{state.epoch}/{arm}"
        version = (await sb.exec(["/opt/cc/bin/claude", "--version"])).stdout.strip()
        if not version.startswith(CC_VERSION):
            raise RuntimeError(f"Claude Code {version!r} in the sandbox, want {CC_VERSION}")
        env = {"PATH": PATH, "HOME": "/root",
               "ANTHROPIC_BASE_URL": "http://proxy:8790",
               "ANTHROPIC_MODEL": main, "ANTHROPIC_SMALL_FAST_MODEL": "ml-team/mimo",
               "CLAUDE_CODE_SUBAGENT_MODEL": ARMS[arm], "DISABLE_TELEMETRY": "1", "DISABLE_AUTOUPDATER": "1",
               "ANTHROPIC_CUSTOM_HEADERS": f"x-run-id: {run_id}",
               # -p stops background subagents 10 minutes after the last turn; wait for them (TIMEOUT still bounds the run)
               "CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS": "0"}
        # The proxy swaps in the fleet token or the key; under caller, Opus requests carry Claude Code's login.
        auth = 'CLAUDE_CODE_OAUTH_TOKEN="$(cat /run/cc-oauth)" ' if OPUS_VIA == "caller" else "ANTHROPIC_AUTH_TOKEN=local "
        # The sandbox must reach the proxy and nothing else (a 501 to GET means the proxy answered).
        net = await sb.exec(["python", "-c", NET_CHECK], timeout=60)
        if net.stdout.split() != ["proxy=ok", "internet=blocked"]:
            raise RuntimeError(f"sandbox network not isolated: {net.stdout} {net.stderr[-500:]}")
        await sb.write_file("/tmp/prompt.txt", f"{state.input_text}\n\n{HINT}\n" if hint else state.input_text)
        r = await sb.exec(["bash", "-c", f"{auth}timeout {TIMEOUT} claude -p --permission-mode acceptEdits "
                           f"--tools {TOOLS} --allowedTools Bash --output-format stream-json --verbose "
                           "< /tmp/prompt.txt > /tmp/cc.jsonl 2> /tmp/cc.err"],
                          cwd="/testbed", env=env, timeout=TIMEOUT + 120)
        stream = await sb.read_file("/tmp/cc.jsonl")
        events = [json.loads(line) for line in stream.splitlines() if line.startswith("{")]
        result = next((e for e in reversed(events) if e.get("type") == "result"), {})
        init = next((e for e in events if e.get("subtype") == "init"), {})
        spawned = [b for e in events if e.get("type") == "assistant" and not e.get("parent_tool_use_id")
                   for b in e["message"].get("content", []) if b.get("type") == "tool_use" and b.get("name") in ("Task", "Agent")]
        sub_models = sorted({e["message"].get("model") for e in events
                             if e.get("type") == "assistant" and e.get("parent_tool_use_id")})
        state.output.completion = result.get("result") or ""
        state.store.set("cc_stdout", stream)
        state.metadata.update(run_id=run_id, arm=arm, main=main, cc_version=version, cc_exit=r.returncode,
                              cc_stderr=(await sb.read_file("/tmp/cc.err"))[-2000:], subagents_spawned=len(spawned), subagent_models=sub_models, hint=hint, opus_via=OPUS_VIA,
                              cc_turns=result.get("num_turns"),
                              cc_tools=init.get("tools"), cc_model=init.get("model"))
        return state
    return solve


@solver
def no_change():
    async def solve(state: TaskState, generate: Generate) -> TaskState:
        return state
    return solve


@task
def auto_mode_swe(arm: str = "sub-mimo", main: str = "ml-team/mimo", n: int = 20, epochs: int = 1,
                  hint: bool = False, samples: str = "samples.txt"):
    """The first n ids of samples.txt, each run `epochs` times."""
    ids = set((HERE / samples).read_text().split()[:n])
    base = swe_bench(sandbox_config=sandbox_config(PORTS.get(arm, 8790)),
                     input_prompt="Please solve the following coding issue:\n\n{issue_text}")
    agent = {"gold": swe_bench_oracle_solver(), "empty": no_change()}.get(arm) or claude_code(arm, main, hint)
    return task_with(base, dataset=base.dataset.filter(lambda s: s.id in ids), solver=agent, model="none",
                     message_limit=None, epochs=epochs, name="auto_mode_swe",
                     metadata={"arm": arm, "main": main, "hint": hint})
