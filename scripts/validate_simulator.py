"""Simulator validation across time steps (DESIGN.md amendment A2).

Writes results/validation/validation_multires.json. Validation seeds are drawn from the V set (10,000-19,999).
Usage: python scripts/validate_simulator.py [--paths N] [--out PATH]
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from amm.glft import glft_value_ce, symmetric_depth  # noqa: E402
from amm.metrics import certainty_equivalent, certainty_equivalent_se, paired_bootstrap, risk_adjusted  # noqa: E402
from amm.params import EnvConfig, MarketParams  # noqa: E402
from amm.simulate import simulate_table, tables_static  # noqa: E402

GAMMA = 0.1
DTS = [0.001, 0.00025, 0.000125, 0.0000625]  # 0.0000625 is a diagnostic refinement, not the primary grid
SEED = 10_000


def run(dt: float, n_paths: int, m: MarketParams) -> dict[str, object]:
    out: dict[str, object] = {"dt": dt, "n_paths": n_paths}
    tol_ce = 0.005  # 0.5% relative tolerance, pre-registered
    analytic = glft_value_ce(GAMMA, m, 10, 1.0)

    # Analytic GLFT validation (capped at Q = 10, the design bound, no liquidation cost).
    env = EnvConfig(dt=dt, Q=10, c_liq=0.0, gamma=GAMMA)
    t0 = time.perf_counter()
    db, da = tables_static(env, m, "glft", GAMMA)
    r = simulate_table(db, da, env, m, n_paths, SEED)
    ce = certainty_equivalent(r.pnl, GAMMA)
    se = certainty_equivalent_se(r.pnl, GAMMA)  # delta-method SE of the CE estimator (amendment A3)
    rel = abs(ce - analytic) / analytic
    out["glft"] = {
        "analytic_ce": analytic,
        "sim_ce": ce,
        "sim_ra": risk_adjusted(r.pnl, GAMMA),
        "ce_se_delta": se,
        "gap_abs": ce - analytic,
        "gap_rel": rel,
        "pass_3se": bool(abs(ce - analytic) <= 3 * se),
        "pass_either": bool(abs(ce - analytic) <= 3 * se or rel <= tol_ce),
        "pass_0p5pct": bool(rel <= tol_ce),
        "seconds": time.perf_counter() - t0,
    }

    # Symmetric benchmark: capped (Q = 10) and uncapped (Q = 200) against the exact discrete-time value.
    d = symmetric_depth(GAMMA, m.k)
    lam = m.A * np.exp(-m.k * d)
    for label, q_bound in [("symmetric_uncapped", 200), ("symmetric_capped", 10)]:
        env_s = EnvConfig(dt=dt, Q=q_bound, c_liq=0.0, gamma=GAMMA)
        db, da = tables_static(env_s, m, "symmetric", GAMMA)
        rs = simulate_table(db, da, env_s, m, n_paths, SEED)
        p = -np.expm1(-lam * dt)
        exact_discrete = 2.0 * d * env_s.n_steps * p
        mean = float(np.mean(rs.pnl))
        se_s = float(np.std(rs.pnl, ddof=1) / np.sqrt(n_paths))
        entry: dict[str, object] = {
            "sim_mean": mean,
            "mean_se": se_s,
            "continuous_closed_form": 2.0 * d * lam * env_s.T,
            "gap_vs_continuous": mean - 2.0 * d * lam * env_s.T,
        }
        if q_bound == 200:  # the exact discrete-time benchmark applies only without the inventory bound
            entry["exact_discrete"] = exact_discrete
            entry["gap_vs_discrete"] = mean - exact_discrete
            entry["pass_3se_vs_discrete"] = bool(abs(mean - exact_discrete) <= 3 * se_s)
        else:
            entry["note"] = "capped: inventory-bound effect, no pass criterion"
        out[label] = entry
    return out


def controller_differences(dt: float, n_paths: int, m: MarketParams, n_boot: int) -> dict[str, object]:
    """Paired CE and RA differences B3-B1 and B3-B2 with paired-path bootstrap CIs (common random numbers)."""
    env = EnvConfig(dt=dt, Q=10, c_liq=0.05, gamma=GAMMA)
    results = {}
    pnl = {}
    for name, rule in [("B1", "symmetric"), ("B2", "as"), ("B3", "glft")]:
        db, da = tables_static(env, m, rule, GAMMA)
        pnl[name] = simulate_table(db, da, env, m, n_paths, SEED).pnl
    for a, b in [("B3", "B1"), ("B3", "B2")]:
        for stat in ["ce", "ra"]:
            point, lo, hi = paired_bootstrap(pnl[a], pnl[b], stat, GAMMA, n_boot=n_boot, seed=0)
            results[f"{a}_minus_{b}_{stat}"] = {"point": point, "ci95": [lo, hi]}
    return results


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--paths", type=int, default=100_000)
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--out", type=Path, default=Path("results/validation/validation_multires.json"))
    args = ap.parse_args()
    m = MarketParams()
    record = {"gamma": GAMMA, "seed": SEED, "runs": [], "controller_differences": []}
    for dt in DTS:
        print(f"dt={dt}", flush=True)
        record["runs"].append(run(dt, args.paths, m))
        record["controller_differences"].append({"dt": dt, **controller_differences(dt, args.paths, m, args.boot)})
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(record, indent=2))
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
