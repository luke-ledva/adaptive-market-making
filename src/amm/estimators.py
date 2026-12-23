
"""Estimators for the adaptive controllers (DESIGN.md section 5), vectorised over paths.

Estimates are updated once per quote block (every R_q steps). Within a block the quoted distance on each side is
fixed, so the Bernoulli trials of that block share one success probability and reduce to two counts.
"""
from __future__ import annotations

from dataclasses import dataclass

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



@dataclass(frozen=True)
class Grid:
    """Grid over (log A, log k). ``n`` points per axis with spacing ``h`` centred on the nominal values.

    ``variance`` selects the covariance scaling. "legacy" reproduces the frozen v1 run (divides by h^2, which is
    incorrect; see amendment A6). "corrected" multiplies by h^2 (the grid-unit to parameter-unit conversion).
    """

    n: int = GRID_N
    h: float = GRID_H
    variance: str = "legacy"

    @property
    def la_axis(self) -> FloatArray:
        return LA0 + self.h * (np.arange(self.n) - self.n // 2)

    @property
    def lk_axis(self) -> FloatArray:
        return LK0 + self.h * (np.arange(self.n) - self.n // 2)

    @property
    def la_flat(self) -> FloatArray:
        return np.repeat(self.la_axis, self.n)

    @property
    def lk_flat(self) -> FloatArray:
        return np.tile(self.lk_axis, self.n)


V1_GRID = Grid()


def block_loglik(
    delta: FloatArray, n_trials: FloatArray, n_success: FloatArray, dt: float, grid: Grid = V1_GRID
) -> FloatArray:
    """Per-path, per-grid-point Bernoulli log-likelihood of a block with fixed quoted distance ``delta``.

    With u = A·exp(−k·delta)·dt and p = 1 − exp(−u): ll = y·log p + (n − y)·log(1 − p) = y·log(−expm1(−u)) − (n − y)·u.
    Blocks with no active trial contribute zero.
    """
    active = n_trials > 0
    d = np.where(np.isfinite(delta), delta, 0.0)
    logu = grid.la_flat[None, :] + np.log(dt) - np.exp(grid.lk_flat)[None, :] * d[:, None]
    u = np.exp(logu)
    logp = np.log(-np.expm1(-u) + 1e-300)
    ll = n_success[:, None] * logp - (n_trials - n_success)[:, None] * u
    return np.where(active[:, None], ll, 0.0)


def fit_surface_diagnostics(
    surface: FloatArray, grid: Grid = V1_GRID, information_factor: FloatArray | float = 1.0,
    exposure_identified: NDArray[np.bool_] | None = None,
) -> tuple[FloatArray, FloatArray, FloatArray, FloatArray, FloatArray, NDArray[np.bool_]]:
    """Maximise the accumulated surface over (log A, log k) with a local quadratic refinement.

    Returns (logA, logk, var_logA, var_logk, covariance entries, identified). The flag requires an interior
    maximum, positive-definite observed information, and condition <= 1e4. A6 uses the flag for fallback;
    the legacy modes preserve their original positive-definiteness-only refinement.
    """
    n_pts, h = grid.n, grid.h
    offs = np.array([(dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)])
    xs, ys = offs[:, 0].astype(float), offs[:, 1].astype(float)
    design = np.column_stack([np.ones(9), xs, ys, xs**2, xs * ys, ys**2])
    pinv = np.linalg.pinv(design)  # (6, 9)
    flat = np.argmax(surface, axis=1)
    i, j = flat // n_pts, flat % n_pts
    interior = (i >= 1) & (i <= n_pts - 2) & (j >= 1) & (j <= n_pts - 2)
    ic = np.clip(i, 1, n_pts - 2)
    jc = np.clip(j, 1, n_pts - 2)
    rows = (ic[:, None] + offs[None, :, 0]) * n_pts + (jc[:, None] + offs[None, :, 1])
    vals = np.take_along_axis(surface, rows, axis=1)  # (n, 9)
    coef = vals @ pinv.T  # (n, 6): c0, c1, c2 (gradient), c3, c4, c5 (quadratic)
    g = coef[:, 1:3]
    a = -2.0 * coef[:, 3]
    b = -coef[:, 4]
    d = -2.0 * coef[:, 5]
    det = a * d - b * b
    posdef = interior & (a > 0) & (det > 0)
    # For a symmetric 2x2 information matrix, condition = lambda_max^2 / det.
    # This avoids cancellation when estimating the smaller eigenvalue.
    lam_max = 0.5 * (a + d + np.hypot(a - d, 2.0 * b))
    identified = posdef & (lam_max**2 <= 1e4 * np.maximum(det, 0.0))
    if exposure_identified is not None:
        identified &= exposure_identified
    usable = identified if grid.variance == "a6" else posdef
    safe_det = np.where(usable, det, 1.0)
    # vertex in grid units: x = Info^{-1} g, with Info = [[a, b], [b, d]] in grid units
    x1 = np.clip((d * g[:, 0] - b * g[:, 1]) / safe_det, -1.0, 1.0)
    x2 = np.clip((-b * g[:, 0] + a * g[:, 1]) / safe_det, -1.0, 1.0)
    la_grid = grid.la_axis[ic]
    lk_grid = grid.lk_axis[jc]
    la_hat = np.where(usable, la_grid + h * x1, grid.la_axis[i])
    lk_hat = np.where(usable, lk_grid + h * x2, grid.lk_axis[j])
    inv_aa = d / safe_det  # Info^{-1} entries in grid units
    inv_kk = a / safe_det
    inv_ak = -b / safe_det
    scale: FloatArray | float
    if grid.variance == "legacy":
        # frozen v1 scaling (divides by h^2): kept only to reproduce the locked run. See amendment A6.
        scale = 1.0 / h**2
        fallback = 4.0 / h**2
    elif grid.variance in {"corrected", "a6"}:
        scale = h**2  # Cov(theta) = h^2 * Info_x^{-1} for theta = h * x
        fallback = (n_pts * h / 2.0) ** 2  # heuristic squared half-width, NOT an estimated covariance
        if grid.variance == "a6":
            scale = scale * information_factor
    else:
        raise ValueError(f"unknown variance mode {grid.variance}")
    cov_aa = np.where(usable, inv_aa * scale, fallback)
    cov_kk = np.where(usable, inv_kk * scale, fallback)
    cov_ak = np.where(usable, inv_ak * scale, 0.0)
    return (
        np.asarray(la_hat, dtype=np.float64),
        np.asarray(lk_hat, dtype=np.float64),
        np.asarray(cov_aa, dtype=np.float64),
        np.asarray(cov_kk, dtype=np.float64),
        np.stack([cov_aa, cov_ak, cov_kk], axis=1).astype(np.float64),
        np.asarray(identified, dtype=np.bool_),
    )


def fit_surface(
    surface: FloatArray, grid: Grid = V1_GRID,
) -> tuple[FloatArray, FloatArray, FloatArray, FloatArray, FloatArray]:
    """Compatibility wrapper; legacy and exploratory modes retain their original estimates."""
    la, lk, va, vk, cov, _ = fit_surface_diagnostics(surface, grid)
    return la, lk, va, vk, cov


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


def exposure_rank_check(weight: FloatArray, first: FloatArray, second: FloatArray) -> NDArray[np.bool_]:
    """Reject structural rank loss in the exposure design (constant quote distance).

    This weighted Gram matrix at nominal k is a rank diagnostic, not the observed information;
    the separate local observed-information condition check is still applied.
    """
    a, b, d = weight, -np.exp(LK0) * first, np.exp(2 * LK0) * second
    det = a * d - b * b
    largest = 0.5 * (a + d + np.hypot(a - d, 2 * b))
    return np.asarray((a > 0) & (det > 0) & (largest**2 <= 1e4 * np.maximum(det, 0.0)), dtype=np.bool_)
