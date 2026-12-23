import numpy as np

from amm.empirical import forecasts, losses, minute_variance


def test_variance_does_not_bridge_missing_seconds() -> None:
    x=np.exp(np.arange(60)*.0001)
    x[5]=np.nan
    v,n=minute_variance(x)
    assert n[0]==57
    assert np.isclose(v[0],1.)


def test_adaptation_is_strictly_lagged() -> None:
    v=np.array([1.,1.,9.,np.nan,1.])
    n=np.full(5,59)
    b,p,c=forecasts(v,n,2)
    assert b==1. and c==0
    assert np.allclose(p,[1.,5.,5.])
    v[2]=100.
    _,p2,_=forecasts(v,n,2)
    assert p2[0]==p[0] and p2[1]>p[1]


def test_zero_realized_variance_qlike_is_finite() -> None:
    assert losses(np.array([0.]),np.array([1.]))["qlike"]==0.


def test_continuity_gate_excludes_resync_crossing() -> None:
    x = np.exp(np.arange(60)*.0001)
    keep = np.ones(59, dtype=bool)
    keep[9] = False
    v, n = minute_variance(x, pair_valid=keep)
    assert n[0] == 58
    assert np.isclose(v[0], 1.)
