# e2e: auto mode on SWE-bench Verified

Real Claude Code solves SWE-bench Verified tasks inside Inspect AI's Docker sandboxes. The main
conversation always uses one model; only the subagents' model differs by arm. The task's own
FAIL_TO_PASS and PASS_TO_PASS tests score each run, and token usage logged at the proxy gives each
run's cost. The plan and the non-inferiority margin are in `PREREG.md`.

| Arm | `CLAUDE_CODE_SUBAGENT_MODEL` | Proxy |
|---|---|---|
| `sub-opus` | `ml-team/opus` | 8790 |
| `sub-mimo` | `ml-team/mimo` | 8790 |
| `sub-auto-low` | `auto`: fitted rule, cutoff for about 30% to Opus | 8790, `ROUTER_RULE=rule-auto-low.json` |
| `sub-auto-high` | `auto`: fitted rule, cutoff for about 50% to Opus | 8791, `ROUTER_RULE=rule-auto-high.json` |
| `sub-auto-otel`, `sub-auto-karpo` | `auto`: untrained 0.5 cut, plumbing only | 8790, 8791 |
| `gold`, `empty` | none: the reference patch, or no change, with no model calls | none |

Named models skip the router, so `sub-opus` and `sub-mimo` can use either proxy.

## Files

- `auto_mode_swe.py` is the Inspect task. Parameters: `arm`, `main`, `n` (the first n ids of
  `samples.txt`, default 20), `epochs` (default 1), `hint` (default false). It runs Claude Code 2.1.337
  in the sample's container as `claude -p --permission-mode acceptEdits --tools Task,Bash,Edit,Read,Write
  --allowedTools Bash`. It does not use `--bare`, because under `--bare` Claude Code offers only Bash, Edit
  and Read, so it cannot start subagents. Each request carries
  `x-run-id: auto_mode_swe/<sample>/<epoch>/<arm>`. The container is on an internal Docker network
  whose only peer is `proxy`, a socat relay to the arm's proxy on the host. Before Claude Code starts,
  the solver checks that the sandbox reaches the proxy and cannot reach 1.1.1.1. It also checks the
  Claude Code version. `hint=true` adds a line that tells the agent to start a subagent first. Use it for
  plumbing only, because it forces subagent use. Per sample, the log keeps Claude Code's stream-json
  stdout (`cc_stdout`), the exit code (124 is the 30-minute timeout), the tools it had, the number of
  subagents it started, and their models.
- `samples.py` writes `samples.txt`: 100 ids from pytest, pylint, flask, sympy, sphinx, astropy,
  django and seaborn. It shuffles each repo's ids with seed 0 and deals them round robin, so every prefix
  covers the repos. Its docstring gives the reasons for the repo choice.
- `host_swe.py` is the host harness the reported result runs on (PREREG, Changes): Claude Code on this
  Mac in a git worktree per task, on its owner's login, graded by `grade.py` (the official swebench
  harness in Docker). Rows go to `logs/host/<arm>.jsonl`.
- `cost.py` joins eval logs (or host rows) with the proxy logs on x-run-id. It prints one JSON row per run: tokens by
  role (main, subagent, small-fast), `usd` (each request priced at the model it went to, cache read and
  write at their own rates), `sub_usd`, `sub_token_share` and the subagent conversations routed to Opus.
  It also prints these checks: `ids`, `isolation`, `subagents` (a run with no subagents is flagged) and
  `tokens`. After the rows, it prints one line per arm with its realized Opus share. Prices are
  `model_price_usd_per_m` in `../routing/config.yaml`.
- `paired.py` gives per-arm pass rate and total cost. Its primary measure is each arm's regression rate
  against `sub-opus`: of the (task, opus epoch, arm epoch) pairs where opus passes, the share the arm
  fails. Beside it, it prints the noise floor between `sub-opus` epochs. It tests one nine (under 10%)
  on a bootstrap over tasks and on an exact Clopper-Pearson bound (`bounds.py`). The net pass difference
  is secondary. `test_paired.py` checks the arithmetic on a hand-worked case.
- `estimate.py` estimates an arm's Opus cost for a run size from measured per-run tokens.
- `cutoffs.py` writes `rule-auto-low.json` and `rule-auto-high.json` from the fitted rule. Each
  threshold is the lower of the Opus-share cutoff on traffic train and the cheapest cutoff whose
  Clopper-Pearson 95% bound on the regression rate on traffic validation is under 10%.
- `../automode/proxy.py` is the auto router (tests: `../automode/test_proxy.py`). `ROUTER_LOG` gets
  one line per decision, one per move to strong, and one per request with run id, conversation,
  asked and routed model, and usage. `ROUTER_RULE` replaces the 0.5 cut with a fitted rule.
  `DIRECT_MODEL`, `DIRECT_URL`, `DIRECT_AS` and `DIRECT_KEY_FILE` send one model straight to its API
  with its own key. `OPUS_VIA=caller` passes the caller's own Authorization header instead (never
  logged). Each request record says which path it took (`via`: fleet, key or caller).
- `run_arms.sh` runs arms side by side at the PREREG size (`-T n=60 -T epochs=2`) under
  `E2E_BUDGET_USD`. The solver starts no run once the Opus spend logged in `logs/real-*.jsonl` reaches
  that budget.

## Setup (once)

```sh
uv venv .venv && uv pip install --python .venv/bin/python inspect_ai inspect_evals 'swebench>=3.0.15,<4' pyyaml
# Claude Code for linux-x64, built in a throwaway container; mounted read-only into every sandbox.
docker run --rm --platform linux/amd64 -v $PWD/.cache:/out node:22-bookworm bash -c \
  'npm install -g --prefix /out/cc @anthropic-ai/claude-code@2.1.337 && cp /usr/local/bin/node /out/cc/bin/'
```

Each sandbox uses one internal Docker network, and all of them share the `auto-mode-swe-egress`
network. Docker Desktop has few address pools. Count the other local networks too. About 25 concurrent
samples is about the limit: on this machine the pools ran out at about 30 networks (`all predefined address pools have been fully subnetted`).

## Plumbing (MiMo only, no Opus)

The proxies run with `STRONG_MODEL=ml-team/mimo`, so a "frontier" decision also lands on MiMo. Never
stop the proxies on 8787 and 8788.

```sh
# FLEET_URL: the fleet gateway's Anthropic endpoint (required; not in the repo)
export FLEET_URL=${FLEET_URL:?set FLEET_URL} SHADOW_RATE=0
L=$PWD/logs; mkdir -p $L; cd ../automode
PORT=8790 SYSTEMONE_URL=http://127.0.0.1:18000/v1/systemone SYSTEMONE_MODEL=ml-team/otel-decision-26b-a4b \
  STRONG_MODEL=ml-team/mimo ROUTER_LOG=$L/proxy-8790.jsonl nohup python3 proxy.py 2>> $L/proxy-8790.err &
PORT=8791 SYSTEMONE_URL=http://127.0.0.1:18001/v1/systemone SYSTEMONE_MODEL=karpo \
  STRONG_MODEL=ml-team/mimo ROUTER_LOG=$L/proxy-8791.jsonl nohup python3 proxy.py 2>> $L/proxy-8791.err &
cd ../e2e
.venv/bin/inspect eval auto_mode_swe.py -T arm=gold  -T n=20 --log-dir logs/gold    # scorer: all pass
.venv/bin/inspect eval auto_mode_swe.py -T arm=empty -T n=20 --log-dir logs/empty   # scorer: all fail
.venv/bin/inspect eval auto_mode_swe.py -T arm=sub-auto-otel -T hint=true --sample-id pylint-dev__pylint-7080 --log-dir logs/inspect
.venv/bin/python cost.py logs/inspect/*.eval
```

## The real run (spends Opus on Dennis's subscription)

`PREREG.md` fixes the size (60 tasks x 2 epochs per arm), the analysis, and the harness: since
2026-12-07 every arm runs on the host harness (`host_swe.py`), with Claude Code on this Mac signed in with
Dennis's Keychain login. The Inspect runs on the routing-bench key are the plumbing check. Before the
auto arms start, `rule-auto-low.json` and `rule-auto-high.json` are committed (`cutoffs.py`).

```sh
export FLEET_URL=${FLEET_URL:?set FLEET_URL} SHADOW_RATE=0 SYSTEMONE_URL=${SYSTEMONE_URL:?set SYSTEMONE_URL}
D="STRONG_MODEL=ml-team/opus DIRECT_MODEL=ml-team/opus DIRECT_AS=claude-opus-5-5 OPUS_VIA=caller"
L=$PWD/logs; cd ../automode
env $D PORT=8790 ROUTER_RULE=../e2e/rule-auto-low.json  ROUTER_LOG=$L/host-8790.jsonl nohup python3 proxy.py 2>> $L/host-8790.err &
env $D PORT=8791 ROUTER_RULE=../e2e/rule-auto-high.json ROUTER_LOG=$L/host-8791.jsonl nohup python3 proxy.py 2>> $L/host-8791.err &
cd ../e2e
for arm in gold empty; do .venv/bin/python host_swe.py --arm $arm; done   # scorer check, no model calls
for arm in sub-opus sub-mimo sub-auto-low sub-auto-high; do
  caffeinate -i .venv/bin/python host_swe.py --arm $arm --n 60 --epochs 2 --jobs 3 >> logs/host-$arm.out 2>&1 &
done
.venv/bin/python cost.py logs/host/sub-*.jsonl --proxy-logs 'logs/host-*.jsonl'
.venv/bin/python paired.py --proxy-logs 'logs/host-*.jsonl' --arm sub-opus logs/host/sub-opus.jsonl \
  --arm sub-mimo logs/host/sub-mimo.jsonl --arm sub-auto-low logs/host/sub-auto-low.jsonl \
  --arm sub-auto-high logs/host/sub-auto-high.jsonl
```

The proxy retries a 429 or 529 from Opus on the same route and never falls back to a key; `host_swe.py`
pauses every worker when a run hits a usage limit, and reruns it. The Inspect harness can also sign in
with the login (`E2E_OPUS_VIA=caller` with a `claude setup-token` token in
`~/.config/auto-mode-swe/cc-oauth.token`, mounted read-only), but the host harness replaced it.

### Later: Opus on the subscription through the fleet gateway

Once modelplane #724 (`spec.auth.apiKey.header`, #596) is live on the cluster, Opus can go through the
gateway as `ml-team/opus-sub`, a ModelEndpoint with no credential that passes the caller's login on.
The gateway then reads its own key only from the header it names and forwards `Authorization`,
`anthropic-version` and `anthropic-beta` unchanged. Not run yet:

```sh
D="STRONG_MODEL=ml-team/opus DIRECT_MODEL=ml-team/opus DIRECT_AS=ml-team/opus-sub OPUS_VIA=gateway GATEWAY_KEY_HEADER=x-modelplane-key"
```

The proxy puts the fleet key in `GATEWAY_KEY_HEADER` on every fleet request and the login in
`Authorization`. A Claude Code that talks to the gateway with no proxy sets the same header with
`ANTHROPIC_CUSTOM_HEADERS="x-modelplane-key: <key>"`; through the proxy, the key stays in the proxy.

Both proxies need `SYSTEMONE_URL` and `SYSTEMONE_MODEL` for the decision model that the fitted rule
asks. `SHADOW_RATE` stays 0 in every arm, so no request is sent twice.
