"""Figures for the README and reports, generated only from saved result files (no new simulation).

Reads: results/l/summary.json, results/l/raw/pnl_and_histories.npz (S2 volatility histories),
results/validation/validation_multires_a3.json, results/estimator/estimator_validation.json.
Writes: reports/figures/*.png
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

OUT = Path("reports/figures")
OUT.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})


def ra_by_scenario() -> None:
    s = json.loads(Path("results/l/summary.json").read_text())
    scns = list(s)
    pols = ["B1", "B2", "B3", "B4", "B5", "B6"]
    x = np.arange(len(scns))
    w = 0.13
    fig, ax = plt.subplots(figsize=(9, 3.4))
    colors = ["#bbbbbb", "#7fa7c9", "#2f5d8a", "#e0a458", "#1b7f5d", "#999999"]
    for i, p in enumerate(pols):
        ax.bar(x + (i - 2.5) * w, [s[k][p]["RA"] for k in scns], w, label=p, color=colors[i],
               hatch="//" if p == "B6" else None)
    ax.set_xticks(x, scns)
    ax.set_ylabel("risk-adjusted P&L (RA, γ = 0.1)")
    ax.set_title("Locked evaluation (5,000 paths per cell): RA by scenario and controller")
    ax.legend(ncol=6, frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.12))
    fig.tight_layout()
    fig.savefig(OUT / "ra_by_scenario.png", dpi=160)
    plt.close(fig)


def s2_tracking() -> None:
    z = np.load("results/l/raw/pnl_and_histories.npz")
    s4 = z["S2__B4__sigma"].astype(float)
    s5 = z["S2__B5__sigma"].astype(float)
    dt, rq = 0.000125, 10
    t = (np.arange(s4.shape[0]) + 1) * rq * dt
    true = np.where((t >= 0.5) & (t < 0.75), 3.0, 2.0)
    fig, ax = plt.subplots(figsize=(7.5, 3.0))
    ax.plot(t, true, color="black", lw=2, label="true σ")
    for arr, lab, col in [(s4, "B4 (simple adaptive)", "#e0a458"), (s5, "B5 (uncertainty-aware)", "#1b7f5d")]:
        ax.plot(t, np.median(arr, axis=1), color=col, label=f"{lab}: median across paths")
        ax.fill_between(t, np.quantile(arr, 0.25, axis=1), np.quantile(arr, 0.75, axis=1), color=col, alpha=0.2)
    ax.set_xlabel("time (units of T)")
    ax.set_ylabel("σ")
    ax.set_title("Scenario S2: volatility jump at t = 0.5, estimated σ̂ with interquartile band")
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT / "s2_volatility_tracking.png", dpi=160)
    plt.close(fig)


def convergence() -> None:
    v = json.loads(Path("results/validation/validation_multires_a3.json").read_text())
    dts = np.array([r["dt"] for r in v["runs"]])
    gap = np.array([abs(r["glft"]["gap_rel"]) * 100 for r in v["runs"]])
    fig, ax = plt.subplots(figsize=(5.2, 3.2))
    ax.loglog(dts, gap, "o-", color="#2f5d8a", label="|gap| to analytic CE (%)")
    ax.axhline(0.5, color="#c0392b", ls="--", lw=1, label="0.5% criterion")
    ax.axvline(0.000125, color="#1b7f5d", ls=":", lw=1, label="primary dt = 0.000125")
    ax.set_xlabel("time step dt")
    ax.set_ylabel("percent gap")
    ax.set_title("GLFT certainty equivalent converges to the analytic value")
    ax.legend(frameon=False, fontsize=7)
    fig.tight_layout()
    fig.savefig(OUT / "convergence_gap.png", dpi=160)
    plt.close(fig)


def estimator() -> None:
    e = json.loads(Path("results/estimator/estimator_validation.json").read_text())
    labels = list(e)
    sd = [e[k]["quote_distance_sd"] for k in labels]
    cr = [min(e[k]["cramer_rao_sd_logk_single_path"], 20) for k in labels]
    v1 = [min(e[k]["v1_frozen_grid7_legacy"]["median_reported_se_logk"], 20) for k in labels]
    v2 = [e[k]["v2_grid13_corrected"]["identified_fraction"] for k in labels]
    fig, ax = plt.subplots(figsize=(7.2, 3.2))
    ax.plot(sd, cr, "o-", color="#1b7f5d", label="Cramér–Rao SE of log k, one path (truth)")
    ax.plot(sd, v1, "s--", color="#c0392b", label="frozen v1 reported SE (fallback value)")
    ax.set_yscale("log")
    ax.set_xlabel("sd of quoted distance (variation the controller creates)")
    ax.set_ylabel("standard error of log k")
    ax2 = ax.twinx()
    ax2.plot(sd, v2, "^:", color="#2f5d8a", label="v2 identified fraction (13-point grid)")
    ax2.set_ylabel("identified fraction")
    ax2.set_ylim(0, 1)
    ax2.spines["top"].set_visible(False)
    lines = ax.get_lines() + ax2.get_lines()
    ax.legend(lines, [ln.get_label() for ln in lines], frameon=False, fontsize=7, loc="upper right")
    ax.set_title("Fill-intensity identification: a mathematical limit and an implementation defect")
    fig.tight_layout()
    fig.savefig(OUT / "estimator_identification.png", dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    ra_by_scenario()
    s2_tracking()
    convergence()
    estimator()
    print("figures written to", OUT)
