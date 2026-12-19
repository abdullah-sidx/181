"""Grid alignment, resampling, cropping, and terrain derivative computation.

Enforces frozen raster contract (`docs/team/COORDINATION.md` §2):
- Shape `(64, 64)`, `100 m` cells, `[row, col] = [y, x]`
- Row `0` = north edge, col `0` = west edge
- SI units (`m`, `rad`, `kg/m^2`)
"""

from __future__ import annotations

from typing import Optional, Tuple

import numpy as np
from scipy import ndimage, stats


def crop_raster(
    arr: np.ndarray,
    window: Tuple[int, int, int, int],
) -> np.ndarray:
    """Crop a 2D raster to `(row_start, col_start, row_end, col_end)` with strict bounds checking."""
    if arr.ndim != 2:
        raise ValueError(f"Expected 2D raster, got shape {arr.shape}")
    r0, c0, r1, c1 = window
    h, w = arr.shape
    if not (0 <= r0 < r1 <= h and 0 <= c0 < c1 <= w):
        raise ValueError(f"Invalid crop window {window} for raster shape {arr.shape}")
    return arr[r0:r1, c0:c1].copy()


def resample_raster(
    arr: np.ndarray,
    target_shape: Tuple[int, int] = (64, 64),
    *,
    kind: str = "continuous",
) -> np.ndarray:
    """Resample a 2D raster to `target_shape`.

    - `kind="continuous"`: block-mean when downsampling by integer factor, else bilinear interpolation.
    - `kind="categorical"`: block-mode when downsampling by integer factor, else nearest-neighbor.
    """
    if arr.ndim != 2:
        raise ValueError(f"Expected 2D raster, got shape {arr.shape}")
    if arr.shape == target_shape:
        return arr.copy()
    if kind not in {"continuous", "categorical"}:
        raise ValueError(f"kind must be 'continuous' or 'categorical', got {kind!r}")

    src_h, src_w = arr.shape
    dst_h, dst_w = target_shape

    # Exact integer downsampling: use exact mean / mode pooling
    if src_h % dst_h == 0 and src_w % dst_w == 0 and src_h >= dst_h and src_w >= dst_w:
        fh, fw = src_h // dst_h, src_w // dst_w
        blocks = arr.reshape(dst_h, fh, dst_w, fw).transpose(0, 2, 1, 3).reshape(dst_h, dst_w, fh * fw)
        if kind == "continuous":
            return np.nanmean(blocks.astype(np.float64), axis=2)
        mode_res = stats.mode(blocks, axis=2, keepdims=False, nan_policy="omit")
        return np.asarray(mode_res.mode, dtype=arr.dtype)

    zoom_y, zoom_x = dst_h / src_h, dst_w / src_w
    if kind == "continuous":
        arr_f = arr.astype(np.float64)
        nan_mask = np.isnan(arr_f)
        if np.any(nan_mask):
            # NaN-aware bilinear interpolation
            filled = np.where(nan_mask, 0.0, arr_f)
            weights = (~nan_mask).astype(np.float64)
            num = ndimage.zoom(filled, (zoom_y, zoom_x), order=1)
            den = ndimage.zoom(weights, (zoom_y, zoom_x), order=1)
            out = np.where(den > 1e-6, num / den, np.nan)
        else:
            out = ndimage.zoom(arr_f, (zoom_y, zoom_x), order=1)
        return out[:dst_h, :dst_w]

    out = ndimage.zoom(arr, (zoom_y, zoom_x), order=0, prefilter=False)
    return out[:dst_h, :dst_w].astype(arr.dtype)


def align_raster(
    arr: np.ndarray,
    *,
    target_shape: Tuple[int, int] = (64, 64),
    kind: str = "continuous",
    crop_window: Optional[Tuple[int, int, int, int]] = None,
    flip_north_south: bool = False,
) -> tuple[np.ndarray, dict]:
    """Align a raster to target `(64, 64)` north-up orientation with optional crop + resample."""
    ops: list[str] = []
    cur = np.asarray(arr)
    orig_shape = list(cur.shape)
    if flip_north_south:
        cur = np.flipud(cur)
        ops.append("flip_north_south")
    if crop_window is not None:
        cur = crop_raster(cur, crop_window)
        ops.append(f"crop:{list(crop_window)}")
    if cur.shape != target_shape:
        cur = resample_raster(cur, target_shape=target_shape, kind=kind)
        ops.append(f"resample_{kind}:{list(cur.shape)}")
    return cur, {"orig_shape": orig_shape, "final_shape": list(cur.shape), "ops": ops}


def compute_slope_aspect(
    elevation_m: np.ndarray,
    cell_size_m: float = 100.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Compute `(slope_rad, aspect_rad)` from north-up elevation raster.

    Convention:
    - Row 0 = north (`y` increases southward), col 0 = west (`x` increases eastward).
    - `slope_rad >= 0`, steepness angle from horizontal.
    - `aspect_rad in [0, 2*pi)`: downslope azimuth clockwise from north (0=N, pi/2=E, pi=S, 3pi/2=W).
    """
    dz_drow, dz_dcol = np.gradient(elevation_m.astype(np.float64), cell_size_m)
    dz_dx = dz_dcol          # east gradient
    dz_dy = -dz_drow         # north gradient (since row increases south)
    slope_rad = np.arctan(np.hypot(dz_dx, dz_dy))
    # Downslope direction vector is (-dz_dx, -dz_dy)
    aspect_rad = np.mod(np.arctan2(-dz_dx, -dz_dy), 2.0 * np.pi)
    return slope_rad, aspect_rad


def validate_world_arrays(
    arrays: dict[str, np.ndarray],
    *,
    expected_shape: Tuple[int, int] = (64, 64),
) -> list[str]:
    """Validate World contract arrays against `docs/team/COORDINATION.md` §2. Returns error list."""
    required = [
        "elevation",
        "slope_rad",
        "aspect_rad",
        "fuel_type",
        "fuel_load",
        "moisture",
        "flammable",
        "asset_value",
        "wind_speed_ms",
        "wind_dir_deg",
        "temp_c",
        "rel_humidity",
    ]
    errors: list[str] = []
    for key in required:
        if key not in arrays:
            errors.append(f"Missing required key: '{key}'")
    if errors:
        return errors

    for key in ("elevation", "slope_rad", "aspect_rad", "fuel_type", "fuel_load", "moisture", "flammable", "asset_value"):
        a = arrays[key]
        if a.shape != expected_shape:
            errors.append(f"Raster '{key}' shape {a.shape} != expected {expected_shape}")
        if a.dtype != bool and not np.all(np.isfinite(a)):
            errors.append(f"Raster '{key}' contains NaN or Inf values")

    if np.any(arrays["slope_rad"] < 0.0) or np.any(arrays["slope_rad"] >= np.pi / 2.0):
        errors.append("slope_rad out of [0, pi/2)")
    if np.any(arrays["moisture"] < 0.0) or np.any(arrays["moisture"] > 1.0):
        errors.append("moisture out of [0, 1]")
    if np.any(arrays["asset_value"] < 0.0):
        errors.append("asset_value contains negative values")
    if np.any(arrays["fuel_load"] < 0.0):
        errors.append("fuel_load contains negative values")
    if arrays["flammable"].dtype != bool:
        errors.append(f"flammable must be bool dtype, got {arrays['flammable'].dtype}")

    t_len = len(arrays["wind_speed_ms"])
    for key in ("wind_speed_ms", "wind_dir_deg", "temp_c", "rel_humidity"):
        w = arrays[key]
        if w.ndim != 1 or len(w) != t_len or t_len == 0:
            errors.append(f"Weather series '{key}' invalid shape {w.shape} (expected ({t_len},))")
        elif not np.all(np.isfinite(w)):
            errors.append(f"Weather series '{key}' contains NaN or Inf values")
    if np.any(arrays["wind_speed_ms"] < 0.0):
        errors.append("wind_speed_ms contains negative values")
    if np.any(arrays["rel_humidity"] < 0.0) or np.any(arrays["rel_humidity"] > 100.0):
        errors.append("rel_humidity out of [0, 100] %")
    return errors
