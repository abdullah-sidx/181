import math

import numpy as np

from fireline.sim.engine import init_sim_state, prepare_landscape, step_sim_state
from fireline.sim.rothermel import load_sim_config
from tests.fixtures.synthetic_world import make_synthetic_world


def test_flat_dry_one_step_paired_sources_against_poisson_solution():
    world = make_synthetic_world(shape=(7, 7))
    world.elevation.fill(0)
    world.fuel_type.fill(1)
    world.flammable.fill(True)
    world.moisture.fill(0)
    cfg = load_sim_config()
    land = prepare_landscape(world, cfg)
    n = 8192
    state = init_sim_state(world, [(3, 2), (3, 4)], ensemble_k=n, cfg=cfg, landscape=land)
    step_sim_state(state, world, land, wind_speed_ms=0, wind_dir_deg=0,
                   rel_humidity=cfg.reference_rh, cfg=cfg, seed_key="flat-dry")
    hazard = float(land.base_ros[3, 2]) * cfg.rate_scale * world.step_min / world.cell_size_m
    assert hazard > 0
    for rc, weight in [((3, 1), 1), ((2, 1), 1 / math.sqrt(2)), ((3, 3), 2)]:
        p = -math.expm1(-weight * hazard)
        observed = np.mean(state.arrival_step[:, rc[0], rc[1]] == 1)
        assert abs(observed - p) <= 5 * math.sqrt(p * (1 - p) / n) + 1 / n
    assert np.all(state.arrival_step[:, 0, :] == -1)
