import numpy as np
import pytest

from amm.hypotheses import bh_adjust, one_sided_p, paired_index_bootstrap, sign_test_p


def test_bh_matches_hand_example() -> None:
    p = [0.01, 0.04, 0.03, 0.005]
    q = bh_adjust(p)
    # sorted: 0.005, 0.01, 0.03, 0.04 -> raw*4/rank: 0.02, 0.02, 0.04, 0.04; monotone already
    assert q == pytest.approx([0.02, 0.04, 0.04, 0.02])


def test_bh_q_values_are_monotone_in_p() -> None:
    rng = np.random.default_rng(0)
    p = rng.uniform(size=9).tolist()
    q = np.array(bh_adjust(p))
    order = np.argsort(p)
    assert np.all(np.diff(q[order]) >= -1e-12)
    assert np.all(q >= np.array(p) - 1e-12)


def test_paired_bootstrap_detects_a_known_mean_shift() -> None:
    rng = np.random.default_rng(3)
    base = rng.normal(0.0, 1.0, 3000)
    a = base + 0.5
    draws, point, _ = paired_index_bootstrap(a, base, "mean", 0.1, n_boot=500, seed=0)
    assert point == pytest.approx(0.5)
    assert one_sided_p(draws, "greater") < 0.01


def test_paired_bootstrap_identical_samples_give_zero_difference() -> None:
    x = np.random.default_rng(4).normal(size=500)
    draws, point, _ = paired_index_bootstrap(x, x, "ra", 0.1, n_boot=100, seed=0)
    assert point == 0.0 and np.allclose(draws, 0.0)


def test_sign_test_is_one_sided() -> None:
    assert sign_test_p(40, 48) < 0.01
    assert sign_test_p(20, 48) > 0.4
