import json

import numpy as np

from fireline.blackout.conventions import ARMS, RESULTS, convention, eligible


def test_wind_axes_and_offsets():
    wx = np.array([[5, 0], [7, 90]])
    expected = {
        "skeleton": (-1, [0, 90]),
        "standard": (1, [0, 90]),
        "flip_x": (1, [0, 270]),
        "swap_from_to": (1, [180, 270]),
        "math_from": (1, [90, 0]),
        "minus10": (-1, [350, 80]),
        "plus10": (-1, [10, 100]),
    }
    assert expected.keys() == ARMS.keys()
    for arm, (sign, angles) in expected.items():
        w, params = convention(arm, wx, {})
        assert params["north"] == sign
        np.testing.assert_array_equal(w[:, 1], angles)
        np.testing.assert_array_equal(w[:, 0], [5, 7])
    np.testing.assert_array_equal(wx[:, 1], [0, 90])


def test_both_intervals_must_exclude_zero():
    pairs = {k: {"standard": {"delta": -0.02, "ci95": [-0.03, -0.01]}} for k in ("cal", "twin")}
    assert eligible(pairs, "standard")
    for group in pairs.values():
        group["standard"]["ci95"][1] = 0
        assert not eligible(pairs, "standard")
        group["standard"]["ci95"][1] = -0.01


def test_cached_wind_decision():
    report = json.loads((RESULTS / "wind_conventions.json").read_text())
    study = json.loads((RESULTS / "estimators.json").read_text())
    def keys(records):
        return [(r["kind"], r["scenario"], r["cut"], r["seed"]) for r in records]
    assert keys(report["records"]) == keys(study["records"])
    for kind, scores in report["summary"].items():
        for arm in ARMS:
            mean = np.mean([r["brier"][arm] for r in report["records"] if r["kind"] == kind])
            np.testing.assert_allclose(scores[arm]["mean"], mean)
            np.testing.assert_allclose(scores[arm]["delta"], mean - scores["skeleton"]["mean"], atol=1e-12)
    assert report["eligible"] == [a for a in ARMS if eligible(report["summary"], a)] == []
