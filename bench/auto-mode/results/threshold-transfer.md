# Threshold transfer (exploratory)

Each cut is set on three datasets and scored on the other three, over all 20 directions. `raw`: P(frontier) >= 0.5 on the direct question, unfitted. `fitted`: the cost-aware score's threshold that recovers 80% of the gap on the fit half. `quantile`: the same strong share as `fitted` on the fit half, taken as the top q of the scoring half's scores. Target share: the strong share on the fit half. Range: min to max over directions. The traffic source is pending.

| router | method | saving vs always-strong, mean (range) | gap recovered, mean (range) | realized − target strong share, mean (max abs) |
|---|---|---|---|---|
| karpo-4b/nine | raw | 24% (10 to 38) | 70% (54 to 99) | +0 pts (31) |
| karpo-4b/nine | fitted | 66% (19 to 95) | 37% (4 to 91) | -33 pts (68) |
| karpo-4b/nine | quantile | 33% (12 to 65) | 70% (47 to 84) | -0 pts (0) |
| otel-26b/nine | raw | 11% (1 to 17) | 91% (83 to 104) | +0 pts (29) |
| otel-26b/nine | fitted | 60% (31 to 97) | 46% (3 to 83) | -26 pts (64) |
| otel-26b/nine | quantile | 35% (19 to 55) | 73% (45 to 86) | -0 pts (0) |
| sr | fitted | 49% (15 to 92) | 53% (7 to 85) | -21 pts (63) |
| sr | quantile | 31% (16 to 98) | 71% (0 to 87) | -4 pts (83) |
| bge | fitted | 47% (8 to 79) | 54% (21 to 92) | -19 pts (52) |
| bge | quantile | 27% (18 to 48) | 75% (54 to 85) | -0 pts (0) |
