"""Vectorised time-stepped market simulation with common random numbers.

Each step draws, for all paths at once, a Gaussian midprice shock and one uniform per side. The uniforms are compared
with each policy's own fill probability, so policies face the same exogenous draws (common random numbers).
Draws depend only on the seed and the step index, never on the policy, so a comparison is paired by construction.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from .params import EnvConfig, MarketParams

FloatArray = NDArray[np.float64]


@dataclass(frozen=True)
class PathResult:
    pnl: FloatArray  # terminal wealth minus starting wealth, after liquidation cost, shape (n_paths,)
    q_final: NDArray[np.int64]
    fills_bid: FloatArray  # total bid fills per path
    fills_ask: FloatArray  # total ask fills per path
    mean_abs_q: FloatArray  # time-average |q| per path


def simulate_table(
    db_table: FloatArray,
    da_table: FloatArray,
    env: EnvConfig,
    m: MarketParams,
    n_paths: int,
    seed: int,
) -> PathResult:
    """Simulate a policy whose offsets depend only on (step, inventory index).

    ``db_table`` and ``da_table`` have shape (n_steps, 2Q+1), indexed by ``[step, q + Q]``. Sides that would breach
    the inventory bound are withdrawn by the risk layer whatever the table says.
    """
    n_steps, n_inv = db_table.shape
    Q = env.Q
    if n_inv != 2 * Q + 1 or n_steps != env.n_steps or da_table.shape != db_table.shape:
        raise ValueError("table shape does not match the environment")
    rng = np.random.default_rng(seed)
    sqrt_dt = np.sqrt(env.dt)
    S = np.full(n_paths, env.s0, dtype=np.float64)
    X = np.zeros(n_paths, dtype=np.float64)
    q = np.zeros(n_paths, dtype=np.int64)
    fills_b = np.zeros(n_paths)
    fills_a = np.zeros(n_paths)
    abs_q = np.zeros(n_paths)
    for step in range(n_steps):
        idx = q + Q
        db = db_table[step, idx].copy()
        da = da_table[step, idx].copy()
        db[q >= Q] = np.inf  # risk layer: no bid that would take inventory above the bound
        da[q <= -Q] = np.inf  # and no ask that would take it below -bound
        z = rng.standard_normal(n_paths)
        u_b = rng.random(n_paths)
        u_a = rng.random(n_paths)
        p_b = -np.expm1(-m.A * np.exp(-m.k * db) * env.dt)
        p_a = -np.expm1(-m.A * np.exp(-m.k * da) * env.dt)
        f_b = u_b < p_b
        f_a = u_a < p_a
        X += np.where(f_a, S + da, 0.0) - np.where(f_b, S - db, 0.0)
        q += f_b.astype(np.int64) - f_a.astype(np.int64)
        fills_b += f_b
        fills_a += f_a
        abs_q += np.abs(q)
        S = S + sqrt_dt * m.sigma * z
    terminal = X + q * S - env.c_liq * np.abs(q)
    # Starting wealth is zero (no cash, no inventory), so terminal wealth is the P&L.
    return PathResult(pnl=terminal, q_final=q, fills_bid=fills_b, fills_ask=fills_a, mean_abs_q=abs_q / n_steps)


def tables_static(env: EnvConfig, m: MarketParams, rule: str, gamma: float) -> tuple[FloatArray, FloatArray]:
    """Offset tables for the static policies B1 (symmetric), B2 (Avellaneda–Stoikov), B3 (GLFT exact)."""
    from .glft import as_offsets, glft_offsets, symmetric_depth

    n = env.n_steps
    Q = env.Q
    inv = np.arange(-Q, Q + 1, dtype=np.float64)
    db = np.empty((n, 2 * Q + 1))
    da = np.empty((n, 2 * Q + 1))
    if rule == "symmetric":
        d = symmetric_depth(gamma, m.k)
        db[:] = d
        da[:] = d
        return db, da
    for step in range(n):
        tau = env.T - step * env.dt
        if rule == "as":
            b, a = as_offsets(tau, inv, gamma, m)
        elif rule == "glft":
            b, a = glft_offsets(tau, gamma, m, Q)
        else:
            raise ValueError(f"unknown rule {rule}")
        db[step] = b
        da[step] = a
    return db, da
