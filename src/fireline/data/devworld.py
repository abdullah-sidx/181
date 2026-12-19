"""Seeded procedural development world & diurnal weather generator (`data/devworld.py`).

Generates an offline, fully reproducible 64x64 @ 100 m world adhering strictly to the
frozen World contract (`docs/team/COORDINATION.md` §2). All outputs carry explicit
`data_provenance = "dev"` metadata.
"""

from __future__ import annotations

import datetime as dt
import json
import pathlib
from typing import Any, Mapping

import numpy as np
import pandas as pd
from scipy import ndimage

from fireline.data.align import compute_slope_aspect, validate_world_arrays


def _fractal_field(rng: np.random.Generator, shape: tuple[int, int]) -> np.ndarray:
    """Multi-octave Gaussian-smoothed noise field normalized to [0, 1]."""
    h, w = shape
    field = np.zeros((h, w), dtype=np.float64)
    for sigma, amp in ((12.0, 0.55), (5.5, 0.30), (2.2, 0.15)):
        noise = rng.standard_normal((h, w))
        layer = ndimage.gaussian_filter(noise, sigma=sigma, mode="reflect")
        lo, hi = float(layer.min()), float(layer.max())
        layer = (layer - lo) / max(hi - lo, 1e-8)
        field += amp * layer
    lo, hi = float(field.min()), float(field.max())
    return (field - lo) / max(hi - lo, 1e-8)


def generate_dev_world(cfg: Mapping[str, Any]) -> tuple[dict[str, np.ndarray], pd.DataFrame, dict[str, Any]]:
    """Generate `(world_rasters, weather_df, meta)` from `configs/data_mapping.yaml`."""
    grid_cfg = cfg["grid"]
    dw_cfg = cfg["devworld"]
    h = int(grid_cfg["rows"])
    w = int(grid_cfg["cols"])
    cell_size_m = float(grid_cfg["cell_size_m"])
    seed = int(dw_cfg["seed"])
    rng = np.random.default_rng(seed)

    # 1. Elevation: fractal hills + ridge line running SW->NE
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    ridge_dist = np.abs((yy - (h - 1)) * 0.72 + xx * 0.69 - h * 0.55) / h
    ridge = np.exp(-((ridge_dist / 0.22) ** 2))
    base_noise = _fractal_field(rng, (h, w))
    elevation = float(dw_cfg["base_elevation_m"]) + float(dw_cfg["relief_m"]) * (
        0.58 * base_noise + 0.42 * ridge
    )
    slope_rad, aspect_rad = compute_slope_aspect(elevation, cell_size_m=cell_size_m)

    # 2. River (non-flammable water mask) winding west-to-east across southern band
    river_center = h * 0.74 + 4.5 * np.sin(xx / 9.0) + 1.5 * np.cos(xx / 4.2)
    water_mask = np.abs(yy - river_center) <= 1.1

    # 3. Road (non-flammable strip) running north-to-south near west-central corridor
    road_center = w * 0.30 + 2.2 * np.sin(yy / 11.0)
    road_mask = (np.abs(xx - road_center) <= 0.6) & (~water_mask)

    # 4. Fuel type correlated with elevation + aspect + patch noise
    elev_norm = (elevation - elevation.min()) / max(elevation.max() - elevation.min(), 1e-8)
    patch = _fractal_field(rng, (h, w))
    north_facing = np.cos(aspect_rad)  # +1 on north-facing (cooler, wetter), -1 south-facing
    veg_score = 0.55 * elev_norm + 0.35 * patch + 0.10 * north_facing

    fuel_type = np.full((h, w), 2, dtype=np.int32)  # default shrub
    fuel_type[veg_score < 0.36] = 1                  # grass
    fuel_type[(veg_score >= 0.36) & (veg_score < 0.62)] = 2  # shrub
    fuel_type[(veg_score >= 0.62) & (north_facing <= 0.15)] = 3  # timber_dry
    fuel_type[(veg_score >= 0.62) & (north_facing > 0.15)] = 4   # timber_wet
    # Rock outcrops on steepest highest peak
    fuel_type[(elev_norm > 0.90) & (slope_rad > 0.35)] = 0
    fuel_type[water_mask | road_mask] = 0

    loads_map = {int(k): float(v) for k, v in dw_cfg["fuel_loads_kg_m2"].items()}
    fuel_load = np.vectorize(lambda ft: loads_map.get(int(ft), 0.0))(fuel_type).astype(np.float64)
    flammable = (fuel_type > 0) & (~water_mask) & (~road_mask)

    # 5. Initial moisture (0..1): wetter near river, higher elevation, north-facing
    dist_water = ndimage.distance_transform_edt(~water_mask) * cell_size_m
    river_wet = 0.35 * np.exp(-dist_water / 350.0)
    moisture = np.clip(
        0.16 + 0.14 * elev_norm + 0.08 * north_facing + river_wet + 0.05 * rng.normal(size=(h, w)),
        0.04,
        0.95,
    )
    moisture[water_mask] = 1.0

    # 6. Synthetic asset value clusters (>= 0; unitless 0..100 priority weight)
    asset_value = np.zeros((h, w), dtype=np.float64)
    clusters = [
        (int(h * 0.28), int(w * 0.72), 4.5, 85.0),
        (int(h * 0.52), int(w * 0.34), 3.8, 65.0),
        (int(h * 0.64), int(w * 0.60), 3.0, 50.0),
    ]
    for cy, cx, sigma, peak in clusters:
        asset_value += peak * np.exp(-(((yy - cy) ** 2 + (xx - cx) ** 2) / (2.0 * sigma**2)))
    asset_value[water_mask] = 0.0
    asset_value = np.round(np.maximum(asset_value, 0.0), 3)

    # 7. Synthetic diurnal weather series with mid-run wind shift (10-min steps)
    n_steps = int(dw_cfg["weather_steps"])
    shift_step = int(dw_cfg["wind_shift_step"])
    t = np.arange(n_steps, dtype=np.float64)
    hours = t * (float(grid_cfg["step_minutes"]) / 60.0)

    # Diurnal temperature peaking around +4..5h, humidity anti-correlated
    temp_c = 25.0 + 9.0 * np.sin((hours - 1.0) * np.pi / 12.0) + rng.normal(0.0, 0.3, size=n_steps)
    rel_humidity = np.clip(
        52.0 - 26.0 * np.sin((hours - 1.0) * np.pi / 12.0) + rng.normal(0.0, 1.0, size=n_steps),
        12.0,
        92.0,
    )
    # Meteorological FROM direction: steady SW (225 deg) shifting to NW (315 deg) at shift_step
    wind_dir_deg = np.where(t < shift_step, 225.0, 315.0) + rng.normal(0.0, 4.0, size=n_steps)
    wind_dir_deg = np.mod(wind_dir_deg, 360.0)
    wind_speed_ms = np.clip(
        5.5 + 3.0 * (t >= shift_step).astype(np.float64) + 1.2 * np.sin(t / 5.0) + rng.normal(0.0, 0.4, size=n_steps),
        0.5,
        22.0,
    )

    weather_df = pd.DataFrame(
        {
            "step": np.arange(n_steps, dtype=int),
            "time_min": np.arange(n_steps, dtype=int) * int(grid_cfg["step_minutes"]),
            "wind_speed_ms": np.round(wind_speed_ms, 3),
            "wind_dir_deg": np.round(wind_dir_deg, 2),
            "temp_c": np.round(temp_c, 2),
            "rel_humidity": np.round(rel_humidity, 2),
        }
    )

    rasters: dict[str, np.ndarray] = {
        "elevation": elevation.astype(np.float64),
        "slope_rad": slope_rad.astype(np.float64),
        "aspect_rad": aspect_rad.astype(np.float64),
        "fuel_type": fuel_type.astype(np.int32),
        "fuel_load": fuel_load.astype(np.float64),
        "moisture": moisture.astype(np.float64),
        "flammable": flammable.astype(bool),
        "asset_value": asset_value.astype(np.float64),
        "road_mask": road_mask.astype(bool),
        "water_mask": water_mask.astype(bool),
    }

    full_arrays = {
        **rasters,
        "wind_speed_ms": weather_df["wind_speed_ms"].to_numpy(dtype=np.float64),
        "wind_dir_deg": weather_df["wind_dir_deg"].to_numpy(dtype=np.float64),
        "temp_c": weather_df["temp_c"].to_numpy(dtype=np.float64),
        "rel_humidity": weather_df["rel_humidity"].to_numpy(dtype=np.float64),
    }
    errors = validate_world_arrays(full_arrays, expected_shape=(h, w))
    if errors:
        raise RuntimeError(f"Generated dev world failed contract validation: {errors}")

    meta = {
        "name": str(dw_cfg["name"]),
        "data_provenance": str(cfg.get("data_provenance", "dev")),
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "generator": "src/fireline/data/devworld.py",
        "seed": seed,
        "grid": {
            "rows": h,
            "cols": w,
            "cell_size_m": cell_size_m,
            "step_minutes": int(grid_cfg["step_minutes"]),
            "row_zero_edge": str(grid_cfg["row_zero_edge"]),
            "col_zero_edge": str(grid_cfg["col_zero_edge"]),
        },
        "units": {
            "elevation": "m",
            "slope_rad": "rad",
            "aspect_rad": "rad (downslope clockwise from north)",
            "fuel_type": "categorical int (0=non_flammable, 1=grass, 2=shrub, 3=timber_dry, 4=timber_wet)",
            "fuel_load": "kg/m^2",
            "moisture": "fraction [0, 1]",
            "flammable": "bool",
            "asset_value": "unitless priority weight >= 0",
            "wind_speed_ms": "m/s",
            "wind_dir_deg": "deg (meteorological FROM, clockwise from north)",
            "temp_c": "C",
            "rel_humidity": "percent [0, 100]",
        },
        "weather_steps": n_steps,
        "wind_shift_step": shift_step,
        "assumptions": list(dw_cfg.get("assumptions", [])),
    }
    return full_arrays, weather_df, meta


def save_dev_world(
    full_arrays: dict[str, np.ndarray],
    weather_df: pd.DataFrame,
    meta: dict[str, Any],
    *,
    raw_dir: pathlib.Path,
    processed_dir: pathlib.Path,
) -> tuple[pathlib.Path, pathlib.Path]:
    """Write raw layer files under `data/raw/dev/` and contract bundle under `data/processed/`."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    processed_dir.mkdir(parents=True, exist_ok=True)

    for key in (
        "elevation",
        "fuel_type",
        "fuel_load",
        "moisture",
        "flammable",
        "asset_value",
        "road_mask",
        "water_mask",
    ):
        np.save(raw_dir / f"{key}.npy", full_arrays[key])
    weather_df.to_csv(raw_dir / "weather_dev.csv", index=False)

    npz_path = processed_dir / f"world_{meta['name']}.npz"
    meta_path = processed_dir / f"world_{meta['name']}.meta.json"
    np.savez_compressed(npz_path, **full_arrays)
    meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return npz_path, meta_path
