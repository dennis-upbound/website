"""Exact binomial (Clopper-Pearson) one-sided upper bound, without scipy."""
import math


def binom_cdf(k: int, n: int, p: float) -> float:
    if p <= 0: return 1.0
    if p >= 1: return 0.0 if k < n else 1.0
    lp, lq = math.log(p), math.log1p(-p)
    return min(1.0, sum(math.exp(math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1) + i * lp + (n - i) * lq)
                        for i in range(k + 1)))


def cp_upper(k: int, n: int, conf: float = 0.95) -> float:
    """The p at which P(X <= k | n, p) = 1 - conf: the one-sided `conf` upper bound on k/n (1 when k == n or n == 0)."""
    if n == 0 or k >= n: return 1.0
    lo, hi = k / n, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if binom_cdf(k, n, mid) > 1 - conf else (lo, mid)
    return hi
