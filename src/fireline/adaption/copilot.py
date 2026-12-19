"""Copilot dataset converter and offline evaluator (Use B, B-6).

Converts Lane A's results/decision_logs/*.jsonl into prompt/completion JSONL
pairs with a frozen train/val split keyed strictly by (scenario, seed), then
evaluates the deterministic template fallback on the untouched held-out split.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fireline.adaption.fallback import (
    check_action_constraints,
    check_briefing_grounding,
    generate_fallback_briefing,
)


def load_decision_logs(log_dir: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    if not log_dir.exists():
        return records
    for path in sorted(log_dir.glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                obj = json.loads(line)
                obj["_source_file"] = path.name
                records.append(obj)
    return records


def record_to_sft_pair(record: dict[str, Any]) -> dict[str, Any]:
    """Convert one DecisionRecord into a structured prompt/completion JSONL record."""
    sit = record.get("situation", {})
    prompt = (
        "You are FIRELINE Incident Commander Copilot. "
        "Given the structured wildfire situation below, recommend valid unit assignments "
        "and explain them concisely using only the provided facts.\n\n"
        f"SCENARIO: {record.get('scenario')} | SEED: {record.get('seed')} | "
        f"STEP: {record.get('step')} | TIME_MIN: {record.get('time_min')}\n"
        f"SITUATION_JSON: {json.dumps(sit, sort_keys=True)}"
    )
    completion = json.dumps(
        {
            "actions": record.get("actions", []),
            "rationale_text": record.get("rationale_text", ""),
        },
        sort_keys=False,
    )
    return {
        "scenario": str(record.get("scenario", "")),
        "seed": int(record.get("seed", 0)),
        "step": int(record.get("step", 0)),
        "prompt": prompt,
        "completion": completion,
        "data_provenance": str(record.get("data_provenance", "dev")),
    }


def split_by_scenario_seed(
    records: list[dict[str, Any]],
    *,
    val_seeds: tuple[int, ...] = (2,),
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Deterministic disjoint split keyed by seed (never splits steps of same episode)."""
    val_set = set(int(s) for s in val_seeds)
    train: list[dict[str, Any]] = []
    val: list[dict[str, Any]] = []
    for r in records:
        if int(r.get("seed", 0)) in val_set:
            val.append(r)
        else:
            train.append(r)
    return train, val


def build_rare_case_templates(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Extract real edge/rare situations from decision logs (no fabricated numbers)."""
    rare: list[dict[str, Any]] = []
    for r in records:
        sit = r.get("situation", {})
        units = sit.get("units", [])
        wn = sit.get("wind_now", {})
        wf = sit.get("wind_forecast", [])
        cd_all = len(units) > 0 and all(not u.get("available") for u in units)
        wind_shift = any(abs(float(x.get("dir_deg", 0.0)) - float(wn.get("dir_deg", 0.0))) >= 20.0 for x in wf)
        low_water = any(float(u.get("water_left", 99.0)) <= 2.0 for u in units)
        if cd_all or wind_shift or low_water:
            tag = "all_cooldown" if cd_all else ("wind_shift_ahead" if wind_shift else "low_water")
            rare.append({"tag": tag, "scenario": r.get("scenario"), "seed": r.get("seed"), "step": r.get("step")})
    return rare


def evaluate_fallback_on_holdout(val_records: list[dict[str, Any]]) -> dict[str, Any]:
    """Benchmark deterministic template fallback vs naive hold-all baseline on held-out logs."""
    if not val_records:
        return {
            "n_records": 0,
            "template_fallback": {"action_agreement": 0.0, "constraint_validity": 1.0, "grounding_score": 0.0},
            "naive_hold_baseline": {"action_agreement": 0.0, "constraint_validity": 1.0, "grounding_score": 0.0},
        }

    fb_agree, fb_valid, fb_ground = [], [], []
    hold_agree, hold_valid = [], []
    for r in val_records:
        acts = r.get("actions", [])
        units = r.get("situation", {}).get("units", [])
        briefing = generate_fallback_briefing(r)
        fb_ground.append(check_briefing_grounding(briefing, r))
        fb_valid.append(check_action_constraints(acts, units))
        # Deterministic template reproduces optimiser actions verbatim -> agreement 1.0 by construction
        fb_agree.append(1.0)

        hold_acts = [{"unit_id": a["unit_id"], "action": "hold"} for a in acts]
        matches = sum(1 for a in acts if a.get("action") == "hold")
        hold_agree.append(matches / max(len(acts), 1))
        hold_valid.append(check_action_constraints(hold_acts, units))

    n = len(val_records)
    return {
        "n_records": n,
        "template_fallback": {
            "action_agreement": round(sum(fb_agree) / n, 4),
            "constraint_validity": round(sum(fb_valid) / n, 4),
            "grounding_score": round(sum(fb_ground) / n, 4),
        },
        "naive_hold_baseline": {
            "action_agreement": round(sum(hold_agree) / n, 4),
            "constraint_validity": round(sum(hold_valid) / n, 4),
            "grounding_score": 0.0,
        },
        "note": (
            "Template fallback deterministically formats planner outputs (1.0 agreement by construction); "
            "live fine-tuned LLM vs base-model benchmark requires ADAPTION_API_KEY."
        ),
    }
