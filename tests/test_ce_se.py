import numpy as np
import pytest

from amm.metrics import certainty_equivalent, certainty_equivalent_se


def test_se_matches_path_bootstrap_for_normal_pnl() -> None:
    rng = np.random.default_rng(42)
    x = rng.normal(10.0, 5.0, 20_000)
    gamma = 0.1
    delta = certainty_equivalent_se(x, gamma)
    boot = np.empty(1000)
    for b in range(boot.shape[0]):
        idx = rng.integers(0, x.shape[0], x.shape[0])
        boot[b] = certainty_equivalent(x[idx], gamma)
    assert delta == pytest.approx(float(np.std(boot, ddof=1)), rel=0.08)


def test_se_is_zero_for_constant_sample_with_bounded_weights() -> None:
    # a constant sample has zero variance of the weights
    assert certainty_equivalent_se(np.full(50, 2.0), 0.1) == pytest.approx(0.0, abs=1e-15)


def test_se_is_stable_under_large_location_shift() -> None:
    rng = np.random.default_rng(1)
    x = rng.normal(0.0, 1.0, 5000)
    base = certainty_equivalent_se(x, 0.1)
    # shifting every P&L by a constant shifts CE by the same constant and leaves the SE unchanged
    shifted = certainty_equivalent_se(x + 1e4, 0.1)
    assert shifted == pytest.approx(base, rel=1e-9)


def test_se_shrinks_with_sample_size() -> None:
    rng = np.random.default_rng(2)
    x = rng.normal(0.0, 3.0, 400_000)
    small = certainty_equivalent_se(x[:10_000], 0.1)
    large = certainty_equivalent_se(x, 0.1)
    assert large < small
    assert large == pytest.approx(small * np.sqrt(10_000 / 400_000), rel=0.1)


def test_rejects_too_few_samples() -> None:
    with pytest.raises(ValueError):
        certainty_equivalent_se(np.array([1.0]), 0.1)
