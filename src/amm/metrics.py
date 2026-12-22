"""Performance metrics for terminal P&L samples."""
from __future__ import annotations

import numpy as np
from numpy.typing import NDArray
from scipy.special import logsumexp  # type: ignore[import-untyped]

FloatArray = NDArray[np.float64]


def certainty_equivalent(pnl: FloatArray, gamma: float) -> float:
    """CE = -(1/gamma) ln E[exp(-gamma * PnL)] under CARA utility, computed stably with log-sum-exp."""
    n = pnl.shape[0]
    value: float = float(logsumexp(-gamma * pnl))
    return float(-(value - np.log(n)) / gamma)


def risk_adjusted(pnl: FloatArray, gamma: float) -> float:
    """RA = mean(PnL) - (gamma/2) * Var(PnL): the primary outcome (DESIGN.md section 6.1)."""
    return float(np.mean(pnl) - 0.5 * gamma * np.var(pnl, ddof=1))


def expected_shortfall(pnl: FloatArray, level: float) -> float:
    """Mean of the worst ``level`` fraction of P&L outcomes."""
    k = max(1, int(np.ceil(level * pnl.shape[0])))
    return float(np.mean(np.sort(pnl)[:k]))


def paired_bootstrap(
    fn_a: FloatArray,
    fn_b: FloatArray,
    statistic: str,
    gamma: float,
    n_boot: int = 2000,
    seed: int = 0,
) -> tuple[float, float, float]:
    """Point estimate and 95% percentile CI of stat(A) - stat(B), resampling path indices jointly.

    ``statistic`` is "ra" or "ce". The resampling keeps the pairing of paths, so the interval reflects paired variation.
    """
    if fn_a.shape != fn_b.shape:
        raise ValueError("paired samples must have the same length")
    if statistic == "ra":
        def fn(x: FloatArray) -> float:
            return risk_adjusted(x, gamma)
    elif statistic == "ce":
        def fn(x: FloatArray) -> float:
            return certainty_equivalent(x, gamma)
    else:
        raise ValueError("statistic must be 'ra' or 'ce'")
    point = fn(fn_a) - fn(fn_b)
    rng = np.random.default_rng(seed)
    n = fn_a.shape[0]
    draws = np.empty(n_boot)
    for b in range(n_boot):
        idx = rng.integers(0, n, n)
        draws[b] = fn(fn_a[idx]) - fn(fn_b[idx])
    return float(point), float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))
