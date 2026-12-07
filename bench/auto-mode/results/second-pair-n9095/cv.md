# Nested-CV ranking (exploratory; PREREG.md deviations)

Out-of-fold scores, outer 5-fold CV stratified by dataset, L2 and threshold chosen inside each outer-train part. Savings are cost saved vs always-strong; differences are CPT(80%) cost / always-strong cost (negative = cheaper). 90% intervals: within-dataset bootstrap; "refit" intervals refit on in-bag items and score out-of-bag (200 draws); p-values Holm-corrected over the preregistered rows. bert-ft is not in the CV: its fine-tune saw the frozen train labels; its test-split row is in table.md. A dataset-only router's per-dataset ROC AUC is meaningless (its score is constant within a dataset).

## second pair: deepseek-v3.1-terminus -> gpt-5, n=9095

Always-cheap quality 0.280, always-strong 0.478, always-cheap cost 1.0% of always-strong. Random CPT(80%) saving 19.8% [17.1, 22.9].

| router | CPT(80%) saving | refit 90% | vs SR (refit, Holm p) | vs random (refit, Holm p) | vs dataset-only | saving at threshold | gap there | gain ROC AUC |
|---|---|---|---|---|---|---|---|---|
| otel-26b/nine +dataset | 59.3% [56.4, 63.1] | — | — | — | -6.1% [-8.7, -3.6] | 58.3% [57.1, 59.5] | 80.6% [78.7, 82.7] | 0.615 |
| karpo-4b/nine +dataset | 59.1% [56.6, 62.1] | — | — | — | -5.9% [-8.7, -3.4] | 57.7% [56.5, 58.9] | 80.8% [79.0, 82.9] | 0.615 |
| sr +dataset | 57.9% [55.2, 61.3] | — | — | — | -4.7% [-8.1, -1.9] | 56.4% [55.1, 57.7] | 80.9% [79.0, 83.0] | 0.608 |
| sr | 57.0% [54.3, 59.8] | [51.7, 60.3] | — | [-41.8, -29.7] p=0.000 | -3.7% [-7.0, -0.8] | 57.1% [55.8, 58.5] | 79.6% [77.7, 81.7] | 0.604 |
| features +dataset | 56.4% [54.1, 58.7] | — | — | — | -3.2% [-5.7, -0.6] | 55.3% [54.1, 56.6] | 80.8% [78.8, 82.8] | 0.589 |
| bge +dataset | 54.2% [51.0, 58.0] | — | — | — | -0.9% [-4.1, 1.9] | 52.3% [51.0, 53.5] | 81.0% [79.1, 83.1] | 0.585 |
| dataset | 53.2% [49.9, 56.6] | [49.7, 60.4] | [-3.5, 5.6] | [-41.5, -29.0] | 0.0% [0.0, 0.0] | 35.3% [34.2, 36.4] | 90.8% [89.2, 92.5] | 0.583 |
| otel-26b/nine | 52.6% [49.3, 56.5] | [48.2, 57.6] | [-1.8, 8.5] p=0.230 | [-38.7, -27.4] p=0.000 | 0.6% [-3.4, 4.2] | 51.3% [49.8, 52.7] | 80.7% [78.9, 82.6] | 0.590 |
| bge | 50.8% [47.9, 54.3] | [46.7, 55.3] | [0.3, 9.1] p=0.180 | [-36.3, -26.1] p=0.000 | 2.5% [-0.9, 5.6] | 51.6% [50.2, 52.9] | 79.6% [77.6, 81.7] | 0.579 |
| karpo-4b/nine | 47.8% [43.6, 53.1] | [43.3, 54.4] | [2.4, 12.9] p=0.000 | [-34.8, -22.7] p=0.000 | 5.4% [1.2, 9.0] | 49.3% [47.7, 50.9] | 79.8% [78.0, 81.8] | 0.594 |
| features | 46.6% [44.0, 49.7] | [43.1, 50.1] | [5.1, 13.6] p=0.000 | [-32.0, -21.6] p=0.000 | 6.6% [3.1, 9.8] | 46.3% [44.7, 47.7] | 79.8% [77.9, 81.8] | 0.553 |
| random-features | 20.2% [18.3, 22.2] | — | — | — | 33.0% [29.0, 37.2] | 17.9% [16.7, 19.2] | 82.9% [81.1, 84.7] | 0.498 |

Gain-head ROC AUC by dataset: bge: aime 0.51, arc-agi 0.60, gpqa 0.51, hle 0.54, livecodebench 0.57, livemathbench 0.70, simpleqa 0.53, swe-bench 0.48, tau2 0.65; dataset: aime 0.41, arc-agi 0.48, gpqa 0.41, hle 0.47, livecodebench 0.51, livemathbench 0.56, simpleqa 0.49, swe-bench 0.47, tau2 0.42; features: aime 0.47, arc-agi 0.57, gpqa 0.31, hle 0.50, livecodebench 0.45, livemathbench 0.47, simpleqa 0.52, swe-bench 0.46, tau2 0.55; karpo-4b/nine: aime 0.53, arc-agi 0.51, gpqa 0.54, hle 0.57, livecodebench 0.72, livemathbench 0.74, simpleqa 0.53, swe-bench 0.47, tau2 0.50; otel-26b/nine: aime 0.45, arc-agi 0.55, gpqa 0.29, hle 0.58, livecodebench 0.71, livemathbench 0.74, simpleqa 0.53, swe-bench 0.50, tau2 0.53; sr: aime 0.46, arc-agi 0.59, gpqa 0.55, hle 0.58, livecodebench 0.63, livemathbench 0.73, simpleqa 0.55, swe-bench 0.56, tau2 0.67

