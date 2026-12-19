"""Unit-to-target assignment via Hungarian optimisation (or greedy ablation).

Score = P(burn) * value * urgency - travel_cost (+ capability fit + hysteresis).
Never hardcodes unit types; checks only generic UnitSpec capability flags.
"""

from __future__ import annotations

import math

import numpy as np
from scipy.optimize import linear_sum_assignment

from fireline.agents.units import UnitAction, UnitState
from fireline.planner.threat import CandidateTarget


def build_score_matrix(
    units: list[UnitState],
    candidates: list[CandidateTarget],
    *,
    discount_delay: bool = True,
    travel_cost_weight: float = 0.45,
    hysteresis_bonus: float = 0.65,
    hysteresis_radius_cells: float = 2.5,
    preemptive_firebreak_bonus: float = 1.25,
    direct_strength_weight: float = 0.85,
) -> np.ndarray:
    """Build score matrix S[n_units, n_candidates]."""
    n_u = len(units)
    n_c = len(candidates)
    scores = np.zeros((n_u, n_c), dtype=np.float64)
    for i, u in enumerate(units):
        spd = max(float(u.spec.speed_cells_per_step), 0.5)
        for j, cand in enumerate(candidates):
            dist = math.hypot(cand.rc[0] - u.rc[0], cand.rc[1] - u.rc[1])
            travel_steps = dist / spd
            travel_cost = travel_cost_weight * travel_steps

            cap_mult = 1.0
            if cand.kind == "direct":
                if u.water_left >= 1.0:
                    cap_mult = 1.15 + direct_strength_weight * float(u.spec.suppression_strength)
                elif u.spec.can_build_firebreak:
                    # Firebreak units cannot build on already burning cells -> penalise direct
                    cap_mult = 0.15
                else:
                    cap_mult = 0.0
            else:
                # Pre-emptive corridor: ideal for firebreak-capable units; secondary for pure water units
                if u.spec.can_build_firebreak:
                    cap_mult = preemptive_firebreak_bonus
                elif u.water_left >= 1.0:
                    cap_mult = 0.45
                else:
                    cap_mult = 0.0

            bonus = 0.0
            if u.last_target_rc is not None:
                prev_d = math.hypot(cand.rc[0] - u.last_target_rc[0], cand.rc[1] - u.last_target_rc[1])
                if prev_d <= hysteresis_radius_cells:
                    bonus = hysteresis_bonus

            # A hot perimeter cell may burn out before a distant unit arrives.
            # Prefer immediate local coverage, even on a less valuable front.
            reach = max(1.0, float(u.spec.suppression_radius_cells))
            delay = max(0.0, (dist - reach) / spd - 1.0) if discount_delay else 0.0
            scores[i, j] = cand.score * cap_mult / (1.0 + delay) - travel_cost + bonus
    return scores


def _choose_action_type(unit: UnitState, cand: CandidateTarget) -> str:
    if cand.kind == "direct":
        if unit.water_left >= 1.0:
            return "suppress"
        if unit.spec.can_build_firebreak:
            return "move"
        return "hold"
    # Pre-emptive target
    if unit.spec.can_build_firebreak:
        return "firebreak"
    if unit.water_left >= 1.0:
        return "wet_line"
    return "hold"


def assign_units(
    units: list[UnitState],
    candidates: list[CandidateTarget],
    *,
    use_hungarian: bool = True,
    discount_delay: bool = True,
    travel_cost_weight: float = 0.45,
    hysteresis_bonus: float = 0.65,
) -> list[UnitAction]:
    """Assign available units to candidate targets respecting cooldown & water capacity."""
    actions_by_id: dict[str, UnitAction] = {}
    avail_units: list[UnitState] = []

    for u in units:
        if u.cooldown_left > 0:
            actions_by_id[u.unit_id] = UnitAction(
                unit_id=u.unit_id, action="hold", target_rc=None, score=0.0, reason_code="COOLDOWN"
            )
        elif u.water_left < 1.0 and not u.spec.can_build_firebreak:
            actions_by_id[u.unit_id] = UnitAction(
                unit_id=u.unit_id, action="hold", target_rc=None, score=0.0, reason_code="NO_WATER"
            )
        else:
            avail_units.append(u)

    if not avail_units or not candidates:
        for u in avail_units:
            actions_by_id[u.unit_id] = UnitAction(
                unit_id=u.unit_id, action="hold", target_rc=None, score=0.0, reason_code="NO_CANDIDATE_TARGET"
            )
        return [actions_by_id[u.unit_id] for u in units]

    score_mat = build_score_matrix(
        avail_units,
        candidates,
        discount_delay=discount_delay,
        travel_cost_weight=travel_cost_weight,
        hysteresis_bonus=hysteresis_bonus,
    )

    assigned_pairs: dict[int, int] = {}
    if use_hungarian:
        row_ind, col_ind = linear_sum_assignment(-score_mat)
        for ri, ci in zip(row_ind, col_ind):
            assigned_pairs[int(ri)] = int(ci)
    else:
        # Greedy assignment ablation: iterate descending (unit, target) score
        used_u: set[int] = set()
        used_c: set[int] = set()
        flat = [
            (float(score_mat[i, j]), i, j)
            for i in range(len(avail_units))
            for j in range(len(candidates))
        ]
        flat.sort(key=lambda x: x[0], reverse=True)
        for _sc, i, j in flat:
            if i not in used_u and j not in used_c:
                assigned_pairs[i] = j
                used_u.add(i)
                used_c.add(j)

    # Any excess available unit beyond len(candidates) picks its best available target
    for i, u in enumerate(avail_units):
        if i in assigned_pairs:
            j = assigned_pairs[i]
        else:
            j = int(np.argmax(score_mat[i]))
        cand = candidates[j]
        act_type = _choose_action_type(u, cand)
        sc = float(score_mat[i, j])
        actions_by_id[u.unit_id] = UnitAction(
            unit_id=u.unit_id,
            action=act_type,
            target_rc=cand.rc if act_type != "hold" else None,
            score=sc,
            reason_code=cand.reason_code,
        )

    return [actions_by_id[u.unit_id] for u in units]
