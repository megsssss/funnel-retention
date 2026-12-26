from math import ceil, sqrt
from statistics import NormalDist

def sample_size(p1: float, p2: float, alpha=0.05, power=0.8) -> int:
    """Per-arm sample size, two-sided two-proportion z-test."""
    if not (0 < p1 < 1 and 0 < p2 < 1) or p1 == p2:
        raise ValueError("rates must be different and strictly between 0 and 1")
    z_a, z_b = NormalDist().inv_cdf(1 - alpha / 2), NormalDist().inv_cdf(power)
    pbar = (p1 + p2) / 2
    n = (z_a * sqrt(2 * pbar * (1 - pbar)) + z_b * sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2 / (p1 - p2) ** 2
    return ceil(n)

def diff_ci(x1, n1, x2, n2, z=1.96):
    """p1 - p2 with a normal-approximation 95% interval."""
    p1, p2 = x1 / n1, x2 / n2
    se = sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)
    return p1 - p2, p1 - p2 - z * se, p1 - p2 + z * se
