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
| Dataset only | 10.0% | 19.6% [7.1, 26.2] | 5.4% [1.8, 8.1] | 96.0% [93.3, 100.3] | 100% | ok |
| Dataset only | 5.0% | 0.0% [0.0, 8.5] | 0.0% [0.0, 3.2] | 100.0% [98.2, 100.0] | 100% | ok |
| Dataset only | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| Dataset only | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| Random | 10.0% | 11.7% [5.5, 18.3] | 7.2% [3.2, 10.5] | 93.3% [90.2, 97.2] | 92% | unresolved |
| Random | 5.0% | 4.2% [1.2, 8.6] | 2.9% [0.6, 5.3] | 97.3% [95.2, 99.5] | 94% | unresolved |
| Random | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| Random | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| Oracle | 10.0% | 60.9% | 0.0% | 104.8% | — | bound |
| Oracle | 5.0% | 60.9% | 0.0% | 104.8% | — | bound |
| Oracle | 1.0% | 60.9% | 0.0% | 104.8% | — | bound |
| Oracle | 0.1% | 60.9% | 0.0% | 104.8% | — | bound |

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
| Dataset only | 10.0% | 20.0% [10.6, 24.1] | 4.4% [1.9, 5.7] | 96.7% [95.4, 99.1] | 100% | ok |
| Dataset only | 5.0% | 8.3% [0.0, 17.9] | 1.9% [0.0, 4.4] | 98.8% [96.4, 100.0] | 98% | ok |
| Dataset only | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| Dataset only | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| Random | 10.0% | 31.2% [15.9, 40.7] | 7.5% [3.6, 10.0] | 94.1% [91.1, 97.3] | 95% | ok |
| Random | 5.0% | 8.7% [4.0, 20.6] | 2.4% [0.9, 5.3] | 98.1% [95.4, 99.3] | 92% | unresolved |
| Random | 1.0% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not reached |
| Random | 0.1% | 0.0% [0.0, 0.0] | 0.0% [0.0, 0.0] | 100.0% [100.0, 100.0] | 100% | not resolvable |
| Oracle | 10.0% | 64.4% | 0.0% | 103.7% | — | bound |
| Oracle | 5.0% | 64.4% | 0.0% | 103.7% | — | bound |
| Oracle | 1.0% | 64.4% | 0.0% | 103.7% | — | bound |
| Oracle | 0.1% | 64.4% | 0.0% | 103.7% | — | bound |

