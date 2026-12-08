# Public bench results (directional; test n=469; 90% paired bootstrap within dataset)

Pair: Qwen2.5-Coder-7B-Instruct -> gpt-5-chat, priced at {'cheap': {'input': 0.14, 'output': 0.28}, 'strong': {'input': 4.0, 'output': 20.0}} $/M. Savings are cost saved vs always-strong. Router serving cost is pending unless marked measured.

**Headline** (karpo-4b/nine, chosen on validation): saves 46.1% [41.4, 50.7] of always-strong cost at the validation threshold, recovering 69.6% [64.7, 74.5] of the cheap-to-strong gap (test n=469; router cost pending).

| router | status | saving at val threshold | gap recovered there | CPT(80%) saving | CPT(50%) saving | cost-curve area | gain ROC AUC | equal-weight saving at threshold | router cost |
|---|---|---|---|---|---|---|---|---|---|
| karpo-4b/nine | preregistered | 46.1% [41.4, 50.7] | 69.6% [64.7, 74.5] | 32.1% [27.2, 36.5] | 67.9% [59.8, 73.1] | 0.626 | 0.653 | 69.3% [64.0, 73.9] | pending |
| bge | preregistered | 42.8% [37.6, 48.1] | 77.1% [72.3, 82.1] | 39.8% [32.7, 44.9] | 66.9% [63.3, 71.3] | 0.639 | 0.655 | 68.5% [60.7, 74.9] | pending |
| otel-26b/nine | preregistered | 42.5% [37.3, 47.3] | 75.3% [70.3, 80.4] | 37.5% [32.5, 42.8] | 64.2% [59.2, 71.6] | 0.625 | 0.668 | 60.7% [51.8, 68.2] | pending |
| sr | preregistered | 42.4% [37.4, 47.4] | 78.7% [73.8, 83.5] | 40.1% [32.1, 46.3] | 69.5% [65.3, 73.7] | 0.638 | 0.653 | 68.0% [61.0, 74.3] | pending |
| bert-ft | preregistered | 29.7% [25.7, 34.1] | 74.5% [69.6, 79.7] | 25.7% [20.6, 30.4] | 54.6% [49.3, 60.3] | 0.542 | 0.657 | 35.2% [25.1, 46.3] | pending |
| features | preregistered | 29.3% [24.4, 34.2] | 81.6% [76.7, 86.4] | 30.4% [26.4, 37.9] | 66.4% [56.6, 71.1] | 0.597 | 0.620 | 39.3% [27.9, 51.1] | pending |
| otel-26b/narrow_score | exploratory | 44.4% [39.3, 49.4] | 75.8% [70.8, 80.6] | 40.7% [35.3, 45.8] | 71.2% [67.2, 74.2] | 0.659 | 0.689 | 64.2% [55.8, 70.8] | pending |
| karpo-4b/narrow_score | exploratory | 40.5% [35.9, 45.1] | 77.7% [72.8, 82.5] | 37.2% [31.0, 44.7] | 71.7% [67.7, 75.2] | 0.655 | 0.682 | 67.9% [60.8, 73.8] | pending |
| karpo-4b/task_category | exploratory | 39.4% [34.9, 44.1] | 73.2% [68.3, 78.1] | 32.7% [25.4, 37.5] | 61.3% [56.7, 66.4] | 0.587 | 0.625 | 72.7% [68.5, 76.4] | pending |
| otel-26b/direct_score | exploratory | 39.3% [34.3, 44.1] | 82.1% [77.6, 86.4] | 41.9% [35.2, 46.1] | 67.0% [62.9, 71.5] | 0.644 | 0.656 | 59.1% [49.8, 66.7] | pending |
| karpo-4b/difficulty_score | exploratory | 38.4% [33.6, 43.4] | 78.2% [73.5, 82.7] | 33.9% [28.8, 44.9] | 64.4% [57.8, 68.4] | 0.615 | 0.644 | 59.0% [49.4, 66.9] | pending |
| otel-26b/difficulty_score | exploratory | 37.6% [32.7, 42.5] | 81.0% [76.4, 85.6] | 39.8% [33.1, 44.6] | 67.6% [63.8, 72.9] | 0.646 | 0.644 | 56.9% [47.5, 64.8] | pending |
| otel-26b/direct_noul | exploratory | 35.7% [31.0, 40.1] | 80.3% [76.0, 84.8] | 35.7% [27.2, 42.2] | 67.1% [62.8, 70.3] | 0.620 | 0.579 | 68.2% [62.9, 72.5] | pending |
| otel-26b/direct_choice | exploratory | 35.3% [30.2, 40.3] | 77.9% [73.3, 82.4] | 30.2% [24.2, 37.2] | 61.5% [57.4, 67.0] | 0.590 | 0.599 | 57.7% [49.3, 64.4] | pending |
| karpo-4b/direct_score | exploratory | 34.7% [30.1, 39.4] | 78.4% [73.9, 82.9] | 33.8% [27.2, 40.4] | 63.3% [55.8, 67.1] | 0.597 | 0.629 | 53.6% [44.8, 61.0] | pending |
| karpo-4b/direct_choice | exploratory | 34.2% [29.5, 38.8] | 79.2% [74.8, 83.7] | 33.6% [28.2, 38.4] | 60.6% [54.9, 64.2] | 0.586 | 0.584 | 52.8% [43.4, 60.6] | pending |
| otel-26b-chat/direct_noul | exploratory | 33.6% [28.8, 38.3] | 76.9% [72.3, 81.3] | 29.4% [22.7, 35.8] | 62.0% [55.6, 67.6] | 0.592 | 0.603 | 53.1% [43.9, 61.0] | pending |
| karpo-4b/direct_noul | exploratory | 33.4% [28.7, 38.1] | 79.7% [75.1, 84.3] | 32.7% [26.2, 37.1] | 61.2% [56.9, 65.8] | 0.585 | 0.580 | 52.7% [43.8, 60.2] | pending |
| dataset | exploratory | 32.4% [29.5, 35.5] | 83.9% [80.1, 88.0] | 36.8% [31.2, 41.3] | 60.0% [55.7, 66.7] | 0.599 | 0.691 | 78.2% [75.2, 81.1] | pending |
| sr (cost-blind) | exploratory | 32.0% [27.4, 36.9] | 75.6% [70.4, 80.8] | 26.6% [21.9, 33.3] | 56.0% [51.6, 61.3] | 0.560 | 0.653 | 43.6% [32.3, 54.9] | pending |
| otel-26b/task_category | exploratory | 31.6% [27.0, 36.4] | 82.1% [78.0, 86.3] | 33.2% [28.1, 38.7] | 59.6% [55.3, 63.3] | 0.585 | 0.586 | 65.1% [60.0, 69.5] | pending |
| bert-ft (cost-blind) | exploratory | 29.7% [25.7, 34.1] | 74.5% [69.6, 79.7] | 25.7% [20.6, 30.4] | 54.6% [49.3, 60.4] | 0.544 | 0.657 | 35.2% [25.1, 46.3] | pending |
| bge (cost-blind) | exploratory | 29.3% [24.6, 34.1] | 77.4% [72.4, 82.2] | 25.9% [21.0, 32.5] | 50.9% [45.8, 55.7] | 0.539 | 0.655 | 30.8% [21.8, 40.4] | pending |
| karpo-4b/direct_score (cost-blind) | exploratory | 29.2% [25.0, 33.8] | 77.7% [72.7, 82.4] | 25.8% [21.6, 31.1] | 61.7% [56.7, 65.8] | 0.573 | 0.629 | 48.2% [38.2, 56.9] | pending |
| otel-26b/narrow_score (cost-blind) | exploratory | 29.1% [25.2, 33.3] | 79.5% [74.6, 84.1] | 28.5% [23.6, 33.1] | 53.1% [46.5, 59.0] | 0.552 | 0.689 | 36.1% [25.2, 47.5] | pending |
| karpo-4b/direct_noul (cost-blind) | exploratory | 27.5% [23.1, 32.1] | 79.7% [75.0, 84.1] | 27.1% [19.2, 32.5] | 55.4% [50.6, 60.3] | 0.537 | 0.580 | 50.1% [40.0, 58.6] | pending |
| otel-26b/difficulty_score (cost-blind) | exploratory | 26.9% [22.6, 31.5] | 83.9% [79.4, 88.5] | 30.5% [25.3, 36.4] | 56.6% [52.5, 61.3] | 0.565 | 0.644 | 29.2% [20.4, 39.5] | pending |
| karpo-4b/direct_choice (cost-blind) | exploratory | 26.3% [21.9, 30.7] | 76.1% [71.2, 80.7] | 21.8% [15.4, 27.6] | 54.8% [49.1, 62.2] | 0.540 | 0.584 | 48.8% [38.9, 57.2] | pending |
| karpo-4b/difficulty_score (cost-blind) | exploratory | 25.5% [21.5, 30.2] | 81.0% [76.3, 85.2] | 25.7% [21.0, 30.7] | 54.2% [48.6, 59.2] | 0.533 | 0.644 | 31.9% [21.2, 43.8] | pending |
| karpo-4b/pair_choice (cost-blind) | exploratory | 23.6% [19.3, 28.3] | 74.5% [69.6, 79.2] | 17.7% [12.9, 22.6] | 43.3% [38.0, 49.8] | 0.471 | 0.482 | 15.0% [12.2, 18.3] | pending |
| otel-26b/pair_choice | exploratory | 23.2% [18.0, 28.6] | 79.5% [74.7, 84.1] | 22.4% [17.6, 29.3] | 56.4% [52.4, 64.4] | 0.562 | 0.582 | 24.3% [14.8, 34.8] | pending |
| karpo-4b/narrow_score (cost-blind) | exploratory | 23.2% [20.0, 26.7] | 80.5% [75.4, 85.7] | 23.4% [18.7, 28.1] | 51.7% [44.4, 56.7] | 0.522 | 0.682 | 18.4% [14.2, 23.6] | pending |
| otel-26b/direct_score (cost-blind) | exploratory | 23.2% [19.0, 27.7] | 83.6% [79.2, 87.8] | 29.5% [22.0, 36.3] | 61.4% [56.3, 67.3] | 0.586 | 0.656 | 25.4% [16.6, 35.5] | pending |
| karpo-4b/pair_choice | exploratory | 23.1% [18.8, 27.3] | 83.9% [79.7, 87.6] | 29.0% [23.0, 33.8] | 54.8% [49.6, 60.9] | 0.548 | 0.482 | 41.7% [31.9, 50.3] | pending |
| otel-26b/nine (cost-blind) | exploratory | 17.1% [14.7, 19.9] | 81.0% [76.5, 85.6] | 18.5% [13.2, 22.5] | 47.9% [42.6, 55.1] | 0.500 | 0.668 | 10.2% [8.2, 12.4] | pending |
| features (cost-blind) | exploratory | 16.3% [13.7, 19.0] | 82.9% [78.5, 87.0] | 17.8% [14.4, 21.1] | 51.6% [38.7, 57.0] | 0.506 | 0.620 | 4.2% [3.4, 5.1] | pending |
| otel-26b/pair_choice (cost-blind) | exploratory | 15.1% [12.6, 18.0] | 77.1% [72.3, 81.8] | 13.7% [11.6, 16.3] | 41.9% [33.8, 46.0] | 0.438 | 0.582 | 8.8% [7.1, 10.9] | pending |
| dataset (cost-blind) | exploratory | 13.7% [11.3, 16.4] | 96.4% [93.4, 99.5] | 24.3% [20.4, 29.7] | 53.2% [47.2, 58.3] | 0.524 | 0.691 | 27.2% [22.1, 33.0] | pending |
| otel-26b/direct_choice (cost-blind) | exploratory | 13.6% [11.5, 16.0] | 81.3% [76.6, 85.8] | 14.4% [11.5, 17.1] | 36.8% [31.2, 40.9] | 0.416 | 0.599 | 10.1% [8.4, 11.9] | pending |
| karpo-4b/task_category (cost-blind) | exploratory | 11.9% [9.7, 14.1] | 79.2% [74.4, 83.9] | 11.6% [9.8, 16.8] | 47.4% [40.7, 54.8] | 0.500 | 0.625 | 8.7% [6.5, 11.2] | pending |
| karpo-4b/nine (cost-blind) | exploratory | 11.7% [9.7, 13.8] | 86.5% [82.6, 90.7] | 17.5% [14.6, 21.0] | 45.1% [39.8, 51.2] | 0.482 | 0.653 | 7.0% [5.4, 9.0] | pending |
| otel-26b/direct_noul (cost-blind) | exploratory | 11.2% [9.3, 13.3] | 83.1% [78.6, 87.4] | 13.0% [10.7, 15.3] | 54.6% [45.9, 62.9] | 0.521 | 0.579 | 9.5% [7.9, 11.3] | pending |
| otel-26b-chat/direct_noul (cost-blind) | exploratory | 10.7% [8.9, 12.8] | 85.2% [80.9, 89.2] | 12.4% [10.4, 14.5] | 36.2% [30.6, 42.6] | 0.409 | 0.603 | 7.4% [5.8, 9.0] | pending |
| otel-26b/task_category (cost-blind) | exploratory | -0.0% [-0.0, 0.0] | 100.0% [100.0, 100.0] | 11.6% [9.4, 13.3] | 36.0% [31.3, 46.8] | 0.454 | 0.586 | 0.0% [-0.0, 0.0] | pending |
| random-features | self-check | 15.9% [12.7, 19.2] | 78.7% [74.0, 83.6] | 14.7% [11.5, 18.6] | 44.0% [38.5, 49.3] | 0.458 | 0.484 | 11.2% [7.8, 15.6] | pending |
| oracle | bound | — | — | 73.3% [69.8, 76.1] | 87.8% [86.3, 89.1] | 0.877 | — | — | — |
| random | baseline | — | — | 19.7% [14.0, 26.9] | 49.2% [41.4, 57.3] | 0.500 | 0.500 | — | — |

Always-cheap quality 0.256, always-strong quality 0.666, always-cheap cost 1.6% of always-strong ($0.01513/request).


## Luna sample (exploratory, unfitted, n=3) sample of 3 items: too small for any conclusion

| router | CPT(80%) / always-strong | cost-curve area |
|---|---|---|
| bert-ft | 0.182545 | 0.910854 |
| bert-ft (cost-blind) | 0.182545 | 0.910854 |
| bge | 0.299417 | 0.793374 |
| bge (cost-blind) | 0.182545 | 0.910854 |
| dataset | 0.299417 | 0.793374 |
| dataset (cost-blind) | 0.883127 | 0.206626 |
| features | 0.299417 | 0.793374 |
| features (cost-blind) | 0.182545 | 0.910854 |
| karpo-4b/difficulty_score | 0.299417 | 0.793374 |
| karpo-4b/difficulty_score (cost-blind) | 0.182545 | 0.910854 |
| karpo-4b/direct_choice | 0.182545 | 0.910854 |
| karpo-4b/direct_choice (cost-blind) | 0.182545 | 0.910854 |
| karpo-4b/direct_noul | 0.182545 | 0.910854 |
| karpo-4b/direct_noul (cost-blind) | 0.182545 | 0.910854 |
| karpo-4b/direct_score | 0.182545 | 0.910854 |
| karpo-4b/direct_score (cost-blind) | 0.182545 | 0.910854 |
| karpo-4b/narrow_score | 0.299417 | 0.793374 |
| karpo-4b/narrow_score (cost-blind) | 1.0 | 0.089146 |
| karpo-4b/nine | 0.182545 | 0.910854 |
| karpo-4b/nine (cost-blind) | 0.182545 | 0.910854 |
| karpo-4b/pair_choice | 0.182545 | 0.910854 |
| karpo-4b/pair_choice (cost-blind) | 1.0 | 0.089146 |
| karpo-4b/task_category | 0.299417 | 0.793374 |
| karpo-4b/task_category (cost-blind) | 0.182545 | 0.910854 |
| openai-luna | 0.884378 | 0.206886 |
| otel-26b-chat/direct_noul | 0.299417 | 0.793374 |
| otel-26b-chat/direct_noul (cost-blind) | 0.883127 | 0.206626 |
| otel-26b/difficulty_score | 0.299417 | 0.793374 |
| otel-26b/difficulty_score (cost-blind) | 0.299417 | 0.793374 |
| otel-26b/direct_choice | 0.182545 | 0.910854 |
| otel-26b/direct_choice (cost-blind) | 1.0 | 0.089146 |
| otel-26b/direct_noul | 0.299417 | 0.793374 |
| otel-26b/direct_noul (cost-blind) | 0.299417 | 0.793374 |
| otel-26b/direct_score | 0.182545 | 0.910854 |
| otel-26b/direct_score (cost-blind) | 0.299417 | 0.793374 |
| otel-26b/narrow_score | 0.299417 | 0.793374 |
| otel-26b/narrow_score (cost-blind) | 0.182545 | 0.910854 |
| otel-26b/nine | 0.299417 | 0.793374 |
| otel-26b/nine (cost-blind) | 0.182545 | 0.910854 |
| otel-26b/pair_choice | 0.299417 | 0.793374 |
| otel-26b/pair_choice (cost-blind) | 0.883127 | 0.206626 |
| otel-26b/task_category | 0.299417 | 0.793374 |
| otel-26b/task_category (cost-blind) | 0.883127 | 0.206626 |
| random-features | 1.0 | 0.089146 |
| sr | 0.299417 | 0.793374 |
| sr (cost-blind) | 0.182545 | 0.910854 |

Checks: curve_ends_are_always_cheap_and_always_strong: pass; every_router_at_most_always_strong_cost: pass; features_joined_by_id_same_test_ids_every_router: pass (469 test ids, 45 routers); labels_match_raw_records: pass (2348 of 2348 items); oracle_beats_every_router_cpt80: pass; random_features_indistinguishable_from_random: pass (cpt80 - random, 90% CI [-0.017962, 0.128084]); splits_disjoint_dedup_before_split: pass; thresholds_and_l2_from_validation_only: pass (fit_scores/threshold never see test)
