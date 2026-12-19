"""Rothermel-inspired rate-of-spread calculations and YAML config loader."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from fireline.sim.states import NEIGHBOR_DIST_FACTOR, NEIGHBOR_OFFSETS

DEFAULT_SIM_CONFIG_PATH = Path(__file__).resolve().parents[3] / "configs" / "sim.yaml"


def _val(entry: Any) -> Any:
    """Extract scalar value from config entry dicts ({value, calibrated_from, note})."""
    if isinstance(entry, dict) and "value" in entry:
        return entry["value"]
    return entry


@dataclass(frozen=True)
class SimConfig:
    """Flattened typed view over configs/sim.yaml."""

    fuel_base_ros: dict[int, float]
    default_base_ros: float
    wind_k: float
    wind_exponent_clip: float
    slope_a_upslope: float
    slope_a_downslope: float
    slope_tan_clip: float
    moisture_extinction: float
    rate_scale: float
    reference_rh: float
    rh_moisture_sensitivity: float
    min_burn_steps: int
    base_burn_steps: float
    fuel_load_steps_per_kg_m2: float
    max_burn_steps: int
    wet_moisture_boost: float
    wet_ignition_multiplier: float
    wet_decay_steps: int
    direct_extinguish_prob_base: float
    wind_speed_sigma_ms: float
    wind_dir_sigma_deg: float
    moisture_sigma: float
    raw: dict[str, Any]


def load_sim_config(path: str | Path | None = None) -> SimConfig:
    """Load simulator calibration parameters from configs/sim.yaml."""
    cfg_path = Path(path) if path is not None else DEFAULT_SIM_CONFIG_PATH
    raw = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))

    fuel_map_raw = raw["fuel_base_ros_m_per_min"]
    fuel_base_ros: dict[int, float] = {}
    default_ros = 2.5
    for k, v in fuel_map_raw.items():
        if str(k) == "default":
            default_ros = float(_val(v))
        else:
            fuel_base_ros[int(k)] = float(_val(v))

    spread = raw["spread"]
    hum = raw["humidity"]
    bd = raw["burn_duration"]
    sup = raw["suppression"]
    ens = raw["ensemble_uncertainty"]

    return SimConfig(
        fuel_base_ros=fuel_base_ros,
        default_base_ros=default_ros,
        wind_k=float(_val(spread["wind_k"])),
        wind_exponent_clip=float(_val(spread["wind_exponent_clip"])),
        slope_a_upslope=float(_val(spread["slope_a_upslope"])),
        slope_a_downslope=float(_val(spread["slope_a_downslope"])),
        slope_tan_clip=float(_val(spread["slope_tan_clip"])),
        moisture_extinction=float(_val(spread["moisture_extinction"])),
        rate_scale=float(_val(spread["rate_scale"])),
        reference_rh=float(_val(hum["reference_rh"])),
        rh_moisture_sensitivity=float(_val(hum["rh_moisture_sensitivity"])),
        min_burn_steps=int(_val(bd["min_steps"])),
        base_burn_steps=float(_val(bd["base_steps"])),
        fuel_load_steps_per_kg_m2=float(_val(bd["fuel_load_steps_per_kg_m2"])),
        max_burn_steps=int(_val(bd["max_steps"])),
        wet_moisture_boost=float(_val(sup["wet_moisture_boost"])),
        wet_ignition_multiplier=float(_val(sup["wet_ignition_multiplier"])),
        wet_decay_steps=int(_val(sup["wet_decay_steps"])),
        direct_extinguish_prob_base=float(_val(sup["direct_extinguish_prob_base"])),
        wind_speed_sigma_ms=float(_val(ens["wind_speed_sigma_ms"])),
        wind_dir_sigma_deg=float(_val(ens["wind_dir_sigma_deg"])),
        moisture_sigma=float(_val(ens["moisture_sigma"])),
        raw=raw,
    )


def base_ros_grid(fuel_type: np.ndarray, cfg: SimConfig) -> np.ndarray:
    """Map integer fuel_type grid [H, W] to base rate of spread (m/min)."""
    out = np.full(fuel_type.shape, cfg.default_base_ros, dtype=np.float32)
    for fcode, ros in cfg.fuel_base_ros.items():
        out[fuel_type == fcode] = np.float32(ros)
    return out


def moisture_damping(moisture: np.ndarray, extinction_moisture: float) -> np.ndarray:
    """Rothermel (1972) moisture damping coefficient in [0, 1].

    Monotonically decreases from 1.0 at moisture=0 to 0.0 at moisture >= extinction_moisture.
    """
    m_ext = max(float(extinction_moisture), 1e-6)
    r = np.clip(moisture.astype(np.float32) / np.float32(m_ext), 0.0, 1.0)
    eta = 1.0 - 2.59 * r + 5.11 * (r**2) - 3.52 * (r**3)
    return np.clip(eta, 0.0, 1.0).astype(np.float32)


def wind_factor(
    wind_speed_ms: float | np.ndarray,
    cos_theta: np.ndarray,
    *,
    wind_k: float,
    exponent_clip: float = 3.5,
) -> np.ndarray:
    """Exponential directional wind factor: exp(clip(k * U * cos(theta)))."""
    u = np.asarray(wind_speed_ms, dtype=np.float32)
    if u.ndim == 1 and cos_theta.ndim == 2:
        exponent = wind_k * u[:, None] * cos_theta
    else:
        exponent = wind_k * u * cos_theta
    exponent = np.clip(exponent, -exponent_clip, exponent_clip)
    return np.exp(exponent).astype(np.float32)


def slope_factor_grid(
    elevation: np.ndarray,
    cell_size_m: float,
    *,
    a_upslope: float,
    a_downslope: float,
    tan_clip: float = 1.5,
) -> np.ndarray:
    """Precompute directional slope factor [8, H, W] for spread FROM cell TO neighbour d.

    Entry [d, r, c] gives the slope multiplier when fire spreads from (r, c) to
    neighbour (r + dr, c + dc). Upslope (z_dst > z_src) amplifies spread;
    downslope (z_dst < z_src) reduces spread.
    """
    h, w = elevation.shape
    elev = elevation.astype(np.float32)
    factors = np.ones((len(NEIGHBOR_OFFSETS), h, w), dtype=np.float32)

    for d, (dr, dc) in enumerate(NEIGHBOR_OFFSETS):
        dist_m = np.float32(cell_size_m * float(NEIGHBOR_DIST_FACTOR[d]))
        # Source slice and destination slice that stay strictly inside [0:H, 0:W]
        sr0, sr1 = max(0, -dr), h - max(0, dr)
        sc0, sc1 = max(0, -dc), w - max(0, dc)
        tr0, tr1 = sr0 + dr, sr1 + dr
        tc0, tc1 = sc0 + dc, sc1 + dc

        dz = elev[tr0:tr1, tc0:tc1] - elev[sr0:sr1, sc0:sc1]
        tan_s = np.clip(dz / dist_m, -tan_clip, tan_clip)
        coeff = np.where(tan_s >= 0.0, np.float32(a_upslope), np.float32(a_downslope))
        factors[d, sr0:sr1, sc0:sc1] = np.exp(coeff * tan_s).astype(np.float32)

    return factors


def burn_duration_grid(fuel_load: np.ndarray, cfg: SimConfig) -> np.ndarray:
    """Compute per-cell burn duration (integer steps) from fuel_load (kg/m^2)."""
    raw_steps = np.rint(cfg.base_burn_steps + cfg.fuel_load_steps_per_kg_m2 * fuel_load)
    return np.clip(raw_steps, cfg.min_burn_steps, cfg.max_burn_steps).astype(np.int16)
