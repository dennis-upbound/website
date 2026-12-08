# Auto mode bench

Code behind the posts
[Building Auto Mode on Modelplane](https://modelplane.ai/blog/auto-mode-on-modelplane) and
[What a Router Can and Can't Learn](https://modelplane.ai/blog/auto-mode-routers).
It lives here while the posts are in draft.

- The public benchmark reruns from this folder with no other checkout:
  `fit.py` (test split), `cv.py` (nested cross-validation, the ranking),
  `nines.py` (quality targets in nines), `cascade.py` (router plus checker),
  `threshold_transfer.py` and
  `cpu_features.py` (prompt features, BGE, Semantic Router, bert-ft), with
  `config.yaml`, `splits.jsonl` (ids and prompt hashes), `data/` (labels, token
  counts and prompts from LLMRouterBench), `features/` (every router's stored
  outputs and the trained Qwen3-0.6B's per-fold logits, plus the karpo probe
  vectors that `make probes` fetches from S3, pinned in `probes.json`)
  and `checker/` (each checker's P(correct) on the cheap model's answers). `results/` holds their outputs; `PAIR.md` and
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
    --post content/blog/2026-12-14-auto-mode-routers/index.mdx \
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

## Add a decision model

`decision_models.yaml` is the one list of decision models. Every bench script reads it, down to the post's
tables and `make verify`. A new entry shows up everywhere with no code edit. This entry fits any
OpenAI-compatible server whose chat endpoint returns logprobs:

```yaml
  - id: my-model
    name: My Model 2B                      # the name the post uses
    label: org/My-Model-2B
    family: decision
    call: {api: openai, urls: [http://localhost:8000/v1], model: org/My-Model-2B}
    sets: [direct_noul]                    # question sets by name; the router row uses the first
    parser: yes_no                         # yes_no, score or classify
    throttle: {workers: 4, rps: 0}
```

Then compute its features on both pairs, rerun the bench and refill the post, and check:

```bash
make features MODEL=my-model ROUTING_DIR=<bench routing/>
make verify
```

The features step is resumable, so rerun it after an interruption. It needs the bench checkout (both pairs'
items and prompts), which `ROUTING_DIR` points at. XGBoost needs the OpenMP runtime, which on macOS is
`brew install libomp`.

## Projection on our own workload

`projection/project.py` (`make projection`) projects what auto mode would save, and how it would change
subagent latency, on our own Claude Code workload. It reads only `projection/data/` and writes
`results/projection.json`; `make verify` reruns it and requires the same bytes. Main stays on Opus and a
share of subagent conversations goes to the cheap model. It keeps three tiers apart:

- **measured, benchmark:** the routing share at the benchmark's operating point.
- **measured, MiMo on RTX PRO 6000:** MiMo as we serve it today, on 2 GPUs shared with users, at our
  GPU cost (with OpenRouter's list price as a second row) and its measured speed.
- **projected, MiMo on B300:** a published Blackwell decode speed, with a cost bounded above by our GLM
  sizing for B300.

Every file in `projection/data/` names its source, date and units:

- `workload.json`: the main and subagent token mix as shares of all tokens, plus subagent requests per
  conversation and output tokens per request. It has no volumes, ids or text.
- `routing.json`: the share of subagents routed to the cheap model, low/mid/high.
- `prices.json`: Opus list prices, MiMo's GPU cost and list price, and the B300 cost bound.
- `speeds.json`: Opus and MiMo as measured at our proxy, and MiMo's published B300-class speed.
- `decision_overhead.jsonl`: measured decision-call times, one row per call.

`projection/build_data.py` rebuilds the measured files from our private logs. To project your own
workload, write `workload.json` in the same shape from your own usage counts and run `make projection`.
