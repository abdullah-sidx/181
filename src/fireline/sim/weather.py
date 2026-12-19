"""Weather conversion helpers (ONLY place converting meteorological wind dir).

COORDINATION.md wind convention:
- wind_dir_deg is meteorological FROM direction, clockwise from north
  (e.g., 270 deg = wind blowing FROM west TOWARD east).
- Never convert wind_dir_deg outside fireline.sim.
"""

from __future__ import annotations

import numpy as np


def wind_toward_unit_vector(wind_dir_deg: float | np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Convert meteorological FROM direction (deg CW from N) to TOWARD (east, north) unit vector."""
    toward_rad = np.deg2rad((np.asarray(wind_dir_deg, dtype=np.float64) + 180.0) % 360.0)
    w_east = np.sin(toward_rad).astype(np.float32)
    w_north = np.cos(toward_rad).astype(np.float32)
    return w_east, w_north


def wind_alignment_cos(
    wind_dir_deg: float | np.ndarray,
    neighbor_east: np.ndarray,
    neighbor_north: np.ndarray,
) -> np.ndarray:
    """Return cos(theta) between wind-toward vector and each 8-neighbour spread direction.

    Accepts scalar wind_dir_deg -> shape [8], or 1D array [K] -> shape [K, 8].
    """
    w_east, w_north = wind_toward_unit_vector(wind_dir_deg)
    if w_east.ndim == 0:
        return (w_east * neighbor_east + w_north * neighbor_north).astype(np.float32)
    return (
        w_east[:, None] * neighbor_east[None, :]
        + w_north[:, None] * neighbor_north[None, :]
    ).astype(np.float32)


def effective_moisture(
    base_moisture: np.ndarray,
    rel_humidity: float | np.ndarray,
    *,
    reference_rh: float = 0.30,
    rh_sensitivity: float = 0.25,
) -> np.ndarray:
    """Adjust base fuel moisture slightly for ambient relative humidity."""
    rh_delta = np.asarray(rel_humidity, dtype=np.float32) - np.float32(reference_rh)
    if rh_delta.ndim == 0:
        return np.clip(base_moisture + np.float32(rh_sensitivity) * rh_delta, 0.0, 1.0).astype(
            np.float32
        )
    return np.clip(
        base_moisture[None, :, :] + np.float32(rh_sensitivity) * rh_delta[:, None, None],
        0.0,
        1.0,
    ).astype(np.float32)
