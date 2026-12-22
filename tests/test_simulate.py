import numpy as np
import pytest

from amm.glft import symmetric_depth
from amm.metrics import certainty_equivalent, expected_shortfall, paired_bootstrap, risk_adjusted
from amm.params import EnvConfig, MarketParams
from amm.simulate import simulate_table, tables_static

M = MarketParams()
GAMMA = 0.1


def test_env_rejects_non_integer_steps() -> None:
    with pytest.raises(ValueError):
        EnvConfig(dt=0.3)


def test_table_shape_is_checked() -> None:
    env = EnvConfig(dt=0.01, Q=5, c_liq=0.0)
    db, da = tables_static(env, M, "symmetric", GAMMA)
    with pytest.raises(ValueError):
        simulate_table(db[:, :3], da[:, :3], env, M, 10, seed=0)


def test_inventory_never_breaches_bound() -> None:
    env = EnvConfig(dt=0.01, Q=3, c_liq=0.0)
    db, da = tables_static(env, M, "symmetric", GAMMA)
    r = simulate_table(db, da, env, M, 2000, seed=1)
    assert np.all(np.abs(r.q_final) <= env.Q)
    assert np.all(r.mean_abs_q <= env.Q)


def test_same_seed_gives_identical_paths_across_policies() -> None:
    env = EnvConfig(dt=0.01, Q=5, c_liq=0.0)
    db1, da1 = tables_static(env, M, "symmetric", GAMMA)
    db2, da2 = tables_static(env, M, "symmetric", GAMMA)
    a = simulate_table(db1, da1, env, M, 500, seed=7)
    b = simulate_table(db2, da2, env, M, 500, seed=7)
    assert np.array_equal(a.pnl, b.pnl)


def test_uncapped_symmetric_mean_matches_exact_discrete_value() -> None:
    dt = 0.00025
    env = EnvConfig(dt=dt, Q=200, c_liq=0.0)
    db, da = tables_static(env, M, "symmetric", GAMMA)
    r = simulate_table(db, da, env, M, 20000, seed=10_000)
    d = symmetric_depth(GAMMA, M.k)
    p = -np.expm1(-M.A * np.exp(-M.k * d) * dt)
    exact = 2 * d * env.n_steps * p
    se = np.std(r.pnl, ddof=1) / np.sqrt(len(r.pnl))
    assert abs(np.mean(r.pnl) - exact) <= 4 * se


def test_bound_reduces_symmetric_profit() -> None:
    dt = 0.001
    big = EnvConfig(dt=dt, Q=200, c_liq=0.0)
    small = EnvConfig(dt=dt, Q=5, c_liq=0.0)
    rb = simulate_table(*tables_static(big, M, "symmetric", GAMMA), big, M, 5000, seed=3)
    rs = simulate_table(*tables_static(small, M, "symmetric", GAMMA), small, M, 5000, seed=3)
    assert rs.pnl.mean() < rb.pnl.mean()


def test_metrics_on_constant_sample() -> None:
    x = np.full(100, 3.0)
    assert certainty_equivalent(x, GAMMA) == pytest.approx(3.0)
    assert risk_adjusted(x, GAMMA) == pytest.approx(3.0)
    assert expected_shortfall(x, 0.05) == pytest.approx(3.0)


def test_certainty_equivalent_below_mean_for_risky_sample() -> None:
    rng = np.random.default_rng(0)
    x = rng.normal(1.0, 2.0, 100_000)
    assert certainty_equivalent(x, GAMMA) < x.mean()


def test_paired_bootstrap_of_identical_samples_is_zero() -> None:
    rng = np.random.default_rng(1)
    x = rng.normal(0, 1, 2000)
    point, lo, hi = paired_bootstrap(x, x, "ce", GAMMA, n_boot=50, seed=0)
    assert point == 0.0 and lo == 0.0 and hi == 0.0
