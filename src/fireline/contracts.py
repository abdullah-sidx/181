"""Frozen shared data contracts for FIRELINE (Lane A & Lane B).

Raster conventions (COORDINATION.md section 2):
- Arrays are indexed [row, col] = [y, x].
- Row 0 = north edge, col 0 = west edge.
- Standard grid shape: (64, 64), cell_size_m = 100.0 m (1 cell = 1 ha),
  step_min = 10.0 min.
- SI units: elevation (m), slope_rad (rad), aspect_rad (rad, steepest
  downslope azimuth clockwise from north: 0=N, pi/2=E, pi=S, 3*pi/2=W),
  fuel_load (kg/m^2), moisture (0-1 fraction), wind_speed_ms (m/s),
  temp_c (deg C), rel_humidity (0-1 fraction).
- Wind convention: wind_dir_deg is meteorological FROM direction,
  clockwise from north (e.g., 270 = blowing from west toward east).
  The simulator converts internally; never convert anywhere else.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

SCHEMA_VERSION = "1.0.0"
STANDARD_SHAPE = (64, 64)
STANDARD_CELL_SIZE_M = 100.0
STANDARD_STEP_MIN = 10.0
VALID_PROVENANCES = ("dev", "core", "core+dev")


@dataclass
class WeatherSeries:
    """Time series of weather conditions, one entry per 10-min step."""

    wind_speed_ms: np.ndarray  # [T] m/s (>= 0)
    wind_dir_deg: np.ndarray  # [T] meteorological FROM deg, clockwise from north
    temp_c: np.ndarray  # [T] degrees Celsius
    rel_humidity: np.ndarray  # [T] fraction in [0, 1]

    @property
    def n_steps(self) -> int:
        return int(self.wind_speed_ms.shape[0])

    def slice(self, start: int, end: int) -> WeatherSeries:
        return WeatherSeries(
            wind_speed_ms=self.wind_speed_ms[start:end],
            wind_dir_deg=self.wind_dir_deg[start:end],
            temp_c=self.temp_c[start:end],
            rel_humidity=self.rel_humidity[start:end],
        )


@dataclass
class World:
    """Static landscape rasters for wildfire simulation and planning."""

    elevation: np.ndarray  # [H, W] float, metres
    slope_rad: np.ndarray  # [H, W] float, radians >= 0
    aspect_rad: np.ndarray  # [H, W] float, radians (0=N, pi/2=E, clockwise)
    fuel_type: np.ndarray  # [H, W] int category code
    fuel_load: np.ndarray  # [H, W] float, kg/m^2 >= 0
    moisture: np.ndarray  # [H, W] float, 0-1 initial fuel moisture fraction
    flammable: np.ndarray  # [H, W] bool
    asset_value: np.ndarray  # [H, W] float >= 0
    road_mask: np.ndarray | None = None  # [H, W] bool optional
    water_mask: np.ndarray | None = None  # [H, W] bool optional
    cell_size_m: float = STANDARD_CELL_SIZE_M
    step_min: float = STANDARD_STEP_MIN
    name: str = "world"
    data_provenance: str = "dev"
    meta: dict[str, Any] = field(default_factory=dict)

    @property
    def shape(self) -> tuple[int, int]:
        return (int(self.elevation.shape[0]), int(self.elevation.shape[1]))


@dataclass(frozen=True)
class UnitSpec:
    """Generic firefighting unit type specification (loaded from configs/units.yaml)."""

    unit_type: str
    speed_cells_per_step: float
    water_capacity: float
    cooldown_steps: int
    suppression_radius_cells: float
    suppression_strength: float
    assumption: bool = True
    description: str = ""
    can_build_firebreak: bool = False
    firebreak_cells_per_step: int = 0
    refill_per_step: float = 0.0


@dataclass
class RolloutResult:
    """Output of a vectorised (ensemble) fire spread rollout."""

    burn_prob: np.ndarray  # [H, W] float in [0, 1]
    arrival_step: np.ndarray  # [K, H, W] int (-1 if never ignited)
    burned_final: np.ndarray  # [K, H, W] bool (True if ignited/burned during rollout)
    timeline_burning: np.ndarray  # [K, T] int (count of burning cells per step)


@dataclass
class DecisionRecord:
    """One per-step record written to results/decision_logs/<scenario>_<seed>.jsonl."""

    schema_version: str
    scenario: str
    seed: int
    step: int
    time_min: float
    situation: dict[str, Any]
    actions: list[dict[str, Any]]
    rationale_text: str
    data_provenance: str = "dev"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), sort_keys=False)


def validate_weather(weather: WeatherSeries) -> dict[str, Any]:
    """Validate WeatherSeries shapes, dtypes, finiteness, and physical ranges."""
    errors: list[str] = []
    arrays = {
        "wind_speed_ms": weather.wind_speed_ms,
        "wind_dir_deg": weather.wind_dir_deg,
        "temp_c": weather.temp_c,
        "rel_humidity": weather.rel_humidity,
    }
    lengths: set[int] = set()
    for name, arr in arrays.items():
        if not isinstance(arr, np.ndarray):
            errors.append(f"weather.{name} must be a numpy.ndarray")
            continue
        if arr.ndim != 1:
            errors.append(f"weather.{name} must be 1D, got shape {arr.shape}")
            continue
        lengths.add(int(arr.shape[0]))
        if not np.all(np.isfinite(arr)):
            errors.append(f"weather.{name} contains non-finite values (NaN/Inf)")

    if len(lengths) > 1:
        errors.append(f"weather series length mismatch: { {k: v.shape[0] for k, v in arrays.items()} }")
    elif lengths == {0}:
        errors.append("weather series must have at least 1 step")

    if not errors:
        if np.any(weather.wind_speed_ms < 0.0):
            errors.append("weather.wind_speed_ms must be >= 0")
        if np.any((weather.rel_humidity < 0.0) | (weather.rel_humidity > 1.0)):
            errors.append("weather.rel_humidity must be a fraction in [0, 1]")

    if errors:
        raise ValueError("Invalid WeatherSeries:\n- " + "\n- ".join(errors))

    return {
        "n_steps": int(weather.wind_speed_ms.shape[0]),
        "wind_speed_range_ms": [float(weather.wind_speed_ms.min()), float(weather.wind_speed_ms.max())],
        "rel_humidity_range": [float(weather.rel_humidity.min()), float(weather.rel_humidity.max())],
        "temp_range_c": [float(weather.temp_c.min()), float(weather.temp_c.max())],
    }


def validate_world(
    world: World,
    weather: WeatherSeries | None = None,
    *,
    require_standard_shape: bool = False,
) -> dict[str, Any]:
    """Validate a World (and optional WeatherSeries) against the frozen contract.

    Raises ValueError with all detected issues. Returns a summary dict when valid.
    """
    errors: list[str] = []

    if not isinstance(world.elevation, np.ndarray) or world.elevation.ndim != 2:
        raise ValueError("Invalid World: elevation must be a 2D numpy.ndarray")

    shape = world.elevation.shape
    if shape[0] <= 0 or shape[1] <= 0:
        errors.append(f"grid shape must be positive, got {shape}")
    if require_standard_shape and shape != STANDARD_SHAPE:
        errors.append(f"expected standard shape {STANDARD_SHAPE}, got {shape}")

    float_fields = (
        "elevation",
        "slope_rad",
        "aspect_rad",
        "fuel_load",
        "moisture",
        "asset_value",
    )
    for fname in float_fields:
        arr = getattr(world, fname)
        if not isinstance(arr, np.ndarray):
            errors.append(f"{fname} must be a numpy.ndarray")
            continue
        if arr.shape != shape:
            errors.append(f"{fname} shape {arr.shape} does not match elevation shape {shape}")
        if not np.issubdtype(arr.dtype, np.number) or np.issubdtype(arr.dtype, np.bool_):
            errors.append(f"{fname} must be numeric, got dtype {arr.dtype}")
        elif not np.all(np.isfinite(arr)):
            errors.append(f"{fname} contains non-finite values (NaN/Inf)")

    if not isinstance(world.fuel_type, np.ndarray):
        errors.append("fuel_type must be a numpy.ndarray")
    else:
        if world.fuel_type.shape != shape:
            errors.append(f"fuel_type shape {world.fuel_type.shape} != {shape}")
        if not np.issubdtype(world.fuel_type.dtype, np.integer):
            errors.append(f"fuel_type must have integer dtype, got {world.fuel_type.dtype}")

    if not isinstance(world.flammable, np.ndarray):
        errors.append("flammable must be a numpy.ndarray")
    else:
        if world.flammable.shape != shape:
            errors.append(f"flammable shape {world.flammable.shape} != {shape}")
        if world.flammable.dtype != np.bool_:
            errors.append(f"flammable must be bool dtype, got {world.flammable.dtype}")

    for opt_name in ("road_mask", "water_mask"):
        arr = getattr(world, opt_name)
        if arr is not None:
            if not isinstance(arr, np.ndarray):
                errors.append(f"{opt_name} must be a numpy.ndarray or None")
            elif arr.shape != shape:
                errors.append(f"{opt_name} shape {arr.shape} != {shape}")
            elif arr.dtype != np.bool_:
                errors.append(f"{opt_name} must be bool dtype, got {arr.dtype}")

    if world.cell_size_m <= 0:
        errors.append(f"cell_size_m must be > 0, got {world.cell_size_m}")
    if world.step_min <= 0:
        errors.append(f"step_min must be > 0, got {world.step_min}")
    if world.data_provenance not in VALID_PROVENANCES:
        errors.append(
            f"data_provenance must be one of {VALID_PROVENANCES}, got {world.data_provenance!r}"
        )

    if not errors:
        if np.any((world.slope_rad < 0.0) | (world.slope_rad >= np.pi / 2.0)):
            errors.append("slope_rad must be in [0, pi/2)")
        if np.any(world.fuel_load < 0.0):
            errors.append("fuel_load must be >= 0")
        if np.any((world.moisture < 0.0) | (world.moisture > 1.0)):
            errors.append("moisture must be in [0, 1]")
        if np.any(world.asset_value < 0.0):
            errors.append("asset_value must be >= 0")

    weather_summary: dict[str, Any] | None = None
    if weather is not None:
        try:
            weather_summary = validate_weather(weather)
        except ValueError as exc:
            errors.append(str(exc))

    if errors:
        raise ValueError("Invalid World:\n- " + "\n- ".join(errors))

    summary: dict[str, Any] = {
        "ok": True,
        "name": world.name,
        "shape": [int(shape[0]), int(shape[1])],
        "cell_size_m": float(world.cell_size_m),
        "step_min": float(world.step_min),
        "data_provenance": world.data_provenance,
        "flammable_cells": int(world.flammable.sum()),
        "total_asset_value": float(world.asset_value.sum()),
        "fuel_types": [int(x) for x in np.unique(world.fuel_type)],
        "has_road_mask": world.road_mask is not None,
        "has_water_mask": world.water_mask is not None,
    }
    if weather_summary is not None:
        summary["weather"] = weather_summary
    return summary


def save_world(
    world: World,
    weather: WeatherSeries,
    directory: str | Path,
    name: str | None = None,
) -> tuple[Path, Path]:
    """Persist a World + WeatherSeries as world_<name>.npz and world_<name>.meta.json."""
    validate_world(world, weather)
    world_name = name or world.name
    out_dir = Path(directory)
    out_dir.mkdir(parents=True, exist_ok=True)
    npz_path = out_dir / f"world_{world_name}.npz"
    meta_path = out_dir / f"world_{world_name}.meta.json"

    arrays: dict[str, np.ndarray] = {
        "elevation": world.elevation.astype(np.float32),
        "slope_rad": world.slope_rad.astype(np.float32),
        "aspect_rad": world.aspect_rad.astype(np.float32),
        "fuel_type": world.fuel_type.astype(np.int32),
        "fuel_load": world.fuel_load.astype(np.float32),
        "moisture": world.moisture.astype(np.float32),
        "flammable": world.flammable.astype(bool),
        "asset_value": world.asset_value.astype(np.float32),
        "wind_speed_ms": weather.wind_speed_ms.astype(np.float32),
        "wind_dir_deg": weather.wind_dir_deg.astype(np.float32),
        "temp_c": weather.temp_c.astype(np.float32),
        "rel_humidity": weather.rel_humidity.astype(np.float32),
    }
    if world.road_mask is not None:
        arrays["road_mask"] = world.road_mask.astype(bool)
    if world.water_mask is not None:
        arrays["water_mask"] = world.water_mask.astype(bool)

    np.savez_compressed(npz_path, **arrays)

    meta_payload = {
        "schema_version": SCHEMA_VERSION,
        "name": world_name,
        "data_provenance": world.data_provenance,
        "shape": list(world.shape),
        "cell_size_m": float(world.cell_size_m),
        "step_min": float(world.step_min),
        "n_steps": weather.n_steps,
        "units": {
            "elevation": "m",
            "slope_rad": "rad",
            "aspect_rad": "rad (0=N, pi/2=E, clockwise downslope)",
            "fuel_type": "int category",
            "fuel_load": "kg/m^2",
            "moisture": "0-1 fraction",
            "asset_value": "dimensionless value >= 0",
            "wind_speed_ms": "m/s",
            "wind_dir_deg": "deg (meteorological FROM, clockwise from N)",
            "temp_c": "deg C",
            "rel_humidity": "0-1 fraction",
        },
        "has_road_mask": world.road_mask is not None,
        "has_water_mask": world.water_mask is not None,
        "extra": world.meta,
    }
    meta_path.write_text(json.dumps(meta_payload, indent=2), encoding="utf-8")
    return npz_path, meta_path


def load_world(npz_path: str | Path, meta_path: str | Path | None = None) -> tuple[World, WeatherSeries]:
    """Load a World + WeatherSeries from world_<name>.npz and companion .meta.json."""
    npz_file = Path(npz_path)
    if meta_path is None:
        # Derive world_<name>.meta.json from world_<name>.npz
        meta_file = npz_file.with_suffix(".meta.json")
    else:
        meta_file = Path(meta_path)

    meta: dict[str, Any] = {}
    if meta_file.exists():
        meta = json.loads(meta_file.read_text(encoding="utf-8"))

    grid_meta = meta.get("grid", {}) if isinstance(meta.get("grid"), dict) else {}
    units_meta = meta.get("units", {}) if isinstance(meta.get("units"), dict) else {}
    extra_meta = dict(meta.get("extra", {}))
    cell_size_m = float(meta.get("cell_size_m", grid_meta.get("cell_size_m", STANDARD_CELL_SIZE_M)))
    step_min = float(meta.get("step_min", grid_meta.get("step_minutes", STANDARD_STEP_MIN)))

    with np.load(npz_file) as data:
        # Normalise relative humidity ONLY when metadata explicitly declares percent [0, 100]
        rh = np.asarray(data["rel_humidity"], dtype=np.float32)
        rh_unit = str(units_meta.get("rel_humidity", "")).lower()
        if "percent" in rh_unit or "100" in rh_unit:
            rh = np.clip(rh / np.float32(100.0), 0.0, 1.0)
            extra_meta["rel_humidity_converted_from"] = "percent [0, 100]"
        elif np.any(rh > 1.0):
            raise ValueError(
                f"{npz_file}: rel_humidity has values > 1.0 and metadata does not declare percent [0, 100]"
            )

        world = World(
            elevation=np.asarray(data["elevation"], dtype=np.float32),
            slope_rad=np.asarray(data["slope_rad"], dtype=np.float32),
            aspect_rad=np.asarray(data["aspect_rad"], dtype=np.float32),
            fuel_type=np.asarray(data["fuel_type"], dtype=np.int32),
            fuel_load=np.asarray(data["fuel_load"], dtype=np.float32),
            moisture=np.asarray(data["moisture"], dtype=np.float32),
            flammable=np.asarray(data["flammable"], dtype=bool),
            asset_value=np.asarray(data["asset_value"], dtype=np.float32),
            road_mask=np.asarray(data["road_mask"], dtype=bool) if "road_mask" in data else None,
            water_mask=np.asarray(data["water_mask"], dtype=bool) if "water_mask" in data else None,
            cell_size_m=cell_size_m,
            step_min=step_min,
            name=str(meta.get("name", npz_file.stem.removeprefix("world_"))),
            data_provenance=str(meta.get("data_provenance", "dev")),
            meta=extra_meta,
        )
        weather = WeatherSeries(
            wind_speed_ms=np.asarray(data["wind_speed_ms"], dtype=np.float32),
            wind_dir_deg=np.asarray(data["wind_dir_deg"], dtype=np.float32),
            temp_c=np.asarray(data["temp_c"], dtype=np.float32),
            rel_humidity=rh,
        )

    validate_world(world, weather)
    return world, weather


def get_git_commit() -> str:
    """Return short HEAD git commit hash, or 'unknown' if unavailable."""
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        return out or "unknown"
    except Exception:
        return "unknown"


def compute_config_hash(*paths: str | Path) -> str:
    """Hash configuration and input files independently of Git text checkout style."""
    hasher = hashlib.sha256()
    for p in sorted(str(Path(x)) for x in paths):
        path = Path(p)
        hasher.update(path.name.encode("utf-8"))
        if path.exists():
            raw = path.read_bytes()
            if path.suffix.lower() in {".yaml", ".yml", ".json", ".jsonl"}:
                raw = raw.replace(b"\r\n", b"\n")
            hasher.update(raw)
        else:
            hasher.update(b"<missing>")
    return hasher.hexdigest()[:16]


def build_results_metadata(
    *,
    data_provenance: str,
    seed_info: dict[str, Any],
    config_paths: list[str | Path] | None = None,
) -> dict[str, Any]:
    """Standard metadata block required in every results/*.json file."""
    if data_provenance not in VALID_PROVENANCES:
        raise ValueError(f"data_provenance must be one of {VALID_PROVENANCES}, got {data_provenance!r}")
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "git_commit": get_git_commit(),
        "seed_info": seed_info,
        "config_hash": compute_config_hash(*(config_paths or [])),
        "data_provenance": data_provenance,
    }
