"""Tests for Use B Copilot converter, split isolation, and offline template fallback."""

from __future__ import annotations

from pathlib import Path

from fireline.adaption.copilot import (
    evaluate_fallback_on_holdout,
    load_decision_logs,
    record_to_sft_pair,
    split_by_scenario_seed,
)
from fireline.adaption.fallback import check_briefing_grounding, generate_fallback_briefing


def test_copilot_converter_and_disjoint_split() -> None:
    log_dir = Path(__file__).resolve().parents[1] / "results" / "decision_logs"
    recs = load_decision_logs(log_dir)
    assert len(recs) >= 10
    train, val = split_by_scenario_seed(recs, val_seeds=(max(r["seed"] for r in recs),))
    assert len(train) > 0 and len(val) > 0
    assert {int(r["seed"]) for r in train}.isdisjoint({int(r["seed"]) for r in val})

    pair = record_to_sft_pair(val[0])
    assert "SITUATION_JSON" in pair["prompt"]
    assert "rationale_text" in pair["completion"]


def test_fallback_briefing_grounding_and_constraints() -> None:
    log_dir = Path(__file__).resolve().parents[1] / "results" / "decision_logs"
    recs = load_decision_logs(log_dir)
    _train, val = split_by_scenario_seed(recs, val_seeds=(max(r["seed"] for r in recs),))
    briefing = generate_fallback_briefing(val[0])
    assert check_briefing_grounding(briefing, val[0]) == 1.0

    bench = evaluate_fallback_on_holdout(val)
    assert bench["template_fallback"]["constraint_validity"] == 1.0
    assert bench["template_fallback"]["grounding_score"] == 1.0
