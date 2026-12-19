"""Smoke test for the optional cached-results Streamlit viewer helpers."""

from __future__ import annotations

from fireline.viz.app import list_decision_logs, load_cached_json, load_decision_log


def test_viz_app_loads_cached_artifacts() -> None:
    comp = load_cached_json("comparison.json")
    abl = load_cached_json("ablations.json")
    sens = load_cached_json("sensitivity.json")
    assert comp is not None and comp["data_provenance"] == "dev"
    assert abl is not None and abl["data_provenance"] == "dev"
    assert sens is not None and sens["data_provenance"] == "dev"

    logs = list_decision_logs()
    assert len(logs) >= 1
    recs = load_decision_log(logs[0])
    assert len(recs) >= 1
    assert "rationale_text" in recs[0]
