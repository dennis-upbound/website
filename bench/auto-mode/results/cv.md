# Nested-CV ranking (exploratory; PREREG.md deviations)

Out-of-fold scores, outer 5-fold CV stratified by dataset, L2 and threshold chosen inside each outer-train part. Savings are cost saved vs always-strong; differences are CPT(80%) cost / always-strong cost (negative = cheaper). 90% intervals: within-dataset bootstrap; "refit" intervals refit on in-bag items and score out-of-bag (200 draws); p-values Holm-corrected over the preregistered rows. bert-ft is not in the CV: its fine-tune saw the frozen train labels; its test-split row is in table.md. A dataset-only router's per-dataset ROC AUC is meaningless (its score is constant within a dataset).

## frozen pair: Qwen2.5-Coder-7B-Instruct -> gpt-5-chat, n=2348

Always-cheap quality 0.243, always-strong 0.665, always-cheap cost 1.6% of always-strong. Random CPT(80%) saving 19.7% [17.1, 22.7].

| router | CPT(80%) saving | refit 90% | vs SR (refit, Holm p) | vs random (refit, Holm p) | vs dataset-only | saving at threshold | gap there | gain ROC AUC |
|---|---|---|---|---|---|---|---|---|
| karpo-4b/nine +dataset | 41.7% [38.4, 44.2] | — | — | — | -5.8% [-7.5, -3.1] | 39.5% [37.4, 41.6] | 81.2% [79.1, 83.3] | 0.688 |
| otel-26b/nine +dataset | 41.2% [37.7, 43.8] | — | — | — | -5.3% [-7.2, -2.4] | 40.4% [38.5, 42.5] | 80.1% [77.9, 82.1] | 0.685 |
| features +dataset | 37.7% [35.4, 40.0] | — | — | — | -1.8% [-3.1, -0.3] | 39.3% [37.6, 41.1] | 78.8% [76.8, 80.9] | 0.673 |
| karpo-4b/nine | 37.2% [33.6, 39.2] | [31.7, 39.4] | [-7.1, 4.6] p=1.000 | [-20.8, -10.5] p=0.000 | -1.3% [-3.2, 2.3] | 36.1% [34.0, 38.3] | 80.7% [78.7, 82.6] | 0.655 |
| dataset | 35.9% [34.0, 38.2] | [33.8, 39.5] | [-8.2, 2.0] | [-21.3, -12.5] | 0.0% [0.0, 0.0] | 31.0% [29.6, 32.5] | 86.1% [84.2, 87.9] | 0.665 |
| otel-26b/nine | 35.9% [33.4, 38.3] | [32.5, 39.2] | [-7.3, 4.0] p=1.000 | [-20.9, -11.2] p=0.000 | 0.0% [-2.4, 2.8] | 34.5% [32.3, 36.7] | 80.7% [78.7, 82.6] | 0.662 |
| bge +dataset | 34.1% [31.6, 38.1] | — | — | — | 1.8% [-1.8, 4.4] | 35.7% [33.6, 37.9] | 79.6% [77.5, 81.8] | 0.653 |
| bge | 33.9% [31.4, 36.3] | [27.9, 36.3] | [-3.1, 7.1] p=1.000 | [-17.5, -7.2] p=0.000 | 2.0% [-0.6, 4.7] | 34.0% [31.8, 36.3] | 79.6% [77.5, 81.7] | 0.640 |
| sr | 33.0% [30.5, 35.5] | [29.2, 39.3] | — | [-20.9, -8.5] p=0.000 | 2.9% [0.3, 5.6] | 35.6% [33.4, 37.8] | 78.2% [76.1, 80.4] | 0.647 |
| sr +dataset | 32.6% [30.2, 37.0] | — | — | — | 3.3% [-0.8, 5.8] | 37.3% [35.3, 39.5] | 77.6% [75.4, 80.0] | 0.658 |
| features | 29.9% [26.7, 31.8] | [26.4, 33.1] | [-0.9, 9.4] p=0.800 | [-14.8, -5.2] p=0.000 | 6.0% [3.9, 9.3] | 29.3% [27.2, 31.3] | 79.6% [77.4, 81.7] | 0.584 |
| random-features | 17.9% [16.3, 19.8] | — | — | — | 18.0% [15.2, 21.0] | 18.1% [16.3, 19.8] | 81.4% [79.3, 83.5] | 0.489 |

Gain-head ROC AUC by dataset: bge: aime 0.40, arenahard 0.55, gpqa 0.50, humaneval 0.46, livecodebench 0.56, livemathbench 0.55; dataset: aime 0.48, arenahard 0.48, gpqa 0.46, humaneval 0.36, livecodebench 0.48, livemathbench 0.51; features: aime 0.50, arenahard 0.42, gpqa 0.61, humaneval 0.49, livecodebench 0.48, livemathbench 0.52; karpo-4b/nine: aime 0.51, arenahard 0.54, gpqa 0.46, humaneval 0.68, livecodebench 0.57, livemathbench 0.55; otel-26b/nine: aime 0.56, arenahard 0.57, gpqa 0.49, humaneval 0.57, livecodebench 0.58, livemathbench 0.59; sr: aime 0.47, arenahard 0.53, gpqa 0.58, humaneval 0.46, livecodebench 0.54, livemathbench 0.55

## frozen pair, no arenahard: Qwen2.5-Coder-7B-Instruct -> gpt-5-chat, n=1598

Always-cheap quality 0.328, always-strong 0.653, always-cheap cost 1.5% of always-strong. Random CPT(80%) saving 19.7% [15.5, 24.4].

| router | CPT(80%) saving | refit 90% | vs SR (refit, Holm p) | vs random (refit, Holm p) | vs dataset-only | saving at threshold | gap there | gain ROC AUC |
|---|---|---|---|---|---|---|---|---|
| karpo-4b/nine +dataset | 49.1% [45.8, 53.3] | — | — | — | -4.8% [-8.8, -2.1] | 50.4% [47.7, 52.9] | 78.3% [74.9, 81.5] | 0.655 |
| karpo-4b/nine | 46.7% [43.3, 51.6] | [41.6, 53.6] | [-16.6, 0.0] p=0.400 | [-36.2, -19.3] p=0.000 | -2.4% [-6.7, 0.4] | 50.1% [47.6, 52.6] | 77.5% [74.1, 80.5] | 0.638 |
| otel-26b/nine +dataset | 46.7% [41.6, 50.7] | — | — | — | -2.4% [-6.3, 1.8] | 49.2% [46.5, 51.7] | 77.1% [73.9, 80.3] | 0.648 |
| features +dataset | 44.8% [40.7, 49.5] | — | — | — | -0.5% [-3.7, 1.6] | 42.6% [40.1, 45.0] | 81.3% [78.2, 84.6] | 0.584 |
| dataset | 44.3% [40.3, 48.1] | [40.5, 50.3] | [-12.9, 2.5] | [-33.2, -18.6] | 0.0% [0.0, 0.0] | 37.9% [35.9, 39.9] | 85.4% [82.7, 88.0] | 0.608 |
| sr +dataset | 41.3% [37.0, 45.1] | — | — | — | 3.0% [-0.9, 7.0] | 40.8% [38.0, 43.7] | 79.0% [75.8, 82.0] | 0.615 |
| bge +dataset | 41.2% [37.6, 46.3] | — | — | — | 3.1% [-2.0, 6.4] | 43.0% [40.2, 45.8] | 78.7% [75.2, 82.0] | 0.608 |
| otel-26b/nine | 40.4% [36.4, 44.3] | [36.7, 47.0] | [-9.0, 5.6] p=1.000 | [-29.5, -15.6] p=0.000 | 3.9% [-0.6, 8.3] | 42.6% [39.8, 45.3] | 78.3% [75.1, 81.2] | 0.611 |
| sr | 40.3% [35.8, 45.4] | [33.1, 47.1] | — | [-28.1, -12.0] p=0.000 | 4.0% [-0.8, 7.9] | 39.9% [37.0, 42.9] | 79.2% [76.0, 82.2] | 0.606 |
| bge | 40.1% [35.5, 44.7] | [30.7, 43.7] | [-5.1, 11.1] p=1.000 | [-25.2, -10.7] p=0.000 | 4.1% [-0.6, 8.5] | 41.0% [38.0, 43.9] | 79.8% [76.4, 83.1] | 0.595 |
| features | 38.4% [33.5, 43.7] | [32.1, 46.9] | [-8.4, 8.6] p=1.000 | [-28.9, -10.7] p=0.000 | 5.8% [1.2, 10.0] | 37.4% [34.6, 40.0] | 80.6% [77.2, 83.8] | 0.505 |
| random-features | 19.0% [16.4, 22.4] | — | — | — | 25.3% [19.9, 29.7] | 16.0% [14.0, 17.9] | 82.9% [79.9, 85.9] | 0.515 |

Gain-head ROC AUC by dataset: bge: aime 0.38, gpqa 0.57, humaneval 0.50, livecodebench 0.55, livemathbench 0.54; dataset: aime 0.48, gpqa 0.46, humaneval 0.44, livecodebench 0.51, livemathbench 0.47; features: aime 0.47, gpqa 0.43, humaneval 0.52, livecodebench 0.51, livemathbench 0.48; karpo-4b/nine: aime 0.57, gpqa 0.51, humaneval 0.66, livecodebench 0.62, livemathbench 0.62; otel-26b/nine: aime 0.69, gpqa 0.43, humaneval 0.55, livecodebench 0.59, livemathbench 0.61; sr: aime 0.52, gpqa 0.61, humaneval 0.42, livecodebench 0.56, livemathbench 0.51

## second pair: deepseek-v3.1-terminus -> gpt-5, n=2184

Always-cheap quality 0.678, always-strong 0.802, always-cheap cost 0.4% of always-strong. Random CPT(80%) saving 19.9% [13.8, 28.7].

| router | CPT(80%) saving | refit 90% | vs SR (refit, Holm p) | vs random (refit, Holm p) | vs dataset-only | saving at threshold | gap there | gain ROC AUC |
|---|---|---|---|---|---|---|---|---|
| otel-26b/nine +dataset | 37.8% [31.5, 44.4] | — | — | — | -4.0% [-22.1, 4.5] | 42.9% [40.0, 45.7] | 74.8% [68.4, 81.1] | 0.684 |
| karpo-4b/nine +dataset | 35.1% [27.4, 40.9] | — | — | — | -1.3% [-17.5, 6.7] | 38.0% [35.5, 40.7] | 76.7% [70.4, 83.1] | 0.694 |
| sr +dataset | 34.1% [28.0, 38.9] | — | — | — | -0.3% [-18.4, 7.9] | 35.6% [33.0, 38.6] | 78.1% [71.3, 85.0] | 0.652 |
| dataset | 33.8% [15.0, 40.4] | [14.5, 45.3] | [-13.9, 21.4] | [-26.5, 9.6] | 0.0% [0.0, 0.0] | 27.9% [26.2, 29.9] | 78.9% [72.6, 85.8] | 0.547 |
| sr | 33.7% [28.6, 39.5] | [23.9, 44.0] | — | [-25.3, 0.7] p=0.560 | 0.1% [-18.6, 7.3] | 36.2% [33.4, 39.1] | 79.0% [72.5, 86.0] | 0.648 |
| karpo-4b/nine | 33.1% [27.1, 40.0] | [24.5, 44.6] | [-14.5, 13.2] p=1.000 | [-25.7, -0.5] p=0.450 | 0.7% [-16.6, 7.2] | 33.2% [30.7, 35.7] | 78.7% [72.5, 84.9] | 0.690 |
| otel-26b/nine | 31.2% [23.5, 37.8] | [21.8, 42.1] | [-11.2, 13.6] p=1.000 | [-24.3, 2.8] p=0.600 | 2.7% [-16.8, 10.9] | 40.7% [37.9, 43.5] | 71.1% [64.6, 78.0] | 0.676 |
| bge | 25.8% [21.7, 32.3] | [18.4, 37.2] | [-6.1, 19.1] p=1.000 | [-18.5, 6.7] p=0.880 | 8.0% [-11.1, 15.3] | 26.5% [24.0, 29.0] | 80.5% [75.0, 86.5] | 0.628 |
| random-features | 25.1% [21.3, 29.9] | — | — | — | 8.7% [-9.6, 15.9] | 19.1% [16.9, 21.4] | 86.0% [80.8, 91.3] | 0.504 |
| features +dataset | 25.0% [14.7, 36.5] | — | — | — | 8.8% [-8.1, 18.1] | 30.7% [28.4, 33.1] | 76.5% [70.2, 83.0] | 0.564 |
| bge +dataset | 24.9% [21.5, 33.8] | — | — | — | 9.0% [-11.5, 15.4] | 27.4% [25.0, 30.0] | 80.0% [74.3, 86.0] | 0.633 |
| features | 23.6% [14.2, 31.4] | [11.7, 33.7] | [-3.8, 24.5] p=1.000 | [-16.7, 10.7] p=0.880 | 10.2% [-7.3, 20.6] | 26.0% [23.6, 28.4] | 77.0% [71.1, 83.0] | 0.538 |

Gain-head ROC AUC by dataset: bge: aime 0.63, arenahard 0.63, gpqa 0.62, livecodebench 0.60, livemathbench 0.63; dataset: aime 0.37, arenahard 0.47, gpqa 0.39, livecodebench 0.47, livemathbench 0.38; features: aime 0.48, arenahard 0.50, gpqa 0.54, livecodebench 0.53, livemathbench 0.59; karpo-4b/nine: aime 0.62, arenahard 0.64, gpqa 0.60, livecodebench 0.73, livemathbench 0.70; otel-26b/nine: aime 0.49, arenahard 0.60, gpqa 0.52, livecodebench 0.72, livemathbench 0.71; sr: aime 0.58, arenahard 0.65, gpqa 0.67, livecodebench 0.63, livemathbench 0.59

