"""Baseline firefighting policies (B0 no intervention, B1 greedy nearest fire)."""

from __future__ import annotations

import math
from typing import Any, Protocol

import numpy as np
from scipy.ndimage import binary_dilation

from fireline.agents.units import UnitAction, UnitState
from fireline.contracts import WeatherSeries, World
from fireline.sim.engine import SimState, StaticLandscape
from fireline.sim.rothermel import SimConfig
from fireline.sim.states import BURNING, UNBURNED


class Policy(Protocol):
    """Interface implemented by baselines and the receding-horizon planner."""

    name: str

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
        ...


class NoInterventionPolicy:
    """B0: Do nothing (uncontrolled wildfire reference baseline)."""

    name = "B0_no_intervention"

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
        actions = [
            UnitAction(unit_id=u.unit_id, action="hold", target_rc=None, score=0.0, reason_code="NO_INTERVENTION")
            for u in units
        ]
        return actions, {"top_threat_cells": []}


class GreedyNearestPolicy:
    """B1: Each available unit targets the nearest active burning cell."""

    name = "B1_greedy_nearest"
    static_priority = False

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
        burning_rc = np.argwhere(sim_state.state[0] == BURNING)
        actions: list[UnitAction] = []
        if len(burning_rc) == 0:
            for u in units:
                actions.append(
                    UnitAction(unit_id=u.unit_id, action="hold", target_rc=None, score=0.0, reason_code="NO_ACTIVE_FIRE")
                )
            return actions, {"top_threat_cells": []}

        # Avoid piling every unit onto the exact same cell when multiple exist
        active = burning_rc
        line_targets = None
        claimed: set[tuple[int, int]] = set()
        for u in units:
            if u.cooldown_left > 0:
                actions.append(
                    UnitAction(unit_id=u.unit_id, action="hold", target_rc=None, score=0.0, reason_code="COOLDOWN")
                )
                continue
            if u.water_left < 1.0 and not u.spec.can_build_firebreak:
                actions.append(
                    UnitAction(unit_id=u.unit_id, action="hold", target_rc=None, score=0.0, reason_code="NO_WATER")
                )
                continue

            burning_rc = active
            if u.water_left < 1.0:
                if line_targets is None:
                    perimeter = binary_dilation(sim_state.state[0] == BURNING, structure=np.ones((3, 3)))
                    line_targets = np.argwhere(perimeter & (sim_state.state[0] == UNBURNED))
                burning_rc = line_targets
                if not len(burning_rc):
                    actions.append(UnitAction(u.unit_id, "hold", None, 0.0, "NO_LINE_TARGET"))
                    continue
            dists = np.hypot(burning_rc[:, 0] - u.rc[0], burning_rc[:, 1] - u.rc[1])
            priorities = 1.0 / (1.0 + dists)
            if self.static_priority:
                rows, cols = burning_rc.T
                for raster in (world.asset_value, world.fuel_load):
                    priorities *= 1 + raster[rows, cols] / max(float(raster.max()), 1e-9)
            order = np.argsort(-priorities)
            chosen_idx = int(order[0])
            for idx in order:
                cand = (int(burning_rc[idx, 0]), int(burning_rc[idx, 1]))
                if cand not in claimed:
                    chosen_idx = int(idx)
                    break
            tr, tc = int(burning_rc[chosen_idx, 0]), int(burning_rc[chosen_idx, 1])
            claimed.add((tr, tc))
            score = float(priorities[chosen_idx])

            # Action type strictly gated by unit capability & remaining water
            act = "suppress" if u.water_left >= 1.0 else "firebreak"
            reason = "NEAREST_BURNING_DIRECT" if act == "suppress" else "NEAREST_BURNING_LINE"
            actions.append(
                UnitAction(
                    unit_id=u.unit_id,
                    action=act,
                    target_rc=(tr, tc),
                    score=score,
                    reason_code="STATIC_RISK" if self.static_priority else reason,
                )
            )

        burning_rc = active
        top_threat = [
            {"rc": [int(burning_rc[i, 0]), int(burning_rc[i, 1])], "p_burn": 1.0, "threat": float(world.asset_value[burning_rc[i, 0], burning_rc[i, 1]])}
            for i in range(min(5, len(burning_rc)))
        ]
        return actions, {"top_threat_cells": top_threat}


class StaticRiskPolicy(GreedyNearestPolicy):
    """Rank active cells by distance-discounted fuel and asset value without forecasts."""

    name = "B2_static_risk"
    static_priority = True
