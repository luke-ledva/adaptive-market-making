"""Market and simulation parameters (immutable)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MarketParams:
    """Fill-intensity and volatility parameters of the simulated market.

    Fill intensity for a quote at distance ``delta`` from the mid is ``A * exp(-k * delta)`` per unit time.
    """

    sigma: float = 2.0
    A: float = 140.0
    k: float = 1.5

    def __post_init__(self) -> None:
        if self.sigma <= 0 or self.A <= 0 or self.k <= 0:
            raise ValueError("sigma, A and k must be positive")


@dataclass(frozen=True)
class EnvConfig:
    """Time grid, inventory bound and terminal rules shared by every policy in a comparison."""

    s0: float = 100.0
    T: float = 1.0
    dt: float = 0.001
    Q: int = 10
    c_liq: float = 0.05
    gamma: float = 0.1
    suspension: bool = True  # disable only for analytic validation, not the research comparison
    cap_steps: int = 200
    quote_steps: int = 10  # quote update interval R_q in steps (block length)

    def __post_init__(self) -> None:
        if self.quote_steps < 1 or self.cap_steps < 1:
            raise ValueError("quote_steps must be positive")
        if self.dt <= 0 or self.T <= 0 or self.Q < 1:
            raise ValueError("invalid time grid or inventory bound")
        n = self.T / self.dt
        if abs(n - round(n)) > 1e-9:
            raise ValueError("T / dt must be an integer")

    @property
    def n_steps(self) -> int:
        return round(self.T / self.dt)
