import json
import numpy as np
from fireline.blackout.data import RESULTS


def test_wind_comparison_keeps_the_assimilation():
    read = lambda name: json.loads((RESULTS / (name + ".json")).read_text())
    w = read("wind_test")
    original = read("estimators")["records"]
    assert len(original) == len(w["records"])
    for a, b in zip(original, w["records"]):
        assert all(a[k] == b[k] for k in ["scenario", "cut", "kind", "seed"])
    for suite, arms in w["summary"].items():
        for arm, stats in arms.items():
            v = np.array([r["brier"][arm] for r in w["records"] if r["kind"] == suite])
            np.testing.assert_allclose(v.mean(0), stats["targets"])
            np.testing.assert_allclose(v.mean(), stats["mean"])
            np.testing.assert_allclose(
                stats["mean"] - arms["skeleton"]["mean"], stats["delta"], atol=1e-12
            )
    scores = read("reliability")["scores"]["calibrated"]
    np.testing.assert_allclose(
        w["summary"]["cal"]["skeleton"]["targets"], [scores[t]["brier"] for t in w["targets"]]
    )
