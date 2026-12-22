"""Hypothesis tests H1–H6 (DESIGN.md section 6.3): paired path-index bootstrap, one-sided tests, BH correction."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from scipy.stats import binomtest  # type: ignore[import-untyped]

FloatArray = NDArray[np.float64]


def _ra(x: FloatArray, gamma: float) -> FloatArray:
    """Risk-adjusted P&L along the last axis (bootstrap rows)."""
    return np.asarray(x.mean(axis=-1) - 0.5 * gamma * x.var(axis=-1, ddof=1), dtype=np.float64)


def _es(x: FloatArray, level: float) -> FloatArray:
    k = max(1, int(np.ceil(level * x.shape[-1])))
    return np.asarray(np.sort(x, axis=-1)[..., :k].mean(axis=-1), dtype=np.float64)


def paired_index_bootstrap(
    a: FloatArray, b: FloatArray, stat: str, gamma: float, n_boot: int, seed: int
) -> tuple[FloatArray, float, float]:
    """Bootstrap distribution of stat(a) - stat(b) over joint path indices. Returns (draws, point, n_draws_check)."""
    rng = np.random.default_rng(seed)
    n = a.shape[0]
    idx = rng.integers(0, n, size=(n_boot, n))
    xa = a[idx]
    xb = b[idx]
    if stat == "ra":
        da = _ra(xa, gamma) - _ra(xb, gamma)
        point = float(_ra(a, gamma) - _ra(b, gamma))
    elif stat == "es5":
        da = _es(xa, 0.05) - _es(xb, 0.05)
        point = float(_es(a, 0.05) - _es(b, 0.05))
    elif stat == "mean":
        da = xa.mean(axis=-1) - xb.mean(axis=-1)
        point = float(a.mean() - b.mean())
    else:
        raise ValueError(stat)
    return da, point, float(n_boot)


@dataclass(frozen=True)
class TestResult:
    hid: str
    scenario: str
    comparison: str
    point: float
    ci95: tuple[float, float]
    p_value: float
    threshold: float  # effect size threshold (absolute) for "meaningful", where defined
    supported: bool
    note: str = ""


def one_sided_p(draws: FloatArray, direction: str, null: float = 0.0) -> float:
    """Bootstrap one-sided p-value. direction 'greater' tests H1: diff > null; 'less' tests diff < null."""
    if direction == "greater":
        return float(np.mean(draws <= null))
    return float(np.mean(draws >= null))


def bh_adjust(p: list[float]) -> list[float]:
    """Benjamini–Hochberg adjusted q-values (monotone)."""
    p_arr = np.asarray(p, dtype=float)
    m = p_arr.size
    order = np.argsort(p_arr)
    ranked = p_arr[order] * m / (np.arange(m) + 1)
    q_sorted = np.minimum.accumulate(ranked[::-1])[::-1]
    q = np.empty(m)
    q[order] = np.minimum(q_sorted, 1.0)
    return [float(x) for x in q]


def ci(draws: FloatArray) -> tuple[float, float]:
    return float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))


def sign_test_p(positives: int, total: int) -> float:
    return float(binomtest(positives, total, 0.5, alternative="greater").pvalue)
