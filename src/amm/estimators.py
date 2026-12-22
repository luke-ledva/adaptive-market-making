"""Estimators for the adaptive controllers (DESIGN.md section 5), vectorised over paths.

Estimates are updated once per quote block (every R_q steps). Within a block the quoted distance on each side is
fixed, so the Bernoulli trials of that block share one success probability and reduce to two counts.
"""
from __future__ import annotations

import numpy as np
from numpy.typing import NDArray
from scipy.special import gammaln  # type: ignore[import-untyped]

FloatArray = NDArray[np.float64]

# Grid for the forgetting-weighted log-likelihood over (log A, log k). Spacing 0.25 in both axes.
GRID_N = 7
GRID_H = 0.25
LA0 = float(np.log(140.0))
LK0 = float(np.log(1.5))
LA_AXIS = LA0 + GRID_H * (np.arange(GRID_N) - GRID_N // 2)
LK_AXIS = LK0 + GRID_H * (np.arange(GRID_N) - GRID_N // 2)
LA_FLAT = np.repeat(LA_AXIS, GRID_N)
LK_FLAT = np.tile(LK_AXIS, GRID_N)

# 3x3 neighbourhood design matrix for a quadratic fit (6 coefficients, 9 points).
_OFFS = np.array([(dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)])
_X, _Y = _OFFS[:, 0].astype(float), _OFFS[:, 1].astype(float)
_D = np.column_stack([np.ones(9), _X, _Y, _X**2, _X * _Y, _Y**2])
_PINV = np.linalg.pinv(_D)  # (6, 9)


def block_loglik(delta: FloatArray, n_trials: FloatArray, n_success: FloatArray, dt: float) -> FloatArray:
    """Per-path, per-grid-point Bernoulli log-likelihood of a block with fixed quoted distance ``delta``.

    With u = A·exp(−k·delta)·dt and p = 1 − exp(−u): ll = y·log p + (n − y)·log(1 − p) = y·log(−expm1(−u)) − (n − y)·u.
    Blocks with no active trial contribute zero.
    """
    active = n_trials > 0
    d = np.where(np.isfinite(delta), delta, 0.0)
    logu = LA_FLAT[None, :] + np.log(dt) - np.exp(LK_FLAT)[None, :] * d[:, None]
    u = np.exp(logu)
    logp = np.log(-np.expm1(-u) + 1e-300)
    ll = n_success[:, None] * logp - (n_trials - n_success)[:, None] * u
    return np.where(active[:, None], ll, 0.0)


def fit_surface(surface: FloatArray) -> tuple[FloatArray, FloatArray, FloatArray, FloatArray, FloatArray]:
    """Maximise the accumulated surface over (log A, log k) with a local quadratic refinement.

    Returns (logA_hat, logk_hat, var_logA, var_logk, cov) with the covariance taken from the inverse of the fitted
    observed information. Paths where the surface has no interior maximum or the information is not positive
    definite get a wide variance (flagged as unidentified by ``identified`` in the caller).
    """
    flat = np.argmax(surface, axis=1)
    i, j = flat // GRID_N, flat % GRID_N
    interior = (i >= 1) & (i <= GRID_N - 2) & (j >= 1) & (j <= GRID_N - 2)
    ic = np.clip(i, 1, GRID_N - 2)
    jc = np.clip(j, 1, GRID_N - 2)
    rows = (ic[:, None] + _OFFS[None, :, 0]) * GRID_N + (jc[:, None] + _OFFS[None, :, 1])
    vals = np.take_along_axis(surface, rows, axis=1)  # (n, 9)
    coef = vals @ _PINV.T  # (n, 6): c0, c1, c2 (gradient), c3, c4, c5 (quadratic)
    g = coef[:, 1:3]
    a = -2.0 * coef[:, 3]
    b = -coef[:, 4]
    d = -2.0 * coef[:, 5]
    det = a * d - b * b
    posdef = interior & (a > 0) & (det > 0)
    safe_det = np.where(posdef, det, 1.0)
    # vertex in grid units: x = Info^{-1} g, Info = [[a, b], [b, d]]
    x1 = (d * g[:, 0] - b * g[:, 1]) / safe_det
    x2 = (-b * g[:, 0] + a * g[:, 1]) / safe_det
    x1 = np.clip(x1, -1.0, 1.0)
    x2 = np.clip(x2, -1.0, 1.0)
    la_grid = LA_AXIS[ic] + 0.0
    lk_grid = LK_AXIS[jc] + 0.0
    la_hat = np.where(posdef, la_grid + GRID_H * x1, LA_AXIS[i])
    lk_hat = np.where(posdef, lk_grid + GRID_H * x2, LK_AXIS[j])
    # covariance of (logA, logk): inverse of Info in parameter units
    cov_aa = np.where(posdef, d / safe_det, 4.0) / GRID_H**2
    cov_kk = np.where(posdef, a / safe_det, 4.0) / GRID_H**2
    cov_ak = np.where(posdef, -b / safe_det, 0.0) / GRID_H**2
    return (
        np.asarray(la_hat, dtype=np.float64),
        np.asarray(lk_hat, dtype=np.float64),
        np.asarray(cov_aa, dtype=np.float64),
        np.asarray(cov_kk, dtype=np.float64),
        np.stack([cov_aa, cov_ak, cov_kk], axis=1).astype(np.float64),
    )


def normal_gamma_predictive(
    z: FloatArray, mu: FloatArray, kap: FloatArray, alpha: FloatArray, beta: FloatArray
) -> FloatArray:
    """Student-t predictive log density for the Normal-Gamma model, elementwise over run lengths."""
    df = 2.0 * alpha
    scale2 = beta * (kap + 1.0) / (alpha * kap)
    return np.asarray(
        gammaln((df + 1.0) / 2.0)
        - gammaln(df / 2.0)
        - 0.5 * np.log(df * np.pi * scale2)
        - (df + 1.0) / 2.0 * np.log1p((z - mu) ** 2 / (df * scale2)),
        dtype=np.float64,
    )
