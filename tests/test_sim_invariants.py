"""Physical invariant, CRN, determinism, and benchmark tests for the spread engine."""

from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import pytest

from fireline.contracts import WeatherSeries, World
from fireline.sim.engine import (
    apply_firebreak,
    apply_suppression,
    burn_probability_map,
    init_sim_state,
    prepare_landscape,
    rollout,
    step_sim_state,
)
from fireline.sim.rothermel import load_sim_config
from fireline.sim.smoke import generate_smoke_figure
from tests.fixtures.synthetic_world import compute_slope_aspect, make_synthetic_world, make_weather_series


def _flat_world(
    shape: tuple[int, int] = (64, 64),
    *,
    moisture: float = 0.12,
    fuel_type: int = 1,
    fuel_load: float = 0.8,
) -> World:
    h, w = shape
    elev = np.zeros((h, w), dtype=np.float32)
    slope, aspect = compute_slope_aspect(elev, 100.0)
    return World(
        elevation=elev,
        slope_rad=slope,
        aspect_rad=aspect,
        fuel_type=np.full((h, w), fuel_type, dtype=np.int32),
        fuel_load=np.full((h, w), fuel_load, dtype=np.float32),
        moisture=np.full((h, w), moisture, dtype=np.float32),
        flammable=np.ones((h, w), dtype=bool),
        asset_value=np.zeros((h, w), dtype=np.float32),
        name="flat_test",
        data_provenance="dev",
    )


def test_determinism_exact() -> None:
    world = make_synthetic_world()
    weather = make_weather_series(n_steps=30, wind_speed_ms=8.0, wind_dir_deg=270.0)
    r1 = rollout(world, weather, [(32, 16)], n_steps=30, seed_key="det-42", ensemble_k=8)
    r2 = rollout(world, weather, [(32, 16)], n_steps=30, seed_key="det-42", ensemble_k=8)
    assert np.array_equal(r1.burned_final, r2.burned_final)
    assert np.array_equal(r1.arrival_step, r2.arrival_step)
    assert np.array_equal(r1.timeline_burning, r2.timeline_burning)


def test_no_spread_into_non_flammable() -> None:
    world = _flat_world()
    # Solid non-flammable barrier across col 32
    world.flammable[:, 32] = False
    world.fuel_type[:, 32] = 0
    world.fuel_load[:, 32] = 0.0
    weather = make_weather_series(n_steps=40, wind_speed_ms=12.0, wind_dir_deg=270.0)
    res = rollout(world, weather, [(32, 20)], n_steps=40, seed_key="barrier-test", ensemble_k=12)
    assert not np.any(res.burned_final[:, :, 32:])


def test_firebreak_halts_spread() -> None:
    world = _flat_world()
    fb = np.zeros((64, 64), dtype=bool)
    fb[:, 30] = True
    weather = make_weather_series(n_steps=40, wind_speed_ms=12.0, wind_dir_deg=270.0)
    res = rollout(world, weather, [(32, 20)], n_steps=40, seed_key="fb-test", ensemble_k=12, firebreak_mask=fb)
    assert not np.any(res.burned_final[:, :, 30:])


def test_downwind_greater_than_upwind() -> None:
    world = _flat_world(moisture=0.10)
    # Wind FROM west (270 deg) -> blowing TOWARD east (+col)
    weather = make_weather_series(n_steps=20, wind_speed_ms=10.0, wind_dir_deg=270.0, rel_humidity=0.20)
    res = rollout(world, weather, [(32, 32)], n_steps=20, seed_key="wind-inv", ensemble_k=24)
    downwind_burned = res.burned_final[:, :, 33:].sum(axis=(1, 2)).mean()
    upwind_burned = res.burned_final[:, :, :32].sum(axis=(1, 2)).mean()
    assert downwind_burned > upwind_burned * 2.0


def test_upslope_greater_than_downslope() -> None:
    h, w = 64, 64
    rows, cols = np.mgrid[0:h, 0:w].astype(np.float32)
    # Elevation increases strictly toward the east (+col)
    elev = cols * 35.0
    slope, aspect = compute_slope_aspect(elev, 100.0)
    world = World(
        elevation=elev,
        slope_rad=slope,
        aspect_rad=aspect,
        fuel_type=np.ones((h, w), dtype=np.int32),
        fuel_load=np.full((h, w), 0.8, dtype=np.float32),
        moisture=np.full((h, w), 0.12, dtype=np.float32),
        flammable=np.ones((h, w), dtype=bool),
        asset_value=np.zeros((h, w), dtype=np.float32),
        name="slope_test",
        data_provenance="dev",
    )
    calm = make_weather_series(n_steps=20, wind_speed_ms=0.0, wind_dir_deg=270.0, rel_humidity=0.20)
    res = rollout(world, calm, [(32, 32)], n_steps=20, seed_key="slope-inv", ensemble_k=24)
    upslope_burned = res.burned_final[:, :, 33:].sum(axis=(1, 2)).mean()
    downslope_burned = res.burned_final[:, :, :32].sum(axis=(1, 2)).mean()
    assert upslope_burned > downslope_burned * 1.5


def test_wetter_fuel_burns_slower() -> None:
    dry = _flat_world(moisture=0.08)
    wet = _flat_world(moisture=0.30)
    extinct = _flat_world(moisture=0.50)
    weather = make_weather_series(n_steps=25, wind_speed_ms=6.0, wind_dir_deg=270.0, rel_humidity=0.30)
    r_dry = rollout(dry, weather, [(32, 32)], n_steps=25, seed_key="moist-inv", ensemble_k=16)
    r_wet = rollout(wet, weather, [(32, 32)], n_steps=25, seed_key="moist-inv", ensemble_k=16)
    r_ext = rollout(extinct, weather, [(32, 32)], n_steps=25, seed_key="moist-inv", ensemble_k=16)
    assert r_dry.burned_final.sum() > r_wet.burned_final.sum()
    # At moisture above extinction (0.40), fire cannot spread past ignition cell
    assert r_ext.burned_final.sum(axis=(1, 2)).max() == 1


def test_crn_policy_does_not_perturb_distant_fire() -> None:
    """Common Random Numbers: intervening far from a fire produces identical spread."""
    world = _flat_world(moisture=0.10)
    cfg = load_sim_config()
    land = prepare_landscape(world, cfg)
    weather = make_weather_series(n_steps=15, wind_speed_ms=5.0, wind_dir_deg=270.0, rel_humidity=0.25)

    s_a = init_sim_state(world, [(32, 32)], ensemble_k=4, cfg=cfg, landscape=land)
    s_b = init_sim_state(world, [(32, 32)], ensemble_k=4, cfg=cfg, landscape=land)

    for t in range(15):
        if t == 2:
            # Intervene at far corner (0, 0) in s_b only (fire never reaches there)
            apply_suppression(s_b, (0, 0), radius_cells=2.0, strength=1.0, cfg=cfg, seed_key="crn-test")
            apply_firebreak(s_b, (5, 5), radius_cells=1.0)
        step_sim_state(
            s_a, world, land,
            wind_speed_ms=float(weather.wind_speed_ms[t]),
            wind_dir_deg=float(weather.wind_dir_deg[t]),
            rel_humidity=float(weather.rel_humidity[t]),
            cfg=cfg,
            seed_key="crn-test",
        )
        step_sim_state(
            s_b, world, land,
            wind_speed_ms=float(weather.wind_speed_ms[t]),
            wind_dir_deg=float(weather.wind_dir_deg[t]),
            rel_humidity=float(weather.rel_humidity[t]),
            cfg=cfg,
            seed_key="crn-test",
        )

    assert np.array_equal(s_a.arrival_step[:, 10:, 10:], s_b.arrival_step[:, 10:, 10:])


def test_burn_probability_map_horizons() -> None:
    world = make_synthetic_world()
    weather = make_weather_series(n_steps=40, wind_speed_ms=7.0, wind_dir_deg=270.0)
    bp = burn_probability_map(world, weather, [(32, 16)], k=8, horizons_steps=(6, 18, 36), seed_key="bp-test")
    assert set(bp.keys()) == {6, 18, 36}
    for h_step, arr in bp.items():
        assert arr.shape == (64, 64)
        assert float(arr.min()) >= 0.0 and float(arr.max()) <= 1.0
    # Monotonic non-decreasing cumulative burn probability with horizon
    assert np.all(bp[18] >= bp[6] - 1e-6)
    assert np.all(bp[36] >= bp[18] - 1e-6)


def test_benchmark_100x32_under_5s() -> None:
    world = make_synthetic_world()
    weather = make_weather_series(n_steps=100, wind_speed_ms=8.0, wind_dir_deg=270.0, wind_shift=True)
    # Warm-up small call
    rollout(world, weather, [(32, 16)], n_steps=5, seed_key="warm", ensemble_k=2)

    t0 = time.perf_counter()
    res = rollout(world, weather, [(32, 16)], n_steps=100, seed_key="bench", ensemble_k=32)
    elapsed = time.perf_counter() - t0
    assert res.burned_final.shape == (32, 64, 64)
    assert elapsed < 5.0, f"Benchmark exceeded 5s: {elapsed:.2f}s"


def test_smoke_figure_generation(tmp_path: Path) -> None:
    out = generate_smoke_figure(tmp_path / "smoke.png")
    assert out.exists() and out.stat().st_size > 10_000
