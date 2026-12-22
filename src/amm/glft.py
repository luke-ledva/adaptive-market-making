"""Quote formulas: Avellaneda–Stoikov (static), symmetric, and the exact GLFT solution under an inventory bound.

Conventions (as in the published models): inventory ``q`` is an integer in [-Q, Q]; ``tau = T - t`` is time to the
horizon; quotes are offsets ``delta_b`` (bid below mid) and ``delta_a`` (ask above mid) that are returned as arrays
indexed by ``q + Q``. A side that would breach the inventory bound has offset ``+inf``.
"""
from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from .params import MarketParams

FloatArray = NDArray[np.float64]


def symmetric_depth(gamma: float, k: float) -> float:
    """Zero-inventory GLFT half-spread: (1/gamma) * ln(1 + gamma/k). Used as the fixed symmetric quote."""
    return float(np.log1p(gamma / k) / gamma)


def as_offsets(tau: float, q: FloatArray, gamma: float, m: MarketParams) -> tuple[FloatArray, FloatArray]:
    """Avellaneda–Stoikov static quotes at time-to-go ``tau`` for inventories ``q``.

    Reservation price r = s - q*gamma*sigma^2*tau; spread = gamma*sigma^2*tau + (2/gamma)*ln(1 + gamma/k).
    Offsets relative to the mid: bid = s - (spread/2 + q*gamma*sigma^2*tau), ask = s + (spread/2 - q*gamma*sigma^2*tau).
    """
    skew = q * gamma * m.sigma**2 * tau
    half = 0.5 * (gamma * m.sigma**2 * tau + (2.0 / gamma) * np.log1p(gamma / m.k))
    return half + skew, half - skew


def glft_matrix(gamma: float, m: MarketParams, Q: int) -> FloatArray:
    """Tridiagonal matrix M with M[q,q] = alpha*q^2 and M[q,q±1] = -eta, indices q = -Q..Q."""
    alpha = m.k * gamma * m.sigma**2 / 2.0
    eta = m.A * (1.0 + gamma / m.k) ** (-(1.0 + m.k / gamma))
    qs = np.arange(-Q, Q + 1, dtype=np.float64)
    M = np.diag(alpha * qs**2)
    off = np.full(2 * Q, -eta)
    M += np.diag(off, 1) + np.diag(off, -1)
    return M


def glft_w(tau: float, gamma: float, m: MarketParams, Q: int) -> FloatArray:
    """w(tau) = exp(-M tau) 1 over inventories -Q..Q, computed from the eigendecomposition of the symmetric M."""
    M = glft_matrix(gamma, m, Q)
    lam, V = np.linalg.eigh(M)
    return np.asarray(V @ (np.exp(-lam * tau) * (V.T @ np.ones(2 * Q + 1))), dtype=np.float64)


def glft_offsets(tau: float, gamma: float, m: MarketParams, Q: int) -> tuple[FloatArray, FloatArray]:
    """Exact GLFT offsets at time-to-go ``tau``.

    delta_b(q) = (1/k) ln(w_q / w_{q+1}) + (1/gamma) ln(1 + gamma/k);  delta_a(q) = (1/k) ln(w_q / w_{q-1}) + same.
    Bid is withdrawn at q = Q and ask at q = -Q (inventory bound).
    """
    w = glft_w(tau, gamma, m, Q)
    c = np.log1p(gamma / m.k) / gamma
    n = 2 * Q + 1
    db = np.full(n, np.inf)
    da = np.full(n, np.inf)
    # index i corresponds to q = i - Q
    db[: n - 1] = np.log(w[:-1] / w[1:]) / m.k + c
    da[1:] = np.log(w[1:] / w[:-1]) / m.k + c
    return db, da


def glft_value_ce(gamma: float, m: MarketParams, Q: int, T: float) -> float:
    """Analytic optimal certainty equivalent at inventory 0 and time 0: (1/k) ln w_0(T)."""
    w = glft_w(T, gamma, m, Q)
    return float(np.log(w[Q]) / m.k)


def glft_offsets_batch(
    tau: float,
    sigma: FloatArray,
    A: FloatArray,
    k: FloatArray,
    gamma: float,
    Q: int,
) -> tuple[FloatArray, FloatArray]:
    """Exact GLFT offsets for many parameter sets at once (one eigendecomposition per path).

    Inputs ``sigma``, ``A``, ``k`` have shape (n,). Returns bid and ask offsets of shape (n, 2Q+1), indexed by q + Q,
    with +inf at the inventory bounds, exactly as ``glft_offsets`` does for a single parameter set.
    """
    n = sigma.shape[0]
    N = 2 * Q + 1
    qs = np.arange(-Q, Q + 1, dtype=np.float64)
    alpha = k * gamma * sigma**2 / 2.0
    eta = A * (1.0 + gamma / k) ** (-(1.0 + k / gamma))
    M = np.zeros((n, N, N))
    idx = np.arange(N)
    M[:, idx, idx] = alpha[:, None] * qs[None, :] ** 2
    M[:, idx[:-1], idx[:-1] + 1] = -eta[:, None]
    M[:, idx[:-1] + 1, idx[:-1]] = -eta[:, None]
    lam, V = np.linalg.eigh(M)
    c = V.sum(axis=1)  # V^T 1 per path
    w = np.einsum("nij,nj->ni", V, np.exp(-lam * tau) * c)
    c0 = np.log1p(gamma / k) / gamma
    db = np.full((n, N), np.inf)
    da = np.full((n, N), np.inf)
    db[:, : N - 1] = np.log(w[:, :-1] / w[:, 1:]) / k[:, None] + c0[:, None]
    da[:, 1:] = np.log(w[:, 1:] / w[:, :-1]) / k[:, None] + c0[:, None]
    return db, da
