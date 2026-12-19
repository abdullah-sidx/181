"""Leakage, split-freeze, and determinism tests for B-3 ignition modeling."""

from __future__ import annotations

import json
import pathlib
import sys

import numpy as np
import pandas as pd

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from fireline.ml.ignition import (
    FULL_FEATURES,
    WEATHER_FEATURES,
    build_and_freeze_ignition_table,
    evaluate_model_with_block_cv,
)


def test_frozen_split_has_zero_block_overlap() -> None:
    frozen = REPO_ROOT / "data" / "processed" / "ignition_table.parquet"
    assert frozen.exists(), "ignition_table.parquet must be frozen on disk"
    df = pd.read_parquet(frozen)
    assert {"block_id", "split", "label"}.issubset(df.columns)
    assert set(df["split"].unique()) == {"train", "val"}
    assert set(df["label"].unique()).issubset({0, 1})

    train_blocks = set(df.loc[df["split"] == "train", "block_id"])
    val_blocks = set(df.loc[df["split"] == "val", "block_id"])
    assert train_blocks.isdisjoint(val_blocks), f"Block overlap: {train_blocks & val_blocks}"
    assert df[FULL_FEATURES].isna().sum().sum() == 0


def test_freeze_guard_is_idempotent(tmp_path: pathlib.Path) -> None:
    cleaned = REPO_ROOT / "data" / "processed" / "algerian_cleaned.parquet"
    frozen_tmp = tmp_path / "ignition_table.parquet"
    df1 = build_and_freeze_ignition_table(cleaned, frozen_tmp, val_blocks=("bejaia_m07", "sba_m09"))
    # Even if called with different val_blocks and force=False, original frozen split MUST persist
    df2 = build_and_freeze_ignition_table(cleaned, frozen_tmp, val_blocks=("bejaia_m06", "sba_m06"), force=False)
    assert df1.equals(df2)
    assert set(df2.loc[df2["split"] == "val", "block_id"]) == {"bejaia_m07", "sba_m09"}


def test_training_is_deterministic_and_ignores_val_labels() -> None:
    df = pd.read_parquet(REPO_ROOT / "data" / "processed" / "ignition_table.parquet")
    _, y1, p1 = evaluate_model_with_block_cv(df, WEATHER_FEATURES, "gradient_boosting", seed=42)
    _, y2, p2 = evaluate_model_with_block_cv(df, WEATHER_FEATURES, "gradient_boosting", seed=42)
    assert np.array_equal(y1, y2)
    assert np.allclose(p1, p2, atol=1e-12)

    # Flip ALL validation labels — predicted probabilities MUST be bit-for-bit identical!
    df_flipped = df.copy()
    val_mask = df_flipped["split"] == "val"
    df_flipped.loc[val_mask, "label"] = 1 - df_flipped.loc[val_mask, "label"]
    _, _, p_flipped = evaluate_model_with_block_cv(df_flipped, WEATHER_FEATURES, "gradient_boosting", seed=42)
    assert np.allclose(p1, p_flipped, atol=1e-12), "Validation labels leaked into training!"


def test_ml_metrics_json_schema_and_provenance() -> None:
    p = REPO_ROOT / "results" / "ml_metrics.json"
    assert p.exists()
    data = json.loads(p.read_text(encoding="utf-8"))
    for key in ("schema_version", "data_provenance", "generated_at", "git_commit", "seed_info", "config_hash"):
        assert key in data
    assert data["data_provenance"] == "dev"
    for fs in ("weather_only", "weather_plus_fwi"):
        for model in ("logistic_regression", "gradient_boosting"):
            ho = data["experiments"][fs][model]["frozen_val_holdout"]
            assert 0.0 <= ho["roc_auc"] <= 1.0
            assert 0.0 <= ho["pr_auc"] <= 1.0
            assert 0.0 <= ho["brier"] <= 1.0
    assert (REPO_ROOT / "figures" / "ml_calibration.png").exists()
