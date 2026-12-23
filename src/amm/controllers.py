"""Quoting controllers B1–B6 (DESIGN.md section 4) behind one interface.

Every controller receives the inventory of each path and the time-to-go at the start of a quote block, and returns bid
and ask offsets for each path. Adaptive controllers also receive one summary per block (their own fills and quoted
distances, and the realised variance rate) and update their estimates from it.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import numpy as np
from numpy.typing import NDArray

from .estimators import (
    GRID_N,
    LA0,
    LK0,
    Grid,
    block_loglik,
    exposure_rank_check,
    fit_surface_diagnostics,
    normal_gamma_predictive,
)
from .glft import as_offsets, glft_offsets, glft_offsets_batch, symmetric_depth
from .params import EnvConfig, MarketParams

FloatArray = NDArray[np.float64]
IntArray = NDArray[np.int64]


@dataclass(frozen=True)
class Truth:
    """True market parameters at the start of a block (used only by the oracle)."""

    sigma: float
    A: float
    k: float


@dataclass(frozen=True)
class BlockStats:
    vol_sq: FloatArray  # realised variance rate over the block (per path)
    n_bid: FloatArray  # active bid trials in the block
    y_bid: FloatArray  # bid fills in the block
    n_ask: FloatArray
    y_ask: FloatArray
    delta_bid: FloatArray  # quoted bid offset used during the block (inf if none)
    delta_ask: FloatArray


class Controller(Protocol):
    name: str

    def begin_block(self, q: IntArray, tau: float, truth: Truth) -> tuple[FloatArray, FloatArray]: ...

    def end_block(self, stats: BlockStats) -> None: ...


def _select(table: FloatArray, q: IntArray, Q: int) -> FloatArray:
    return np.asarray(table[np.arange(q.shape[0]), q + Q], dtype=np.float64)


class StaticController:
    """B1 (symmetric), B2 (Avellaneda–Stoikov at nominal θ0) and B3 (exact GLFT at nominal θ0)."""

    def __init__(self, rule: str, env: EnvConfig, m: MarketParams, n_paths: int) -> None:
        if rule not in {"symmetric", "as", "glft"}:
            raise ValueError(f"unknown static rule {rule}")
        self.rule = rule
        self.name = {"symmetric": "B1", "as": "B2", "glft": "B3"}[rule]
        self.env = env
        self.m = m
        self.n = n_paths

    def begin_block(self, q: IntArray, tau: float, truth: Truth) -> tuple[FloatArray, FloatArray]:
        Q, g = self.env.Q, self.env.gamma
        if self.rule == "symmetric":
            d = symmetric_depth(g, self.m.k)
            full = np.full(self.n, d)
            return full, full.copy()
        if self.rule == "as":
            b, a = as_offsets(tau, q.astype(np.float64), g, self.m)
            return np.asarray(b, dtype=np.float64), np.asarray(a, dtype=np.float64)
        db, da = glft_offsets(tau, g, self.m, Q)
        return np.asarray(db[q + Q], dtype=np.float64), np.asarray(da[q + Q], dtype=np.float64)

    def end_block(self, stats: BlockStats) -> None:
        return None


class OracleController:
    """B6: exact GLFT on the true current parameters. Informational; uses no future information."""

    name = "B6"

    def __init__(self, env: EnvConfig, n_paths: int) -> None:
        self.env = env
        self.n = n_paths

    def begin_block(self, q: IntArray, tau: float, truth: Truth) -> tuple[FloatArray, FloatArray]:
        Q, g = self.env.Q, self.env.gamma
        full = np.full(self.n, 1.0)
        db, da = glft_offsets_batch(tau, full * truth.sigma, full * truth.A, full * truth.k, g, Q)
        return _select(db, q, Q), _select(da, q, Q)

    def end_block(self, stats: BlockStats) -> None:
        return None


@dataclass(frozen=True)
class AdaptiveConfig:
    """Tunable settings of B4/B5 (DESIGN.md section 5 and 9). Half-lives are in steps; the time step is env.dt."""

    half_life_vol: float = 2000.0
    half_life_fill: float = 4000.0
    shrink_c: float = 0.5  # prior sd as a fraction of |θ0| (DESIGN section 5.3)
    tau_lo: float = 0.1
    tau_hi: float = 0.5
    window_blocks: int = 5  # W = 50 steps at R_q = 10
    expected_run_blocks: float = 100.0  # H in blocks (hazard = 1/H)
    max_run_blocks: int = 40  # truncation of the run-length posterior
    strong_fill_scale: float = 0.5  # short fill memory on a strong change
    estimate_fill: bool = True  # False: ablation that holds (A, k) at nominal values (exploratory only)
    grid_n: int = 7  # v1 (frozen): 7 points per axis, spacing 0.25, legacy variance scaling
    grid_h: float = 0.25
    grid_variance: str = "legacy"  # "corrected" is the v2 exploratory variant (amendment A6)


class AdaptiveController:
    """B4 (plain point estimates into GLFT) and B5 (shrunk estimates, change-gated adaptation)."""

    def __init__(
        self,
        mode: str,
        env: EnvConfig,
        n_paths: int,
        cfg: AdaptiveConfig,
        r_q: int,
    ) -> None:
        if mode not in {"B4", "B5"}:
            raise ValueError("mode must be B4 or B5")
        self.mode = mode
        self.name = mode
        self.env = env
        self.n = n_paths
        self.cfg = cfg
        self.r_q = r_q
        n = n_paths
        self.vol_var = np.full(n, 4.0)  # nominal sigma0 = 2, so sigma0^2 = 4
        self.surf = np.zeros((n, GRID_N * GRID_N))
        self.sig_q = np.full(n, 2.0)
        self.A_q = np.full(n, float(np.exp(LA0)))
        self.k_q = np.full(n, float(np.exp(LK0)))
        self.floor_flag = np.zeros(n, dtype=bool)
        self.divergent_blocks = np.zeros(n, dtype=np.int64)
        self.unidentified_blocks = np.zeros(n, dtype=np.int64)
        self.clip_counts = np.zeros((n, 3), dtype=np.int64)
        self.clip_excess = np.zeros((n, 3))
        self.weight_sum = np.zeros(n)
        self.weight_sq_sum = np.zeros(n)
        self.dist_sum = np.zeros(n)
        self.dist_sq_sum = np.zeros(n)
        self.floor_offset = symmetric_depth(env.gamma, np.exp(LK0))
        self.sigma_hist: list[FloatArray] = []
        self.p_hist: list[FloatArray] = []
        self.strong_hist: list[NDArray[np.bool_]] = []
        H = cfg.max_run_blocks + 1
        self.R = np.zeros((n, H))
        self.R[:, 0] = 1.0
        self.mu = np.zeros((n, H))
        self.kap = np.ones((n, H))
        self.alpha = np.ones((n, H))
        self.beta = np.ones((n, H))
        self.lam_vol = 0.5 ** (r_q / cfg.half_life_vol)
        self.rho_fill = 0.5 ** (r_q / cfg.half_life_fill)
        self.dt = env.dt
        self.grid = Grid(n=cfg.grid_n, h=cfg.grid_h, variance=cfg.grid_variance)
        self.surf = np.zeros((n, self.grid.n * self.grid.n))

    def begin_block(self, q: IntArray, tau: float, truth: Truth) -> tuple[FloatArray, FloatArray]:
        Q, g = self.env.Q, self.env.gamma
        # stability safeguard (DESIGN section 8.2): estimates are clipped to a bounded range around the nominal values
        original = np.column_stack([self.sig_q, self.A_q, self.k_q])
        nominal = np.array([2.0, 140.0, 1.5])
        clipped = np.clip(original, nominal / 4.0, nominal * 4.0)
        self.clip_counts += (original != clipped).astype(np.int64)
        self.clip_excess += np.abs(original - clipped) / nominal
        self.sig_q, self.A_q, self.k_q = clipped.T
        db_all, da_all = glft_offsets_batch(tau, self.sig_q, self.A_q, self.k_q, g, Q)
        bad = ((~np.isfinite(db_all[np.arange(q.shape[0]), q + Q])) & (q < Q)) | (
            (~np.isfinite(da_all[np.arange(q.shape[0]), q + Q])) & (q > -Q)
        )
        self.divergent_blocks += bad.astype(np.int64)
        db = _select(db_all, q, Q)
        da = _select(da_all, q, Q)
        if self.mode == "B5":
            floor = np.where(self.floor_flag, self.floor_offset, 0.0)
            db = np.maximum(db, floor)
            da = np.maximum(da, floor)
        return db, da

    def end_block(self, stats: BlockStats) -> None:
        c = self.cfg
        cfg_c = c.shrink_c
        # 1. volatility: exponentially weighted mean of realised variance rates (naive, as in DESIGN section 5.1)
        vol_prev = self.vol_var.copy()
        self.vol_var = self.lam_vol * self.vol_var + (1.0 - self.lam_vol) * stats.vol_sq
        # 2. fill intensity: forgetting-weighted log-likelihood surface over (log A, log k)
        self.surf = self.rho_fill * self.surf + block_loglik(
            stats.delta_bid, stats.n_bid, stats.y_bid, self.dt, self.grid
        ) + block_loglik(stats.delta_ask, stats.n_ask, stats.y_ask, self.dt, self.grid)
        # Track actual forgetting weights including resets. The ratio of squared to linear weights
        # is the scalar sandwich correction under approximately homogeneous block information.
        active_trials = stats.n_bid + stats.n_ask
        self.weight_sum = self.rho_fill * self.weight_sum + active_trials
        self.weight_sq_sum = self.rho_fill**2 * self.weight_sq_sum + active_trials
        db = np.where(stats.n_bid > 0, stats.delta_bid, 0.0)
        da = np.where(stats.n_ask > 0, stats.delta_ask, 0.0)
        self.dist_sum = self.rho_fill * self.dist_sum + stats.n_bid * db + stats.n_ask * da
        self.dist_sq_sum = self.rho_fill * self.dist_sq_sum + stats.n_bid * db**2 + stats.n_ask * da**2
        strong = np.zeros(self.n, dtype=bool)
        unc = np.zeros(self.n, dtype=bool)
        if self.mode == "B5":
            # 3. change detection on block-level log standardised variance rates (Adams and MacKay, 2007)
            z = np.log((stats.vol_sq + 1e-12) / vol_prev)
            p = self._bocpd(z)
            strong = p >= c.tau_hi
            unc = (p >= c.tau_lo) & ~strong
            # strong change: short volatility memory (trust the current block) and short fill memory
            self.vol_var = np.where(strong, stats.vol_sq, self.vol_var)
            self.surf = np.where(strong[:, None], c.strong_fill_scale * self.surf, self.surf)
            self.dist_sum = np.where(strong, c.strong_fill_scale * self.dist_sum, self.dist_sum)
            self.dist_sq_sum = np.where(strong, c.strong_fill_scale * self.dist_sq_sum, self.dist_sq_sum)
            self.weight_sum = np.where(strong, c.strong_fill_scale * self.weight_sum, self.weight_sum)
            self.weight_sq_sum = np.where(strong, c.strong_fill_scale**2 * self.weight_sq_sum, self.weight_sq_sum)
            self.p_hist.append(p)
            self.strong_hist.append(strong)
        self.sigma_hist.append(np.sqrt(self.vol_var))
        # 4. estimates and their uncertainty
        factor = np.divide(self.weight_sq_sum, self.weight_sum, out=np.ones(self.n), where=self.weight_sum > 0)
        rank_ok = exposure_rank_check(self.weight_sum, self.dist_sum, self.dist_sq_sum)
        la, lk, cov_aa, cov_kk, _cov, identified = fit_surface_diagnostics(self.surf, self.grid, factor, rank_ok)
        self.unidentified_blocks += ~identified
        if not c.estimate_fill:
            la = np.full(self.n, LA0)
            lk = np.full(self.n, LK0)
            cov_aa = np.zeros(self.n)
            cov_kk = np.zeros(self.n)
        k_hat = np.exp(lk)
        lsig = 0.5 * np.log(self.vol_var)
        n_eff_vol = (1.0 + self.lam_vol) / (1.0 - self.lam_vol)
        var_lsig = 1.0 / (2.0 * n_eff_vol)
        if self.mode == "B4":
            self.sig_q = np.sqrt(self.vol_var)
            self.A_q = np.exp(la)
            self.k_q = k_hat
            return
        # 5. shrinkage toward nominal values (DESIGN section 5.3); σ is trusted fully after a strong change
        tau_s = cfg_c * abs(np.log(2.0))
        w_s = np.where(strong, 1.0, tau_s**2 / (tau_s**2 + var_lsig))
        lsig_t = w_s * lsig + (1.0 - w_s) * np.log(2.0)
        tau_a = cfg_c * abs(LA0)
        w_a = tau_a**2 / (tau_a**2 + cov_aa)
        la_t = w_a * la + (1.0 - w_a) * LA0
        tau_k = cfg_c * 1.5
        var_k = k_hat**2 * cov_kk
        w_k = tau_k**2 / (tau_k**2 + var_k)
        k_t = w_k * k_hat + (1.0 - w_k) * 1.5
        self.sig_q = np.exp(lsig_t)
        self.A_q = np.exp(la_t)
        self.k_q = k_t
        self.floor_flag = unc

    def _bocpd(self, z: FloatArray) -> FloatArray:
        c = self.cfg
        h = 1.0 / c.expected_run_blocks
        pred = np.exp(normal_gamma_predictive(z[:, None], self.mu, self.kap, self.alpha, self.beta))
        joint = self.R * pred
        growth = joint * (1.0 - h)
        cp = (joint * h).sum(axis=1)
        newR = np.zeros_like(self.R)
        newR[:, 1:] = growth[:, :-1]
        newR[:, 0] = cp
        newR /= np.maximum(newR.sum(axis=1, keepdims=True), 1e-300)
        # Normal-Gamma update for each existing run length, shifted by one
        mu_u = (self.kap * self.mu + z[:, None]) / (self.kap + 1.0)
        kap_u = self.kap + 1.0
        alpha_u = self.alpha + 0.5
        beta_u = self.beta + self.kap * (z[:, None] - self.mu) ** 2 / (2.0 * (self.kap + 1.0))
        new_mu = np.zeros_like(self.mu)
        new_kap = np.ones_like(self.kap)
        new_alpha = np.ones_like(self.alpha)
        new_beta = np.ones_like(self.beta)
        new_mu[:, 1:] = mu_u[:, :-1]
        new_kap[:, 1:] = kap_u[:, :-1]
        new_alpha[:, 1:] = alpha_u[:, :-1]
        new_beta[:, 1:] = beta_u[:, :-1]
        self.R, self.mu, self.kap, self.alpha, self.beta = newR, new_mu, new_kap, new_alpha, new_beta
        return np.asarray(self.R[:, : c.window_blocks].sum(axis=1), dtype=np.float64)


def make_controller(
    name: str,
    env: EnvConfig,
    m: MarketParams,
    n_paths: int,
    cfg: AdaptiveConfig | None = None,
) -> Controller:
    if name in {"B1", "B2", "B3"}:
        rule = {"B1": "symmetric", "B2": "as", "B3": "glft"}[name]
        return StaticController(rule, env, m, n_paths)
    if name == "B6":
        return OracleController(env, n_paths)
    if name in {"B4", "B5"}:
        return AdaptiveController(name, env, n_paths, cfg or AdaptiveConfig(), r_q=env.quote_steps)
    raise ValueError(f"unknown controller {name}")
