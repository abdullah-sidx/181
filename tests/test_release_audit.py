import json
import numpy as np
import pandas as pd
from fireline.blackout.data import ROOT, RESULTS, TARGETS
from fireline.blackout.sanity import angle, bearing


def test_blind_distribution_and_fold_trace():
    audit = json.loads((RESULTS / "release_audit.json").read_text())
    kernel = json.loads((RESULTS / "kernel.json").read_text())
    b = json.loads((RESULTS / "blackout.json").read_text())
    for r in audit["folds"]:
        assert set(r["fit"]) == set(kernel["cuts"]) - {r["cut"]}
    e = audit["relative_brier"]
    assert e["ci95"][0] < e["relative"] < e["ci95"][1]
    np.testing.assert_allclose(
        e["relative"], 1 - b["macro_brier"]["belief"][1] / b["macro_brier"]["open"][1]
    )
    groups = pd.read_csv(ROOT / "outputs/blind_predictions_all.csv").groupby(
        ["scenario_id", "cutoff_step"]
    )
    assert len(audit["blind"]) == len(groups)
    for r in audit["blind"]:
        df = groups.get_group((r["scenario"], r["cut"]))
        np.testing.assert_allclose(r["expected"], df[TARGETS].sum())
        for target, d in r["distribution"].items():
            np.testing.assert_array_equal(d["hist"], np.histogram(df[target], np.linspace(0, 1, 11))[0])
        assert r["wind_from"] == b["packets"][f"{r['scenario']}_{r['cut']}"]["wind"][1]
        assert r["physical_error"] == angle(r["downwind"], r["wind_effect"])
    assert bearing([-1, 0]) == 0 and bearing([0, 1]) == 90 and angle(350, 10) == 20
