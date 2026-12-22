import json
import numpy as np
from fireline.blackout.data import RESULTS
from fireline.blackout.invent_stress import classify, ARMS


def test_cooldown_alone_is_not_outage():
    assert classify("Unit cooling down") == 0
    assert classify("Wind reversed. Sensor offline. Two conflicting reports.") == 7


def test_invent_profile_pairs():
    data = json.loads((RESULTS / "invent_stress.json").read_text())
    base = json.loads((RESULTS / "stress.json").read_text())
    profile = data["profile"]
    assert sum(profile["counts"]) == profile["unique"] <= profile["rows"]
    ref = {r["world_seed"]: r["brier"] for r in base["records"]}
    assert len(data["records"]) == len(ref)
    assert {r["seed"] for r in data["records"]} == set(ref)
    for row in data["records"]:
        for j, arm in ARMS.items():
            np.testing.assert_allclose(row["brier"][j], ref[row["seed"]][arm])
    means = np.mean([r["brier"] for r in data["records"]], 0)
    np.testing.assert_allclose(means, data["means"])
    weighted = np.average(means, axis=0, weights=profile["counts"])
    np.testing.assert_allclose(weighted, data["weighted"])
    np.testing.assert_allclose(np.mean(weighted - means[0]), data["delta"])
