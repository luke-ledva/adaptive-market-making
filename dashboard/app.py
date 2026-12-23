"""Interactive controller dashboard. Every number and plot is produced by the simulation engine (src/amm) on the fly.

Run: make dashboard   (or: .venv/bin/streamlit run dashboard/app.py)
Nothing is read from stored results. Seeds are free inputs; the default sandbox seed block (50,000 onward) is outside
the development, validation and locked sets and is labelled as exploratory.
"""
from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from amm.controllers import AdaptiveConfig, make_controller  # noqa: E402
from amm.engine import R_Q, simulate  # noqa: E402
from amm.metrics import certainty_equivalent, expected_shortfall, risk_adjusted  # noqa: E402
from amm.params import EnvConfig, MarketParams  # noqa: E402
from amm.scenarios import build  # noqa: E402

SCENARIO_HELP = {
    "S0": "stationary base (σ=2, A=140, k=1.5)",
    "S1": "volatility drifts linearly from 2 to 3",
    "S2": "volatility jumps to 3 between 0.5 and 0.75, then returns to 2",
    "S3": "liquidity halves (A 140 → 70) from t = 0.5",
    "S4": "directional drift μ = +1 from t = 0.5",
    "S5": "each fill moves the mid by η against the controller",
    "S6": "combined: S2 + S3 + S5",
    "S7": "one noisy midprice observation (σ_obs = 0.5) per quote block",
    "S7p": "S2 with noisy sparse observation",
}


@st.cache_resource
def frozen() -> dict[str, dict[str, object]]:
    return yaml.safe_load((ROOT / "configs" / "frozen.yaml").read_text())


def adaptive_cfg(name: str, variant: str) -> AdaptiveConfig:
    base = AdaptiveConfig(**{k: v for k, v in frozen()[name].items()})
    if variant == "A6 amended (corrected, 7-point grid)":
        return replace(base, grid_variance="a6")
    if variant == "v2 exploratory (corrected variance, 13-point grid)":
        return replace(base, grid_n=13, grid_variance="corrected")
    return base


@st.cache_data(show_spinner=False)
def run(scn_name: str, policies: tuple[str, ...], gamma: float, c_liq: float, eta: float | None,
        paths: int, seed: int, variant: str) -> dict[str, object]:
    env = EnvConfig(dt=0.000125, c_liq=c_liq, gamma=gamma)
    m = MarketParams()
    scn = build(scn_name, env, m)
    if eta is not None:
        scn = replace(scn, eta=eta)
    res: dict[str, object] = {"scn": scn, "env": env, "by": {}}
    for p in policies:
        cfg = adaptive_cfg(p, variant) if p in {"B4", "B5"} else None
        r = simulate(make_controller(p, env, m, paths, cfg), scn, env, paths, seed)
        res["by"][p] = r  # type: ignore[index]
    return res


def summary_table(res: dict[str, object], gamma: float) -> pd.DataFrame:
    rows = []
    for p, r in res["by"].items():  # type: ignore[attr-defined]
        pnl = r.pnl
        rows.append({
            "policy": p,
            "RA": risk_adjusted(pnl, gamma),
            "CE": certainty_equivalent(pnl, gamma),
            "mean PnL": float(pnl.mean()),
            "ES 5%": expected_shortfall(pnl, 0.05),
            "median max drawdown": float(np.median(r.max_drawdown)),
            "mean |q|": float(r.mean_abs_q.mean()),
            "fills per path": float(np.mean(r.fills_bid + r.fills_ask)),
            "steps suspended": float(r.suspended_steps.mean()),
        })
    return pd.DataFrame(rows).set_index("policy").round(3)


def main() -> None:
    st.set_page_config(page_title="Adaptive market making: controller dashboard", layout="wide")
    st.title("Adaptive market making: controller response to changing conditions")
    st.caption("Every number below is produced by the simulation engine on the fly. Exploratory sandbox; "
               "the pre-registered results are in RESULTS.md and are not reproduced here.")
    with st.sidebar:
        st.header("Market")
        scn_name = st.selectbox(
            "Scenario", list(SCENARIO_HELP), index=2,
            format_func=lambda s: f"{s}: {SCENARIO_HELP[s]}",
        )
        gamma = st.select_slider("Risk aversion γ", options=[0.01, 0.05, 0.1, 0.2, 0.5], value=0.1)
        c_liq = st.select_slider("Liquidation cost c_liq", options=[0.0, 0.05, 0.1, 0.2], value=0.05)
        eta_on = st.checkbox("Override adverse-selection η", value=False)
        eta = st.slider("η (mid move per fill)", 0.0, 0.5, 0.2, 0.05) if eta_on else None
        st.header("Controllers")
        policies = st.multiselect("Policies", ["B1", "B2", "B3", "B4", "B5", "B6"], default=["B3", "B4", "B5"])
        variant = st.radio("Adaptive estimator", ["A6 amended (corrected, 7-point grid)",
                                                 "v1 legacy (covariance defect; superseded)",
                                                 "v2 exploratory (corrected variance, 13-point grid)"])
        st.header("Simulation")
        paths = st.slider("Paths", 100, 2000, 500, 100)
        seed = st.number_input("Seed", min_value=0, value=50_000, step=1)
    if not policies:
        st.info("Select at least one policy.")
        return
    res = run(scn_name, tuple(policies), gamma, c_liq, eta, paths, int(seed), variant)
    env = res["env"]
    t = np.arange(1, env.n_steps // R_Q + 1) * R_Q * env.dt / env.T  # time of each block-end estimate
    st.subheader("Summary")
    st.dataframe(summary_table(res, gamma), use_container_width=True)

    scn = res["scn"]
    st.subheader("Volatility: true path and controller estimates")
    fig, ax = plt.subplots(figsize=(8, 3.2))
    true_sigma = np.asarray(scn.sigma)[::R_Q][: len(t)]
    ax.plot(np.arange(len(true_sigma)) * R_Q * env.dt / env.T, true_sigma, color="black", lw=2, label="true σ")
    for p in policies:
        r = res["by"][p]  # type: ignore[index]
        if r.sigma_hist is None:
            continue
        s = np.asarray(r.sigma_hist)
        tt = t[: s.shape[0]]
        ax.plot(tt, np.median(s, axis=1), label=f"{p} median σ̂")
        ax.fill_between(tt, np.quantile(s, 0.25, axis=1), np.quantile(s, 0.75, axis=1), alpha=0.15)
    ax.set_xlabel("time")
    ax.set_ylabel("σ")
    ax.legend(frameon=False)
    st.pyplot(fig)

    if "B5" in policies and res["by"]["B5"].p_hist is not None:  # type: ignore[index]
        r5 = res["by"]["B5"]  # type: ignore[index]
        st.subheader("B5 change detection")
        fig2, ax2 = plt.subplots(figsize=(8, 2.8))
        p_mean = np.mean(r5.p_hist, axis=1)
        share = np.mean(r5.strong_hist, axis=1)
        tp = t[: p_mean.shape[0]]
        ax2.plot(tp, p_mean, label="mean change probability")
        ax2.plot(tp, share, label="share of paths flagged strong")
        ax2.set_xlabel("time")
        ax2.legend(frameon=False)
        st.pyplot(fig2)

    st.subheader("Terminal P&L distribution")
    fig3, ax3 = plt.subplots(figsize=(8, 3.2))
    for p in policies:
        ax3.hist(res["by"][p].pnl, bins=60, histtype="step", density=True, label=p)  # type: ignore[index]
    ax3.set_xlabel("P&L")
    ax3.legend(frameon=False)
    st.pyplot(fig3)
    st.caption(f"Scenario {scn_name} at γ={gamma}, c_liq={c_liq}, seed {int(seed)}, {paths} paths. "
               "Estimates are shown as the median and interquartile range across paths.")


main()
