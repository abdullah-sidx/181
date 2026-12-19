"""Tests for generic firefighting units, constraints, and baseline policies."""

from __future__ import annotations

import math

import pytest

from fireline.agents.policies import GreedyNearestPolicy, NoInterventionPolicy
from fireline.agents.runner import run_episode
from fireline.agents.units import UnitAction, UnitState, instantiate_fleet, load_unit_specs
from fireline.contracts import UnitSpec
from fireline.sim.engine import init_sim_state
from fireline.sim.rothermel import load_sim_config
from tests.fixtures.synthetic_world import make_synthetic_world, make_weather_series


def test_units_yaml_has_generic_assumption_types() -> None:
    specs = load_unit_specs()
    assert len(specs) >= 3
    for utype, spec in specs.items():
        assert isinstance(spec, UnitSpec)
        assert spec.assumption is True, f"{utype} must be flagged assumption: true before hour-12 core specs"
        assert spec.speed_cells_per_step > 0
        assert spec.water_capacity > 0
        assert spec.cooldown_steps >= 0
        assert spec.suppression_radius_cells > 0
        assert 0.0 < spec.suppression_strength <= 1.0


def test_speed_constraint_never_violated() -> None:
    spec = UnitSpec(
        unit_type="slow_test",
        speed_cells_per_step=3.0,
        water_capacity=5.0,
        cooldown_steps=1,
        suppression_radius_cells=1.0,
        suppression_strength=0.8,
        assumption=True,
    )
    unit = UnitState(unit_id="T1", spec=spec, rc=(0, 0), water_left=5.0)
    for _ in range(15):
        prev = unit.rc
        d = unit.move_toward((60, 60), (64, 64))
        assert d <= spec.speed_cells_per_step + 1e-6
        assert math.hypot(unit.rc[0] - prev[0], unit.rc[1] - prev[1]) <= spec.speed_cells_per_step + 1e-6


def test_cooldown_and_capacity_constraints_enforced() -> None:
    """Custom aggressive policy that illegally tries to suppress every step must be blocked."""

    class SpamSuppressPolicy:
        name = "spam_illegal"

        def plan_actions(self, *, units, **kwargs):
            return (
                [UnitAction(unit_id=u.unit_id, action="suppress", target_rc=u.rc, score=1.0, reason_code="SPAM") for u in units],
                {"top_threat_cells": []},
            )

    spec = UnitSpec(
        unit_type="cap_test",
        speed_cells_per_step=2.0,
        water_capacity=3.0,
        cooldown_steps=2,
        suppression_radius_cells=1.5,
        suppression_strength=0.9,
        assumption=True,
    )
    fleet = [UnitState(unit_id="T1", spec=spec, rc=(32, 16), water_left=3.0)]
    world = make_synthetic_world()
    weather = make_weather_series(n_steps=20, wind_speed_ms=5.0)
    res = run_episode(
        world=world,
        weather=weather,
        ignitions=[(32, 16)],
        policy=SpamSuppressPolicy(),
        seed=1,
        n_steps=20,
        scenario="constraint_test",
        units=fleet,
        log_decisions=True,
    )
    # Water capacity is strictly 3.0 -> max 3 suppressions even over 20 steps
    assert res.suppression_actions <= 3
    assert res.resource_use <= 3.0 + 1e-6

    # Verify cooldown gap: between any two actions where unit was available and acted,
    # next step(s) show cooldown_left > 0
    saw_cooldown = any(
        rec.situation["units"][0]["cooldown_left"] > 0
        for rec in res.decision_records
    )
    assert saw_cooldown or res.suppression_actions <= 1


def test_identical_initial_conditions_and_b1_beats_or_equals_b0() -> None:
    world = make_synthetic_world()
    weather = make_weather_series(n_steps=36, wind_speed_ms=6.0, wind_dir_deg=270.0)
    r0 = run_episode(world=world, weather=weather, ignitions=[(32, 20)], policy=NoInterventionPolicy(), seed=7, n_steps=36, scenario="base")
    r1 = run_episode(world=world, weather=weather, ignitions=[(32, 20)], policy=GreedyNearestPolicy(), seed=7, n_steps=36, scenario="base")

    assert r0.resource_use == 0.0
    assert r0.travel_m == 0.0
    assert r1.suppression_actions > 0
    assert r1.travel_m > 0.0
    assert r1.burned_area_ha <= r0.burned_area_ha
    # Reproducibility check
    r1_rep = run_episode(world=world, weather=weather, ignitions=[(32, 20)], policy=GreedyNearestPolicy(), seed=7, n_steps=36, scenario="base")
    assert r1.metrics_dict() == r1_rep.metrics_dict()
    assert r1.data_provenance == "dev"


def test_instantiate_fleet_scaling_for_sensitivity() -> None:
    f0 = instantiate_fleet((64, 64), max_units=0)
    f3 = instantiate_fleet((64, 64), max_units=3)
    f8 = instantiate_fleet((64, 64), max_units=8)
    assert len(f0) == 0
    assert len(f3) == 3
    assert len(f8) == 8
    assert len({u.unit_id for u in f8}) == 8
