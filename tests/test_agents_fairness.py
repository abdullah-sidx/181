"""Counterfactual checks for common command inputs and shared resource limits."""
import numpy as np
import pytest

from fireline.agents.policies import GreedyNearestPolicy, StaticRiskPolicy
from fireline.agents.runner import run_episode
from fireline.agents.units import instantiate_fleet
from fireline.planner.policy import RecedingHorizonPolicy
from tests.fixtures.synthetic_world import make_synthetic_world, make_weather_series


def test_no_future_weather_or_world_rng_in_dispatch():
    world = make_synthetic_world()
    first = make_weather_series(n_steps=5)
    second = make_weather_series(n_steps=5)
    second.wind_speed_ms[1:] = 99
    second.wind_dir_deg[1:] = 31
    second.rel_humidity[1:] = 1

    class Inspect(RecedingHorizonPolicy):
        def plan_actions(self, **kwargs):
            assert kwargs["seed"] == 0 and kwargs["scenario"] == "dispatch"
            assert kwargs["weather"].n_steps == 1
            return super().plan_actions(**kwargs)

    def observe(wx, seed):
        ep = run_episode(world=world, weather=wx, ignitions=[(32, 20)], n_steps=2,
                         seed=seed, policy=Inspect(), scenario="secret", log_decisions=True)
        row = ep.decision_records[0]
        return row.actions, row.situation
    assert observe(first, 713) == observe(second, 949)


@pytest.mark.parametrize("policy", [GreedyNearestPolicy(), StaticRiskPolicy(), RecedingHorizonPolicy()])
def test_same_constraints_even_when_every_unit_cooling(policy):
    world = make_synthetic_world()
    units = instantiate_fleet(world.shape)
    for u in units:
        u.cooldown_left = 2
    ep = run_episode(world=world, weather=make_weather_series(), ignitions=[(32, 20)],
                     policy=policy, units=units, n_steps=4, seed=42, log_decisions=True)
    assert all(a["action"] == "hold" for rec in ep.decision_records[:2] for a in rec.actions)
    assert ep.water_used <= sum(u.water_left for u in units)
    for u in units:
        trail = np.array(ep.unit_trails[u.unit_id])
        assert np.all(trail[:3] == u.rc)
        assert np.all(np.linalg.norm(np.diff(trail, axis=0), axis=1) <= u.spec.speed_cells_per_step)
    assert len(ep.decision_ms) == len(ep.decision_records)
