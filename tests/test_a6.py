import numpy as np
import pytest

from amm.controllers import AdaptiveConfig, AdaptiveController, BlockStats
from amm.estimators import Grid, exposure_rank_check, fit_surface_diagnostics
from amm.params import EnvConfig


def test_covariance_transform_and_correlation() -> None:
    info = np.array([[12., 3.], [3., 7.]])
    true_cov = np.linalg.inv(info)
    for h in (0.25, 0.125):
        grid = Grid(h=h, variance="a6")
        coords = np.stack([grid.la_flat - grid.la_axis[3], grid.lk_flat - grid.lk_axis[3]], axis=1)
        surface = (-0.5 * np.einsum("ni,ij,nj->n", coords, info, coords))[None, :]
        _, _, _, _, cov, flag = fit_surface_diagnostics(surface, grid, information_factor=0.6)
        assert flag[0]
        assert cov[0] == pytest.approx(0.6 * true_cov[[0, 0, 1], [0, 1, 1]])


def test_condition_flag_and_boundary() -> None:
    grid = Grid(variance="a6")
    x = grid.la_flat - grid.la_axis[3]
    y = grid.lk_flat - grid.lk_axis[3]
    for surface in (-x*x - 1e-6*y*y, x - y*y, np.zeros_like(x)):
        _, _, va, vk, _, flag = fit_surface_diagnostics(surface[None, :], grid)
        assert not flag[0]
        assert va[0] == vk[0] == pytest.approx((grid.n * grid.h / 2)**2)


def test_weight_decay_tracks_active_trials() -> None:
    ctrl = AdaptiveController("B4", EnvConfig(), 1, AdaptiveConfig(grid_variance="a6"), 10)
    a = np.array([1.0])
    stats = BlockStats(a*4, a*10, a, a*10, a, a*.6, a*.7)
    ctrl.end_block(stats)
    ctrl.end_block(stats)
    assert ctrl.weight_sum[0] == pytest.approx(20*(1+ctrl.rho_fill))
    assert ctrl.weight_sq_sum[0] == pytest.approx(20*(1+ctrl.rho_fill**2))


def test_exact_constant_quote_distance_is_unidentified() -> None:
    w = np.array([1000., 1000.])
    d = np.array([0.65, 0.65])
    flag = exposure_rank_check(w, w*d, w*(d*d + np.array([0., 0.12])))
    assert flag.tolist() == [False, True]
