"""Receding-horizon ensemble threat estimation for the FIRELINE planner.

Runs K perturbed vectorised rollouts starting from the current SimState
using a planner-only RNG stream (never peeking at the real world's CRN stream).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from fireline.contracts import WeatherSeries, World
from fireline.sim.engine import SimState, StaticLandscape, rollout, step_rng
from fireline.sim.rothermel import SimConfig
from fireline.sim.states import BURNING, NEIGHBOR_OFFSETS, UNBURNED


@dataclass(frozen=True)
class CandidateTarget:
    """A candidate suppression or pre-emptive line target cell."""

    rc: tuple[int, int]
    kind: str  # "direct" | "preemptive"
    p_burn: float
    mean_arrival: float
    value: float
    urgency: float
    score: float
    reason_code: str


@dataclass
class ThreatEstimate:
    """Per-cell threat map produced by receding-horizon ensemble rollouts."""

    burn_prob: np.ndarray  # [H, W] float32 in [0, 1]
    mean_arrival: np.ndarray  # [H, W] float32 (steps ahead; inf if never burned)
    threat_score: np.ndarray  # [H, W] float32 (P(burn) * value * urgency)
    burning_mask: np.ndarray  # [H, W] bool
    horizon_steps: int
    ensemble_k: int


def _slice_forecast_weather(
    weather: WeatherSeries,
    step: int,
    horizon_steps: int,
    *,
    use_wind_forecast: bool,
) -> WeatherSeries:
    t_max = weather.n_steps
    wi = min(int(step), t_max - 1)
    if use_wind_forecast:
        idxs = [min(wi + d, t_max - 1) for d in range(horizon_steps)]
    else:
        # Ablation: freeze current wind/weather across the whole lookahead horizon
        idxs = [wi] * horizon_steps
    idx_arr = np.array(idxs, dtype=np.int32)
    return WeatherSeries(
        wind_speed_ms=weather.wind_speed_ms[idx_arr],
        wind_dir_deg=weather.wind_dir_deg[idx_arr],
        temp_c=weather.temp_c[idx_arr],
        rel_humidity=weather.rel_humidity[idx_arr],
    )


def _replicate_sim_state(sim_state: SimState, k: int) -> SimState:
    return SimState(
        state=np.broadcast_to(sim_state.state[0:1], (k, *sim_state.shape)).copy(),
        burn_remaining=np.broadcast_to(sim_state.burn_remaining[0:1], (k, *sim_state.shape)).copy(),
        arrival_step=np.broadcast_to(sim_state.arrival_step[0:1], (k, *sim_state.shape)).copy(),
        moisture=np.broadcast_to(sim_state.moisture[0:1], (k, *sim_state.shape)).copy(),
        wet_timer=np.broadcast_to(sim_state.wet_timer[0:1], (k, *sim_state.shape)).copy(),
        step=0,  # reset relative step offset for lookahead rollout
    )


def estimate_threat(
    *,
    step: int,
    world: World,
    sim_state: SimState,
    weather: WeatherSeries,
    cfg: SimConfig,
    scenario: str,
    seed: int,
    horizon_steps: int = 12,
    ensemble_k: int = 8,
    use_ensemble: bool = True,
    use_wind_forecast: bool = True,
    asset_weight: float = 4.0,
    urgency_tau: float = 4.0,
) -> ThreatEstimate:
    """Run K perturbed rollouts from sim_state and compute P(burn) * value * urgency."""
    k = int(ensemble_k) if use_ensemble else 1
    k = max(1, k)
    h_steps = max(1, int(horizon_steps))

    ens_state = _replicate_sim_state(sim_state, k)
    # Mark cells that were ALREADY burning/burned before lookahead so arrival measures future spread
    already_seen = ens_state.arrival_step[0] >= 0
    ens_state.arrival_step[:] = -1

    w_slice = _slice_forecast_weather(weather, step, h_steps, use_wind_forecast=use_wind_forecast)

    plan_key = f"plan|{scenario}|{seed}|{step}"
    if use_ensemble and k > 1:
        rng = step_rng(plan_key, step, stream="perturb")
        ws_d = rng.normal(0.0, cfg.wind_speed_sigma_ms, size=k).astype(np.float32)
        wd_d = rng.normal(0.0, cfg.wind_dir_sigma_deg, size=k).astype(np.float32)
        m_d = rng.normal(0.0, cfg.moisture_sigma, size=k).astype(np.float32)
        ens_state.moisture = np.clip(ens_state.moisture + m_d[:, None, None], 0.0, 1.0).astype(np.float32)
    else:
        ws_d = None
        wd_d = None

    res = rollout(
        world,
        w_slice,
        ignitions=[],
        n_steps=h_steps,
        seed_key=plan_key,
        ensemble_k=k,
        cfg=cfg,
        wind_speed_delta=ws_d,
        wind_dir_delta=wd_d,
        initial_state=ens_state,
    )

    future_burn = res.arrival_step >= 0
    burn_prob = future_burn.mean(axis=0).astype(np.float32)
    burn_prob[already_seen] = 0.0

    # Mean arrival step among ensemble members that burn the cell
    arr = res.arrival_step.astype(np.float32)
    arr[~future_burn] = 0.0
    counts = future_burn.sum(axis=0).astype(np.float32)
    mean_arrival = np.full(world.shape, np.inf, dtype=np.float32)
    has_arr = counts > 0
    mean_arrival[has_arr] = arr.sum(axis=0)[has_arr] / counts[has_arr]

    max_asset = float(world.asset_value.max())
    asset_norm = (world.asset_value / max_asset) if max_asset > 0.0 else np.zeros_like(world.asset_value)
    # Every flammable cell carries unit base value (prevents further area spread) plus asset value
    cell_value = np.where(world.flammable, 1.0 + asset_weight * asset_norm, 0.0).astype(np.float32)

    urgency = np.zeros(world.shape, dtype=np.float32)
    urgency[has_arr] = (1.0 / (1.0 + np.maximum(0.0, mean_arrival[has_arr]) / float(urgency_tau))).astype(
        np.float32
    )

    threat_score = (burn_prob * cell_value * urgency).astype(np.float32)
    burning_mask = sim_state.state[0] == BURNING

    return ThreatEstimate(
        burn_prob=burn_prob,
        mean_arrival=mean_arrival,
        threat_score=threat_score,
        burning_mask=burning_mask,
        horizon_steps=h_steps,
        ensemble_k=k,
    )


def _neighbor_threat_sum(threat_score: np.ndarray, unburned_mask: np.ndarray) -> np.ndarray:
    """Sum of threat_score over the 8 unburned flammable neighbours of each cell."""
    h, w = threat_score.shape
    contrib = np.where(unburned_mask, threat_score, 0.0).astype(np.float32)
    out = np.zeros((h, w), dtype=np.float32)
    for dr, dc in NEIGHBOR_OFFSETS:
        sr0, sr1 = max(0, -dr), h - max(0, dr)
        sc0, sc1 = max(0, -dc), w - max(0, dc)
        tr0, tr1 = sr0 + dr, sr1 + dr
        tc0, tc1 = sc0 + dc, sc1 + dc
        out[sr0:sr1, sc0:sc1] += contrib[tr0:tr1, tc0:tc1]
    return out


def _select_diverse(
    candidates: list[CandidateTarget],
    *,
    max_count: int,
    min_sep_cells: float,
) -> list[CandidateTarget]:
    """Greedy spatial non-maximum selection so targets cover the active front/corridors."""
    ordered = sorted(candidates, key=lambda c: c.score, reverse=True)
    selected: list[CandidateTarget] = []
    min_sep_sq = min_sep_cells**2
    for cand in ordered:
        if len(selected) >= max_count:
            break
        if all((cand.rc[0] - s.rc[0]) ** 2 + (cand.rc[1] - s.rc[1]) ** 2 >= min_sep_sq for s in selected):
            selected.append(cand)
    return selected


def extract_candidate_targets(
    *,
    world: World,
    sim_state: SimState,
    threat: ThreatEstimate,
    allow_preemptive: bool = True,
    max_direct: int = 16,
    max_preemptive: int = 12,
    min_sep_cells: float = 2.0,
    preempt_min_prob: float = 0.25,
    preempt_max_arrival: float = 8.0,
) -> list[CandidateTarget]:
    """Extract spatially diverse direct-attack and pre-emptive corridor targets."""
    s0 = sim_state.state[0]
    unburned = (s0 == UNBURNED) & world.flammable
    nb_threat = _neighbor_threat_sum(threat.threat_score, unburned)
    max_asset = float(world.asset_value.max())

    # 1. Direct attack targets: active burning perimeter cells (adjacent to unburned fuel)
    # Score = downstream neighbor threat (captures fire head!) + small asset tie-breaker
    direct_cands: list[CandidateTarget] = []
    burn_rc = np.argwhere(threat.burning_mask)
    for r, c in burn_rc:
        ri, ci = int(r), int(c)
        nbt = float(nb_threat[ri, ci])
        if nbt <= 1e-6 and len(burn_rc) > 4:
            # Skip interior cells surrounded by already burned/non-flammable cells
            continue
        asset_bonus = (float(world.asset_value[ri, ci]) / max_asset) if max_asset > 0.0 else 0.0
        val = 1.0 + nbt + asset_bonus
        direct_cands.append(
            CandidateTarget(
                rc=(ri, ci),
                kind="direct",
                p_burn=1.0,
                mean_arrival=0.0,
                value=val,
                urgency=1.0,
                score=val,
                reason_code="HEAD_DIRECT_ATTACK",
            )
        )

    # Fallback if all burning cells are interior
    if not direct_cands and len(burn_rc) > 0:
        for r, c in burn_rc[:max_direct]:
            ri, ci = int(r), int(c)
            direct_cands.append(
                CandidateTarget(
                    rc=(ri, ci),
                    kind="direct",
                    p_burn=1.0,
                    mean_arrival=0.0,
                    value=1.0,
                    urgency=1.0,
                    score=1.0,
                    reason_code="RESIDUAL_MOPUP",
                )
            )

    eff_sep = 1.0 if len(burn_rc) <= 10 else min_sep_cells
    selected_direct = _select_diverse(direct_cands, max_count=max_direct, min_sep_cells=eff_sep)
    if not allow_preemptive:
        return selected_direct

    # 2. Pre-emptive corridor targets: unburned cells in high-probability approaching path
    pre_mask = (
        unburned
        & (threat.burn_prob >= preempt_min_prob)
        & (threat.mean_arrival >= 2.0)
        & (threat.mean_arrival <= preempt_max_arrival)
    )
    pre_rc = np.argwhere(pre_mask)
    pre_cands: list[CandidateTarget] = []
    for r, c in pre_rc:
        ri, ci = int(r), int(c)
        pb = float(threat.burn_prob[ri, ci])
        ma = float(threat.mean_arrival[ri, ci])
        ts = float(threat.threat_score[ri, ci])
        # Protecting a high-threat corridor shields its downstream neighbors as well
        corridor_val = ts + 0.55 * float(nb_threat[ri, ci])
        urg = 1.0 / (1.0 + ma / 4.0)
        reason = "PROTECT_ASSET_CORRIDOR" if world.asset_value[ri, ci] > 1.0 else "PREEMPTIVE_CONTAINMENT_LINE"
        pre_cands.append(
            CandidateTarget(
                rc=(ri, ci),
                kind="preemptive",
                p_burn=pb,
                mean_arrival=ma,
                value=corridor_val,
                urgency=urg,
                score=corridor_val,
                reason_code=reason,
            )
        )

    selected_pre = _select_diverse(pre_cands, max_count=max_preemptive, min_sep_cells=min_sep_cells)
    return selected_direct + selected_pre
