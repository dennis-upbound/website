# e2e: auto mode on SWE-bench Verified

Real Claude Code solves SWE-bench Verified tasks inside Inspect AI's Docker sandboxes. The main
conversation always uses one model; only the subagents' model differs by arm. The task's own
FAIL_TO_PASS and PASS_TO_PASS tests score each run, and token usage logged at the proxy gives each
run's cost.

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
- `cost.py` joins eval logs with the proxy logs on x-run-id. It prints one JSON row per run: tokens by
  role (main, subagent, small-fast), `usd` (each request priced at the model it went to, cache read and
  write at their own rates), `sub_usd`, `sub_token_share` and the subagent conversations routed to Opus.
  It also prints these checks: `ids`, `isolation`, `subagents` (a run with no subagents is flagged) and
  `tokens`. After the rows, it prints one line per arm with its realized Opus share. Prices are
  `model_price_usd_per_m` in `../prices.yaml`.
- `paired.py` gives per-arm pass rate and total cost, and each arm minus `sub-opus` paired by task. It
  uses a bootstrap over tasks and gives a non-inferiority verdict against the margin in `PREREG.md`.
- `estimate.py` estimates an arm's Opus cost for a run size from measured per-run tokens.
- `cutoffs.py` writes `rule-auto-low.json` and `rule-auto-high.json` from the fitted rule and its
  System One answers on traffic train (quantile cutoffs).
- `../proxy/proxy.py` is the auto router. `ROUTER_LOG` gets
  one line per decision, one per move to strong, and one per request with run id, conversation,
  asked and routed model, and usage. `ROUTER_RULE` replaces the 0.5 cut with a fitted rule.
  `DIRECT_MODEL`, `DIRECT_URL`, `DIRECT_AS` and `DIRECT_KEY_FILE` send one model straight to its API
  with its own key.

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
L=$PWD/logs; mkdir -p $L; cd ../proxy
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

## The real run (spends Opus: needs Dennis's approval)

The real run has 4 arms, each with 50 tasks x 3 epochs on the same tasks, main = `ml-team/opus`, and no
hint. Before it starts:

1. Dennis approves the cost estimate (`estimate.py`, below) for all four arms.
2. The scorer check (`gold`, `empty`) passes on `-T n=50`.
3. `PREREG.md` has a committed margin, and the fitted rule's `rule-auto-low.json` and
   `rule-auto-high.json` are committed (`cutoffs.py`).
4. Nothing runs from Tue 21:00 to Wed 01:00 PT (gateway maintenance).

Opus goes only through the routing-bench API key. The proxies send `ml-team/opus` straight to the API
with that key:

```sh
D="STRONG_MODEL=ml-team/opus DIRECT_MODEL=ml-team/opus DIRECT_AS=claude-opus-5-5 DIRECT_KEY_FILE=$HOME/.config/anthropic/routing-bench.key"
L=$PWD/logs; cd ../proxy
env $D PORT=8790 ROUTER_RULE=../e2e/rule-auto-low.json  ROUTER_LOG=$L/real-8790.jsonl nohup python3 proxy.py 2>> $L/real-8790.err &
env $D PORT=8791 ROUTER_RULE=../e2e/rule-auto-high.json ROUTER_LOG=$L/real-8791.jsonl nohup python3 proxy.py 2>> $L/real-8791.err &
cd ../e2e
# opus and mimo first: they do not depend on the rule
for arm in sub-opus sub-mimo sub-auto-low sub-auto-high; do
  .venv/bin/inspect eval auto_mode_swe.py -T arm=$arm -T main=ml-team/opus -T n=50 -T epochs=3 \
    --max-samples 8 --log-dir logs/real-$arm
done
.venv/bin/python cost.py logs/real-*/*.eval --proxy-logs 'logs/real-*.jsonl'
.venv/bin/python paired.py --proxy-logs 'logs/real-*.jsonl' --arm sub-opus 'logs/real-sub-opus/*.eval' \
  --arm sub-mimo 'logs/real-sub-mimo/*.eval' --arm sub-auto-low 'logs/real-sub-auto-low/*.eval' \
  --arm sub-auto-high 'logs/real-sub-auto-high/*.eval'
```

Both proxies need `SYSTEMONE_URL` and `SYSTEMONE_MODEL` for the decision model that the fitted rule
asks.
