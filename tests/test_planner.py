"""Tests for the receding-horizon planner, constraints, determinism, and log schema."""

from __future__ import annotations

import json
import math
from pathlib import Path

from fireline.agents.runner import run_episode, write_decision_log
from fireline.planner.policy import RecedingHorizonPolicy
from tests.fixtures.synthetic_world import make_synthetic_world, make_weather_series

REQUIRED_LOG_KEYS = {
    "schema_version",
    "scenario",
    "seed",
    "step",
    "time_min",
    "situation",
    "actions",
    "rationale_text",
    "data_provenance",
}
REQUIRED_SIT_KEYS = {
    "fire_front_summary",
    "wind_now",
    "wind_forecast",
    "units",
    "top_threat_cells",
}


def test_planner_determinism_and_log_schema(tmp_path: Path) -> None:
    world = make_synthetic_world()
    weather = make_weather_series(n_steps=30, wind_speed_ms=7.0, wind_dir_deg=270.0, wind_shift=True, shift_step=12)
    pol = RecedingHorizonPolicy(horizon_steps=8, ensemble_k=4)

    r1 = run_episode(world=world, weather=weather, ignitions=[(32, 20)], policy=pol, seed=42, n_steps=20, scenario="p_det", log_decisions=True)
    r2 = run_episode(world=world, weather=weather, ignitions=[(32, 20)], policy=pol, seed=42, n_steps=20, scenario="p_det", log_decisions=True)

    assert r1.metrics_dict() == r2.metrics_dict()
    assert len(r1.decision_records) == len(r2.decision_records)
    assert len(r1.decision_records) > 0

    log_path = write_decision_log(r1.decision_records, tmp_path / "p_det_42.jsonl")
    lines = log_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == len(r1.decision_records)

    for line in lines:
        obj = json.loads(line)
        assert REQUIRED_LOG_KEYS.issubset(obj.keys())
        assert REQUIRED_SIT_KEYS.issubset(obj["situation"].keys())
        assert obj["data_provenance"] == "dev"
        assert isinstance(obj["rationale_text"], str) and len(obj["rationale_text"]) > 10
        for act in obj["actions"]:
            assert {"unit_id", "action", "target_rc", "score", "reason_code"}.issubset(act.keys())


def test_planner_ablation_flags_respect_constraints() -> None:
    world = make_synthetic_world()
    weather = make_weather_series(n_steps=24, wind_speed_ms=7.0, wind_dir_deg=270.0)
    variants = [
        RecedingHorizonPolicy(name="no_ens", use_ensemble=False, horizon_steps=6),
        RecedingHorizonPolicy(name="no_wf", use_wind_forecast=False, horizon_steps=6, ensemble_k=3),
        RecedingHorizonPolicy(name="greedy_assign", use_hungarian=False, horizon_steps=6, ensemble_k=3),
        RecedingHorizonPolicy(name="direct_only", allow_preemptive=False, horizon_steps=6, ensemble_k=3),
    ]
    for pol in variants:
        res = run_episode(world=world, weather=weather, ignitions=[(32, 20)], policy=pol, seed=5, n_steps=18, scenario="ablate_smoke")
        assert 0.0 <= res.assets_protected_ratio <= 1.0
        assert res.burned_area_ha >= 1.0
        # Verify trails never violate finite coords
        for uid, trail in res.unit_trails.items():
            assert len(trail) >= 1
            for r, c in trail:
                assert 0 <= r < 64 and 0 <= c < 64
