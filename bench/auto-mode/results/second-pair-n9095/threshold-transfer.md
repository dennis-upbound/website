# Threshold transfer (exploratory)

Each cut is set on three datasets and scored on the other three, over all 20 directions. `raw`: P(frontier) >= 0.5 on the direct question, unfitted. `fitted`: the cost-aware score's threshold that recovers 80% of the gap on the fit half. `quantile`: the same strong share as `fitted` on the fit half, taken as the top q of the scoring half's scores. Target share: the strong share on the fit half. Range: min to max over directions. The traffic source is pending.

| router | method | saving vs always-strong, mean (range) | gap recovered, mean (range) | realized − target strong share, mean (max abs) |
|---|---|---|---|---|
| karpo-4b/nine | fitted | 63% (7 to 100) | 22% (-3 to 94) | -46 pts (78) |
| karpo-4b/nine | quantile | 20% (4 to 84) | 67% (7 to 97) | -0 pts (0) |
| otel-26b/nine | fitted | 60% (5 to 99) | 45% (-6 to 100) | -25 pts (78) |
| otel-26b/nine | quantile | 37% (0 to 82) | 72% (16 to 100) | +0 pts (24) |
| sr | fitted | 47% (12 to 97) | 39% (2 to 87) | -29 pts (67) |
| sr | quantile | 22% (0 to 84) | 72% (19 to 100) | +0 pts (52) |
| bge | fitted | 33% (1 to 96) | 64% (-1 to 100) | -7 pts (67) |
| bge | quantile | 29% (4 to 88) | 72% (12 to 101) | -0 pts (0) |
