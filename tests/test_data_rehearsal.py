from pathlib import Path

import json
import numpy as np
import pandas as pd
import pytest
import yaml

from fireline.adaption.imitation import evaluate_imitation
from fireline.data.rehearsal import CFG, RAW, read_fixture
from fireline.ml.observations import score


def test_mock_grid_and_conflicting_weather(tmp_path):
    cfg = yaml.safe_load(CFG.read_text(encoding="utf8"))
    world, wx, repairs = read_fixture(RAW, cfg)
    assert world.shape == (64, 64) and world.data_provenance == "dev"
    assert repairs == dict(duplicates=1, weather_imputations=2, missing_elevation=1)
    assert np.all((wx.rel_humidity >= 0) & (wx.rel_humidity <= 1))
    (tmp_path / "layers.npz").write_bytes((RAW / "layers.npz").read_bytes())
    table = pd.read_csv(RAW / "station.csv", sep=";")
    dup = table.duplicated("tick")
    table.loc[dup, "air_f"] += 1
    table.to_csv(tmp_path / "station.csv", index=False)
    with pytest.raises(ValueError, match="Conflicting"):
        read_fixture(tmp_path, cfg)


def test_unknown_and_previously_active_cells_do_not_score():
    before = np.array([[[0, 0, -1, 1, 0]]])
    after = np.array([[[0, 1, 1, 1, -1]]])
    result = score(before, after, after.astype(float))
    assert result["eligible_cells"] == 2
    assert result["new_detections"] == 1 and result["brier"] == 0


def test_copilot_holdout_is_a_different_incident():
    root = Path(__file__).resolve().parents[1] / "docs/adaption"
    def scenarios(part):
        return {json.loads(line)["scenario"] for line in
                (root / f"use_b_copilot_{part}.jsonl").read_text().splitlines()}
    assert scenarios("train") == {"wind_shift"}
    assert scenarios("val") == {"second_spot_fire"}
    with pytest.raises(ValueError):
        evaluate_imitation([{"scenario":"same"}], [{"scenario":"same"}])


def test_extra_training_cannot_reuse_holdout_or_observed_seeds():
    from fireline.adaption.imitation import compare_training_extra
    train = [{"scenario": "wind_shift", "seed": 1}]
    val = [{"scenario": "second_spot_fire", "seed": 2}]
    with pytest.raises(ValueError, match="reused"):
        compare_training_extra(train, val, {2: (train, val)})
    wrong = [dict(val[0], seed=3)]
    with pytest.raises(ValueError, match="training scenarios"):
        compare_training_extra(train, val, {3: (wrong, wrong)})
