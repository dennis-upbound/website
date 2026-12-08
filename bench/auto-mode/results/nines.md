# Saving by quality target (exploratory)

Regression rate: of the items the strong model passes, the share the router fails. Arenahard is left out (judge ties). Each cut is the cheapest whose Clopper-Pearson **95% upper bound** on validation regression is under the target; savings and regression rates carry **90% refit-bootstrap intervals**. "Holds": share of bootstrap draws whose out-of-bag regression rate meets the target. Statuses: not resolvable (fewer than 3/target strong-passing items), not reached (only all-to-strong meets the bound), unresolved (the 90% interval crosses the target).

## frozen pair: Qwen2.5-Coder-7B-Instruct -> gpt-5-chat, n=1598, strong passes 1044

| router | target regression | saving vs always-strong | regression rate | net quality vs strong | holds | status |
|---|---|---|---|---|---|---|
| OTel-2.0-Decision-26B-A4B | 10.0% | 29.8% [18.7, 38.0] | 6.6% [2.9, 9.5] | 93.9% [91.4, 97.4] | 97% | ok |
| OTel-2.0-Decision-26B-A4B | 5.0% | 12.6% [3.8, 22.4] | 2.0% [0.5, 4.5] | 98.2% [95.8, 99.7] | 97% | ok |
| OTel-2.0-Decision-26B-A4B | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| OTel-2.0-Decision-26B-A4B | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| karpo-decision 4B | 10.0% | 31.5% [19.1, 38.6] | 6.8% [3.4, 9.6] | 94.5% [91.9, 97.3] | 96% | ok |
| karpo-decision 4B | 5.0% | 12.5% [5.9, 23.6] | 1.8% [0.5, 5.0] | 98.6% [95.6, 99.5] | 95% | unresolved |
| karpo-decision 4B | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| karpo-decision 4B | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| Semantic Router classifier | 10.0% | 25.8% [12.8, 32.7] | 6.9% [3.1, 10.1] | 94.0% [91.4, 97.7] | 94% | unresolved |
| Semantic Router classifier | 5.0% | 9.8% [3.0, 15.9] | 2.1% [0.3, 4.5] | 98.4% [96.2, 100.0] | 98% | ok |
| Semantic Router classifier | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| Semantic Router classifier | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| BGE embedding | 10.0% | 24.8% [13.7, 32.3] | 6.8% [3.3, 10.1] | 94.4% [91.5, 97.5] | 94% | unresolved |
| BGE embedding | 5.0% | 13.2% [3.6, 19.8] | 2.8% [0.5, 5.6] | 97.8% [95.5, 99.7] | 94% | unresolved |
| BGE embedding | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| BGE embedding | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| Prompt features | 10.0% | 23.7% [12.4, 30.4] | 7.5% [2.9, 10.1] | 95.3% [93.0, 99.2] | 94% | unresolved |
| Prompt features | 5.0% | 10.5% [3.0, 16.7] | 3.3% [0.5, 5.2] | 98.4% [97.1, 100.3] | 94% | unresolved |
| Prompt features | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| Prompt features | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| OTel-2.0-Decision-26B-A4B through chat completions | 10.0% | 28.4% [16.1, 33.9] | 6.9% [3.0, 9.4] | 93.6% [91.0, 97.2] | 96% | ok |
| OTel-2.0-Decision-26B-A4B through chat completions | 5.0% | 9.3% [3.1, 18.9] | 2.1% [0.5, 4.4] | 98.0% [95.8, 99.5] | 98% | ok |
| OTel-2.0-Decision-26B-A4B through chat completions | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| OTel-2.0-Decision-26B-A4B through chat completions | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| Dataset only | 10.0% | 19.6% [7.1, 26.2] | 5.4% [1.8, 8.1] | 96.0% [93.3, 100.3] | 100% | ok |
| Dataset only | 5.0% | 0.0% [0.0, 8.5] | 0.0% [0.0, 3.2] | 100.0% [98.2, 100.0] | 100% | ok |
| Dataset only | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| Dataset only | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| OTel-2.0-Decision-26B-A4B + dataset | 10.0% | 35.5% [19.6, 40.2] | 7.6% [2.8, 10.1] | 93.8% [91.6, 98.5] | 94% | unresolved |
| OTel-2.0-Decision-26B-A4B + dataset | 5.0% | 12.8% [7.1, 23.6] | 2.0% [0.5, 4.8] | 98.2% [95.7, 99.7] | 96% | ok |
| OTel-2.0-Decision-26B-A4B + dataset | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| OTel-2.0-Decision-26B-A4B + dataset | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| karpo-decision 4B + dataset | 10.0% | 29.3% [19.9, 41.2] | 5.6% [3.2, 10.0] | 95.9% [91.6, 97.9] | 95% | unresolved |
| karpo-decision 4B + dataset | 5.0% | 11.6% [6.2, 23.9] | 1.9% [0.5, 4.6] | 98.4% [96.0, 99.7] | 98% | ok |
| karpo-decision 4B + dataset | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| karpo-decision 4B + dataset | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| Semantic Router classifier + dataset | 10.0% | 24.4% [13.1, 33.4] | 6.2% [2.8, 10.5] | 94.6% [90.9, 98.0] | 94% | unresolved |
| Semantic Router classifier + dataset | 5.0% | 9.7% [3.1, 16.9] | 2.1% [0.5, 4.7] | 98.4% [96.0, 100.0] | 96% | ok |
| Semantic Router classifier + dataset | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| Semantic Router classifier + dataset | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| BGE embedding + dataset | 10.0% | 26.0% [14.1, 34.0] | 6.3% [3.2, 10.3] | 95.0% [91.4, 97.7] | 94% | unresolved |
| BGE embedding + dataset | 5.0% | 13.0% [3.8, 19.5] | 2.4% [0.5, 5.3] | 98.3% [95.5, 99.7] | 94% | unresolved |
| BGE embedding + dataset | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| BGE embedding + dataset | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| Prompt features + dataset | 10.0% | 23.2% [16.0, 36.1] | 6.1% [3.0, 9.8] | 95.7% [92.4, 98.1] | 96% | ok |
| Prompt features + dataset | 5.0% | 10.8% [3.4, 17.3] | 2.8% [0.5, 4.8] | 97.5% [95.7, 99.5] | 96% | ok |
| Prompt features + dataset | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| Prompt features + dataset | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| XGBoost stack | 10.0% | 34.0% [20.4, 42.8] | 6.6% [3.3, 9.9] | 94.3% [91.2, 97.0] | 95% | ok |
| XGBoost stack | 5.0% | 17.4% [6.3, 24.2] | 2.4% [0.8, 4.8] | 98.0% [95.5, 99.5] | 96% | ok |
| XGBoost stack | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| XGBoost stack | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| XGBoost stack, no decision models | 10.0% | 27.5% [16.0, 33.2] | 7.2% [3.6, 9.5] | 93.4% [91.5, 96.7] | 96% | ok |
| XGBoost stack, no decision models | 5.0% | 9.4% [3.9, 17.6] | 1.9% [0.7, 4.2] | 98.2% [95.9, 99.4] | 98% | ok |
| XGBoost stack, no decision models | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| XGBoost stack, no decision models | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| Logistic stack | 10.0% | 36.5% [20.0, 42.1] | 7.4% [2.9, 10.8] | 94.3% [91.2, 97.9] | 91% | unresolved |
| Logistic stack | 5.0% | 14.0% [6.5, 24.3] | 1.7% [0.5, 5.1] | 98.9% [95.5, 99.7] | 94% | unresolved |
| Logistic stack | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| Logistic stack | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| Random | 10.0% | 11.7% [5.5, 18.3] | 7.2% [3.2, 10.5] | 93.3% [90.2, 97.2] | 92% | unresolved |
| Random | 5.0% | 4.2% [1.2, 8.6] | 2.9% [0.6, 5.3] | 97.3% [95.2, 99.5] | 94% | unresolved |
| Random | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| Random | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| karpo 4B, probe | 10.0% | 20.6% [12.0, 32.2] | 5.7% [3.2, 9.9] | 95.9% [91.2, 98.2] | 96% | ok |
| karpo 4B, probe | 5.0% | 10.3% [3.1, 16.4] | 2.6% [0.5, 4.9] | 98.3% [95.9, 100.0] | 95% | ok |
| karpo 4B, probe | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| karpo 4B, probe | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| Qwen3-0.6B, trained on outcomes | 10.0% | 12.9% [9.7, 21.1] | 5.5% [3.1, 10.6] | 96.9% [91.4, 99.5] | 90% | unresolved |
| Qwen3-0.6B, trained on outcomes | 5.0% | 6.7% [3.5, 12.3] | 2.0% [0.5, 5.5] | 99.9% [96.3, 100.8] | 92% | unresolved |
| Qwen3-0.6B, trained on outcomes | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| Qwen3-0.6B, trained on outcomes | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| Oracle | 10.0% | 60.9% | 0.0% | 104.8% | — | bound |
| Oracle | 5.0% | 60.9% | 0.0% | 104.8% | — | bound |
| Oracle | 1.0% | 60.9% | 0.0% | 104.8% | — | bound |
| Oracle | 0.1% | 60.9% | 0.0% | 104.8% | — | bound |
| Cascade, upper bound: perfect verifier | 10.0% | 18.2% | 0.0% | 104.8% | — | bound |
| Cascade, upper bound: perfect verifier | 5.0% | 18.2% | 0.0% | 104.8% | — | bound |
| Cascade, upper bound: perfect verifier | 1.0% | 18.2% | 0.0% | 104.8% | — | bound |
| Cascade, upper bound: perfect verifier | 0.1% | 18.2% | 0.0% | 104.8% | — | bound |

## second pair: deepseek-v3.1-terminus -> gpt-5, n=1434, strong passes 1229

| router | target regression | saving vs always-strong | regression rate | net quality vs strong | holds | status |
|---|---|---|---|---|---|---|
| OTel-2.0-Decision-26B-A4B | 10.0% | 51.3% [25.8, 58.9] | 9.2% [3.7, 10.6] | 92.3% [91.3, 97.2] | 92% | unresolved |
| OTel-2.0-Decision-26B-A4B | 5.0% | 23.7% [7.8, 32.5] | 3.8% [0.7, 5.2] | 96.6% [95.7, 99.6] | 94% | unresolved |
| OTel-2.0-Decision-26B-A4B | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| OTel-2.0-Decision-26B-A4B | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| karpo-decision 4B | 10.0% | 40.0% [23.6, 50.9] | 6.8% [3.6, 10.3] | 94.4% [90.8, 97.5] | 94% | unresolved |
| karpo-decision 4B | 5.0% | 15.5% [7.0, 27.9] | 1.8% [0.9, 5.2] | 98.4% [95.3, 99.6] | 94% | unresolved |
| karpo-decision 4B | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| karpo-decision 4B | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| Semantic Router classifier | 10.0% | 43.3% [23.0, 51.9] | 7.9% [3.4, 11.2] | 93.6% [90.3, 97.5] | 91% | unresolved |
| Semantic Router classifier | 5.0% | 17.2% [7.2, 27.1] | 2.8% [0.9, 4.9] | 97.5% [95.5, 99.6] | 95% | ok |
| Semantic Router classifier | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| Semantic Router classifier | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| BGE embedding | 10.0% | 31.3% [17.5, 44.7] | 6.5% [3.1, 10.3] | 94.6% [90.9, 97.8] | 94% | unresolved |
| BGE embedding | 5.0% | 15.4% [4.4, 22.2] | 2.4% [0.7, 5.1] | 98.1% [95.5, 99.6] | 94% | unresolved |
| BGE embedding | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| BGE embedding | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| Prompt features | 10.0% | 38.9% [23.8, 52.6] | 7.0% [3.7, 10.0] | 94.4% [91.5, 97.4] | 95% | unresolved |
| Prompt features | 5.0% | 13.2% [3.9, 26.5] | 2.8% [0.7, 4.8] | 97.6% [95.8, 99.6] | 96% | ok |
| Prompt features | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| Prompt features | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| OTel-2.0-Decision-26B-A4B through chat completions | 10.0% | 33.1% [17.8, 43.2] | 7.6% [3.5, 10.4] | 93.9% [91.1, 97.5] | 94% | unresolved |
| OTel-2.0-Decision-26B-A4B through chat completions | 5.0% | 14.5% [3.7, 20.7] | 3.5% [0.7, 4.7] | 97.1% [96.0, 99.4] | 96% | ok |
| OTel-2.0-Decision-26B-A4B through chat completions | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| OTel-2.0-Decision-26B-A4B through chat completions | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| Dataset only | 10.0% | 20.0% [10.6, 24.1] | 4.4% [1.9, 5.7] | 96.7% [95.4, 99.1] | 100% | ok |
| Dataset only | 5.0% | 8.3% [0.0, 17.9] | 1.9% [0.0, 4.4] | 98.8% [96.4, 100.0] | 98% | ok |
| Dataset only | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| Dataset only | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| OTel-2.0-Decision-26B-A4B + dataset | 10.0% | 48.7% [25.5, 57.2] | 8.3% [3.5, 11.1] | 92.8% [90.3, 97.4] | 91% | unresolved |
| OTel-2.0-Decision-26B-A4B + dataset | 5.0% | 22.1% [6.8, 33.0] | 3.3% [0.9, 5.2] | 97.0% [95.6, 99.5] | 94% | unresolved |
| OTel-2.0-Decision-26B-A4B + dataset | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| OTel-2.0-Decision-26B-A4B + dataset | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| karpo-decision 4B + dataset | 10.0% | 44.3% [23.6, 53.5] | 7.6% [3.4, 10.7] | 93.7% [90.7, 97.7] | 92% | unresolved |
| karpo-decision 4B + dataset | 5.0% | 19.3% [6.9, 30.1] | 2.9% [0.9, 5.8] | 97.4% [95.0, 99.5] | 90% | unresolved |
| karpo-decision 4B + dataset | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| karpo-decision 4B + dataset | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| Semantic Router classifier + dataset | 10.0% | 42.9% [23.5, 52.1] | 8.0% [3.4, 10.9] | 93.4% [90.6, 97.6] | 90% | unresolved |
| Semantic Router classifier + dataset | 5.0% | 17.6% [7.2, 27.2] | 2.9% [0.9, 5.2] | 97.5% [95.5, 99.6] | 94% | unresolved |
| Semantic Router classifier + dataset | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| Semantic Router classifier + dataset | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| BGE embedding + dataset | 10.0% | 32.5% [17.0, 44.6] | 6.5% [2.8, 10.3] | 94.7% [91.1, 97.8] | 94% | unresolved |
| BGE embedding + dataset | 5.0% | 13.0% [4.1, 22.0] | 2.4% [0.7, 4.9] | 98.1% [95.6, 99.6] | 96% | ok |
| BGE embedding + dataset | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| BGE embedding + dataset | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| Prompt features + dataset | 10.0% | 43.0% [23.3, 50.9] | 7.8% [3.9, 10.3] | 93.8% [91.1, 97.4] | 93% | unresolved |
| Prompt features + dataset | 5.0% | 15.1% [2.9, 26.8] | 3.3% [0.7, 5.1] | 97.4% [95.5, 99.6] | 93% | unresolved |
| Prompt features + dataset | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| Prompt features + dataset | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| XGBoost stack | 10.0% | 47.3% [26.7, 54.9] | 8.1% [3.6, 11.4] | 93.2% [90.0, 97.4] | 90% | unresolved |
| XGBoost stack | 5.0% | 16.1% [6.9, 30.3] | 2.7% [0.7, 4.8] | 97.8% [95.6, 99.6] | 96% | ok |
| XGBoost stack | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| XGBoost stack | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| XGBoost stack, no decision models | 10.0% | 40.4% [20.6, 49.1] | 8.1% [3.7, 10.9] | 93.4% [90.6, 97.2] | 93% | unresolved |
| XGBoost stack, no decision models | 5.0% | 13.8% [4.3, 23.9] | 2.9% [0.9, 4.9] | 97.7% [95.8, 99.6] | 96% | ok |
| XGBoost stack, no decision models | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| XGBoost stack, no decision models | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| Logistic stack | 10.0% | 48.6% [25.6, 57.3] | 8.4% [3.4, 10.4] | 92.8% [90.5, 97.4] | 90% | unresolved |
| Logistic stack | 5.0% | 25.1% [6.9, 33.4] | 3.6% [0.9, 5.7] | 97.2% [95.1, 99.3] | 90% | unresolved |
| Logistic stack | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| Logistic stack | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| Random | 10.0% | 31.2% [15.9, 40.7] | 7.5% [3.6, 10.0] | 94.1% [91.1, 97.3] | 95% | ok |
| Random | 5.0% | 8.7% [4.0, 20.6] | 2.4% [0.9, 5.3] | 98.1% [95.4, 99.3] | 92% | unresolved |
| Random | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| Random | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| karpo 4B, probe | 10.0% | 32.6% [19.9, 50.1] | 7.2% [3.7, 10.8] | 93.8% [91.0, 97.3] | 90% | unresolved |
| karpo 4B, probe | 5.0% | 15.2% [6.0, 25.2] | 3.2% [0.9, 5.6] | 97.4% [95.4, 99.8] | 92% | unresolved |
| karpo 4B, probe | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| karpo 4B, probe | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| Oracle | 10.0% | 64.4% | 0.0% | 103.7% | — | bound |
| Oracle | 5.0% | 64.4% | 0.0% | 103.7% | — | bound |
| Oracle | 1.0% | 64.4% | 0.0% | 103.7% | — | bound |
| Oracle | 0.1% | 64.4% | 0.0% | 103.7% | — | bound |
| Cascade, upper bound: perfect verifier | 10.0% | 33.6% | 0.0% | 103.7% | — | bound |
| Cascade, upper bound: perfect verifier | 5.0% | 33.6% | 0.0% | 103.7% | — | bound |
| Cascade, upper bound: perfect verifier | 1.0% | 33.6% | 0.0% | 103.7% | — | bound |
| Cascade, upper bound: perfect verifier | 0.1% | 33.6% | 0.0% | 103.7% | — | bound |

