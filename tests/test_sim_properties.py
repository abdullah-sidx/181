"""Reproducible property sweeps over boundaries, grid dimensions, physics and ingest."""
from dataclasses import replace
import numpy as np
import pytest

from fireline.data.align import resample_raster
from fireline.evaluation.ellipse import reference_ratio
from fireline.sim.engine import init_sim_state, rollout, apply_suppression
from fireline.sim.rothermel import load_sim_config, moisture_damping
from tests.fixtures.synthetic_world import make_synthetic_world, make_weather_series


@pytest.mark.parametrize("seed", range(10))
def test_extreme_weather_and_empty_fuel(seed):
    rng = np.random.default_rng(seed)
    h, w = map(int, rng.integers(7, 39, size=2))
    world = make_synthetic_world(shape=(h, w))
    world.flammable.fill(seed % 3 != 0)
    if not world.flammable.any():
        world.fuel_load.fill(0)
        world.fuel_type.fill(0)
    wx = make_weather_series(n_steps=5, wind_speed_ms=[0, 1e5][seed % 2],
                             wind_dir_deg=float(rng.uniform(0, 360)), rel_humidity=float(seed % 2))
    def simulate():
        return rollout(world, wx, [(0, 0), (h-1, w-1)], 5, seed, ensemble_k=3)
    a = simulate()
    assert np.array_equal(a.arrival_step, simulate().arrival_step)
    assert not np.any(a.burned_final[:, ~world.flammable])
    assert np.all((0 <= a.burn_prob) & (a.burn_prob <= 1))
    assert not np.any(a.burned_final[:, 0, -1])


def test_water_applied_once_and_zero_effect_control():
    cfg = replace(load_sim_config(), direct_extinguish_prob_base=1, wet_moisture_boost=.1)
    world = make_synthetic_world()
    world.flammable.fill(True)
    world.moisture.fill(.1)
    state = init_sim_state(world, [(1, 1)])
    assert apply_suppression(state, (1, 1), radius_cells=0, strength=1, cfg=cfg) == (1, 0)
    assert state.moisture[0, 1, 1] == pytest.approx(.2)
    zero = replace(cfg, wet_moisture_boost=0)
    assert apply_suppression(state, (1, 2), radius_cells=0, strength=0, cfg=zero) == (0, 0)


def test_reference_equations():
    eta = moisture_damping(np.array([0., .2, .4, .5]), .4)
    np.testing.assert_allclose(eta, [1, .5425, 0, 0], atol=1e-6)
    assert reference_ratio(0) == pytest.approx(1)
    assert reference_ratio(2) == pytest.approx(1.505, abs=.001)
    assert reference_ratio(100) == 8


def test_pooling_properties():
    rng = np.random.default_rng(421)
    for _ in range(25):
        h, w = map(int, rng.integers(2, 25, 2))
        a = rng.normal(size=(2*h, 2*w))
        b = resample_raster(a, (h, w))
        assert b.mean() == pytest.approx(a.mean())
        assert set(np.unique(resample_raster(np.sign(a), (h, w), kind="categorical"))) <= {-1, 1}
