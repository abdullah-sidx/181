"""Tests for frozen FIRELINE contracts and the synthetic fixture world."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from fireline.contracts import (
    DecisionRecord,
    RolloutResult,
    UnitSpec,
    WeatherSeries,
    build_results_metadata,
    load_world,
    validate_weather,
    validate_world,
    save_world,
)
from tests.fixtures.synthetic_world import make_synthetic_world, make_weather_series


def test_synthetic_world_validates_against_contract() -> None:
    world = make_synthetic_world()
    weather = make_weather_series(n_steps=72, wind_shift=True)
    summary = validate_world(world, weather, require_standard_shape=True)
    assert summary["ok"] is True
    assert summary["shape"] == [64, 64]
    assert summary["data_provenance"] == "dev"
    assert summary["has_road_mask"] is True
    assert summary["has_water_mask"] is True
    assert summary["flammable_cells"] < 64 * 64
    assert summary["total_asset_value"] > 0.0
    assert weather.n_steps == 72
    assert weather.wind_dir_deg[0] != weather.wind_dir_deg[-1]


def test_world_roundtrip_save_load(tmp_path: Path) -> None:
    world = make_synthetic_world()
    weather = make_weather_series(n_steps=24, wind_shift=False)
    npz_path, meta_path = save_world(world, weather, tmp_path, name="roundtrip")
    assert npz_path.name == "world_roundtrip.npz"
    assert meta_path.name == "world_roundtrip.meta.json"

    loaded_world, loaded_weather = load_world(npz_path, meta_path)
    assert loaded_world.shape == world.shape
    assert np.allclose(loaded_world.elevation, world.elevation)
    assert np.array_equal(loaded_world.flammable, world.flammable)
    assert np.array_equal(loaded_world.fuel_type, world.fuel_type)
    assert np.allclose(loaded_weather.wind_speed_ms, weather.wind_speed_ms)
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    assert meta["data_provenance"] == "dev"
    assert "units" in meta


def test_validate_world_catches_bad_inputs() -> None:
    world = make_synthetic_world()
    world.moisture[0, 0] = 1.5
    with pytest.raises(ValueError, match="moisture"):
        validate_world(world)

    bad_weather = WeatherSeries(
        wind_speed_ms=np.array([-1.0, 2.0]),
        wind_dir_deg=np.array([270.0, 270.0]),
        temp_c=np.array([30.0, 30.0]),
        rel_humidity=np.array([0.3, 0.3]),
    )
    with pytest.raises(ValueError, match="wind_speed_ms"):
        validate_weather(bad_weather)


def test_decision_record_and_results_metadata() -> None:
    rec = DecisionRecord(
        schema_version="1.0.0",
        scenario="calm",
        seed=42,
        step=0,
        time_min=0.0,
        situation={
            "fire_front_summary": {"burning": 1, "burned": 1},
            "wind_now": {"speed_ms": 5.0, "dir_deg": 270.0},
            "wind_forecast": [],
            "units": [],
            "top_threat_cells": [],
        },
        actions=[],
        rationale_text="No actions assigned at step 0.",
        data_provenance="dev",
    )
    payload = json.loads(rec.to_json())
    assert payload["scenario"] == "calm"
    assert payload["data_provenance"] == "dev"

    meta = build_results_metadata(
        data_provenance="dev",
        seed_info={"seeds": [0, 1, 2]},
        config_paths=["pyproject.toml"],
    )
    for key in ("schema_version", "generated_at", "git_commit", "seed_info", "config_hash", "data_provenance"):
        assert key in meta
    assert meta["data_provenance"] == "dev"


def test_unitspec_and_rollout_result_types() -> None:
    u = UnitSpec(
        unit_type="dummy_alpha",
        speed_cells_per_step=4.0,
        water_capacity=10.0,
        cooldown_steps=1,
        suppression_radius_cells=1.5,
        suppression_strength=0.8,
        assumption=True,
    )
    assert u.assumption is True
    res = RolloutResult(
        burn_prob=np.zeros((64, 64), dtype=np.float32),
        arrival_step=np.full((2, 64, 64), -1, dtype=np.int32),
        burned_final=np.zeros((2, 64, 64), dtype=bool),
        timeline_burning=np.zeros((2, 10), dtype=np.int32),
    )
    assert res.burn_prob.shape == (64, 64)


def test_config_hash_is_portable_but_binary_inputs_are_exact(tmp_path):
    from fireline.contracts import compute_config_hash

    for suffix in ("yaml", "jsonl", "npz", "parquet"):
        path = tmp_path / ("config." + suffix)
        path.write_bytes(b"one\ntwo\n")
        lf = compute_config_hash(path)
        path.write_bytes(b"one\r\ntwo\r\n")
        assert (lf == compute_config_hash(path)) == (suffix in ("yaml", "jsonl"))
        path.write_bytes(b"one\nthree\n")
        assert lf != compute_config_hash(path)
