"""Recompute the README comparison from raw episodes, independent of row order."""
import json
import shutil

from scripts import verify_submission


def test_detect_tampering_in_paired_table(tmp_path, monkeypatch):
    original = verify_submission.RESULTS
    for name in ("ablations.json", "sensitivity.json", "pilot.json"):
        shutil.copyfile(original / name, tmp_path / name)
    monkeypatch.setattr(verify_submission, "RESULTS", tmp_path)
    data = json.loads((original / "comparison.json").read_text(encoding="utf8"))
    block = data["scenarios"]["calm"]
    block["episodes"].reverse()

    def run_check():
        (tmp_path / "comparison.json").write_text(json.dumps(data), encoding="utf8")
        errors = []
        verify_submission._check_paired_runs(errors, final=False)
        return errors

    assert run_check() == []
    summary = block["policies"]["optimised_rh"]
    summary["worst_decile_mean_ha"] += 1
    summary["censored_fraction"] += .1
    block["paired_tests"]["optimised_vs_B1"]["burned_area_ha"]["ci95_diff"][0] += 1
    errors = run_check()
    for field in ("Tail risk", "Censoring", "Paired area estimate"):
        assert any(field in error for error in errors)
