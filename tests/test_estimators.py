import json
import numpy as np
from fireline.blackout.data import RESULTS, TARGETS


def test_matched_replays():
    study = json.loads((RESULTS / "estimators.json").read_text())
    baseline = json.loads((RESULTS / "blackout.json").read_text())
    assert study["targets"] == list(TARGETS)
    cal = [r for r in study["records"] if r["kind"] == "cal"]
    sims = [r for r in study["records"] if r["kind"] == "twin"]
    assert len(set(r["world_seed"] for r in sims)) == len(sims) == 24
    assert len(cal) == len(json.loads((RESULTS / "kernel.json").read_text())["cuts"])
    np.testing.assert_allclose(
        np.mean([r["brier"]["particle"] for r in cal], 0), baseline["macro_brier"]["belief"]
    )
    for kind, rows in (("cal", cal), ("twin", sims)):
        for arm in ("particle", "smoother", "grid"):
            a = np.array([r["brier"][arm] for r in rows])
            assert a.shape == (len(rows), 4) and ((a >= 0) & (a <= 1)).all()
            np.testing.assert_allclose(study["summary"][kind][arm], a.mean())
    assert (
        study["selected"]
        == min(study["summary"]["cal"], key=lambda a: sum(x[a] for x in study["summary"].values()))
        == "particle"
    )


def test_stress_is_paired():
    arms = json.loads((RESULTS / "stress.json").read_text())
    twins = json.loads((RESULTS / "estimators.json").read_text())
    reference = {
        r["world_seed"]: r["brier"]["particle"] for r in twins["records"] if r["kind"] == "twin"
    }
    assert {r["world_seed"]: r["brier"]["matched"] for r in arms["records"]} == reference
    for arm, result in arms["summary"].items():
        mean = np.mean([r["brier"][arm] for r in arms["records"]], axis=0)
        np.testing.assert_allclose(mean, result["mean"])
        np.testing.assert_allclose(
            mean.mean() - np.mean(list(reference.values())), result["delta"], atol=1e-12
        )
    np.testing.assert_allclose(
        arms["summary"]["rotated_forecast"]["mean"][:2], arms["summary"]["matched"]["mean"][:2]
    )


def test_joint_calibration():
    from fireline.blackout.reliability import transform
    from fireline.blackout.forecast import validate

    x = np.array([[0.2, 0.3, 0.1, 0.7], [0.0, 0.0, 0.0, 0.0]])
    np.testing.assert_allclose(transform(x, 1), x)
    validate(transform(x, 1.5), np.array([True, False]))
    study = json.loads((RESULTS / "reliability.json").read_text())
    export = json.loads((RESULTS / "blackout.json").read_text())
    assert export["blind_temperature"] in study["temperatures"]
    cuts = set(f["cut"] for f in study["folds"])
    for f in study["folds"]:
        assert set(f["train"]) == cuts - {f["cut"]}
        assert f["temperature"] == study["temperatures"][np.argmin(f["loss"])]
    for arm, row in study["scores"].items():
        by_target = np.mean([f[arm] for f in study["folds"]], 0)
        for i, t in enumerate(TARGETS):
            n, p, q = np.array(row[t]["bins"]).T
            assert n.sum() == 4096 * len(cuts)
            np.testing.assert_allclose(np.average(abs(p - q), weights=n), row[t]["ece"])
            np.testing.assert_allclose(by_target[i], row[t]["brier"])


def test_control_rejects_heldout_rows():
    import pandas as pd
    import pytest
    from fireline.blackout.transition_control import CFG, compare

    x = np.arange(40).reshape(8, 5) / 50
    df = pd.DataFrame(x, columns=CFG["features"])
    df["scenario_id"] = ["a"] * 4 + ["b"] * 4
    df["ignited_next_step"] = [0, 1] * 4
    df["moisture_missing"] = 0
    folds = [["a"], ["b"]]
    cache = [{i: x[i] for i in idx} for idx in (range(4, 8), range(4))]
    result = compare(df, folds, cache)
    assert result["metrics"]["raw"] == result["metrics"]["adapted"]
    cache[0][0] = x[0]
    with pytest.raises(ValueError, match="training folds"):
        compare(df, folds, cache)
    report = json.loads((RESULTS / "transition_control.json").read_text())
    assert not report["adapted_available"] and "adapted" not in report["metrics"]
    kernel = json.loads((RESULTS / "kernel.json").read_text())
    assert sum(f["rows"] for f in report["folds"]) == kernel["model"]["rows"]
    np.testing.assert_allclose(report["metrics"]["raw"]["brier"], kernel["model"]["metrics"]["brier"])


def test_residuals_match_nested_scores():
    cases = json.loads((RESULTS / "failure_cases.json").read_text())
    folds = json.loads((RESULTS / "reliability.json").read_text())["folds"]
    assert [r["cut"] for r in cases["records"]] == [f["cut"] for f in folds]
    for row, fold in zip(cases["records"], folds):
        np.testing.assert_allclose(row["brier"], fold["calibrated"])
        np.testing.assert_allclose(row["macro"], np.mean(row["brier"]))
        assert max(row["brier"]) <= row["peak"]["brier"] <= 1


def test_demo_frame_count():
    from PIL import Image

    with Image.open(RESULTS.parent / "figures/forecast_loop.gif") as gif:
        assert gif.n_frames == len(json.loads((RESULTS / "kernel.json").read_text())["cuts"])
        assert gif.info["loop"] == 0
