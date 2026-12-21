"""Generic firefighting unit specs, runtime state, and YAML loader.

No unit type names or physical parameters are hardcoded here; everything
is loaded from configs/units.yaml per ADDENDUM_DATA_PHASES.md.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from fireline.contracts import UnitSpec

DEFAULT_UNITS_CONFIG_PATH = Path(__file__).resolve().parents[3] / "configs" / "units_dev" / "units.yaml"


@dataclass
class UnitState:
    """Mutable runtime state for a single firefighting unit."""

    unit_id: str
    spec: UnitSpec
    rc: tuple[int, int]
    water_left: float
    cooldown_left: int = 0
    travel_cells: float = 0.0
    actions_used: int = 0
    water_used: float = 0.0
    firebreaks_built: int = 0
    last_target_rc: tuple[int, int] | None = None
    path: list[tuple[int, int]] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.path:
            self.path.append((int(self.rc[0]), int(self.rc[1])))

    @property
    def is_available(self) -> bool:
        """True if unit is off cooldown and can perform water or firebreak actions."""
        if self.cooldown_left > 0:
            return False
        return self.water_left >= 1.0 or self.spec.can_build_firebreak

    @property
    def can_suppress(self) -> bool:
        return self.cooldown_left == 0 and self.water_left >= 1.0

    @property
    def can_firebreak(self) -> bool:
        return self.cooldown_left == 0 and self.spec.can_build_firebreak

    def clone(self) -> UnitState:
        return UnitState(
            unit_id=self.unit_id,
            spec=self.spec,
            rc=(int(self.rc[0]), int(self.rc[1])),
            water_left=float(self.water_left),
            cooldown_left=int(self.cooldown_left),
            travel_cells=float(self.travel_cells),
            actions_used=int(self.actions_used),
            water_used=float(self.water_used),
            firebreaks_built=int(self.firebreaks_built),
            last_target_rc=None if self.last_target_rc is None else (int(self.last_target_rc[0]), int(self.last_target_rc[1])),
            path=list(self.path),
        )

    def move_toward(
        self,
        target_rc: tuple[int, int],
        world_shape: tuple[int, int],
    ) -> float:
        """Move at most spec.speed_cells_per_step toward target_rc. Returns distance moved (cells)."""
        h, w = world_shape
        r0, c0 = self.rc
        tr = max(0, min(h - 1, int(target_rc[0])))
        tc = max(0, min(w - 1, int(target_rc[1])))
        dr = tr - r0
        dc = tc - c0
        dist = math.hypot(dr, dc)
        if dist <= 1e-9:
            self.path.append((r0, c0))
            return 0.0
        max_step = float(self.spec.speed_cells_per_step)
        if dist <= max_step + 1e-9:
            new_r, new_c = tr, tc
            step_dist = dist
        else:
            frac = max_step / dist
            # Floor/round conservatively so Euclidean step never exceeds speed_cells_per_step
            cand_r = r0 + int(math.floor(dr * frac)) if dr >= 0 else r0 + int(math.ceil(dr * frac))
            cand_c = c0 + int(math.floor(dc * frac)) if dc >= 0 else c0 + int(math.ceil(dc * frac))
            new_r = max(0, min(h - 1, cand_r))
            new_c = max(0, min(w - 1, cand_c))
            step_dist = math.hypot(new_r - r0, new_c - c0)
            if step_dist > max_step + 1e-9:
                # Safety clamp (never exceed speed limit)
                new_r, new_c = r0, c0
                step_dist = 0.0

        self.rc = (new_r, new_c)
        self.travel_cells += step_dist
        self.path.append(self.rc)
        return step_dist

    def to_status_dict(self) -> dict[str, Any]:
        return {
            "id": self.unit_id,
            "type": self.spec.unit_type,
            "rc": [int(self.rc[0]), int(self.rc[1])],
            "available": bool(self.is_available),
            "cooldown_left": int(self.cooldown_left),
            "water_left": round(float(self.water_left), 2),
        }


@dataclass(frozen=True)
class UnitAction:
    """Single unit command for a simulation step."""

    unit_id: str
    action: str  # "suppress" | "wet_line" | "firebreak" | "move" | "hold"
    target_rc: tuple[int, int] | None
    score: float = 0.0
    reason_code: str = "HOLD"

    def to_dict(self) -> dict[str, Any]:
        return {
            "unit_id": self.unit_id,
            "action": self.action,
            "target_rc": [int(self.target_rc[0]), int(self.target_rc[1])] if self.target_rc is not None else None,
            "score": round(float(self.score), 4),
            "reason_code": self.reason_code,
        }


def load_units_yaml(path: str | Path | None = None) -> dict[str, Any]:
    cfg_path = Path(path) if path is not None else DEFAULT_UNITS_CONFIG_PATH
    return yaml.safe_load(cfg_path.read_text(encoding="utf-8"))


def load_unit_specs(path: str | Path | None = None) -> dict[str, UnitSpec]:
    """Load generic UnitSpec definitions strictly from configs/units.yaml."""
    raw = load_units_yaml(path)
    specs: dict[str, UnitSpec] = {}
    for utype, params in raw["unit_types"].items():
        specs[str(utype)] = UnitSpec(
            unit_type=str(utype),
            speed_cells_per_step=float(params["speed_cells_per_step"]),
            water_capacity=float(params["water_capacity"]),
            cooldown_steps=int(params["cooldown_steps"]),
            suppression_radius_cells=float(params["suppression_radius_cells"]),
            suppression_strength=float(params["suppression_strength"]),
            assumption=bool(params.get("assumption", True)),
            description=str(params.get("description", "")),
            can_build_firebreak=bool(params.get("can_build_firebreak", False)),
            firebreak_cells_per_step=int(params.get("firebreak_cells_per_step", 0)),
            refill_per_step=float(params.get("refill_per_step", 0.0)),
        )
    return specs


def instantiate_fleet(
    world_shape: tuple[int, int],
    *,
    specs: dict[str, UnitSpec] | None = None,
    fleet_config: list[dict[str, Any]] | None = None,
    units_path: str | Path | None = None,
    max_units: int | None = None,
) -> list[UnitState]:
    """Build initial UnitState list from configs/units.yaml (or explicit override).

    If max_units exceeds len(default_fleet), cycles deterministically across
    unit types for sensitivity sweeps (e.g., 0..10 units).
    """
    raw = load_units_yaml(units_path)
    unit_specs = specs if specs is not None else load_unit_specs(units_path)
    entries = list(fleet_config) if fleet_config is not None else list(raw.get("default_fleet", []))
    if not entries:
        return []

    if max_units is not None:
        if max_units <= 0:
            return []
        base_entries = list(entries)
        while len(entries) < max_units:
            idx = len(entries)
            tmpl = dict(base_entries[idx % len(base_entries)])
            tmpl["id"] = f"U{idx + 1}"
            # Slightly offset duplicate starting positions
            if "start_frac" in tmpl:
                fr, fc = float(tmpl["start_frac"][0]), float(tmpl["start_frac"][1])
                offset = ((idx // len(base_entries)) * 0.04) * (1 if idx % 2 == 0 else -1)
                tmpl["start_frac"] = [min(0.92, max(0.08, fr + offset)), fc]
            entries.append(tmpl)
        entries = entries[:max_units]

    h, w = world_shape
    fleet: list[UnitState] = []
    for entry in entries:
        utype = str(entry["type"])
        if utype not in unit_specs:
            raise KeyError(f"Unit type {utype!r} not found in units config (available: {list(unit_specs)})")
        spec = unit_specs[utype]
        if "start_rc" in entry:
            r, c = int(entry["start_rc"][0]), int(entry["start_rc"][1])
        else:
            fr, fc = entry.get("start_frac", [0.5, 0.75])
            r = int(round(float(fr) * (h - 1)))
            c = int(round(float(fc) * (w - 1)))
        r = max(0, min(h - 1, r))
        c = max(0, min(w - 1, c))
        fleet.append(
            UnitState(
                unit_id=str(entry["id"]),
                spec=spec,
                rc=(r, c),
                water_left=float(spec.water_capacity),
            )
        )
    return fleet
