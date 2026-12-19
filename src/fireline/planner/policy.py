"""Receding-horizon threat-weighted firefighting planner policy."""

from __future__ import annotations

from typing import Any

from fireline.agents.units import UnitAction, UnitState
from fireline.contracts import WeatherSeries, World
from fireline.planner.assign import assign_units
from fireline.planner.threat import estimate_threat, extract_candidate_targets
from fireline.sim.engine import SimState, StaticLandscape
from fireline.sim.rothermel import SimConfig
from fireline.sim.states import BURNING


class RecedingHorizonPolicy:
    """Optimised planner: ensemble lookahead -> threat map -> Hungarian assignment."""

    def __init__(
        self,
        *,
        name: str = "optimised_rh",
        horizon_steps: int = 12,
        ensemble_k: int = 8,
        use_ensemble: bool = True,
        use_wind_forecast: bool = True,
        use_hungarian: bool = True,
        allow_preemptive: bool = True,
        discount_delay: bool = True,
        travel_cost_weight: float = 0.45,
        hysteresis_bonus: float = 0.65,
        asset_weight: float = 4.0,
        preempt_min_prob: float = 0.25,
    ) -> None:
        self.name = name
        self.discount_delay = discount_delay
        self.horizon_steps = int(horizon_steps)
        self.ensemble_k = int(ensemble_k)
        self.use_ensemble = bool(use_ensemble)
        self.use_wind_forecast = bool(use_wind_forecast)
        self.use_hungarian = bool(use_hungarian)
        self.allow_preemptive = bool(allow_preemptive)
        self.travel_cost_weight = float(travel_cost_weight)
        self.hysteresis_bonus = float(hysteresis_bonus)
        self.asset_weight = float(asset_weight)
        self.preempt_min_prob = float(preempt_min_prob)

    def plan_actions(
        self,
        *,
        step: int,
        world: World,
        sim_state: SimState,
        landscape: StaticLandscape,
        weather: WeatherSeries,
        units: list[UnitState],
        cfg: SimConfig,
        scenario: str,
        seed: int,
    ) -> tuple[list[UnitAction], dict[str, Any]]:
        if not (sim_state.state[0] == BURNING).any():
            actions = [
                UnitAction(unit_id=u.unit_id, action="hold", target_rc=None, score=0.0, reason_code="NO_ACTIVE_FIRE")
                for u in units
            ]
            return actions, {"top_threat_cells": []}

        # Skip expensive rollout if all units are currently unavailable
        if all(not u.is_available for u in units):
            actions = []
            for u in units:
                rc_code = "COOLDOWN" if u.cooldown_left > 0 else "NO_WATER"
                actions.append(
                    UnitAction(unit_id=u.unit_id, action="hold", target_rc=None, score=0.0, reason_code=rc_code)
                )
            return actions, {"top_threat_cells": []}

        threat = estimate_threat(
            step=step,
            world=world,
            sim_state=sim_state,
            weather=weather,
            cfg=cfg,
            scenario=scenario,
            seed=seed,
            horizon_steps=self.horizon_steps,
            ensemble_k=self.ensemble_k,
            use_ensemble=self.use_ensemble,
            use_wind_forecast=self.use_wind_forecast,
            asset_weight=self.asset_weight,
        )

        candidates = extract_candidate_targets(
            world=world,
            sim_state=sim_state,
            threat=threat,
            allow_preemptive=self.allow_preemptive,
            preempt_min_prob=self.preempt_min_prob,
        )

        actions = assign_units(
            units,
            candidates,
            discount_delay=self.discount_delay,
            use_hungarian=self.use_hungarian,
            travel_cost_weight=self.travel_cost_weight,
            hysteresis_bonus=self.hysteresis_bonus,
        )

        top_cands = sorted(candidates, key=lambda c: c.score, reverse=True)[:5]
        top_threat = [
            {
                "rc": [int(c.rc[0]), int(c.rc[1])],
                "kind": c.kind,
                "p_burn": round(float(c.p_burn), 3),
                "mean_arrival_steps": round(float(c.mean_arrival), 2),
                "threat_score": round(float(c.score), 3),
            }
            for c in top_cands
        ]
        return actions, {"top_threat_cells": top_threat}
