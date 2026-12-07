# Public bench results (directional; test n=469; 90% paired bootstrap within dataset)

Pair: MiMo-7B-RL-0530 -> gpt-5-chat, priced at {'cheap': {'input': 0.14, 'output': 0.28}, 'strong': {'input': 4.0, 'output': 20.0}} $/M. Savings are cost saved vs always-strong. Router serving cost is pending unless marked measured.

**Headline** (otel-26b/nine, chosen on validation): saves 31.2% [26.6, 36.1] of always-strong cost at the validation threshold, recovering 83.4% [79.6, 87.2] of the cheap-to-strong gap (test n=469; router cost pending).

| router | status | saving at val threshold | gap recovered there | CPT(80%) saving | CPT(50%) saving | AUC | equal-weight saving at threshold | router cost |
|---|---|---|---|---|---|---|---|---|
| bge | preregistered | 34.2% [29.2, 39.2] | 76.0% [71.8, 80.3] | 29.6% [23.9, 34.6] | 54.5% [49.6, 59.5] | 0.564 | 35.9% [26.4, 46.2] | pending |
| otel-26b/nine | preregistered | 31.2% [26.6, 36.1] | 83.4% [79.6, 87.2] | 37.1% [30.2, 42.0] | 59.8% [55.2, 64.1] | 0.597 | 38.0% [25.9, 49.8] | pending |
| sr | preregistered | 31.0% [25.8, 36.5] | 84.9% [81.1, 88.5] | 34.9% [29.9, 39.8] | 59.9% [56.0, 64.2] | 0.587 | 37.8% [26.5, 49.4] | pending |
| karpo-4b/nine | preregistered | 31.0% [26.7, 35.5] | 78.8% [74.6, 82.7] | 29.5% [24.0, 34.8] | 58.2% [54.2, 62.4] | 0.574 | 47.9% [39.2, 55.9] | pending |
| bert-ft | preregistered | 20.5% [17.0, 24.4] | 82.7% [78.8, 86.4] | 22.5% [18.3, 28.1] | 54.9% [47.9, 60.6] | 0.539 | 19.5% [10.9, 31.5] | pending |
| features | preregistered | 6.5% [4.9, 8.3] | 82.3% [78.8, 85.7] | 8.0% [5.9, 10.3] | 33.0% [28.1, 37.4] | 0.395 | 1.8% [1.2, 2.4] | pending |
| otel-26b/difficulty_score | exploratory | 36.8% [31.9, 41.6] | 82.1% [78.5, 85.7] | 38.9% [33.9, 43.8] | 66.8% [61.8, 71.2] | 0.644 | 56.0% [46.5, 63.9] | pending |
| otel-26b/direct_noul | exploratory | 36.8% [32.2, 41.3] | 78.8% [75.0, 82.6] | 33.8% [26.0, 40.5] | 68.6% [65.2, 71.8] | 0.637 | 70.4% [65.3, 74.7] | pending |
| otel-26b/narrow_score | exploratory | 35.4% [30.4, 40.6] | 81.8% [78.0, 85.5] | 37.4% [32.7, 43.2] | 65.6% [61.4, 69.0] | 0.632 | 44.2% [32.9, 55.2] | pending |
| otel-26b/direct_score | exploratory | 34.2% [29.3, 39.4] | 82.7% [78.8, 86.2] | 38.0% [32.1, 42.8] | 65.9% [62.2, 69.2] | 0.635 | 54.3% [44.3, 62.3] | pending |
| karpo-4b/direct_noul | exploratory | 32.1% [27.3, 36.8] | 81.9% [77.9, 85.9] | 35.4% [29.1, 39.1] | 62.5% [56.4, 66.1] | 0.602 | 50.7% [40.7, 59.0] | pending |
| karpo-4b/direct_choice | exploratory | 30.6% [25.9, 35.2] | 79.5% [75.4, 83.6] | 29.2% [24.6, 34.9] | 55.7% [51.8, 60.7] | 0.566 | 50.6% [41.1, 58.6] | pending |
| karpo-4b/difficulty_score | exploratory | 29.3% [24.9, 34.0] | 81.9% [78.0, 85.7] | 32.0% [26.5, 36.4] | 56.5% [52.1, 61.9] | 0.579 | 47.8% [37.6, 56.3] | pending |
| karpo-4b/direct_score | exploratory | 28.3% [24.1, 32.8] | 80.1% [76.3, 83.9] | 28.3% [24.5, 32.8] | 54.2% [49.8, 58.5] | 0.556 | 44.8% [34.5, 53.4] | pending |
| karpo-4b/pair_choice | exploratory | 26.2% [21.8, 30.7] | 79.3% [75.4, 83.1] | 25.5% [21.6, 30.3] | 58.1% [54.0, 62.7] | 0.568 | 43.2% [33.1, 52.4] | pending |
| karpo-4b/narrow_score | exploratory | 26.1% [22.1, 30.1] | 80.6% [76.4, 84.8] | 26.6% [22.3, 33.5] | 60.0% [56.5, 64.5] | 0.584 | 19.4% [12.3, 27.6] | pending |
| karpo-4b/task_category | exploratory | 17.1% [13.8, 20.8] | 76.5% [72.3, 80.6] | 14.4% [10.9, 17.5] | 38.1% [32.6, 43.3] | 0.449 | 23.0% [14.8, 32.7] | pending |
| otel-26b/pair_choice | exploratory | 13.0% [10.6, 15.8] | 75.8% [71.5, 80.0] | 11.7% [9.7, 14.0] | 39.9% [33.8, 45.9] | 0.461 | 7.5% [6.0, 9.3] | pending |
| otel-26b/direct_choice | exploratory | 8.2% [6.6, 10.2] | 86.4% [82.7, 89.9] | 23.0% [16.4, 29.8] | 62.1% [56.4, 66.5] | 0.586 | 6.8% [5.4, 8.4] | pending |
| otel-26b/task_category | exploratory | 0.1% [-0.0, 0.4] | 99.8% [99.4, 100.0] | 8.3% [6.3, 9.9] | 26.3% [22.9, 30.6] | 0.369 | 0.1% [-0.0, 0.2] | pending |
| random-features | self-check | 16.5% [13.2, 20.1] | 81.4% [77.5, 85.1] | 17.2% [14.4, 20.4] | 44.7% [40.0, 49.4] | 0.481 | 10.5% [7.4, 14.5] | pending |
| oracle | bound | — | — | 67.6% [64.2, 70.6] | 85.2% [83.6, 86.5] | 0.851 | — | — |
| random | baseline | — | — | 19.2% [19.1, 19.2] | 47.9% [47.8, 48.1] | 0.500 | — | — |

Always-cheap quality 0.094, always-strong quality 0.666, always-cheap cost 4.1% of always-strong ($0.01513/request).


## Luna sample (exploratory, unfitted, n=3) sample of 3 items: too small for any conclusion

| router | CPT(80%) / always-strong | AUC |
|---|---|---|
| bert-ft | 0.192515 | 0.911753 |
| bge | 0.192515 | 0.911753 |
| features | 0.888502 | 0.201957 |
| karpo-4b/difficulty_score | 0.192515 | 0.911753 |
| karpo-4b/direct_choice | 0.192515 | 0.911753 |
| karpo-4b/direct_noul | 0.192515 | 0.911753 |
| karpo-4b/direct_score | 0.192515 | 0.911753 |
| karpo-4b/narrow_score | 0.192515 | 0.911753 |
| karpo-4b/nine | 0.192515 | 0.911753 |
| karpo-4b/pair_choice | 0.192515 | 0.911753 |
| karpo-4b/task_category | 0.192515 | 0.911753 |
| openai-luna | 0.889753 | 0.202215 |
| otel-26b/difficulty_score | 0.304013 | 0.798043 |
| otel-26b/direct_choice | 0.192515 | 0.911753 |
| otel-26b/direct_noul | 0.304013 | 0.798043 |
| otel-26b/direct_score | 0.304013 | 0.798043 |
| otel-26b/narrow_score | 0.192515 | 0.911753 |
| otel-26b/nine | 0.192515 | 0.911753 |
| otel-26b/pair_choice | 0.192515 | 0.911753 |
| otel-26b/task_category | 0.192515 | 0.911753 |
| random-features | 1.0 | 0.088247 |
| sr | 0.192515 | 0.911753 |

Checks: curve_ends_are_always_cheap_and_always_strong: pass; every_router_at_most_always_strong_cost: pass; features_joined_by_id_same_test_ids_every_router: pass (469 test ids, 21 routers); labels_match_raw_records: pass (2348 of 2348 items); oracle_beats_every_router_cpt80: pass; random_features_indistinguishable_from_random: pass (cpt80 - random, 90% CI [-0.012946, 0.047463]); splits_disjoint_dedup_before_split: pass; thresholds_and_l2_from_validation_only: pass (fit_scores/threshold never see test)
