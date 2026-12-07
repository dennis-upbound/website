# Auto mode bench

Code behind the post
[Auto Mode on Modelplane](https://modelplane.ai/blog/auto-mode-on-modelplane).
It lives here while the post is in draft.

- The public benchmark reruns from this folder with no other checkout:
  `fit.py` (test split), `cv.py` (nested cross-validation, the ranking),
  `nines.py` (quality targets in nines), `threshold_transfer.py` and
  `cpu_features.py` (prompt features, BGE, Semantic Router, bert-ft), with
  `config.yaml`, `splits.jsonl` (ids and prompt hashes), `data/` (labels, token
  counts and prompts from LLMRouterBench) and `features/` (every router's stored
  outputs). `results/` holds their outputs; `PAIR.md` and
  `PREREGISTRATION.md` record the pair and every change. `make verify` reruns
  them, checks byte-identical outputs and checks the post's numbers.
- `recipes/` holds the ModelDeployments for the decision models: OTel and
  Semantic Router's d3 on vLLM 0.34 with raw logprobs, and karpo-decision on
  its own server.
- `questions.yaml` lists the narrow questions asked of each decision model.
- `charts/` renders the post's charts from a `results.json` (see
  `charts/SCHEMA.md`) and fills the post's chart and table slots:

  ```bash
  uv run charts/fill.py --public results.json \
    --post content/blog/2026-12-07-auto-mode-on-modelplane/index.mdx \
    --assets public/blog/auto-mode-on-modelplane
  ```

  The fonts are Inter and Outfit, both under the SIL Open Font License.
- `examples/` holds the smoke test: ten requests fixed before any run
  (`examples.yaml`), the script that asks a decision model every question about
  each (`uv run examples/examples.py NAME=URL ...`), and its answers.
- `proxy/` is the router as a local Anthropic Messages proxy: `model: auto`
  goes to the cheap or strong model after one System One request, pinned per
  conversation, with the strong model as the fallback. `decide.py` holds the
  input rule and request it shares with the benchmark (needs `tiktoken`). Set
  `FLEET_URL` and `FLEET_TOKEN_FILE`. The post's Claude Code run used it.
  `pinstore.py` shares pins across replicas, `meter.py` holds the fallback
  spend cap, the shadow sample and the regression monitor, `shadow_run.py`
  reruns shadowed tasks on the strong model, and `flips.py` counts decisions
  that change with the batch.
- `recipes/opus.yaml` fronts Claude Opus as a ModelService backed by
  Anthropic's API, so the gateway routes `ml-team/opus` like any other model.
- `proxy/gif/` records the post's subagent demo (asciinema, then agg).
- `examples/smoke.py` sends the smoke-test requests through auto routers and
  prints each routing decision with its time; `examples/record.sh` records the
  post's GIF of it.
