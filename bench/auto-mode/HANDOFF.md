# Handoff, auto mode posts (2026-12-08)

- **Split: done** (917944c). Part 1 `content/blog/2026-12-07-auto-mode-on-modelplane`, part 2
  `content/blog/2026-12-14-auto-mode-routers`. `sources.yaml` and `sources-routers.yaml` trace each post;
  `verify.py` runs the bench claims on part 2 and the slot and source checks on both.
- **Resync to prototype 9303c45: committed** with this file. Room check, gateway placement, sequential
  fail-safe with live canary, and the `AUTO:sim` findings (marked simulated). `sources.py` and vale were
  clean, and `make verify` fails only on the pending slots `headline-attempt3` and `e2e-attempt3`.
- **Resync to prototype 5c9cab6: committed** with this file. Part 1: cost function over one certified
  table, the start-cheap break-even, client cost functions inside the operator's floor, candidate scope
  and the whole-session arm, projected KV admission with hysteresis, per-tenant fail-safe; the eval-plugin
  block and ModelService names dropped (header and internal names). Part 2: new "Simulating and proving
  the design" section (sim numbers marked simulated, Lean proofs at a high level). Cover text now says
  "cost function" and "frontier"; its 2.6× and 99% figures are older than the posts and need a check.
  vale (on .md copies; the config skips .mdx), `sources.py`, lint and validate-posts are clean.
- **Cleanup: not started.** Candidates, each to be checked with grep first:
  - public/blog/auto-mode-on-modelplane: `auto-mode.svg`, `pareto.*`, `lost.*`
  - `nines_charts.pareto` and the matching `verify.charts` name
  - `concepts.lost` chart and the chart and public parts of `verify.lost_check` (keep its lost.json checks)
  - `plots.py`'s curves, dots, demo and main, plus fill.py's old-format, champagne and demo branches
  - the `chart-agent` and `table-agent` entries in `verify.FILLED`
  - `proxy/gif/`, `examples/record.sh`, and the README and SCHEMA.md lines that name them
  - Makefile line 69, which copies `lost` to public
