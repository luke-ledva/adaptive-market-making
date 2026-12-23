"""Vectorised time-stepped engine shared by every controller (DESIGN.md sections 2, 7.5 and 6.2).

Exogenous random numbers (midprice shocks, fill uniforms, observation noise) are drawn in a fixed order that does not
depend on the controller, so every policy run with the same seed and scenario faces the same market (common random
numbers). Quotes are recomputed every R_q steps; the controller sees one summary per block.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from .controllers import BlockStats, Controller, Truth
from .params import EnvConfig
from .scenarios import Scenario

FloatArray = NDArray[np.float64]
IntArray = NDArray[np.int64]

R_Q = 10  # default quote update interval in steps (EnvConfig.quote_steps)
D_MAX = 5.0  # drawdown limit for suspension (DESIGN section 7.5)
CAP_STEPS = 200  # steps at the inventory cap before suspension


@dataclass(frozen=True)
class SimResult:
    pnl: FloatArray
    mean_abs_q: FloatArray
    fills_bid: FloatArray
    fills_ask: FloatArray
    max_drawdown: FloatArray
    suspended_steps: FloatArray
    sigma_hist: FloatArray | None  # (blocks, paths) estimated volatility, adaptive controllers only
    p_hist: FloatArray | None  # (blocks, paths) change-point probability, B5 only
    strong_hist: FloatArray | None  # (blocks, paths) strong-change flags, B5 only
    q_final: IntArray
    liquidation_cost: FloatArray
    divergent_blocks: FloatArray | None  # adaptive controllers only
    unidentified_blocks: FloatArray | None = None
    clip_counts: FloatArray | None = None
    clip_excess: FloatArray | None = None


def simulate(controller: Controller, scn: Scenario, env: EnvConfig, n_paths: int, seed: int) -> SimResult:
    n_steps = env.n_steps
    if scn.sigma.shape[0] != n_steps or scn.A.shape[0] != n_steps or scn.mu.shape[0] != n_steps:
        raise ValueError("scenario paths do not match the time grid")
    if n_steps % env.quote_steps != 0:
        raise ValueError("number of steps must be a multiple of the quote interval")
    Q = env.Q
    dt = env.dt
    sq = np.sqrt(dt)
    r_q = env.quote_steps
    block_time = r_q * dt
    n_blocks = n_steps // r_q
    rng = np.random.default_rng(seed)

    S = np.full(n_paths, env.s0)
    X = np.zeros(n_paths)
    q = np.zeros(n_paths, dtype=np.int64)
    peak = np.zeros(n_paths)
    max_dd = np.zeros(n_paths)
    susp = np.zeros(n_paths, dtype=bool)
    cap_cnt = np.zeros(n_paths, dtype=np.int64)
    susp_steps = np.zeros(n_paths)
    fills_b = np.zeros(n_paths)
    fills_a = np.zeros(n_paths)
    abs_q = np.zeros(n_paths)

    blk_rv = np.zeros(n_paths)
    blk_nb = np.zeros(n_paths)
    blk_yb = np.zeros(n_paths)
    blk_na = np.zeros(n_paths)
    blk_ya = np.zeros(n_paths)
    blk_db = np.full(n_paths, np.inf)
    blk_da = np.full(n_paths, np.inf)
    eps0 = rng.standard_normal(n_paths)
    obs_prev = S + scn.obs_sd * eps0
    db = da = np.full(n_paths, np.inf)

    adaptive = hasattr(controller, "sigma_hist")
    sigma_hist = np.zeros((n_blocks, n_paths)) if adaptive else None

    for k in range(n_steps):
        t = k * dt
        tau = env.T - t
        if k % r_q == 0:
            if k > 0:
                # observation at the block boundary: noisy midprice (sparse) or realised variance (full)
                eps = rng.standard_normal(n_paths)
                obs_now = S + scn.obs_sd * eps
                if scn.sparse:
                    vol_sq = (obs_now - obs_prev) ** 2 / block_time
                else:
                    vol_sq = blk_rv / block_time
                obs_prev = obs_now
                controller.end_block(
                    BlockStats(
                        vol_sq=vol_sq,
                        n_bid=blk_nb.copy(),
                        y_bid=blk_yb.copy(),
                        n_ask=blk_na.copy(),
                        y_ask=blk_ya.copy(),
                        delta_bid=blk_db.copy(),
                        delta_ask=blk_da.copy(),
                    )
                )
                blk_rv[:] = 0.0
                blk_nb[:] = 0.0
                blk_yb[:] = 0.0
                blk_na[:] = 0.0
                blk_ya[:] = 0.0
                if adaptive:
                    assert sigma_hist is not None
                    sigma_hist[k // r_q - 1] = controller.sigma_hist[-1]  # type: ignore[attr-defined]
                    # the first block is quoted from nominal θ0 and gets its estimate at the first boundary
            truth = Truth(sigma=float(scn.sigma[k]), A=float(scn.A[k]), k=scn.k)
            db, da = controller.begin_block(q, tau, truth)
            blk_db = db.copy()
            blk_da = da.copy()
        sig_k = scn.sigma[k]
        A_k = scn.A[k]
        mu_k = scn.mu[k]
        # risk layer: inventory bound and suspension (DESIGN section 7.5)
        act_b = np.isfinite(db) & ~susp & (q < Q)
        act_a = np.isfinite(da) & ~susp & (q > -Q)
        # quotes are used only when active; fill probability uses the true intensity
        p_b = np.where(act_b, -np.expm1(-A_k * np.exp(-scn.k * np.where(act_b, db, 0.0)) * dt), 0.0)
        p_a = np.where(act_a, -np.expm1(-A_k * np.exp(-scn.k * np.where(act_a, da, 0.0)) * dt), 0.0)
        z = rng.standard_normal(n_paths)
        u_b = rng.random(n_paths)
        u_a = rng.random(n_paths)
        f_b = (u_b < p_b) & act_b
        f_a = (u_a < p_a) & act_a
        blk_nb += act_b
        blk_na += act_a
        blk_yb += f_b
        blk_ya += f_a
        # cash and inventory at the pre-move midprice
        X += np.where(f_a, S + np.where(act_a, da, 0.0), 0.0) - np.where(f_b, S - np.where(act_b, db, 0.0), 0.0)
        q = q + f_b.astype(np.int64) - f_a.astype(np.int64)
        fills_b += f_b
        fills_a += f_a
        abs_q += np.abs(q)
        dS = mu_k * dt + sig_k * sq * z
        blk_rv += dS * dS
        S = S + dS - scn.eta * f_b + scn.eta * f_a  # adverse selection moves the mid against the controller
        # mark-to-market drawdown and suspension
        W = X + q * S
        peak = np.maximum(peak, W)
        dd = peak - W
        max_dd = np.maximum(max_dd, dd)
        cap_cnt = np.where(np.abs(q) >= Q, cap_cnt + 1, 0)
        resume = (np.abs(q) <= Q / 2) & (dd < D_MAX / 2)
        if env.suspension:
            susp = np.where(susp, ~resume, (dd > D_MAX) | (cap_cnt > env.cap_steps))
        susp_steps += susp

    terminal = X + q * S - env.c_liq * np.abs(q)
    if adaptive:
        assert sigma_hist is not None
        sigma_hist_out = sigma_hist[:-1]  # the final block is never followed by a boundary, so it has no estimate
        p_out = np.stack(controller.p_hist) if controller.p_hist else None  # type: ignore[attr-defined]
        strong_out = np.stack(controller.strong_hist).astype(float) if controller.strong_hist else None  # type: ignore[attr-defined]
    else:
        sigma_hist_out, p_out, strong_out = None, None, None
    return SimResult(
        pnl=terminal,
        mean_abs_q=abs_q / n_steps,
        fills_bid=fills_b,
        fills_ask=fills_a,
        max_drawdown=max_dd,
        suspended_steps=susp_steps,
        sigma_hist=sigma_hist_out,
        p_hist=p_out,
        strong_hist=strong_out,
        q_final=q,
        liquidation_cost=env.c_liq * np.abs(q).astype(float),
        divergent_blocks=getattr(controller, "divergent_blocks", None),
        unidentified_blocks=getattr(controller, "unidentified_blocks", None),
        clip_counts=getattr(controller, "clip_counts", None),
        clip_excess=getattr(controller, "clip_excess", None),
    )
