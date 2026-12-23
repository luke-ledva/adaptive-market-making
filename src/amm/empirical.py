"""Causal forecasting of observed midpoint variance; no fill inference."""
from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]


def minute_variance(mid: FloatArray, minimum: int = 54,
                    pair_valid: NDArray[np.bool_] | None = None) -> tuple[FloatArray, NDArray[np.int64]]:
    """Within-minute squared log-return mean in bps²/s, never bridge missing seconds."""
    if len(mid) % 60:
        raise ValueError("expected complete 60-second blocks")
    if np.any(np.isfinite(mid) & (mid <= 0)):
        raise ValueError("nonpositive midpoint")
    arr = mid.reshape(-1, 60)
    ret = np.diff(np.log(arr), axis=1)*1e4
    ok = np.isfinite(ret)
    if pair_valid is not None:
        if len(pair_valid) != len(mid)-1:
            raise ValueError("pair continuity length mismatch")
        # Discard inter-minute pairs; only within-minute adjacent returns are used.
        mask = np.concatenate([pair_valid, np.array([False])]).reshape(-1,60)[:,:59]
        ok &= mask
    n = ok.sum(axis=1)
    sums = np.where(ok, ret**2, 0.).sum(axis=1)
    var = np.divide(sums, n, out=np.full(len(n), np.nan), where=n >= minimum)
    return var, n


def forecasts(var: FloatArray, counts: NDArray[np.int64], calibration: int = 120
              ) -> tuple[float, FloatArray, int]:
    """Static training rate and causal EWMA for subsequent minutes only."""
    if len(var) != len(counts) or not 0 < calibration < len(var):
        raise ValueError("invalid calibration split")
    good = np.isfinite(var[:calibration])
    if not good.any():
        raise ValueError("empty calibration")
    baseline = float(np.average(var[:calibration][good], weights=counts[:calibration][good]))
    if not np.isfinite(baseline) or baseline <= 0:
        raise ValueError("nonpositive calibration")
    pred = np.empty(len(var)-calibration)
    estimate, clipped = baseline, 0
    for i, observed in enumerate(var[calibration:]):
        pred[i] = np.clip(estimate, baseline/16, baseline*16)
        clipped += int(pred[i] != estimate)
        if np.isfinite(observed):
            estimate = .5*estimate+.5*observed
    return baseline, pred, clipped


def losses(actual: FloatArray, predicted: FloatArray) -> dict[str, float]:
    if actual.shape != predicted.shape:
        raise ValueError("shape mismatch")
    good = np.isfinite(actual) & np.isfinite(predicted) & (predicted > 0)
    if not good.any():
        raise ValueError("no evaluable observations")
    a, p = actual[good], predicted[good]
    return {"qlike": float(np.mean(np.log(p)+a/p)), "mse": float(np.mean((a-p)**2))}
