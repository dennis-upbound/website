# e2e preregistration

Fixed before any auto-arm run. Change it only with a dated entry under Changes.

- **Arms.** `sub-opus`, `sub-mimo`, `sub-auto-low`, `sub-auto-high`. Main is `ml-team/opus` in every
  arm; only `CLAUDE_CODE_SUBAGENT_MODEL` differs. The subagent hint is on in every arm (Changes).
- **Tasks.** The first 60 ids of `samples.txt` (seed 0, stratified by repo, see `samples.py`), 2 epochs
  per arm (`-T n=60 -T epochs=2`). The same tasks and epochs in every arm.
- **Budget.** A hard stop of $140 of Opus on the routing-bench key, enforced by the solver
  (`E2E_BUDGET_USD`): no run starts once the Opus spend logged at the proxy reaches it. The opus and mimo
  arms run first, stopping at $70, so the auto arms keep their share.
- **Size and estimate** (`estimate.py results/plumbing-2026-12-07/rows.jsonl --tasks 60 --epochs 2`, from
  MiMo-main plumbing tokens): all four arms $100 if every input token is a cache read, $462 if none is.
  Two Opus calibration runs (`results/calib-2026-12-07/rows.jsonl`) read 92% of input from cache and
  cost $0.13 and $0.31, so the lower figure is the likely one. 60 x 2 is the largest size with at least 2
  epochs whose likely cost leaves about $40 under the stop.
- **Auto rule.** One frozen rule fitted on the traffic train split. `cutoffs.py` sets each arm's
  threshold to the lower of two cutoffs. One sends the target share of traffic-train requests to Opus:
  about 30% for `sub-auto-low` and 50% for `sub-auto-high`. The other is risk-controlled: on traffic
  validation, the cheapest cutoff whose exact binomial (Clopper-Pearson) 95% upper bound on the
  regression rate is under 10%.
  `rule-auto-low.json` and `rule-auto-high.json` record both cutoffs and both targets, and are committed
  before the auto runs. `cost.py` reports each arm's realized Opus share of subagent conversations.
- **Primary analysis** (docs/experiments.md, "Quality targets"). `paired.py` computes the regression
  rate of each auto arm against `sub-opus`. It counts every (task, opus epoch, auto epoch) pair where the
  opus epoch passes and takes the share where the auto epoch fails. The bar is one nine, under 10%, on the
  upper 90% bound from a bootstrap over tasks and on an exact Clopper-Pearson 95% bound with tasks as
  trials. The noise floor is the same rate between different
  `sub-opus` epochs and is reported beside every regression rate.
- **Secondary.** Per-arm pass rate and total cost (main + subagents + small-fast, cache-priced). Net
  pass difference against `sub-opus`, paired by task, with a bootstrap over tasks. It is non-inferior
  when the one-sided 95% lower bound is above -margin.
- **Margin** (set 2026-12-07, Changes). An auto arm is non-inferior if it keeps at least 90% of the
  tasks the `sub-opus` arm passes, the benchmark's target: its regression rate on opus-passed
  task-epochs, with an exact Clopper-Pearson 95% upper bound, is under 10%. The secondary net pass
  difference uses the same 10 points.

margin: 0.10

## Changes

- **2026-12-07: Opus billing for the auto arms.** Dennis approved running the auto arms' Opus requests
  on the Claude Code subscription login on this machine, not the routing-bench key. The model
  (`claude-opus-5-5`), the requests and the analysis do not change; only the billing does.
  `sub-opus` and `sub-mimo` stay on the key, as they started. The auto arms run with
  `E2E_OPUS_VIA=caller` and a proxy with `OPUS_VIA=caller`. The proxy retries a 429 or 529 on
  the same route and never falls back to the key. Every request record and result row
  records `via` (fleet, key or caller), and `cost.py`'s `via` check fails any run whose Opus went
  another way. The $140 budget now counts only key spend (`via` other than caller).
- **2026-12-07: host harness for every arm (replaces the entry above for the reported result).** Dennis
  moved the agent out of the Inspect Docker sandbox onto this Mac, so Claude Code signs in with his
  Keychain login and sends the subscription `Authorization` itself. `host_swe.py` runs each task in a git
  worktree at its base commit, with the same prompt, tools, 30-minute timeout and main (`ml-team/opus`)
  in every arm, through a proxy with `OPUS_VIA=caller`, so Opus is billed to the subscription in all four
  arms. It takes `git diff` as the patch, and `grade.py` grades it with the official swebench harness in
  Docker (prebuilt x86_64 images, no model calls). All four arms, the gold/empty scorer check included,
  run on this harness with the same 60 tasks x 2 epochs. The Inspect `sub-opus` and `sub-mimo` runs on
  the key are the plumbing check, not the reported result. The agent cannot run the tasks' tests on the
  host (their environments live in the Docker images); that holds for every arm alike. Every row records
  `via`; a run stopped by a rate or usage limit is not recorded and runs again after a wait.
- **2026-12-07: the subagent hint is on in every arm.** In the first 5 host `sub-opus` runs without it,
  Opus spawned no subagent (0% of runs, 0% of tokens), so the arms would not differ and the test would
  measure nothing. Every arm's prompt now ends with the same hint (`auto_mode_swe.HINT`): "Before
  anything else, use the Task tool to spawn a subagent that finds the code relevant to this issue. Run
  the tests before you finish." The no-hint rows are kept apart (`logs/host/nohint/`) and not reported.
  This is fixed before any auto arm runs.
- **2026-12-07: the margin is set (Dennis).** Non-inferior means keeping at least 90% of the tasks
  `sub-opus` passes, the same target as the benchmark: the regression rate on opus-passed task-epochs,
  with a 95% Clopper-Pearson upper bound (`paired.py` gives it with tasks as trials, which does not treat
  a task's epochs as independent). At 60 tasks x 2 epochs that bound will likely be wide, so the result
  is directional unless the bound falls under 10%. Set before any auto arm runs.
- **2026-12-07: the auto arms use a rule fitted on the public benchmark, not our traffic (Dennis).**
  The traffic rule is not frozen yet, and waiting for it would hold the auto arms for days; the arms
  start now for speed. `fit_bench_rule.py` fits one logistic head on karpo-decision 4B's nine noul
  answers on the benchmark's train split (label: the cheap model fails; L2 by validation log loss).
  Thresholds are train-set quantiles that send about 30% (`sub-auto-low`, 0.905041) and 50%
  (`sub-auto-high`, 0.836035) of items to Opus; our subagents' realized Opus share will differ and
  `cost.py` reports it. Frozen by hash before any auto run:
  `rule-auto-low.json` sha256 `ffa1ebc78833a21129c2a8c6ba5364fc4724ce79763a7f908c3bc5df3d7f4394`,
  `rule-auto-high.json` sha256 `3634fc5e3f3863f42fe5feddd81abd55d963674c9527ab7b2c34b45f3238285f`.
  This replaces the auto-rule bullet above (traffic-train fit, `cutoffs.py`); the traffic rule and its
  test stay for later. Both arms run on the host harness with the hint and Opus on the caller's login.

- **2026-12-08: the first full host attempt is void; all four arms rerun with a sharper hint.** In it the
  subagents ran on Opus in every arm: Opus answered the hint with the built-in Explore agent, which on
  Claude Code 2.1.339 ignores `CLAUDE_CODE_SUBAGENT_MODEL` (1 of 120 `sub-mimo` runs reached MiMo, and the
  auto proxies logged no decision). `cost.py` had also counted a second key of the main conversation as
  a subagent, so the earlier "6 of 6 runs spawned a subagent" check was wrong. A one-task check with the
  hint naming `subagent_type general-purpose` sent the subagent to MiMo. The hint is now, in every arm:
  "Before anything else, use the Task tool with subagent_type general-purpose to spawn a subagent that
  finds the code relevant to this issue. Run the tests before you finish." `cost.py` now takes the
  conversation with the most tools as main and those with fewer as subagents. Attempt 1's rows are kept
  in `logs/host/attempt1/` and not reported. Rules, tasks, epochs and analysis are unchanged.
