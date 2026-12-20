"""Offline weather schedules for controlled development scenarios."""
import numpy as np

from fireline.contracts import WeatherSeries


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
