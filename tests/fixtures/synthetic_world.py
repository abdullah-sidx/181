"""Synthetic 64x64 fixture world matching the frozen FIRELINE World contract.

Contains:
- A hill (west-central Gaussian peak)
- A ridge (elongated north-south ridge east of center)
- A curved river (non-flammable strip with water_mask=True)
- An access road (road_mask=True)
- Mixed fuel types (0=non-flammable/water, 1=grass, 2=shrub, 3=timber)
- Asset clusters (settlement and infrastructure on the eastern side)
- A configurable WeatherSeries with an optional mid-run wind shift
"""

from __future__ import annotations

import numpy as np

from fireline.contracts import (
    STANDARD_CELL_SIZE_M,
    STANDARD_SHAPE,
    STANDARD_STEP_MIN,
    WeatherSeries,
    World,
)


def compute_slope_aspect(
    elevation: np.ndarray, cell_size_m: float = STANDARD_CELL_SIZE_M
) -> tuple[np.ndarray, np.ndarray]:
    """Compute slope_rad (>=0) and downslope aspect_rad (0=N, pi/2=E, clockwise).

    Array convention: row 0 = north (+row goes south), col 0 = west (+col goes east).
    """
    dz_drow, dz_dcol = np.gradient(elevation.astype(np.float64), cell_size_m)
    # Eastward component = dz/dcol; Northward component = -dz/drow
    dz_deast = dz_dcol
    dz_dnorth = -dz_drow
    grad_mag = np.hypot(dz_deast, dz_dnorth)
    slope_rad = np.arctan(grad_mag)

    # Steepest downslope vector = (-dz_deast, -dz_dnorth)
    # Azimuth clockwise from north: atan2(east, north)
    aspect_rad = np.arctan2(-dz_deast, -dz_dnorth) % (2.0 * np.pi)
    return slope_rad.astype(np.float32), aspect_rad.astype(np.float32)


def make_weather_series(
    n_steps: int = 72,
    *,
    wind_speed_ms: float = 7.0,
    wind_dir_deg: float = 270.0,
    temp_c: float = 32.0,
    rel_humidity: float = 0.25,
    wind_shift: bool = False,
    shift_step: int = 24,
    shift_dir_deg: float = 195.0,
    shift_speed_ms: float | None = None,
    diurnal_amp_c: float = 3.0,
    seed: int | None = None,
) -> WeatherSeries:
    """Create a synthetic WeatherSeries with optional mid-run wind shift.

    wind_dir_deg is meteorological FROM direction (clockwise from north).
    Default 270.0 = wind blowing FROM the west (toward east / +col).
    """
    t = np.arange(n_steps, dtype=np.float32)
    diurnal = np.sin(2.0 * np.pi * t / 144.0)

    speeds = np.full(n_steps, wind_speed_ms, dtype=np.float32)
    dirs = np.full(n_steps, wind_dir_deg % 360.0, dtype=np.float32)
    temps = (temp_c + diurnal_amp_c * diurnal).astype(np.float32)
    rh = np.clip(rel_humidity - 0.05 * diurnal, 0.05, 0.98).astype(np.float32)

    if wind_shift and shift_step < n_steps:
        dirs[shift_step:] = shift_dir_deg % 360.0
        if shift_speed_ms is not None:
            speeds[shift_step:] = shift_speed_ms

    if seed is not None:
        rng = np.random.default_rng(seed)
        speeds = np.clip(speeds + rng.normal(0.0, 0.4, size=n_steps), 0.0, None).astype(np.float32)
        dirs = (dirs + rng.normal(0.0, 3.0, size=n_steps)) % 360.0
        dirs = dirs.astype(np.float32)

    return WeatherSeries(
        wind_speed_ms=speeds,
        wind_dir_deg=dirs,
        temp_c=temps,
        rel_humidity=rh,
    )


def make_synthetic_world(
    shape: tuple[int, int] = STANDARD_SHAPE,
    *,
    cell_size_m: float = STANDARD_CELL_SIZE_M,
    step_min: float = STANDARD_STEP_MIN,
    base_moisture: float = 0.18,
    name: str = "synthetic_fixture",
) -> World:
    """Build a deterministic 64x64 synthetic landscape for testing and dev work."""
    h, w = shape
    rows, cols = np.mgrid[0:h, 0:w].astype(np.float32)

    # 1. Elevation: hill (west-central) + ridge (east-central) + gentle tilt
    hill = 220.0 * np.exp(-(((rows - 32.0) / 10.0) ** 2 + ((cols - 20.0) / 9.0) ** 2))
    ridge_center_col = 40.0 + 3.0 * np.sin(rows / 10.0)
    ridge = 260.0 * np.exp(-(((cols - ridge_center_col) / 6.0) ** 2)) * np.exp(
        -(((rows - 30.0) / 24.0) ** 2)
    )
    elevation = (100.0 + hill + ridge + 0.6 * (h - rows)).astype(np.float32)
    slope_rad, aspect_rad = compute_slope_aspect(elevation, cell_size_m)

    # 2. River: curved non-flammable strip running north-south with a bridge gap
    river_col = np.round(31.0 + 4.0 * np.sin(rows / 9.0)).astype(np.int32)
    water_mask = np.abs(cols - river_col) <= 1.0
    # Leave a dry crossing in the south (rows 46..54) so fire can flank around if wind shifts
    water_mask[(rows >= 46) & (rows <= 54)] = False

    # 3. Road: thin east-west corridor across row 32
    road_mask = (np.abs(rows - 48.0) <= 0.5) & (~water_mask)

    # 4. Mixed fuel types: 0=water/non-flammable, 1=grass, 2=shrub, 3=timber
    fuel_type = np.ones((h, w), dtype=np.int32)  # default grass
    shrub_zone = (cols >= 16) & (cols <= 46) & (rows >= 10) & (rows <= 52)
    timber_zone = (elevation >= 240.0) | ((rows >= 12) & (rows <= 36) & (cols >= 36) & (cols <= 50))
    fuel_type[shrub_zone] = 2
    fuel_type[timber_zone] = 3
    fuel_type[water_mask] = 0

    fuel_load_map = {0: 0.0, 1: 0.45, 2: 1.15, 3: 2.20}
    fuel_load = np.zeros((h, w), dtype=np.float32)
    for ftype, load in fuel_load_map.items():
        fuel_load[fuel_type == ftype] = load
    fuel_load[road_mask] *= 0.15

    flammable = (~water_mask) & (fuel_type > 0)

    # 5. Moisture: wetter near river and at higher north-facing slopes
    moisture = np.full((h, w), base_moisture, dtype=np.float32)
    dist_to_river = np.abs(cols - river_col)
    moisture += 0.14 * np.exp(-dist_to_river / 3.0)
    moisture += 0.05 * np.cos(aspect_rad) * np.clip(slope_rad / 0.5, 0.0, 1.0)
    moisture = np.clip(moisture, 0.04, 0.95).astype(np.float32)
    moisture[water_mask] = 1.0

    # 6. Asset value clusters: town (NE) and critical substation (SE)
    asset_value = np.zeros((h, w), dtype=np.float32)
    town = 100.0 * np.exp(-(((rows - 22.0) / 4.5) ** 2 + ((cols - 52.0) / 4.5) ** 2))
    substation = 80.0 * np.exp(-(((rows - 44.0) / 3.0) ** 2 + ((cols - 53.0) / 3.0) ** 2))
    village = 50.0 * np.exp(-(((rows - 34.0) / 3.0) ** 2 + ((cols - 26.0) / 3.0) ** 2))
    asset_value = (town + substation + village).astype(np.float32)
    asset_value[asset_value < 2.0] = 0.0
    asset_value[water_mask] = 0.0

    return World(
        elevation=elevation,
        slope_rad=slope_rad,
        aspect_rad=aspect_rad,
        fuel_type=fuel_type,
        fuel_load=fuel_load,
        moisture=moisture,
        flammable=flammable,
        asset_value=asset_value,
        road_mask=road_mask,
        water_mask=water_mask,
        cell_size_m=cell_size_m,
        step_min=step_min,
        name=name,
        data_provenance="dev",
        meta={"source": "synthetic_fixture", "description": "Hill + ridge + river + road + mixed fuels + asset clusters"},
    )
