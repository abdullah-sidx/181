"""Deterministic, zero-hallucination Incident Commander briefing fallback (Use B).

Every statement in the generated briefing is derived strictly from structured
DecisionRecord fields (situation, actions, rationale_text). Used whenever the
Adaption API is offline or no live fine-tuned endpoint is configured.
"""

from __future__ import annotations

from typing import Any


def generate_fallback_briefing(record: dict[str, Any]) -> str:
    """Render a structured, factual Incident Commander briefing from a DecisionRecord dict."""
    scenario = str(record.get("scenario", "unknown"))
    seed = record.get("seed", "?")
    step = record.get("step", "?")
    time_min = float(record.get("time_min", 0.0))
    sit = record.get("situation", {})
    fs = sit.get("fire_front_summary", {})
    wn = sit.get("wind_now", {})
    wf = sit.get("wind_forecast", [])
    units = sit.get("units", [])
    threats = sit.get("top_threat_cells", [])
    actions = record.get("actions", [])

    burning = int(fs.get("burning_cells", 0))
    burned = int(fs.get("burned_cells", 0))
    suppressed = int(fs.get("suppressed_cells", 0))
    firebreaks = int(fs.get("firebreak_cells", 0))
    centroid = fs.get("burning_centroid_rc")

    w_spd = float(wn.get("speed_ms", 0.0))
    w_dir = float(wn.get("dir_deg", 0.0))
    temp_c = float(wn.get("temp_c", 0.0))
    rh = float(wn.get("rel_humidity", 0.0))

    lines = [
        f"### Incident Briefing — `{scenario}` (seed {seed}, step {step}, t+{time_min:.0f} min)",
        f"- **Fire Status:** {burning} burning cell(s), {burned} burned total, "
        f"{suppressed} wet/suppressed, {firebreaks} firebreak cell(s)"
        + (f", front centroid at ({centroid[0]:.1f}, {centroid[1]:.1f})." if centroid else "."),
        f"- **Weather:** wind {w_spd:.1f} m/s from {w_dir:.0f} deg, temp {temp_c:.1f} C, RH {rh:.2f}.",
    ]

    if wf:
        last_fc = wf[-1]
        fc_spd = float(last_fc.get("speed_ms", w_spd))
        fc_dir = float(last_fc.get("dir_deg", w_dir))
        if abs(fc_dir - w_dir) >= 15.0 or abs(fc_spd - w_spd) >= 1.5:
            lines.append(
                f"- **Forecast Shift:** +{last_fc.get('offset_steps', '?')} steps -> "
                f"{fc_spd:.1f} m/s from {fc_dir:.0f} deg."
            )
        else:
            lines.append(
                f"- **Forecast:** steady (~{fc_spd:.1f} m/s from {fc_dir:.0f} deg "
                f"at +{last_fc.get('offset_steps', '?')} steps)."
            )

    avail_count = sum(1 for u in units if u.get("available"))
    cd_count = sum(1 for u in units if int(u.get("cooldown_left", 0)) > 0)
    lines.append(f"- **Fleet:** {avail_count}/{len(units)} available ({cd_count} on cooldown).")

    if threats:
        top = threats[0]
        rc = top.get("rc")
        pb = float(top.get("p_burn", 0.0))
        kind = top.get("kind", "target")
        lines.append(f"- **Top Threat:** {kind} cell {rc} (P(burn)={pb:.2f}).")

    dispatched = [a for a in actions if a.get("action") != "hold"]
    holds = [a for a in actions if a.get("action") == "hold"]
    if dispatched:
        lines.append("- **Orders:**")
        for a in dispatched:
            tgt = a.get("target_rc")
            tgt_s = f"({tgt[0]}, {tgt[1]})" if tgt is not None else "none"
            lines.append(
                f"  - `{a['unit_id']}`: **{a['action']}** at `{tgt_s}` "
                f"(score `{float(a.get('score', 0.0)):.2f}`, reason `{a.get('reason_code', 'N/A')}`)"
            )
    else:
        lines.append("- **Orders:** All units holding.")

    if holds:
        hold_summary = ", ".join(f"`{a['unit_id']}` ({a.get('reason_code', 'HOLD')})" for a in holds)
        lines.append(f"- **Holding:** {hold_summary}.")

    return "\n".join(lines)


def check_briefing_grounding(briefing: str, record: dict[str, Any]) -> float:
    """Verify exact factual grounding of a briefing against structured DecisionRecord fields.

    Returns fraction of checked numeric/identifier facts accurately present in briefing.
    """
    sit = record.get("situation", {})
    fs = sit.get("fire_front_summary", {})
    wn = sit.get("wind_now", {})
    actions = record.get("actions", [])

    checks: list[bool] = [
        f"{int(fs.get('burning_cells', 0))} burning" in briefing,
        f"{int(fs.get('burned_cells', 0))} burned" in briefing,
        f"{float(wn.get('speed_ms', 0.0)):.1f} m/s" in briefing,
        f"{float(wn.get('dir_deg', 0.0)):.0f} deg" in briefing,
    ]
    for a in actions:
        uid = str(a.get("unit_id", ""))
        if uid:
            checks.append(uid in briefing)
    return float(sum(checks) / max(len(checks), 1))


def check_action_constraints(actions: list[dict[str, Any]], units: list[dict[str, Any]]) -> float:
    """Verify every dispatched action respects unit availability (cooldown & water)."""
    if not actions:
        return 1.0
    unit_map = {str(u["id"]): u for u in units}
    valid = 0
    for a in actions:
        u = unit_map.get(str(a.get("unit_id")))
        if u is None:
            continue
        act = a.get("action")
        if act == "hold":
            valid += 1
        elif bool(u.get("available")) and int(u.get("cooldown_left", 0)) == 0:
            if act in ("suppress", "wet_line") and float(u.get("water_left", 0.0)) < 1.0:
                continue
            valid += 1
    return float(valid / len(actions))
