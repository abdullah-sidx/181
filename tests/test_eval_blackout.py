import json
from pathlib import Path
import numpy as np
import pytest

from fireline.blackout.data import ROOT, TARGETS
from fireline.blackout.check import check_exports
from fireline.blackout.forecast import validate
from fireline.blackout.model import select


def result(name):
    return json.loads((ROOT / "results" / (name + ".json")).read_text(encoding="utf8"))


def test_submission_order_causality_and_probabilities():
    audit = result("causality")
    mask = np.ones(4096, bool)
    mask[audit["rock_cells"]] = False
    forecasts = result("blackout")
    cuts = result("kernel")["cuts"]
    check_exports(ROOT / "outputs", forecasts["files"], mask, cuts)
    assert len(audit["proof"]) == 2 * len(cuts)
    for record in audit["proof"]:
        key = f"{record['scenario']}_{record['cutoff_step']}"
        assert forecasts["packets"][key]["max_arrival"] <= record["cutoff_step"]
        assert record["raw_equal"] and record["export_equal"]


def test_fold_choice_independent_of_held_out_loss():
    k = result("kernel")
    for index in range(len(k["cuts"])):
        original = select(k["grid"], index)
        changed = [
            dict(r, loss=[v if i != index else 1e8 * j for i, v in enumerate(r["loss"])])
            for j, r in enumerate(k["grid"])
        ]
        choice = select(changed, index)
        assert all(choice[key] == original[key] for key in ("duration", "north", "scale"))


def test_nonburnable_cells_excluded():
    with pytest.raises(ValueError):
        validate(np.array([[0.0, 0.0, 0.1, 0.2]]), np.array([False]))


def test_replay_budget_never_increases_or_reuses_cooling_units():
    for events in result("core_comparison")["traces"].values():
        for before, after in zip(events, events[1:]):
            cooling = np.array(before["ready"]) > after["step"]
            spent = np.array(before["remaining"]) - np.array(after["remaining"])
            assert np.all((spent == 0) | (spent == 1))
            assert not np.any(spent[cooling])
            assert np.all(np.array(after["remaining"]) >= 0)
            assert spent.sum() == len(set(after["targets"])) == len(after["targets"])
            np.testing.assert_array_equal(
                np.array(before["positions"])[cooling], np.array(after["positions"])[cooling]
            )
