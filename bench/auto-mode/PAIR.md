# PAIR: the stand-in model pair

- **Cheap:** `Qwen2.5-Coder-7B-Instruct` — stands in for MiMo-V2.6-Flash (since 2026-12-07; was `MiMo-7B-RL-0530`).
- **Strong:** `gpt-5-chat` — stands in for Claude Opus.

## Pair change, 2026-12-07 (rule stated before refitting)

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

## Closeness criterion (fixed before splitting)

Candidate pools are fixed in `run.py`. A candidate pair is scored by joint coverage — the number of release items where both models have results with identical prompts, MMLU-Pro excluded — and ties are broken by distance from the real pair, in this order:

1. **Cheap:** same model family as MiMo-V2.6-Flash first (MiMo-7B-RL-0530), then same size class (Qwen3-8B, Llama-3.1-Nemotron-Nano-8B-v1).
2. **Strong:** Claude family first (claude-opus-4.1, claude-sonnet-4), then other frontier labs' frontier tier (gpt-5, gemini-2.5-pro, ...).

## Coverage of the chosen pair

`_paircov.py` prints full candidate coverage; the chosen pair covers 3098 items before dedup and 2348 after.

## Item counts per dataset and split (after dedup)

| dataset | train | validation | test | total |
|---|---|---|---|---|
| aime | 36 | 12 | 12 | 60 |
| arenahard | 450 | 150 | 150 | 750 |
| gpqa | 119 | 40 | 39 | 198 |
| humaneval | 98 | 33 | 33 | 164 |
| livecodebench | 633 | 211 | 211 | 1055 |
| livemathbench | 73 | 24 | 24 | 121 |
| **total** | **1409** | **470** | **469** | **2348** |

## CPU routers (cpu_features.py)

- Semantic Router classifier: `vllm-sr/category_classifier_modernbert-base_model` at revision
  `3b6eaf84449a4e8e23e27367466cac6a097297f1` (14 category probabilities + mean-pooled embedding).
- Every CPU router sees `router_input` text and truncates at 512 tokens (BGE's limit).
- Stand-in token counts come from the release records, priced at the real pair's list prices (config.yaml).
- **Unequal input length.** The CPU encoders (BGE, the SR classifier, bert-ft) see only the first 512
  tokens of `router_input`. The decision models see all of it, up to 2,000 head + 6,000 tail tokens.
  Results don't control for this difference.

## Second pair (sensitivity, `cv.py`)

`deepseek-v3.1-terminus` (open, 0.1% at cap, $0.27/$1.00 per M on OpenRouter) vs `gpt-5` (0.0% at
cap). The pair covers 2,184 bench items: gpt-5 has no humaneval. Tokens are priced at the real pair's
list prices, as for the frozen pair.
