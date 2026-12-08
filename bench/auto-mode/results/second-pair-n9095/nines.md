# Saving by quality target (exploratory)

Regression rate: of the items the strong model passes, the share the router fails. Arenahard is left out (judge ties). Each cut is the cheapest whose Clopper-Pearson **95% upper bound** on validation regression is under the target; savings and regression rates carry **90% refit-bootstrap intervals**. "Holds": share of bootstrap draws whose out-of-bag regression rate meets the target. Statuses: not resolvable (fewer than 3/target strong-passing items), not reached (only all-to-strong meets the bound), unresolved (the 90% interval crosses the target).

## second pair: deepseek-v3.1-terminus -> gpt-5, n=9095, strong passes 4351

| router | target regression | saving vs always-strong | regression rate | net quality vs strong | holds | status |
|---|---|---|---|---|---|---|
| OTel-2.0-Decision-26B-A4B | 10.0% | 42.0% [35.7, 48.1] | 8.0% [6.3, 10.3] | 94.2% [92.1, 95.7] | 92% | unresolved |
| OTel-2.0-Decision-26B-A4B | 5.0% | 24.1% [18.0, 29.6] | 3.9% [2.4, 5.3] | 97.4% [96.1, 98.6] | 92% | unresolved |
| OTel-2.0-Decision-26B-A4B | 1.0% | 3.0% [0.9, 5.8] | 0.4% [0.1, 0.9] | 100.0% [99.5, 100.2] | 96% | ok |
| OTel-2.0-Decision-26B-A4B | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| karpo-decision 4B | 10.0% | 37.6% [30.3, 44.9] | 8.3% [6.1, 10.0] | 93.7% [92.2, 95.7] | 94% | unresolved |
| karpo-decision 4B | 5.0% | 18.4% [15.3, 24.6] | 3.4% [2.4, 5.1] | 97.6% [96.2, 98.6] | 93% | unresolved |
| karpo-decision 4B | 1.0% | 4.0% [1.3, 7.0] | 0.6% [0.1, 1.0] | 99.6% [99.3, 100.0] | 94% | unresolved |
| karpo-decision 4B | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| Semantic Router classifier | 10.0% | 42.0% [35.4, 47.3] | 8.1% [6.3, 10.0] | 95.0% [93.4, 96.7] | 95% | ok |
| Semantic Router classifier | 5.0% | 23.0% [14.0, 28.1] | 3.8% [2.3, 4.9] | 97.8% [96.8, 99.1] | 96% | ok |
| Semantic Router classifier | 1.0% | 2.3% [0.6, 4.6] | 0.5% [0.1, 0.8] | 99.8% [99.5, 100.1] | 98% | ok |
| Semantic Router classifier | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| BGE embedding | 10.0% | 40.4% [32.4, 45.1] | 8.7% [6.3, 10.3] | 94.5% [93.0, 96.7] | 93% | unresolved |
| BGE embedding | 5.0% | 20.8% [14.8, 26.9] | 3.7% [2.4, 5.3] | 98.0% [96.7, 99.1] | 92% | unresolved |
| BGE embedding | 1.0% | 1.8% [0.6, 4.5] | 0.3% [0.1, 1.0] | 100.0% [99.6, 100.3] | 94% | unresolved |
| BGE embedding | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| Prompt features | 10.0% | 34.3% [27.6, 42.4] | 8.1% [6.4, 10.3] | 94.6% [92.5, 96.4] | 93% | unresolved |
| Prompt features | 5.0% | 15.4% [12.8, 18.0] | 3.6% [2.5, 4.8] | 98.6% [97.4, 99.7] | 98% | ok |
| Prompt features | 1.0% | 3.3% [0.4, 5.7] | 0.5% [0.1, 1.0] | 100.4% [100.0, 100.8] | 96% | ok |
| Prompt features | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| OTel-2.0-Decision-26B-A4B through chat completions | 10.0% | 25.7% [23.0, 30.0] | 7.7% [6.5, 9.8] | 93.5% [91.5, 94.8] | 96% | ok |
| OTel-2.0-Decision-26B-A4B through chat completions | 5.0% | 13.2% [10.3, 16.7] | 3.6% [2.4, 5.0] | 97.2% [95.8, 98.2] | 95% | ok |
| OTel-2.0-Decision-26B-A4B through chat completions | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 98% | ok |
| OTel-2.0-Decision-26B-A4B through chat completions | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| Dataset only | 10.0% | 35.3% [24.6, 37.2] | 6.9% [3.4, 7.8] | 96.2% [95.0, 99.4] | 100% | ok |
| Dataset only | 5.0% | 22.9% [17.0, 25.7] | 3.1% [1.9, 3.9] | 99.4% [98.3, 100.2] | 100% | ok |
| Dataset only | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | ok |
| Dataset only | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| OTel-2.0-Decision-26B-A4B + dataset | 10.0% | 46.1% [40.0, 52.2] | 8.3% [6.5, 10.2] | 95.2% [93.3, 97.0] | 92% | unresolved |
| OTel-2.0-Decision-26B-A4B + dataset | 5.0% | 26.2% [20.7, 30.4] | 3.8% [2.5, 4.9] | 97.7% [96.9, 99.0] | 96% | ok |
| OTel-2.0-Decision-26B-A4B + dataset | 1.0% | 3.8% [1.4, 6.4] | 0.5% [0.1, 1.0] | 99.9% [99.5, 100.2] | 94% | unresolved |
| OTel-2.0-Decision-26B-A4B + dataset | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| karpo-decision 4B + dataset | 10.0% | 45.8% [39.7, 53.0] | 7.9% [6.5, 10.3] | 95.5% [93.1, 96.9] | 92% | unresolved |
| karpo-decision 4B + dataset | 5.0% | 26.1% [20.4, 30.2] | 4.0% [2.6, 5.0] | 97.4% [96.7, 98.8] | 94% | unresolved |
| karpo-decision 4B + dataset | 1.0% | 2.6% [1.0, 5.3] | 0.4% [0.1, 1.0] | 99.7% [99.2, 100.1] | 96% | ok |
| karpo-decision 4B + dataset | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| Semantic Router classifier + dataset | 10.0% | 43.5% [36.8, 49.4] | 8.3% [6.2, 10.1] | 95.0% [93.4, 96.8] | 94% | unresolved |
| Semantic Router classifier + dataset | 5.0% | 23.4% [14.8, 29.3] | 3.7% [2.4, 5.0] | 98.0% [96.8, 99.2] | 94% | unresolved |
| Semantic Router classifier + dataset | 1.0% | 3.2% [0.6, 5.0] | 0.6% [0.1, 0.8] | 99.8% [99.6, 100.1] | 98% | ok |
| Semantic Router classifier + dataset | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| BGE embedding + dataset | 10.0% | 42.7% [35.2, 47.6] | 8.6% [6.4, 10.5] | 94.9% [92.9, 96.9] | 90% | unresolved |
| BGE embedding + dataset | 5.0% | 24.5% [16.7, 29.5] | 3.9% [2.4, 5.2] | 98.2% [96.9, 99.3] | 93% | unresolved |
| BGE embedding + dataset | 1.0% | 1.6% [0.7, 5.3] | 0.3% [0.1, 1.0] | 100.0% [99.6, 100.3] | 95% | ok |
| BGE embedding + dataset | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| Prompt features + dataset | 10.0% | 43.6% [38.4, 49.7] | 8.1% [6.4, 10.1] | 95.4% [93.4, 97.2] | 94% | unresolved |
| Prompt features + dataset | 5.0% | 26.8% [19.5, 31.4] | 4.0% [2.5, 5.3] | 98.3% [97.3, 99.5] | 92% | unresolved |
| Prompt features + dataset | 1.0% | 2.1% [0.6, 5.1] | 0.2% [0.0, 1.0] | 99.8% [99.2, 100.1] | 96% | ok |
| Prompt features + dataset | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| XGBoost stack | 10.0% | 44.7% [39.5, 52.3] | 8.2% [6.4, 10.2] | 94.7% [92.8, 96.6] | 92% | unresolved |
| XGBoost stack | 5.0% | 27.5% [20.4, 31.1] | 4.0% [2.7, 5.0] | 97.4% [96.5, 98.7] | 96% | ok |
| XGBoost stack | 1.0% | 4.5% [1.1, 7.8] | 0.6% [0.1, 1.0] | 99.8% [99.5, 100.2] | 95% | ok |
| XGBoost stack | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| XGBoost stack, no decision models | 10.0% | 41.8% [37.4, 47.2] | 8.0% [6.3, 10.0] | 94.9% [92.9, 96.3] | 94% | unresolved |
| XGBoost stack, no decision models | 5.0% | 25.6% [20.9, 29.7] | 3.6% [2.6, 4.9] | 97.8% [96.6, 98.8] | 96% | ok |
| XGBoost stack, no decision models | 1.0% | 4.7% [0.5, 7.2] | 0.6% [0.1, 0.8] | 99.4% [99.2, 100.1] | 98% | ok |
| XGBoost stack, no decision models | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| Logistic stack | 10.0% | 46.4% [39.6, 52.4] | 8.5% [6.4, 10.3] | 94.6% [93.0, 96.4] | 92% | unresolved |
| Logistic stack | 5.0% | 26.1% [19.9, 31.9] | 3.8% [2.6, 5.1] | 97.5% [96.4, 98.5] | 94% | unresolved |
| Logistic stack | 1.0% | 4.5% [1.0, 6.2] | 0.5% [0.1, 0.9] | 99.8% [99.4, 100.2] | 96% | ok |
| Logistic stack | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| Random | 10.0% | 15.6% [11.8, 19.4] | 7.5% [6.0, 10.4] | 94.0% [91.7, 95.4] | 92% | unresolved |
| Random | 5.0% | 6.4% [4.6, 9.3] | 3.5% [2.3, 5.0] | 97.1% [95.8, 98.4] | 94% | unresolved |
| Random | 1.0% | 0.7% [0.1, 1.7] | 0.5% [0.1, 0.9] | 99.5% [99.3, 100.0] | 98% | ok |
| Random | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| karpo 4B, probe | 10.0% | 36.5% [28.7, 42.0] | 8.0% [6.3, 10.1] | 94.7% [92.5, 96.2] | 92% | unresolved |
| karpo 4B, probe | 5.0% | 15.3% [10.2, 20.2] | 3.7% [2.4, 5.0] | 97.9% [96.5, 99.0] | 94% | unresolved |
| karpo 4B, probe | 1.0% | 1.1% [0.2, 3.9] | 0.3% [0.1, 1.1] | 99.8% [99.2, 100.0] | 93% | unresolved |
| karpo 4B, probe | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| Qwen3-0.6B, trained on outcomes | 10.0% | 25.8% [20.7, 27.4] | 8.5% [6.3, 10.3] | 95.4% [94.2, 97.9] | 92% | unresolved |
| Qwen3-0.6B, trained on outcomes | 5.0% | 13.2% [8.9, 15.5] | 4.0% [2.3, 5.2] | 99.0% [97.5, 99.9] | 91% | unresolved |
| Qwen3-0.6B, trained on outcomes | 1.0% | 1.4% [0.7, 4.4] | 0.3% [0.1, 1.0] | 100.0% [99.8, 100.5] | 96% | ok |
| Qwen3-0.6B, trained on outcomes | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| Oracle | 10.0% | 69.5% | 0.0% | 111.4% | — | bound |
| Oracle | 5.0% | 69.5% | 0.0% | 111.4% | — | bound |
| Oracle | 1.0% | 69.5% | 0.0% | 111.4% | — | bound |
| Oracle | 0.1% | 69.5% | 0.0% | 111.4% | — | bound |
| Cascade, upper bound: perfect verifier | 10.0% | 17.0% | 0.0% | 111.4% | — | bound |
| Cascade, upper bound: perfect verifier | 5.0% | 17.0% | 0.0% | 111.4% | — | bound |
| Cascade, upper bound: perfect verifier | 1.0% | 17.0% | 0.0% | 111.4% | — | bound |
| Cascade, upper bound: perfect verifier | 0.1% | 17.0% | 0.0% | 111.4% | — | bound |

