"""Independent validation of the fill-intensity estimator on controlled synthetic data (research item 1).

For known (A, k) it simulates quote blocks at a controlled spread of quoted distances, then compares:
  - the production estimator (grid maximum + quadratic refinement, with the identification flag),
  - a direct maximum-likelihood fit (bounded L-BFGS-B from several starts),
  - a profile likelihood over k, which exposes the ridge directly,
  - the Fisher information at the truth (the Cramér–Rao benchmark for a single path).
Identification limits are judged from the Fisher information, not from the optimiser: a singular information
matrix means no estimator can separate A from k; a non-singular one with a failed optimiser is an implementation
problem.
Output: results/estimator/estimator_validation.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from amm.estimators import Grid, block_loglik, fit_surface  # noqa: E402

DT = 0.000125
A_TRUE = 140.0
K_TRUE = 1.5
N_BLOCKS = 80  # 800 steps, i.e. 0.1 time units of data per path (matches a typical quote-block history)
N_PATHS = 300
REPS = [("none", 0.0), ("low", 0.05), ("moderate", 0.15), ("high", 0.40)]
rng = np.random.default_rng(20260101)


def simulate_trials(sd: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Quoted distances (blocks, paths), trial counts and fill counts for each path."""
    base = 0.65
    delta = base + sd * rng.standard_normal((N_BLOCKS, N_PATHS))
    delta = np.maximum(delta, 0.05)
    p = -np.expm1(-A_TRUE * np.exp(-K_TRUE * delta) * DT)
    n = np.full((N_BLOCKS, N_PATHS), 10.0)
    y = rng.binomial(10, p).astype(float)
    return delta, n, y


def neg_loglik(theta: np.ndarray, delta: np.ndarray, n: np.ndarray, y: np.ndarray) -> float:
    la, lk = theta
    u = np.exp(la + np.log(DT) - np.exp(lk) * delta)
    logp = np.log(-np.expm1(-u) + 1e-300)
    return float(-np.sum(y * logp - (n - y) * u))


def direct_mle(delta: np.ndarray, n: np.ndarray, y: np.ndarray) -> tuple[float, float, bool]:
    best = None
    starts = [(np.log(140), np.log(1.5)), (np.log(80), np.log(0.8)), (np.log(250), np.log(3.0))]
    bounds = [(np.log(10), np.log(5000)), (np.log(0.05), np.log(30))]
    for s in starts:
        r = minimize(neg_loglik, np.array(s), args=(delta, n, y), method="L-BFGS-B", bounds=bounds)
        if best is None or r.fun < best.fun:
            best = r
    assert best is not None
    return float(best.x[0]), float(best.x[1]), bool(best.success)


def fisher_info(delta: np.ndarray, n: np.ndarray) -> np.ndarray:
    """Observed information at the truth for one path: sum over blocks of n·(dp/dθ)²/(p(1−p))."""
    u = A_TRUE * np.exp(-K_TRUE * delta) * DT
    p = -np.expm1(-u)
    # du/dlogA = u ; du/dlogk = -k*delta*u ; for p = 1 - exp(-u): dp/du = exp(-u)
    du = np.stack([u, -K_TRUE * delta * u])
    dp = np.exp(-u) * du
    w = n / (p * (1 - p) + 1e-300)
    info = np.zeros((2, 2))
    for i in range(2):
        for j in range(2):
            info[i, j] = float(np.sum(dp[i] * dp[j] * w))
    return info


def profile_curve(delta: np.ndarray, n: np.ndarray, y: np.ndarray) -> list[tuple[float, float]]:
    """Profile log-likelihood over k: maximise over log A for each fixed k (1-D bounded search)."""
    out = []
    for kk in np.linspace(0.6, 3.0, 13):
        def f(la: float, kk: float = kk) -> float:
            return neg_loglik(np.array([la, np.log(kk)]), delta, n, y)
        grid = np.linspace(np.log(20), np.log(2000), 200)
        vals = [f(g) for g in grid]
        i = int(np.argmin(vals))
        out.append((float(kk), float(-vals[i])))
    return out


def fisher_per_path(delta: np.ndarray, n: np.ndarray) -> np.ndarray:
    """Per-path Fisher information (sum over blocks) for (log A, log k) at the truth."""
    return fisher_info(delta, n)


def run_variant(delta: np.ndarray, n: np.ndarray, y: np.ndarray, grid: Grid) -> dict[str, np.ndarray]:
    surf = np.zeros((N_PATHS, grid.n * grid.n))
    for b in range(N_BLOCKS):
        surf += block_loglik(delta[b], n[b], y[b], DT, grid)
    la, lk, va, vk, _ = fit_surface(surf, grid)
    flat = np.argmax(surf, axis=1)
    i, j = flat // grid.n, flat % grid.n
    edge = (i == 0) | (i == grid.n - 1) | (j == 0) | (j == grid.n - 1)
    identified = (~edge) & (vk < (grid.n * grid.h / 2.0) ** 2 * 0.99)
    return {"la": la, "lk": lk, "va": va, "vk": vk, "edge": edge, "identified": identified}


def main() -> None:
    from amm.estimators import Grid

    variants = {
        "v1_frozen_grid7_legacy": Grid(n=7, h=0.25, variance="legacy"),
        "v2_grid7_corrected": Grid(n=7, h=0.25, variance="corrected"),
        "v2_grid13_corrected": Grid(n=13, h=0.25, variance="corrected"),
    }
    levels = [("none", 0.0), ("low", 0.05), ("moderate", 0.15), ("high", 0.40)]
    results: dict[str, dict[str, object]] = {}
    for label, sd in levels:
        delta, n, y = simulate_trials(sd)
        info_mat = np.zeros((2, 2))
        for i in range(N_PATHS):
            info_mat += fisher_per_path(delta[:, i], n[:, i])
        info_mat /= N_PATHS
        eig = np.linalg.eigvalsh(info_mat)
        cond = float(eig[-1] / eig[0]) if eig[0] > 1e-12 else float("inf")
        cr_se = np.sqrt(np.diag(np.linalg.pinv(info_mat))) if eig[0] > 1e-12 else np.array([np.inf, np.inf])
        row: dict[str, object] = {
            "quote_distance_sd": sd,
            "fisher_eig_min": float(eig[0]),
            "fisher_eig_max": float(eig[-1]),
            "fisher_condition_number": cond,
            "cramer_rao_sd_logA_single_path": float(cr_se[0]),
            "cramer_rao_sd_logk_single_path": float(cr_se[1]),
        }
        # direct MLE on a subset of paths, with ridge diagnostics
        m = 60
        mle = [direct_mle(delta[:, i], n[:, i], y[:, i]) for i in range(m)]
        la_m = np.array([t[0] for t in mle])
        lk_m = np.array([t[1] for t in mle])
        conv = np.array([t[2] for t in mle])
        at_bound = (
            (lk_m <= np.log(0.05) + 1e-3)
            | (lk_m >= np.log(30) - 1e-3)
            | (la_m >= np.log(5000) - 1e-3)
            | (la_m <= np.log(10) + 1e-3)
        )
        row["mle_converged_rate"] = float(conv.mean())
        row["mle_at_bounds_fraction"] = float(at_bound.mean())
        row["mle_sd_logk_interior"] = float(np.std(lk_m[~at_bound])) if (~at_bound).sum() > 2 else None
        row["profile_loglik_range_over_k"] = float(
            np.ptp([v for _, v in profile_curve(delta[:, 0], n[:, 0], y[:, 0])])
        )
        for vname, grid in variants.items():
            out = run_variant(delta, n, y, grid)
            ident = out["identified"]
            err = out["lk"] - np.log(K_TRUE)
            se = np.sqrt(out["vk"])
            row[vname] = {
                "edge_fraction": float(out["edge"].mean()),
                "identified_fraction": float(ident.mean()),
                "sd_logk_all": float(np.std(out["lk"])),
                "sd_logA_all": float(np.std(out["la"])),
                "median_reported_se_logk": float(np.median(se)),
                "sd_logk_identified": float(np.std(out["lk"][ident])) if ident.sum() > 2 else None,
                "coverage95_logk_identified": (
                    float(np.mean(np.abs(err[ident]) <= 1.96 * se[ident])) if ident.sum() > 2 else None
                ),
            }
        results[label] = row
        print(label, json.dumps(row, default=float)[:600], flush=True)
    out_dir = Path("results/estimator")
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "estimator_validation.json").write_text(json.dumps(results, indent=2, default=float))
    print("wrote", out_dir / "estimator_validation.json", flush=True)


if __name__ == "__main__":
    main()
