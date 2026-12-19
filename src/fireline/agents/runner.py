"""Identical-initial-condition multi-agent simulation runner.

All policies run on the exact same (world, weather, ignitions, seed, fleet),
and fire spread draws strictly from CRN streams keyed by (scenario, seed, step).
Metrics match COORDINATION.md section 2 exactly.
"""

from __future__ import annotations

import json
import time
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Sequence

import numpy as np

from fireline.agents.policies import Policy
from fireline.agents.units import UnitAction, UnitState, instantiate_fleet
from fireline.contracts import (
    SCHEMA_VERSION,
    DecisionRecord,
    WeatherSeries,
    World,
)
from fireline.sim.engine import (
    SimState,
    StaticLandscape,
    apply_firebreak,
    apply_ignition,
    apply_suppression,
    init_sim_state,
    prepare_landscape,
    step_sim_state,
)
from fireline.sim.rothermel import SimConfig, load_sim_config
from fireline.sim.states import BURNED, BURNING, FIREBREAK, SUPPRESSED


@dataclass
class EpisodeResult:
    """Outputs and COORDINATION.md metrics from a single policy episode."""

    policy_name: str
    scenario: str
    seed: int
    n_steps: int
    burned_area_ha: float
    containment_time_min: float
    censored: bool
    resource_use: float
    suppression_actions: int
    travel_m: float
    assets_protected_ratio: float
    assets_burned_value: float
    timeline_burning: list[int]
    decision_ms: list[float] = field(default_factory=list)
    water_used: float = 0.0
    firebreak_cells: int = 0
    unit_trails: dict[str, list[list[int]]] = field(default_factory=dict)
    decision_records: list[DecisionRecord] = field(default_factory=list)
    final_state: SimState | None = None
    data_provenance: str = "dev"

    def metrics_dict(self) -> dict[str, Any]:
        return {
            "policy": self.policy_name,
            "scenario": self.scenario,
            "seed": int(self.seed),
            "burned_area_ha": round(float(self.burned_area_ha), 3),
            "containment_time_min": round(float(self.containment_time_min), 2),
            "censored": bool(self.censored),
            "water_used": self.water_used,
            "firebreak_cells": self.firebreak_cells,
            "resource_use": round(float(self.resource_use), 3),
            "suppression_actions": int(self.suppression_actions),
            "travel_m": round(float(self.travel_m), 2),
            "assets_protected_ratio": round(float(self.assets_protected_ratio), 6),
            "assets_burned_value": round(float(self.assets_burned_value), 3),
            "data_provenance": self.data_provenance,
        }


def _build_situation(
    *,
    step: int,
    sim_state: SimState,
    weather: WeatherSeries,
    units: list[UnitState],
    top_threat_cells: list[dict[str, Any]],
) -> dict[str, Any]:
    s0 = sim_state.state[0]
    burning_mask = s0 == BURNING
    burned_mask = sim_state.arrival_step[0] >= 0
    burning_rc = np.argwhere(burning_mask)
    if len(burning_rc) > 0:
        centroid = [round(float(burning_rc[:, 0].mean()), 2), round(float(burning_rc[:, 1].mean()), 2)]
        bbox = [
            int(burning_rc[:, 0].min()),
            int(burning_rc[:, 1].min()),
            int(burning_rc[:, 0].max()),
            int(burning_rc[:, 1].max()),
        ]
    else:
        centroid = None
        bbox = None

    wi = min(step, weather.n_steps - 1)
    forecast_end = wi + 6
    wind_forecast = [
        {
            "offset_steps": int(k - wi),
            "speed_ms": round(float(weather.wind_speed_ms[wi]), 2),
            "dir_deg": round(float(weather.wind_dir_deg[wi]), 1),
        }
        for k in range(wi + 1, forecast_end)
    ]

    return {
        "fire_front_summary": {
            "burning_cells": int(burning_mask.sum()),
            "burned_cells": int(burned_mask.sum()),
            "suppressed_cells": int((s0 == SUPPRESSED).sum()),
            "firebreak_cells": int((s0 == FIREBREAK).sum()),
            "burning_centroid_rc": centroid,
            "burning_bbox_r0c0r1c1": bbox,
        },
        "wind_now": {
            "speed_ms": round(float(weather.wind_speed_ms[wi]), 2),
            "dir_deg": round(float(weather.wind_dir_deg[wi]), 1),
            "temp_c": round(float(weather.temp_c[wi]), 2),
            "rel_humidity": round(float(weather.rel_humidity[wi]), 3),
        },
        "wind_forecast": wind_forecast,
        "units": [u.to_status_dict() for u in units],
        "top_threat_cells": top_threat_cells[:5],
    }


def _format_rationale(situation: dict[str, Any], actions: list[dict[str, Any]]) -> str:
    """Strictly templated, factual rationale derived only from situation + actions."""
    fs = situation["fire_front_summary"]
    wn = situation["wind_now"]
    active = [a for a in actions if a["action"] != "hold"]
    header = (
        f"Active fire: {fs['burning_cells']} burning cells "
        f"({fs['burned_cells']} burned total); "
        f"wind {wn['speed_ms']:.1f} m/s from {wn['dir_deg']:.0f} deg, "
        f"RH {wn['rel_humidity']:.2f}."
    )
    if not active:
        return f"{header} No units dispatched this step."
    parts = []
    for a in active:
        tgt = a["target_rc"]
        tgt_str = f"({tgt[0]},{tgt[1]})" if tgt is not None else "none"
        parts.append(f"{a['unit_id']}->{a['action']}@{tgt_str} [{a['reason_code']}]")
    return f"{header} Dispatched {len(active)} unit(s): " + "; ".join(parts) + "."


def _execute_unit_action(
    unit: UnitState,
    action: UnitAction,
    sim_state: SimState,
    world: World,
    cfg: SimConfig,
    seed_key: str,
) -> None:
    """Enforce movement, cooldown, water capacity, and execute suppression/firebreak."""
    if unit.cooldown_left > 0 or action.target_rc is None or action.action == "hold":
        unit.path.append(unit.rc)
        return

    # 1. Move toward target (strictly clamped to speed_cells_per_step)
    unit.move_toward(action.target_rc, world.shape)
    unit.last_target_rc = (int(action.target_rc[0]), int(action.target_rc[1]))

    if action.action == "move":
        return

    # 2. Check cooldown and reach before executing active suppression / firebreak
    if unit.cooldown_left > 0:
        return

    dist_to_target = math.hypot(action.target_rc[0] - unit.rc[0], action.target_rc[1] - unit.rc[1])
    reach = max(float(unit.spec.suppression_radius_cells), 1.0)
    if dist_to_target > reach + 1e-6:
        # Unit moved closer this step; cannot suppress until within range
        return

    if action.action in ("suppress", "wet_line"):
        if unit.water_left < 1.0:
            return
        apply_suppression(
            sim_state,
            action.target_rc,
            radius_cells=unit.spec.suppression_radius_cells,
            strength=unit.spec.suppression_strength,
            cfg=cfg,
            seed_key=seed_key,
            action_id=unit.unit_id,
        )
        unit.water_left = max(0.0, unit.water_left - 1.0)
        unit.water_used += 1.0
        unit.actions_used += 1
        unit.cooldown_left = int(unit.spec.cooldown_steps)
    elif action.action == "firebreak":
        if not unit.spec.can_build_firebreak:
            return
        rad = 0.0 if unit.spec.firebreak_cells_per_step <= 1 else 0.75
        built = apply_firebreak(sim_state, action.target_rc, radius_cells=rad)
        unit.firebreaks_built += built
        unit.actions_used += 1
        unit.cooldown_left = int(unit.spec.cooldown_steps)


def run_episode(
    *,
    world: World,
    weather: WeatherSeries,
    ignitions: Sequence[tuple[int, int]],
    policy: Policy,
    seed: int,
    n_steps: int = 72,
    scenario: str = "default",
    units: list[UnitState] | None = None,
    units_path: str | Path | None = None,
    cfg: SimConfig | None = None,
    landscape: StaticLandscape | None = None,
    spot_ignitions: dict[int, list[tuple[int, int]]] | None = None,
    log_decisions: bool = False,
    observe: Callable[[int, SimState, list[UnitState]], None] | None = None,
) -> EpisodeResult:
    """Run one single-world episode with exact CRN seed_key = f'{scenario}|{seed}'."""
    sim_cfg = cfg if cfg is not None else load_sim_config()
    land = landscape if landscape is not None else prepare_landscape(world, sim_cfg)
    fleet = [u.clone() for u in units] if units is not None else instantiate_fleet(world.shape, units_path=units_path)
    seed_key = f"{scenario}|{int(seed)}"

    sim_state = init_sim_state(
        world,
        ignitions,
        ensemble_k=1,
        cfg=sim_cfg,
        landscape=land,
    )

    timeline_burning: list[int] = []
    decision_records: list[DecisionRecord] = []
    decision_ms = []
    containment_step: int | None = None
    last_spot_step = max(spot_ignitions.keys()) if spot_ignitions else -1

    for t in range(int(n_steps)):
        # Inject scheduled spot ignitions (e.g., second_spot_fire scenario)
        if spot_ignitions and t in spot_ignitions:
            apply_ignition(sim_state, spot_ignitions[t], land)

        if observe is not None:
            observe(t, sim_state, fleet)
        burning_now = int(np.sum(sim_state.state[0] == BURNING))
        timeline_burning.append(burning_now)

        if burning_now == 0 and t > last_spot_step:
            if containment_step is None:
                containment_step = t
            # Record idle step if desired? Stop early for speed once no more spot fires can arrive.
            break

        # Plan actions using live weather & state (never mutates spread RNG)
        # Persistence forecast. Withhold the realized future, scenario identity and spread seed.
        wi = min(t, weather.n_steps - 1)
        observed = weather.slice(wi, wi + 1)
        started = time.perf_counter_ns()
        actions, ctx = policy.plan_actions(
            step=t,
            world=world,
            sim_state=sim_state,
            landscape=land,
            weather=observed,
            units=fleet,
            cfg=sim_cfg,
            scenario="dispatch",
            seed=0,
        )
        decision_ms.append((time.perf_counter_ns() - started) / 1e6)

        if log_decisions:
            situation = _build_situation(
                step=t,
                sim_state=sim_state,
                weather=observed,
                units=fleet,
                top_threat_cells=ctx.get("top_threat_cells", []),
            )
            act_dicts = [a.to_dict() for a in actions]
            rationale = _format_rationale(situation, act_dicts)
            decision_records.append(
                DecisionRecord(
                    schema_version=SCHEMA_VERSION,
                    scenario=scenario,
                    seed=int(seed),
                    step=t,
                    time_min=round(float(t * world.step_min), 2),
                    situation=situation,
                    actions=act_dicts,
                    rationale_text=rationale,
                    data_provenance=world.data_provenance,
                )
            )

        # Snapshot which units entered this step already on cooldown
        was_on_cooldown = {u.unit_id: (u.cooldown_left > 0) for u in fleet}

        # Execute actions respecting constraints
        unit_by_id = {u.unit_id: u for u in fleet}
        acted_ids: set[str] = set()
        for act in actions:
            u = unit_by_id.get(act.unit_id)
            if u is None or u.unit_id in acted_ids:
                continue
            acted_ids.add(u.unit_id)
            _execute_unit_action(u, act, sim_state, world, sim_cfg, seed_key)

        for u in fleet:
            if u.unit_id not in acted_ids:
                u.path.append(u.rc)
            if was_on_cooldown[u.unit_id]:
                u.cooldown_left = max(0, u.cooldown_left - 1)
            if u.spec.refill_per_step > 0.0 and u.water_left < u.spec.water_capacity:
                u.water_left = min(u.spec.water_capacity, u.water_left + u.spec.refill_per_step)

        # Advance fire by 1 step with pure CRN
        wi = min(t, weather.n_steps - 1)
        step_sim_state(
            sim_state,
            world,
            land,
            wind_speed_ms=float(weather.wind_speed_ms[wi]),
            wind_dir_deg=float(weather.wind_dir_deg[wi]),
            rel_humidity=float(weather.rel_humidity[wi]),
            cfg=sim_cfg,
            seed_key=seed_key,
        )

        # Check containment after step if no future spot fires
        if t + 1 > last_spot_step and int(np.sum(sim_state.state[0] == BURNING)) == 0:
            if containment_step is None:
                containment_step = t + 1
            timeline_burning.append(0)
            break

    if observe is not None and n_steps > 0 and sim_state.step > t:
        observe(sim_state.step, sim_state, fleet)

    # Pad timeline? Keep actual length up to n_steps
    if len(timeline_burning) > n_steps:
        timeline_burning = timeline_burning[:n_steps]

    burned_mask = sim_state.arrival_step[0] >= 0
    ha_per_cell = (world.cell_size_m / 100.0) ** 2
    burned_area_ha = float(burned_mask.sum()) * ha_per_cell

    if containment_step is not None:
        containment_time_min = float(containment_step * world.step_min)
        censored = False
    else:
        containment_time_min = float(n_steps * world.step_min)
        censored = True

    total_asset = float(world.asset_value.sum())
    burned_asset = float(world.asset_value[burned_mask].sum())
    unburned_asset = max(0.0, total_asset - burned_asset)
    assets_protected_ratio = (unburned_asset / total_asset) if total_asset > 0.0 else 1.0

    resource_use = float(sum(u.water_used + u.firebreaks_built for u in fleet))
    suppression_actions = int(sum(u.actions_used for u in fleet))
    travel_m = float(sum(u.travel_cells for u in fleet) * world.cell_size_m)
    unit_trails = {u.unit_id: [[int(r), int(c)] for r, c in u.path] for u in fleet}

    return EpisodeResult(
        policy_name=policy.name,
        decision_ms=decision_ms,
        scenario=scenario,
        seed=int(seed),
        n_steps=int(n_steps),
        burned_area_ha=burned_area_ha,
        containment_time_min=containment_time_min,
        censored=censored,
        water_used=float(sum(u.water_used for u in fleet)),
        firebreak_cells=int(sum(u.firebreaks_built for u in fleet)),
        resource_use=resource_use,
        suppression_actions=suppression_actions,
        travel_m=travel_m,
        assets_protected_ratio=assets_protected_ratio,
        assets_burned_value=burned_asset,
        timeline_burning=timeline_burning,
        unit_trails=unit_trails,
        decision_records=decision_records,
        final_state=sim_state,
        data_provenance=world.data_provenance,
    )



def write_decision_log(records: Sequence[DecisionRecord], path: str | Path, *, metadata: dict | None = None) -> Path:
    dest = Path(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps({**(metadata or {}), **r.to_dict()}) for r in records]
    dest.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    return dest
