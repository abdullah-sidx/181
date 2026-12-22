import json
import numpy as np
import pandas as pd
import pytest
from fireline.blackout.edge_adaption import align, interval, partition, render, FIELDS
from fireline.blackout.data import RESULTS


def test_training_prompt_lineage():
    df = pd.DataFrame(np.arange(30).reshape(6, 5), columns=FIELDS)
    df["scenario_id"] = [1, 2, 3, 1, 2, 3]
    df["ignited_next_step"] = [0, 1] * 3
    df.loc[0, "moisture"] = np.nan
    tr, va = partition(df, [3])
    assert set(tr.scenario_id).isdisjoint(va.scenario_id)
    source = list(render(tr))
    assert "moisture=missing" in source[0]["prompt"]
    # Changing a local label cannot change an input prompt.
    altered = tr.copy()
    altered["ignited_next_step"] = 1 - altered["ignited_next_step"]
    assert [r["prompt"] for r in render(altered)] == [r["prompt"] for r in source]
    rows = [dict(r, enhanced_prompt="Reword " + r["prompt"], completion="discard") for r in source]
    assert list(align(tr, rows[::-1])) == [3, 2, 1, 0]
    assert 1 not in align(tr, rows + [rows[1]])
    with pytest.raises(ValueError, match="Unknown"):
        align(tr, [dict(rows[0], prompt=next(render(va))["prompt"])])
    quarantine = set()
    mixed = [dict(rows[0], enhanced_prompt="E00002"), *rows]
    assert set(align(tr, mixed, quarantine=quarantine)) == {1,2,3}
    assert quarantine == {0}
    with pytest.raises(ValueError, match="Conflicting"):
        align(tr, [dict(rows[0], enhanced_prompt="E00002")])


def test_group_bootstrap_sign_and_identity():
    y = np.array([0, 1] * 8)
    g = np.repeat(np.arange(4), 4)
    p = np.full(len(y), 0.5)
    same = interval(y, g, p, p, n=20)
    np.testing.assert_allclose(same["ci95"], 0)
    strong = interval(y, g, p, y, n=20)
    assert strong["delta"][0] < 0 and strong["delta"][1] > 0


def test_live_holdout_never_uploaded():
    path = RESULTS / "edge_adaption.json"
    report = json.loads(path.read_text())
    model = json.loads((RESULTS / "kernel.json").read_text())["model"]
    assert report["groups"] == sorted(model["validation_groups"][0])
    assert report["holdout_rows"] + report["training_rows"] == model["rows"]
    assert 0 < report["paired_rows"] <= min(report["training_rows"], report["output_rows"])
    e = report["effect"]
    np.testing.assert_allclose(e["delta"], np.subtract(e["adapted"], e["raw"]))
    assert e["draws"] > 0
