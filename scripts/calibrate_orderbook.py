"""Descriptive calibration from completed Kraken BTC/USD book recordings (research item 2).

Reads the derived replay tables (book_states.parquet, trades.parquet per session) from a directory supplied on the
command line. Writes summary statistics only: no prices, quantities or timestamps from the recordings are stored.
Usage (needs pandas and pyarrow, see the 'calibration' extra in pyproject.toml):
  python scripts/calibrate_orderbook.py --data-dir <dir containing <session>/book_states.parquet> \
      --out results/calibration
Limitations stated in the output: short total duration; no own-order fills, so no counterfactual fill probability.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

SESSIONS = ["verify_btc", "btc_session_b", "btc_session_a", "btc_feed_1"]


def load(data_dir: Path, s: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    book = pd.read_parquet(data_dir / s / "book_states.parquet")
    trades = pd.read_parquet(data_dir / s / "trades.parquet")
    return book, trades


def realised_vol(mid: pd.Series, ts_s: pd.Series, grid_s: float) -> dict[str, float]:
    """Sample the mid on a grid of ``grid_s`` seconds (last observation carried
    forward), then sum squared log returns."""
    t = ts_s.to_numpy()
    m = mid.to_numpy()
    start = t[0]
    edges = np.arange(start, t[-1], grid_s)
    idx = np.searchsorted(t, edges, side="right") - 1
    idx = idx[idx >= 0]
    sampled = m[idx]
    r = np.diff(np.log(sampled))
    total_s = float(t[-1] - t[0])
    rv_rate = float(np.sum(r**2) / total_s)  # per second
    return {
        "grid_s": grid_s,
        "vol_per_sqrt_s_log": float(np.sqrt(rv_rate)),
        "vol_per_sqrt_hour_log": float(np.sqrt(rv_rate * 3600.0)),
        "n_returns": int(r.size),
    }


def regimes(mid: pd.Series, ts_s: pd.Series, window_s: float = 60.0) -> dict[str, float]:
    t = ts_s.to_numpy()
    m = mid.to_numpy()
    edges = np.arange(t[0], t[-1] - window_s, window_s)
    if edges.size < 10:
        return {"windows": int(edges.size)}
    idx = np.searchsorted(t, edges, side="right") - 1
    idx2 = np.searchsorted(t, edges + window_s, side="right") - 1
    rv = []
    for a, b in zip(idx, idx2, strict=True):
        seg = np.log(m[a : b + 1])
        rv.append(float(np.sum(np.diff(seg) ** 2)))
    rv_arr = np.array(rv)
    logrv = np.log(rv_arr + 1e-16)
    q1, q2 = np.quantile(logrv, [1 / 3, 2 / 3])
    state = np.digitize(logrv, [q1, q2])
    persist = float(np.mean(state[1:] == state[:-1]))
    ac1 = float(np.corrcoef(logrv[:-1], logrv[1:])[0, 1]) if logrv.size > 3 else float("nan")
    return {"windows": int(logrv.size), "window_s": window_s, "tercile_persistence": persist,
            "log_rv_lag1_autocorr": ac1, "rv_cv": float(np.std(rv_arr) / max(np.mean(rv_arr), 1e-30))}


def session_stats(book: pd.DataFrame, trades: pd.DataFrame) -> dict[str, object]:
    quotes = book[book["bid1"].notna() & book["ask1"].notna()].copy()
    quotes["ts_s"] = quotes["ts_ns"].astype(float) / 1e9
    quotes = quotes.sort_values("ts_s")
    mid = quotes["mid"].astype(float).reset_index(drop=True)
    ts = quotes["ts_s"].reset_index(drop=True)
    dur = float(ts.iloc[-1] - ts.iloc[0])
    tr = trades.copy()
    tr = tr[tr["price"].notna()]
    out: dict[str, object] = {
        "duration_s": dur,
        "book_updates": int(len(quotes)),
        "trades": int(len(tr)),
        "trade_rate_per_s": float(len(tr) / dur) if dur > 0 else float("nan"),
        "mid_first": float(mid.iloc[0]),
        "mid_last": float(mid.iloc[-1]),
        "spread_price_quantiles": {str(q): float(quotes["spread"].quantile(q)) for q in [0.05, 0.5, 0.95]},
        "relative_spread_median": float((quotes["spread"] / quotes["mid"]).median()),
        "depth_top1_bid_median": float(quotes["bv1"].median()),
        "depth_top1_ask_median": float(quotes["av1"].median()),
        "depth_top10_bid_median": float(quotes["bv10"].median()),
        "depth_top10_ask_median": float(quotes["av10"].median()),
        "imbalance_top10_median": float(
            ((quotes["bv10"] - quotes["av10"]) / (quotes["bv10"] + quotes["av10"])).median()
        ),
        "volatility": [realised_vol(mid, ts, g) for g in [1.0, 10.0]],
        "regimes": regimes(mid, ts),
    }
    if len(tr):
        out["trade_size_btc_quantiles"] = {str(q): float(tr["qty"].quantile(q)) for q in [0.1, 0.5, 0.9]}
        out["trade_sides"] = tr["side"].value_counts().to_dict()
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=Path("results/calibration"))
    args = ap.parse_args()
    per: dict[str, object] = {}
    pooled_q: list[pd.DataFrame] = []
    for s in SESSIONS:
        if not (args.data_dir / s / "book_states.parquet").exists():
            continue
        book, trades = load(args.data_dir, s)
        per[s] = session_stats(book, trades)
        pooled_q.append(book)
        print(s, "done", flush=True)
    total_s = sum(float(v["duration_s"]) for v in per.values())  # type: ignore[index]
    out = {
        "sessions": per,
        "total_duration_s": total_s,
        "total_duration_hours": total_s / 3600.0,
        "tick_size_price": 0.1,
        "limitations": [
            "Total recorded time is under one hour, drawn from several separate sessions.",
            "No own-order fills are recorded, so fill probabilities at the controller's quotes cannot be estimated.",
            "Market trades are not fills of hypothetical quotes; trade rates are not fill intensities.",
            "The recordings cover one instrument (BTC/USD) at one exchange, in one short window.",
        ],
    }
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "calibration_summary.json").write_text(json.dumps(out, indent=2, default=float))
    print("wrote", args.out / "calibration_summary.json", flush=True)


if __name__ == "__main__":
    main()
