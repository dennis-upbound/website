# Preregistration and its deviations

This file joins the bench's preregistration (`PREREG.md`) and its pair record (`PAIR.md`) from the
private bench repo, with every dated deviation. The bench code, `fit.py`, `cv.py` and the pair scan
`pair_candidates.py`, writes the files in `results/`. `make verify` checks them against the post.

## Analysis plan (frozen before any test result)

Splits and analysis are fixed here before the test split is opened. The commit that contains
`splits.jsonl`, `PAIR.md` and this file is the freeze point. Preregistered against
the bench v2 design (changes 1, 5 and 6).

### Directional label

The test split is 469 items, under the preregistered 2,000 (v1 min_test). Per bench-v2 change 1,
**every public result computed on this split is labeled "directional"** in the post, the table and
any figure — it is evidence about the direction of an effect, not a confirmatory test.

### Primary number

**CPT** — the cost to recover a stated share of the quality gap between always-cheap and
always-strong — **at the operating threshold chosen on validation**, scored on test.

- **Primary: CPT on test at the validation-chosen threshold.** The threshold is selected on
  validation only; test is opened once.
- **Secondary: CPT(80%) read off the test curve** (v1 headline form, now demoted per bench-v2
  change 5).

### Exploratory (pre-labeled; never presented as the primary result)

From bench-v2 change 5, all of the following are exploratory:

- the three direct-question forms (`direct_choice` as choice, as yes/no, as score);
- the other regimes (`pair_choice`, `difficulty_score`, `task_category`);
- Luna (`openai-luna`): direct choice only, unfitted, on a seeded test sample that grows 8 items per dataset per day (the org allows 50 requests a day), with every router scored on the same sample beside it;
- the better-of-two tuned SR choice — **and** Semantic Router's `sr` classifier and `d3` arms are
  reported separately, not fused;
- the score-graded question set `questions-score.yaml` (the nine noul questions as ordered scores
  instead of yes/no; defined in `routing/questions-score.yaml`, scored like any other regime).

Also secondary/exploratory per v1: CPT(50%), area under the curve, leave-one-dataset-out.

### Pass margin rule

- All pass/fail bounds are **90% paired-bootstrap intervals** (not 95%), per bench-v2 change 1: the
  margin is widened to the bootstrap's 90% interval width because the directional test split is
  small.
- The **pass margin** — the non-inferiority gap against tuned Semantic Router in test 1 of the
  design doc (upper bound of the paired interval on decision-model cost − SR cost must be below
  this share of the always-strong/always-cheap cost gap) — is set to **the bootstrap's 90%
  interval width** on that difference. It is computed once from the train-split bootstrap, recorded
  here with that number before the test split is opened, and then held fixed for all test-stage
  comparisons. One margin, stated up front, applied to every router's comparison; nothing retuned
  after seeing test.
- Bootstrap draws resample within each dataset (`config.yaml: leakage.bootstrap`), 2,000 draws,
  both models' quality recomputed per draw.

### Weighting (bench-v2 change 6)

- **Pooled CPT:** all test items weighted equally.
- **Equal-weight-per-dataset CPT:** each dataset contributes 1/num_datasets regardless of size.
  Both are reported side by side for every router; neither is chosen after the fact.
- Leave-one-dataset-out remains reported (secondary).

### Commit

The freeze point is the commit that adds this file, `splits.jsonl` and `PAIR.md` together
(`bench v2: splits, pair, preregistration`); its hash is recorded in our private run log.
### Deviations (dated; the rules above are unchanged)

- **2026-12-07, stand-in pair.** The cheap model changed from `MiMo-7B-RL-0530` to
  `Qwen2.5-Coder-7B-Instruct`. LLMRouterBench capped MiMo-7B-RL-0530 at 2,048 output tokens, and 93%
  of its bench outputs hit the cap, so its labels measured truncation rather than difficulty. The rule
  and the candidate table are in `PAIR.md` and `results/pair-candidates.md`. The item set and
  `splits.jsonl` are unchanged. This change came after the first test results, which are kept in
  `results/old-pair-truncated/`.
- **2026-12-07, pass margin.** The margin (the train-split bootstrap's 90% interval width) was not
  recorded before the test split was opened. `fit.py` computes it from train only
  (`pass_margin_train_bootstrap_90_width` in `results/results.json`), but after test results existed.
- **2026-12-07, primary metric.** CPT at the validation-chosen threshold compares routers at different
  recovered-gap levels on test, because each router's threshold lands differently out of sample. So
  every row also reports the gap recovered at that threshold and CPT(80%), which compares all routers
  at equal quality.
- **2026-12-07, routing score.** The preregistered score, (1 − P̂(cheap passes)) × P̂(strong passes | cheap
  fails), ignores per-item cost. The cost curve is in dollars, and strong cost per request varies about
  6x between items. That cost correlates with cheap failing, so a good failure predictor routes the most
  expensive items first. Every router now has a third head: ridge regression of log(strong cost −
  cheap cost) on the same features, trained on train with L2 chosen on validation. Each router ranks
  by expected gain divided by predicted extra cost. The old cost-blind score stays as an exploratory
  row per router. This fix was found from the test table, so the test split is no longer untouched.
  The headline is now exploratory, with this disclosure. Nothing else was retuned.
- **2026-12-07, whole public bench now exploratory.** The test split has been read three times (old
  pair, new pair, cost-aware score), and the ranking flipped between reads. No public result is
  confirmatory. Routers are now ranked by nested cross-validation over all items (`cv.py`,
  `results/cv.md`): outer 5-fold CV stratified by dataset, with L2 and threshold chosen inside each
  outer-train part. The headline metric is CPT(80%) saving vs always-strong, with paired differences
  against Semantic Router and against random. Those intervals come from a refit bootstrap, and their
  p-values are Holm-corrected over the preregistered rows. Each at-threshold saving sits next to the
  gap it recovers. The test-split numbers (`results/table.md`) are secondary. The sensitivity runs are
  exploratory too: dataset one-hot added to every router, a run without arenahard, and a second pair
  (deepseek-v3.1-terminus vs gpt-5).
- **2026-12-07, quality targets in nines.** CPT(80%) asks what recovering 80% of the gap costs, but
  80% of the gap still loses about 13% of the items strong passes (`results/cv.json`), which no user
  would accept as "as good as strong". The headline is now the regression rate: of the items strong
  passes, the share the router's choice fails. Targets are 10%, 5%, 1% and 0.1% (one to three
  nines). Each router's threshold is the cheapest one whose exact binomial (Clopper-Pearson) 95%
  upper bound on validation regression is under the target, inside each outer fold of the same
  nested CV (`nines.py`, `results/nines.md`). A target needs about 3/target strong-passing items to
  be resolvable at all; rows report "not resolvable", "not reached" (no threshold meets the bound)
  or "unresolved" (the 90% refit-bootstrap interval crosses the target). Arenahard is excluded
  because its labels are fractional, so a regression is undefined there. CPT(80%) stays as a
  secondary column. This change came after every earlier result was read, so it is exploratory too.
- **2026-12-07, scale-up for nines resolution (exploratory).** LLMRouterBench scores its small open
  models and its frontier models on mostly different datasets. The frozen pair (one from each pool)
  shares six, so it has 1,598 items without arenahard and MMLU-Pro, 1,044 of which gpt-5-chat passes.
  That can resolve two nines but never three, which needs about 3,000. The second pair,
  deepseek-v3.1-terminus to gpt-5, both frontier-pool models, shares 9,095 items on nine datasets,
  4,351 of which gpt-5 passes. Its nines rerun on all of them (`scale.py`, `dm_features.py`,
  `results/second-pair-n9095/`). Arenahard stays out (judge-scored, fractional labels); MMLU-Pro
  stays out for every router, because Semantic Router's classifier trained on it. The decision
  models answer the nine questions only at this scale; the direct-question forms stay on the 2,348.
  Every nines run now has a cascade reference row: try cheap, check with a perfect verifier (the
  stored outcome), escalate on failure. Its regression rate is 0 by construction, so it is an upper
  bound on what verification buys.

## Stand-in model pair

- **Cheap:** `Qwen2.5-Coder-7B-Instruct` — stands in for MiMo-V2.6-Flash (since 2026-12-07; was `MiMo-7B-RL-0530`).
- **Strong:** `gpt-5-chat` — stands in for Claude Opus.

### Pair change, 2026-12-07 (rule stated before refitting)

`MiMo-7B-RL-0530` hit its 2,048-token output cap on 93% of the bench items (scored 0 on 2,063 of them),
so its failures mostly meant "truncated", not "too hard". `pair_candidates.py` measures every release
model (`results/pair-candidates.md`; a record is at the cap when it reaches 90% of the model's largest
completion). The cheap model is the one that meets all of these rules, with the highest pass rate on the bench items:

1. at its output cap on under 5% of the bench items;
2. open weights;
3. in the cheapest quartile of the release's 40 models by list price, the band of MiMo-V2.6-Flash
   ($0.14/$0.28 per M). Models without an OpenRouter listing are placed by size: the only listed
   7-9B model (Llama-3.1-8B-Instruct, $0.05/$0.08) is the cheapest listed model, so the open 7-9B
   models fill that quartile, and the large MoE models (qwen3-235b-a22b-2507 at $0.14/$0.80 and up) do not.

The result is `Qwen2.5-Coder-7B-Instruct` (0.4% at cap, 24.3% pass). Qwen3-8B (53.3%) and
DeepSeek-R1-0528-Qwen3-8B (48.7%) are excluded by rule 1 (7.7% and 7.5% at cap). `gpt-5-chat` stays
as the strong model (0.1% at cap). The new pair covers the same 2,348 prompts, so the dedup and the
seeded split are unchanged (`splits.jsonl` is byte-identical). If the band is read by listed price
alone, qwen3-235b-a22b-2507 (0.1% at cap, 67.7% pass) would win the rules. It passes more often than
gpt-5-chat on its 2,184 items (67.7% vs 65.5%), so it leaves no cheap-to-strong gap to route.

### Closeness criterion (fixed before splitting)

Candidate pools are fixed in `run.py` from the bench v1 design. A candidate pair is scored by joint coverage — the number of release items where both models have results with identical prompts, MMLU-Pro excluded — and ties are broken by distance from the real pair, in this order:

1. **Cheap:** same model family as MiMo-V2.6-Flash first (MiMo-7B-RL-0530), then same size class (Qwen3-8B, Llama-3.1-Nemotron-Nano-8B-v1).
2. **Strong:** Claude family first (claude-opus-4.1, claude-sonnet-4), then other frontier labs' frontier tier (gpt-5, gemini-2.5-pro, ...).

### Coverage of the chosen pair

The chosen pair covers 3098 items before dedup and 2348 after.

### Item counts per dataset and split (after dedup)

| dataset | train | validation | test | total |
|---|---|---|---|---|
| aime | 36 | 12 | 12 | 60 |
| arenahard | 450 | 150 | 150 | 750 |
| gpqa | 119 | 40 | 39 | 198 |
| humaneval | 98 | 33 | 33 | 164 |
| livecodebench | 633 | 211 | 211 | 1055 |
| livemathbench | 73 | 24 | 24 | 121 |
| **total** | **1409** | **470** | **469** | **2348** |

### CPU routers (cpu_features.py)

- Semantic Router classifier: `vllm-sr/category_classifier_modernbert-base_model` at revision
  `3b6eaf84449a4e8e23e27367466cac6a097297f1` (14 category probabilities + mean-pooled embedding).
- Every CPU router sees `router_input` text and truncates at 512 tokens (BGE's limit).
- Stand-in token counts come from the release records, priced at the real pair's list prices (config.yaml).
- **Unequal input length.** The CPU encoders (BGE, the SR classifier, bert-ft) see only the first 512
  tokens of `router_input`. The decision models see all of it, up to 2,000 head + 6,000 tail tokens.
  Results don't control for this difference.

### Second pair (sensitivity, `cv.py`)

`deepseek-v3.1-terminus` (open, 0.1% at cap, $0.27/$1.00 per M on OpenRouter) vs `gpt-5` (0.0% at
cap). The pair covers 2,184 bench items: gpt-5 has no humaneval. Tokens are priced at the real pair's
list prices, as for the frozen pair.
