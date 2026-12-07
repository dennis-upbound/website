# e2e preregistration

Fixed before any auto-arm run. Change it only with a dated entry under Changes.

- **Arms.** `sub-opus`, `sub-mimo`, `sub-auto-low`, `sub-auto-high`. Main is `ml-team/opus` in every
  arm; only `CLAUDE_CODE_SUBAGENT_MODEL` differs. No subagent hint (`hint=false`).
- **Tasks.** The first 50 ids of `samples.txt` (seed 0, stratified by repo, see `samples.py`), 3 epochs
  per arm. The same tasks in every arm.
- **Auto rule.** One frozen rule fitted on the traffic train split. `cutoffs.py` sets two thresholds on
  that rule's score over traffic train, so that about 30% (`sub-auto-low`) and 50% (`sub-auto-high`) of
  requests go to Opus. `rule-auto-low.json` and `rule-auto-high.json` are committed before the auto runs.
  `cost.py` reports each arm's realized Opus share of subagent conversations.
- **Primary analysis.** `paired.py`: per-arm pass rate and total cost (main + subagents + small-fast,
  cache-priced). Each auto arm minus `sub-opus`, paired by task, with a bootstrap over tasks. An auto arm
  is non-inferior when the one-sided 95% lower bound of its difference is above -margin.
- **Margin.** Not set yet. `paired.py` gives no verdict until a line `margin: <x>`
  (in pass-rate units, e.g. `0.05` for 5 points) is committed here.

## Changes

None.
