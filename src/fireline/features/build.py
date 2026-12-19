"""Terrain, fuel, and meteorological feature engineering (`src/fireline/features/build.py`).

Produces raster features (slope, aspect, curvature, fuel load, dryness index,
distance-to-road/water when those masks exist) and weather wind `(u, v)` components.
"""

from __future__ import annotations

import numpy as np
from scipy import ndimage


def wind_from_deg_to_uv(
    wind_speed_ms: np.ndarray,
    wind_dir_deg: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Convert meteorological *from* wind `(speed, dir_deg)` to flow vector `(u_east, v_north)`.

    Convention (`docs/team/COORDINATION.md` §2): `wind_dir_deg` = direction wind blows FROM,
    clockwise from north (0 = from north -> blowing south: u=0, v=-speed).
    """
    rad = np.deg2rad(wind_dir_deg)
    u = -wind_speed_ms * np.sin(rad)
    v = -wind_speed_ms * np.cos(rad)
    return u, v


def compute_curvature(elevation_m: np.ndarray, cell_size_m: float = 100.0) -> np.ndarray:
    """Discrete Laplacian curvature proxy (1/m); positive = trough/concave, negative = ridge."""
    return ndimage.laplace(elevation_m.astype(np.float64), mode="nearest") / (cell_size_m**2)


def compute_dryness_index(
    moisture: np.ndarray,
    temp_c: float,
    rel_humidity_pct: float,
) -> np.ndarray:
    """Simple bounded dryness index in [0, 1] combining fuel moisture, temperature, and RH."""
    rh_frac = np.clip(rel_humidity_pct / 100.0, 0.05, 1.0)
    temp_factor = np.clip((temp_c - 5.0) / 40.0, 0.0, 1.5)
    raw = (1.0 - np.clip(moisture, 0.0, 1.0)) * (0.5 + 0.5 * temp_factor) * (1.0 - 0.6 * rh_frac)
    return np.clip(raw, 0.0, 1.0)


def build_world_features(
    world_arrays: dict[str, np.ndarray],
    *,
    cell_size_m: float = 100.0,
) -> dict[str, np.ndarray]:
    """Build engineered feature stack from a World contract dict.

    `dist_to_road_m` and `dist_to_water_m` are only emitted if `road_mask` / `water_mask`
    are present in `world_arrays` (per `docs/team/LANE_B.md` B-2).
    """
    elev = world_arrays["elevation"]
    u, v = wind_from_deg_to_uv(world_arrays["wind_speed_ms"], world_arrays["wind_dir_deg"])
    mean_temp = float(np.mean(world_arrays["temp_c"]))
    mean_rh = float(np.mean(world_arrays["rel_humidity"]))

    feats: dict[str, np.ndarray] = {
        "slope_rad": world_arrays["slope_rad"].astype(np.float64),
        "aspect_rad": world_arrays["aspect_rad"].astype(np.float64),
        "curvature": compute_curvature(elev, cell_size_m=cell_size_m),
        "fuel_load": world_arrays["fuel_load"].astype(np.float64),
        "dryness_index": compute_dryness_index(world_arrays["moisture"], mean_temp, mean_rh),
        "wind_u_ms": u.astype(np.float64),
        "wind_v_ms": v.astype(np.float64),
    }

    if "road_mask" in world_arrays and np.any(world_arrays["road_mask"]):
        feats["dist_to_road_m"] = (
            ndimage.distance_transform_edt(~world_arrays["road_mask"].astype(bool)) * cell_size_m
        )
    if "water_mask" in world_arrays and np.any(world_arrays["water_mask"]):
        feats["dist_to_water_m"] = (
            ndimage.distance_transform_edt(~world_arrays["water_mask"].astype(bool)) * cell_size_m
        )
    return feats
