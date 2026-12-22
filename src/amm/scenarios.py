"""Scenario definitions (DESIGN.md section 7) as time paths of the true market parameters.

A Scenario holds arrays over the time grid, so the same engine runs every family and robustness cell.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
from numpy.typing import NDArray

from .params import EnvConfig, MarketParams

FloatArray = NDArray[np.float64]


@dataclass(frozen=True)
class Scenario:
    name: str
    sigma: FloatArray  # true volatility per step
    A: FloatArray  # true fill-intensity scale per step
    k: float  # true fill-intensity decay (constant)
    mu: FloatArray  # true drift per step
    eta: float  # adverse-selection jump on each fill (mid moves against the controller)
    obs_sd: float  # observation noise on the midprice
    sparse: bool  # True: one noisy observation per quote block; False: full observation of increments


def base_scenario(env: EnvConfig, m: MarketParams, name: str = "S0") -> Scenario:
    n = env.n_steps
    return Scenario(
        name=name,
        sigma=np.full(n, m.sigma),
        A=np.full(n, m.A),
        k=m.k,
        mu=np.zeros(n),
        eta=0.0,
        obs_sd=0.0,
        sparse=False,
    )


def _times(env: EnvConfig) -> FloatArray:
    return np.arange(env.n_steps) * env.dt / env.T


def build(name: str, env: EnvConfig, m: MarketParams) -> Scenario:
    """Named scenario families S0–S7 and S7' (the abrupt variant with noisy sparse observations)."""
    s0 = base_scenario(env, m, name)
    t = _times(env)
    if name == "S0":
        return s0
    if name == "S1":
        return replace(s0, sigma=m.sigma + (3.0 - m.sigma) * t)
    if name == "S2":
        sig = np.where((t >= 0.5) & (t < 0.75), 3.0, m.sigma)
        return replace(s0, sigma=sig)
    if name == "S3":
        return replace(s0, A=np.where(t >= 0.5, 70.0, m.A))
    if name == "S4":
        return replace(s0, mu=np.where(t >= 0.5, 1.0, 0.0))
    if name == "S5":
        return replace(s0, eta=0.2)
    if name == "S6":
        sig = np.where((t >= 0.5) & (t < 0.75), 3.0, m.sigma)
        return replace(s0, sigma=sig, A=np.where(t >= 0.5, 70.0, m.A), eta=0.2)
    if name == "S7":
        return replace(s0, obs_sd=0.5, sparse=True)
    if name == "S7p":
        sig = np.where((t >= 0.5) & (t < 0.75), 3.0, m.sigma)
        return replace(s0, sigma=sig, obs_sd=0.5, sparse=True, name="S7p")
    raise ValueError(f"unknown scenario {name}")


def perturbed(
    scn: Scenario,
    sigma_mult: float = 1.0,
    A_mult: float = 1.0,
    k_mult: float = 1.0,
    obs_sd: float | None = None,
) -> Scenario:
    """Robustness perturbation of the true environment (DESIGN.md section 7.3); controllers keep their nominal θ0."""
    new_obs = scn.obs_sd if obs_sd is None else obs_sd
    return replace(
        scn,
        name=f"{scn.name}|sig{sigma_mult}|A{A_mult}|k{k_mult}|obs{new_obs}",
        sigma=scn.sigma * sigma_mult,
        A=scn.A * A_mult,
        k=scn.k * k_mult,
        obs_sd=new_obs,
        sparse=True if new_obs > 0 else scn.sparse,
    )
