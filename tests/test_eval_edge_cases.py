"""Edge-case hardening tests for simulator, agents, and planner (A-7)."""

from __future__ import annotations

import numpy as np

from fireline.agents.policies import GreedyNearestPolicy
from fireline.agents.runner import run_episode
from fireline.agents.units import UnitState
from fireline.contracts import UnitSpec, World
from fireline.planner.policy import RecedingHorizonPolicy
from fireline.sim.engine import rollout
from tests.fixtures.synthetic_world import compute_slope_aspect, make_synthetic_world, make_weather_series


def test_ignition_on_grid_boundaries() -> None:
    world = make_synthetic_world()
    weather = make_weather_series(n_steps=16, wind_speed_ms=6.0, wind_dir_deg=270.0)
    corners = [(0, 0), (0, 63), (63, 0), (63, 63)]
    res = rollout(world, weather, corners, n_steps=16, seed_key="edge-corners", ensemble_k=4)
    assert res.burned_final.shape == (4, 64, 64)
    assert np.all(np.isfinite(res.burn_prob))


def test_no_flammable_path_isolated_ignition() -> None:
    h, w = 32, 32
    elev = np.zeros((h, w), dtype=np.float32)
    slope, aspect = compute_slope_aspect(elev, 100.0)
    flam = np.zeros((h, w), dtype=bool)
    flam[16, 16] = True
    world = World(
        elevation=elev,
        slope_rad=slope,
        aspect_rad=aspect,
        fuel_type=flam.astype(np.int32),
        fuel_load=flam.astype(np.float32) * 1.0,
        moisture=np.full((h, w), 0.15, dtype=np.float32),
        flammable=flam,
        asset_value=np.zeros((h, w), dtype=np.float32),
        name="isolated",
        data_provenance="dev",
    )
    weather = make_weather_series(n_steps=20, wind_speed_ms=10.0)
    res = rollout(world, weather, [(16, 16)], n_steps=20, seed_key="isolated", ensemble_k=4)
    assert np.all(res.burned_final.sum(axis=(1, 2)) == 1)


def test_all_units_on_cooldown() -> None:
    world = make_synthetic_world()
    weather = make_weather_series(n_steps=12, wind_speed_ms=5.0)
    spec = UnitSpec(
        unit_type="cd_only",
        speed_cells_per_step=3.0,
        water_capacity=10.0,
        cooldown_steps=50,
        suppression_radius_cells=1.5,
        suppression_strength=0.8,
        assumption=True,
    )
    fleet = [
        UnitState(unit_id="C1", spec=spec, rc=(20, 20), water_left=10.0, cooldown_left=20),
        UnitState(unit_id="C2", spec=spec, rc=(40, 40), water_left=10.0, cooldown_left=20),
    ]
    res = run_episode(
        world=world,
        weather=weather,
        ignitions=[(32, 20)],
        policy=RecedingHorizonPolicy(horizon_steps=6, ensemble_k=3),
        seed=0,
        n_steps=10,
        scenario="all_cd",
        units=fleet,
        log_decisions=True,
    )
    assert res.suppression_actions == 0
    assert res.resource_use == 0.0
    assert all(a["reason_code"] == "COOLDOWN" for rec in res.decision_records for a in rec.actions)


def test_zero_wind_and_extreme_wind_stability() -> None:
    world = make_synthetic_world()
    w_zero = make_weather_series(n_steps=20, wind_speed_ms=0.0, wind_dir_deg=0.0)
    w_ext = make_weather_series(n_steps=20, wind_speed_ms=45.0, wind_dir_deg=135.0)
    r_zero = rollout(world, w_zero, [(32, 20)], n_steps=20, seed_key="w0", ensemble_k=6)
    r_ext = rollout(world, w_ext, [(32, 20)], n_steps=20, seed_key="wext", ensemble_k=6)
    assert np.all(np.isfinite(r_zero.burn_prob))
    assert np.all(np.isfinite(r_ext.burn_prob))
    assert r_ext.burned_final.sum() >= r_zero.burned_final.sum()
    # Planner also runs cleanly under extreme wind
    ep = run_episode(
        world=world,
        weather=w_ext,
        ignitions=[(32, 20)],
        policy=RecedingHorizonPolicy(horizon_steps=6, ensemble_k=4),
        seed=2,
        n_steps=15,
        scenario="extreme_wind",
    )
    assert ep.burned_area_ha >= 1.0
    assert 0.0 <= ep.assets_protected_ratio <= 1.0
    assert GreedyNearestPolicy().name == "B1_greedy_nearest"


def test_real_world_dev_integration_if_present() -> None:
    """Validate Lane B's data/processed/world_dev.npz end-to-end when available (A-7)."""
    from pathlib import Path
    from fireline.contracts import load_world, validate_world

    dev_npz = Path(__file__).resolve().parents[1] / "data" / "processed" / "world_dev.npz"
    if not dev_npz.exists():
        return
    world, weather = load_world(dev_npz)
    summary = validate_world(world, weather, require_standard_shape=True)
    assert summary["ok"] is True
    assert summary["data_provenance"] == "dev"
    # Pick a flammable cell east of the road barrier
    flam_rc = np.argwhere(world.flammable & (np.arange(world.shape[1])[None, :] >= 24))
    ign = (int(flam_rc[len(flam_rc) // 2, 0]), int(flam_rc[len(flam_rc) // 2, 1]))
    res = rollout(world, weather, [ign], n_steps=24, seed_key="dev-integ", ensemble_k=4)
    assert np.all(np.isfinite(res.burn_prob))
    assert res.burned_final.sum() >= 4
    ep = run_episode(
        world=world,
        weather=weather,
        ignitions=[ign],
        policy=RecedingHorizonPolicy(horizon_steps=6, ensemble_k=3),
        seed=0,
        n_steps=16,
        scenario="dev_integ",
    )
    assert ep.data_provenance == "dev"
    assert 0.0 <= ep.assets_protected_ratio <= 1.0
