import numpy as np

from amm.glft import glft_offsets, glft_offsets_batch
from amm.params import MarketParams


def test_batch_matches_single_parameter_solver() -> None:
    gamma, Q, tau = 0.1, 10, 0.4
    params = [MarketParams(2.0, 140.0, 1.5), MarketParams(3.0, 70.0, 2.0), MarketParams(1.2, 200.0, 0.9)]
    sigma = np.array([p.sigma for p in params])
    A = np.array([p.A for p in params])
    k = np.array([p.k for p in params])
    db, da = glft_offsets_batch(tau, sigma, A, k, gamma, Q)
    for i, p in enumerate(params):
        db1, da1 = glft_offsets(tau, gamma, p, Q)
        assert np.allclose(db[i], db1, equal_nan=False)
        assert np.allclose(da[i], da1, equal_nan=False)


def test_batch_bounds_are_infinite() -> None:
    db, da = glft_offsets_batch(0.5, np.array([2.0]), np.array([140.0]), np.array([1.5]), 0.1, 5)
    assert db[0, -1] == np.inf and da[0, 0] == np.inf
