"""Vectorised Rothermel-inspired wildfire spread engine with CRN.

Engine API (COORDINATION.md section 2):
- rollout(world, weather, ignitions, n_steps, seed_key, ensemble_k=1, ...) -> RolloutResult
- burn_probability_map(world, weather, ignitions, k, horizons_steps=(6, 18, 36), ...) -> dict[int, np.ndarray]

Plus interactive step API (SimState + init_sim_state + step_sim_state + interventions)
so multi-agent suppression policies share the exact same physics engine.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any, Sequence

import numpy as np

from fireline.contracts import RolloutResult, WeatherSeries, World
from fireline.sim.rothermel import (
    SimConfig,
    base_ros_grid,
    burn_duration_grid,
    load_sim_config,
    moisture_damping,
    slope_factor_grid,
    wind_factor,
)
from fireline.sim.states import (
    BURNED,
    BURNING,
    FIREBREAK,
    NEIGHBOR_DIST_FACTOR,
    NEIGHBOR_EAST,
    NEIGHBOR_NORTH,
    NEIGHBOR_OFFSETS,
    NON_FLAMMABLE,
    SUPPRESSED,
    UNBURNED,
)
from fireline.sim.weather import effective_moisture, wind_alignment_cos


@dataclass
class StaticLandscape:
    """Precomputed static grids for fast vectorised rollouts."""

    base_ros: np.ndarray  # [H, W] float32 (m/min)
    slope_factor: np.ndarray  # [8, H, W] float32
    burn_duration: np.ndarray  # [H, W] int16 (steps)
    neighbor_dist_m: np.ndarray  # [8] float32 (m)
    flammable: np.ndarray  # [H, W] bool
    cell_size_m: float
    step_min: float


@dataclass
class SimState:
    """Mutable vectorised simulation state across K ensemble members."""

    state: np.ndarray  # [K, H, W] uint8
    burn_remaining: np.ndarray  # [K, H, W] int16
    arrival_step: np.ndarray  # [K, H, W] int32 (-1 if never ignited)
    moisture: np.ndarray  # [K, H, W] float32 (base + suppression wetness)
    wet_timer: np.ndarray  # [K, H, W] int16 (remaining steps of active wetting)
    step: int = 0

    @property
    def ensemble_k(self) -> int:
        return int(self.state.shape[0])

    @property
    def shape(self) -> tuple[int, int]:
        return (int(self.state.shape[1]), int(self.state.shape[2]))

    def copy(self) -> SimState:
        return SimState(
            state=self.state.copy(),
            burn_remaining=self.burn_remaining.copy(),
            arrival_step=self.arrival_step.copy(),
            moisture=self.moisture.copy(),
            wet_timer=self.wet_timer.copy(),
            step=self.step,
        )


def step_rng(seed_key: Any, step: int, stream: str = "spread") -> np.random.Generator:
    """Deterministic RNG keyed strictly by (seed_key, stream, step).

    Independent of Python hash randomization and independent of policy calls (CRN).
    """
    payload = f"{seed_key}|{stream}|{int(step)}".encode("utf-8")
    digest = hashlib.blake2b(payload, digest_size=8).digest()
    seed_int = int.from_bytes(digest, byteorder="little", signed=False)
    return np.random.default_rng(seed_int)


def prepare_landscape(world: World, cfg: SimConfig) -> StaticLandscape:
    """Precompute static terrain/fuel arrays once per world."""
    b_ros = base_ros_grid(world.fuel_type, cfg)
    b_ros = np.where(world.flammable, b_ros, np.float32(0.0)).astype(np.float32)
    s_fac = slope_factor_grid(
        world.elevation,
        world.cell_size_m,
        a_upslope=cfg.slope_a_upslope,
        a_downslope=cfg.slope_a_downslope,
        tan_clip=cfg.slope_tan_clip,
    )
    b_dur = burn_duration_grid(world.fuel_load, cfg)
    n_dist = (NEIGHBOR_DIST_FACTOR * np.float32(world.cell_size_m)).astype(np.float32)
    return StaticLandscape(
        base_ros=b_ros,
        slope_factor=s_fac,
        burn_duration=b_dur,
        neighbor_dist_m=n_dist,
        flammable=world.flammable.astype(bool),
        cell_size_m=float(world.cell_size_m),
        step_min=float(world.step_min),
    )


def _normalize_ignitions(
    ignitions: Any,
    k: int,
    h: int,
    w: int,
) -> np.ndarray:
    """Convert ignition specification to bool mask [K, H, W]."""
    if isinstance(ignitions, np.ndarray):
        arr = ignitions.astype(bool)
        if arr.ndim == 2:
            if arr.shape != (h, w):
                raise ValueError(f"ignition mask shape {arr.shape} != {(h, w)}")
            return np.broadcast_to(arr[None, :, :], (k, h, w)).copy()
        if arr.ndim == 3:
            if arr.shape != (k, h, w):
                raise ValueError(f"ignition mask shape {arr.shape} != {(k, h, w)}")
            return arr.copy()
        raise ValueError(f"ignition array must be 2D or 3D, got {arr.ndim}D")

    mask = np.zeros((h, w), dtype=bool)
    if (
        isinstance(ignitions, (tuple, list))
        and len(ignitions) == 2
        and all(isinstance(x, (int, np.integer)) for x in ignitions)
    ):
        r, c = int(ignitions[0]), int(ignitions[1])
        if 0 <= r < h and 0 <= c < w:
            mask[r, c] = True
    elif isinstance(ignitions, Sequence):
        for item in ignitions:
            r, c = int(item[0]), int(item[1])
            if 0 <= r < h and 0 <= c < w:
                mask[r, c] = True
    else:
        raise ValueError(f"Unsupported ignitions format: {type(ignitions)}")

    return np.broadcast_to(mask[None, :, :], (k, h, w)).copy()


def init_sim_state(
    world: World,
    ignitions: Any,
    *,
    ensemble_k: int = 1,
    cfg: SimConfig | None = None,
    landscape: StaticLandscape | None = None,
    firebreak_mask: np.ndarray | None = None,
    moisture_delta: np.ndarray | None = None,
) -> SimState:
    """Initialize a vectorised SimState for K ensemble members."""
    if ensemble_k < 1:
        raise ValueError(f"ensemble_k must be >= 1, got {ensemble_k}")
    sim_cfg = cfg if cfg is not None else load_sim_config()
    land = landscape if landscape is not None else prepare_landscape(world, sim_cfg)
    h, w = world.shape

    state = np.full((ensemble_k, h, w), UNBURNED, dtype=np.uint8)
    state[:, ~land.flammable] = NON_FLAMMABLE

    if firebreak_mask is not None:
        fb = np.asarray(firebreak_mask, dtype=bool)
        if fb.shape != (h, w):
            raise ValueError(f"firebreak_mask shape {fb.shape} != {(h, w)}")
        state[:, fb & land.flammable] = FIREBREAK

    ign_mask = _normalize_ignitions(ignitions, ensemble_k, h, w)
    # Only ignite flammable non-firebreak cells
    valid_ign = ign_mask & (state == UNBURNED)
    state[valid_ign] = BURNING

    burn_remaining = np.zeros((ensemble_k, h, w), dtype=np.int16)
    burn_dur_b = np.broadcast_to(land.burn_duration[None, :, :], (ensemble_k, h, w))
    burn_remaining[valid_ign] = burn_dur_b[valid_ign]

    arrival_step = np.full((ensemble_k, h, w), -1, dtype=np.int32)
    arrival_step[valid_ign] = 0

    base_moist = np.broadcast_to(world.moisture.astype(np.float32)[None, :, :], (ensemble_k, h, w)).copy()
    if moisture_delta is not None:
        md = np.asarray(moisture_delta, dtype=np.float32).reshape(ensemble_k, 1, 1)
        base_moist = np.clip(base_moist + md, 0.0, 1.0).astype(np.float32)

    wet_timer = np.zeros((ensemble_k, h, w), dtype=np.int16)
    return SimState(
        state=state,
        burn_remaining=burn_remaining,
        arrival_step=arrival_step,
        moisture=base_moist,
        wet_timer=wet_timer,
        step=0,
    )


def apply_ignition(
    sim_state: SimState,
    rc_list: Sequence[tuple[int, int]],
    landscape: StaticLandscape,
) -> int:
    """Inject spot-fire ignitions into UNBURNED or SUPPRESSED cells. Returns newly ignited count."""
    h, w = sim_state.shape
    added = 0
    for r, c in rc_list:
        if 0 <= r < h and 0 <= c < w:
            can_ign = (sim_state.state[:, r, c] == UNBURNED) | (
                sim_state.state[:, r, c] == SUPPRESSED
            )
            if np.any(can_ign):
                sim_state.state[can_ign, r, c] = BURNING
                sim_state.burn_remaining[can_ign, r, c] = landscape.burn_duration[r, c]
                unseen = can_ign & (sim_state.arrival_step[:, r, c] < 0)
                sim_state.arrival_step[unseen, r, c] = sim_state.step
                added += int(can_ign.sum())
    return added


def apply_firebreak(
    sim_state: SimState,
    target_rc: tuple[int, int],
    radius_cells: float = 0.0,
) -> int:
    """Convert UNBURNED/SUPPRESSED cells within radius to FIREBREAK. Returns cells converted."""
    r0, c0 = int(target_rc[0]), int(target_rc[1])
    h, w = sim_state.shape
    rad = max(float(radius_cells), 0.0)
    rr_min = max(0, int(np.floor(r0 - rad)))
    rr_max = min(h - 1, int(np.ceil(r0 + rad)))
    cc_min = max(0, int(np.floor(c0 - rad)))
    cc_max = min(w - 1, int(np.ceil(c0 + rad)))

    changed = 0
    for r in range(rr_min, rr_max + 1):
        for c in range(cc_min, cc_max + 1):
            if (r - r0) ** 2 + (c - c0) ** 2 <= rad**2 + 1e-6:
                elig = (sim_state.state[:, r, c] == UNBURNED) | (
                    sim_state.state[:, r, c] == SUPPRESSED
                )
                if np.any(elig):
                    sim_state.state[elig, r, c] = FIREBREAK
                    changed += int(elig.sum())
    return changed


def apply_suppression(
    sim_state: SimState,
    target_rc: tuple[int, int],
    *,
    radius_cells: float,
    strength: float,
    cfg: SimConfig,
    seed_key: Any = "default",
    action_id: str = "suppress",
) -> tuple[int, int]:
    """Apply water/suppressant around target_rc.

    Uses a dedicated CRN stream separate from fire spread randomness so policy
    actions never perturb the fire's spread random numbers.
    Returns (cells_extinguished, cells_wetted).
    """
    r0, c0 = int(target_rc[0]), int(target_rc[1])
    h, w = sim_state.shape
    rad = max(float(radius_cells), 0.0)
    rr_min = max(0, int(np.floor(r0 - rad)))
    rr_max = min(h - 1, int(np.ceil(r0 + rad)))
    cc_min = max(0, int(np.floor(c0 - rad)))
    cc_max = min(w - 1, int(np.ceil(c0 + rad)))

    rng = step_rng(seed_key, sim_state.step, stream=f"suppress|{action_id}|{r0},{c0}")
    p_ext = float(np.clip(strength * cfg.direct_extinguish_prob_base, 0.0, 1.0))

    extinguished = 0
    wetted = 0
    for r in range(rr_min, rr_max + 1):
        for c in range(cc_min, cc_max + 1):
            dist_sq = (r - r0) ** 2 + (c - c0) ** 2
            if dist_sq > rad**2 + 1e-6:
                continue
            falloff = 1.0 if rad <= 0.0 else max(0.35, 1.0 - 0.5 * (dist_sq**0.5) / rad)
            cell_p_ext = p_ext * falloff

            # Snapshot eligibility before extinction to avoid a second moisture dose.
            is_unb = (sim_state.state[:, r, c] == UNBURNED) | (sim_state.state[:, r, c] == SUPPRESSED)
            # Direct attack on burning cells
            is_burn = sim_state.state[:, r, c] == BURNING
            if np.any(is_burn):
                rolls = rng.random(sim_state.ensemble_k, dtype=np.float32)
                put_out = is_burn & (rolls < cell_p_ext)
                if np.any(put_out):
                    sim_state.state[put_out, r, c] = SUPPRESSED
                    sim_state.burn_remaining[put_out, r, c] = 0
                    sim_state.wet_timer[put_out, r, c] = np.int16(cfg.wet_decay_steps)
                    sim_state.moisture[put_out, r, c] = np.clip(
                        sim_state.moisture[put_out, r, c] + np.float32(cfg.wet_moisture_boost * falloff),
                        0.0,
                        1.0,
                    )
                    extinguished += int(put_out.sum())

            # Pre-emptive wetting on unburned / already suppressed cells
            if cfg.wet_moisture_boost > 0 and np.any(is_unb):
                sim_state.state[is_unb, r, c] = SUPPRESSED
                sim_state.wet_timer[is_unb, r, c] = np.int16(cfg.wet_decay_steps)
                sim_state.moisture[is_unb, r, c] = np.clip(
                    sim_state.moisture[is_unb, r, c] + np.float32(cfg.wet_moisture_boost * falloff),
                    0.0,
                    1.0,
                )
                wetted += int(is_unb.sum())

    return extinguished, wetted


def step_sim_state(
    sim_state: SimState,
    world: World,
    landscape: StaticLandscape,
    *,
    wind_speed_ms: float | np.ndarray,
    wind_dir_deg: float | np.ndarray,
    rel_humidity: float | np.ndarray,
    cfg: SimConfig,
    seed_key: Any,
) -> int:
    """Advance SimState by exactly 1 time step in-place (vectorised over K).

    Returns total number of newly ignited cells across all K members.
    """
    k, h, w = sim_state.state.shape
    next_step = sim_state.step + 1

    # Always draw CRN uniform array identically for (seed_key, next_step)
    rng = step_rng(seed_key, next_step, stream="spread")
    u_ign = rng.random((k, h, w), dtype=np.float32)

    burning_mask = sim_state.state == BURNING
    has_fire = bool(np.any(burning_mask))

    new_ignitions = np.zeros((k, h, w), dtype=bool)
    if has_fire:
        # Wind alignment cos(theta) for all 8 neighbours: [K, 8] or [8]
        w_dir = np.asarray(wind_dir_deg, dtype=np.float32)
        w_spd = np.asarray(wind_speed_ms, dtype=np.float32)
        cos_th = wind_alignment_cos(w_dir, NEIGHBOR_EAST, NEIGHBOR_NORTH)
        w_fac = wind_factor(
            w_spd,
            cos_th,
            wind_k=cfg.wind_k,
            exponent_clip=cfg.wind_exponent_clip,
        )
        if w_fac.ndim == 1:
            w_fac = np.broadcast_to(w_fac[None, :], (k, len(NEIGHBOR_OFFSETS)))

        # Ambient humidity-adjusted moisture damping [K, H, W]
        rh = np.asarray(rel_humidity, dtype=np.float32)
        if rh.ndim == 0:
            eff_m = np.clip(
                sim_state.moisture
                + np.float32(cfg.rh_moisture_sensitivity) * (rh - np.float32(cfg.reference_rh)),
                0.0,
                1.0,
            )
        else:
            eff_m = np.clip(
                sim_state.moisture
                + np.float32(cfg.rh_moisture_sensitivity)
                * (rh[:, None, None] - np.float32(cfg.reference_rh)),
                0.0,
                1.0,
            )
        eta_m = moisture_damping(eff_m, cfg.moisture_extinction)

        # Target susceptibility: UNBURNED = 1.0, SUPPRESSED = wet_ignition_multiplier, else 0.0
        target_mult = np.zeros((k, h, w), dtype=np.float32)
        target_mult[sim_state.state == UNBURNED] = np.float32(1.0)
        target_mult[sim_state.state == SUPPRESSED] = np.float32(cfg.wet_ignition_multiplier)
        # Receptor moisture also dampens ignition into wetter cells
        receptor_suscept = target_mult * eta_m

        # Source ROS scale (base_ros * rate_scale * dt_min)
        src_base = landscape.base_ros * np.float32(cfg.rate_scale * landscape.step_min)

        # Accumulate total Poisson hazard into each destination cell from 8 neighbours
        hazard = np.zeros((k, h, w), dtype=np.float32)
        for d, (dr, dc) in enumerate(NEIGHBOR_OFFSETS):
            sr0, sr1 = max(0, -dr), h - max(0, dr)
            sc0, sc1 = max(0, -dc), w - max(0, dc)
            tr0, tr1 = sr0 + dr, sr1 + dr
            tc0, tc1 = sc0 + dc, sc1 + dc

            b_slice = burning_mask[:, sr0:sr1, sc0:sc1]
            if not np.any(b_slice):
                continue

            # Source spread potential = src_base * slope_factor * wind_factor / distance
            inv_d = np.float32(1.0) / landscape.neighbor_dist_m[d]
            static_edge = src_base[sr0:sr1, sc0:sc1] * landscape.slope_factor[d, sr0:sr1, sc0:sc1] * inv_d
            edge_lambda = (
                b_slice.astype(np.float32)
                * static_edge[None, :, :]
                * w_fac[:, d][:, None, None]
            )
            hazard[:, tr0:tr1, tc0:tc1] += edge_lambda

        hazard *= receptor_suscept
        p_ign = 1.0 - np.exp(-hazard)
        eligible = (sim_state.state == UNBURNED) | (sim_state.state == SUPPRESSED)
        new_ignitions = eligible & (p_ign > 0.0) & (u_ign < p_ign)

    # 1. Advance burn countdown on previously burning cells
    sim_state.burn_remaining[burning_mask] -= 1
    burnt_out = burning_mask & (sim_state.burn_remaining <= 0)
    sim_state.state[burnt_out] = BURNED
    sim_state.burn_remaining[burnt_out] = 0

    # 2. Apply new ignitions
    if np.any(new_ignitions):
        sim_state.state[new_ignitions] = BURNING
        dur_b = np.broadcast_to(landscape.burn_duration[None, :, :], (k, h, w))
        sim_state.burn_remaining[new_ignitions] = dur_b[new_ignitions]
        unseen = new_ignitions & (sim_state.arrival_step < 0)
        sim_state.arrival_step[unseen] = next_step
        sim_state.wet_timer[new_ignitions] = 0

    # 3. Decay wetness timers on suppressed cells that did not ignite
    wet_mask = (sim_state.state == SUPPRESSED) & (sim_state.wet_timer > 0)
    if np.any(wet_mask):
        sim_state.wet_timer[wet_mask] -= 1
        dried = wet_mask & (sim_state.wet_timer <= 0)
        if np.any(dried):
            sim_state.state[dried] = UNBURNED
            base_m_b = np.broadcast_to(world.moisture.astype(np.float32)[None, :, :], (k, h, w))
            sim_state.moisture[dried] = base_m_b[dried]

    sim_state.step = next_step
    return int(new_ignitions.sum())


def rollout(
    world: World,
    weather: WeatherSeries,
    ignitions: Any,
    n_steps: int,
    seed_key: Any,
    ensemble_k: int = 1,
    *,
    cfg: SimConfig | None = None,
    firebreak_mask: np.ndarray | None = None,
    wind_speed_delta: np.ndarray | None = None,
    wind_dir_delta: np.ndarray | None = None,
    moisture_delta: np.ndarray | None = None,
    initial_state: SimState | None = None,
) -> RolloutResult:
    """Run a vectorised K-member wildfire rollout (COORDINATION.md Engine API)."""
    sim_cfg = cfg if cfg is not None else load_sim_config()
    landscape = prepare_landscape(world, sim_cfg)
    if initial_state is not None:
        sim_state = initial_state.copy()
        k = sim_state.ensemble_k
    else:
        sim_state = init_sim_state(
            world,
            ignitions,
            ensemble_k=ensemble_k,
            cfg=sim_cfg,
            landscape=landscape,
            firebreak_mask=firebreak_mask,
            moisture_delta=moisture_delta,
        )
        k = ensemble_k

    n_steps = int(n_steps)
    timeline = np.zeros((k, n_steps), dtype=np.int32)
    t_max = weather.n_steps
    w_spd_d = None if wind_speed_delta is None else np.asarray(wind_speed_delta, dtype=np.float32)
    w_dir_d = None if wind_dir_delta is None else np.asarray(wind_dir_delta, dtype=np.float32)

    for i in range(n_steps):
        timeline[:, i] = np.sum(sim_state.state == BURNING, axis=(1, 2), dtype=np.int32)
        if not np.any(sim_state.state == BURNING):
            break
        wi = min(i, t_max - 1)
        ws = float(weather.wind_speed_ms[wi])
        wd = float(weather.wind_dir_deg[wi])
        rh = float(weather.rel_humidity[wi])
        if w_spd_d is not None:
            ws_arg: float | np.ndarray = np.clip(ws + w_spd_d, 0.0, None)
        else:
            ws_arg = ws
        if w_dir_d is not None:
            wd_arg: float | np.ndarray = (wd + w_dir_d) % 360.0
        else:
            wd_arg = wd
        step_sim_state(
            sim_state,
            world,
            landscape,
            wind_speed_ms=ws_arg,
            wind_dir_deg=wd_arg,
            rel_humidity=rh,
            cfg=sim_cfg,
            seed_key=seed_key,
        )

    burned_final = sim_state.arrival_step >= 0
    burn_prob = burned_final.mean(axis=0).astype(np.float32)
    return RolloutResult(
        burn_prob=burn_prob,
        arrival_step=sim_state.arrival_step,
        burned_final=burned_final,
        timeline_burning=timeline,
    )


def burn_probability_map(
    world: World,
    weather: WeatherSeries,
    ignitions: Any,
    k: int,
    horizons_steps: Sequence[int] = (6, 18, 36),
    *,
    seed_key: Any = "burn_prob",
    cfg: SimConfig | None = None,
    wind_speed_sigma_ms: float | None = None,
    wind_dir_sigma_deg: float | None = None,
    moisture_sigma: float | None = None,
) -> dict[int, np.ndarray]:
    """Compute ensemble burn-probability maps at multiple horizons (+1h, +3h, +6h)."""
    sim_cfg = cfg if cfg is not None else load_sim_config()
    horizons = sorted({int(h) for h in horizons_steps if int(h) >= 0})
    if not horizons:
        return {}
    max_h = max(horizons)

    rng = step_rng(seed_key, 0, stream="ensemble_perturb")
    ws_sig = sim_cfg.wind_speed_sigma_ms if wind_speed_sigma_ms is None else float(wind_speed_sigma_ms)
    wd_sig = sim_cfg.wind_dir_sigma_deg if wind_dir_sigma_deg is None else float(wind_dir_sigma_deg)
    m_sig = sim_cfg.moisture_sigma if moisture_sigma is None else float(moisture_sigma)

    ws_delta = rng.normal(0.0, ws_sig, size=k).astype(np.float32) if ws_sig > 0 else None
    wd_delta = rng.normal(0.0, wd_sig, size=k).astype(np.float32) if wd_sig > 0 else None
    m_delta = rng.normal(0.0, m_sig, size=k).astype(np.float32) if m_sig > 0 else None

    res = rollout(
        world,
        weather,
        ignitions,
        n_steps=max_h,
        seed_key=seed_key,
        ensemble_k=k,
        cfg=sim_cfg,
        wind_speed_delta=ws_delta,
        wind_dir_delta=wd_delta,
        moisture_delta=m_delta,
    )

    out: dict[int, np.ndarray] = {}
    for h_step in horizons:
        burned_by_h = (res.arrival_step >= 0) & (res.arrival_step <= h_step)
        out[h_step] = burned_by_h.mean(axis=0).astype(np.float32)
    return out
