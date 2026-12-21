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
