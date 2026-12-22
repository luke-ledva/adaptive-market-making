import numpy as np
import pytest
from scipy.linalg import expm

from amm.glft import as_offsets, glft_matrix, glft_offsets, glft_value_ce, glft_w, symmetric_depth
from amm.params import MarketParams

M = MarketParams()
GAMMA = 0.1
Q = 10


def test_symmetric_depth_closed_form() -> None:
    d = symmetric_depth(GAMMA, M.k)
    assert d == pytest.approx(np.log1p(GAMMA / M.k) / GAMMA)
    assert d == pytest.approx(0.6454, abs=1e-4)


def test_expected_symmetric_profit_matches_continuous_formula() -> None:
    d = symmetric_depth(GAMMA, M.k)
    lam = M.A * np.exp(-M.k * d)
    assert 2 * lam * d * 1.0 == pytest.approx(68.635, abs=1e-3)


def test_eigen_w_matches_matrix_exponential() -> None:
    tau = 0.37
    expected = expm(-glft_matrix(GAMMA, M, Q) * tau) @ np.ones(2 * Q + 1)
    assert np.allclose(glft_w(tau, GAMMA, M, Q), expected, rtol=1e-10)


def test_matrix_is_symmetric_tridiagonal() -> None:
    A = glft_matrix(GAMMA, M, Q)
    assert np.allclose(A, A.T)
    assert np.allclose(np.triu(A, 2), 0) and np.allclose(np.tril(A, -2), 0)


def test_offsets_have_inventory_symmetry_and_bounds() -> None:
    db, da = glft_offsets(0.5, GAMMA, M, Q)
    for q in range(-Q, Q + 1):
        i = q + Q
        j = -q + Q
        if np.isfinite(db[i]):
            assert db[i] == pytest.approx(da[j])
    assert db[2 * Q] == np.inf  # no bid at the upper inventory bound
    assert da[0] == np.inf  # no ask at the lower inventory bound


def test_offsets_are_wider_for_long_inventory_bid_side() -> None:
    db, da = glft_offsets(0.5, GAMMA, M, Q)
    # long inventory (q > 0) makes bids less attractive: bid offset grows with q
    assert db[Q + 3] > db[Q] and da[Q + 3] < da[Q]


def test_as_offsets_skew_direction() -> None:
    b, a = as_offsets(0.5, np.array([-2.0, 0.0, 2.0]), GAMMA, M)
    assert b[2] > b[1] > b[0]
    assert a[2] < a[1] < a[0]


def test_analytic_value_matches_reference_simulator() -> None:
    # 64.13 is the analytic optimum reported by the market-making-simulator reference project at gamma=0.1.
    assert glft_value_ce(GAMMA, M, Q, 1.0) == pytest.approx(64.13, abs=0.01)
