"""A6 estimator scaling and stateful-engine validation on non-evaluation seeds."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from amm.controllers import make_controller  # noqa: E402
from amm.engine import simulate  # noqa: E402
from amm.estimators import Grid, block_loglik, exposure_rank_check, fit_surface_diagnostics  # noqa: E402
from amm.glft import glft_value_ce  # noqa: E402
from amm.metrics import certainty_equivalent, certainty_equivalent_se, risk_adjusted  # noqa: E402
from amm.params import EnvConfig, MarketParams  # noqa: E402
from amm.scenarios import build  # noqa: E402


def main() -> None:
    rng = np.random.default_rng(192810)
    m = MarketParams()
    dt = 0.000125
    rows = []
    grid = Grid(variance="a6")
    for sd in (0.0, 0.05, 0.4):
        delta = np.maximum(0.05, 0.65 + sd * rng.standard_normal(800))
        n = np.full(delta.shape, 100.)
        p = -np.expm1(-m.A * np.exp(-m.k * delta) * dt)
        y = rng.binomial(n.astype(int), p).astype(float)
        w = 0.998 ** np.arange(len(n)-1, -1, -1)
        factor = float(np.sum(w*w*n) / np.sum(w*n))
        surf = sum((wi * block_loglik(np.array([d]), np.array([ni]), np.array([yi]), dt, grid)
                    for d, ni, yi, wi in zip(delta, n, y, w, strict=True)), np.zeros((1, grid.n**2)))
        rank = exposure_rank_check(np.array([np.sum(w*n)]), np.array([np.sum(w*n*delta)]),
                                   np.array([np.sum(w*n*delta**2)]))
        la, lk, _, _, cov, flag = fit_surface_diagnostics(surf, grid, factor, rank)
        if sd == 0.0:
            assert not flag[0], "constant spread cannot identify A and k separately"

        def nll(theta: np.ndarray, delta=delta, w=w, n=n, y=y) -> float:
            u = np.exp(theta[0] - np.exp(theta[1])*delta) * dt
            return float(-np.sum(w*(y*np.log(-np.expm1(-u)) - (n-y)*u)))

        bounds = [(float(grid.la_axis[0]), float(grid.la_axis[-1])),
                  (float(grid.lk_axis[0]), float(grid.lk_axis[-1]))]
        fit = minimize(nll, np.array([np.log(m.A), np.log(m.k)]), bounds=bounds, method="L-BFGS-B")
        row = {"distance_sd": sd, "known_A": m.A, "known_k": m.k, "grid_fit": [float(la[0]), float(lk[0])],
               "mle": fit.x.tolist(), "mle_converged": bool(fit.success), "identified": bool(flag[0]),
               "grid_nll": nll(np.array([la[0], lk[0]])), "mle_nll": float(fit.fun), "weight_factor": factor,
               "reported_covariance_entries": cov[0].tolist()}
        rows.append(row)
        print(row, flush=True)
    validation = []
    for suspension in (False, True):
        env = EnvConfig(dt=dt, c_liq=0.0, suspension=suspension)
        r = simulate(make_controller("B3", env, m, 100000), build("S0", env, m), env, 100000, 192811)
        ce = certainty_equivalent(r.pnl, env.gamma)
        se = certainty_equivalent_se(r.pnl, env.gamma)
        analytic = glft_value_ce(env.gamma, m, env.Q, env.T)
        row = {"suspension": suspension, "paths": len(r.pnl), "CE": ce, "CE_se": se,
               "analytic_unconstrained_CE": analytic,
               "relative_gap": abs(ce-analytic)/abs(analytic), "RA": risk_adjusted(r.pnl, env.gamma),
               "mean_suspended_steps": float(r.suspended_steps.mean())}
        validation.append(row)
        print(row, flush=True)
    rankings = []
    for suspension in (False, True):
        env = EnvConfig(dt=dt, c_liq=0.05, suspension=suspension)
        for policy in ("B2", "B3"):
            r = simulate(make_controller(policy, env, m, 20000), build("S0", env, m), env, 20000, 192812)
            row = {"policy": policy, "suspension": suspension, "liquidation_cost": 0.05,
                   "RA": risk_adjusted(r.pnl, env.gamma), "mean_suspended_steps": float(r.suspended_steps.mean())}
            rankings.append(row)
            print(row, flush=True)
    path = ROOT / "results" / "validation" / "a6_stateful.json"
    path.write_text(json.dumps({"estimator": rows, "engine": validation, "risk_layer_rankings": rankings}, indent=2))


if __name__ == "__main__":
    main()
