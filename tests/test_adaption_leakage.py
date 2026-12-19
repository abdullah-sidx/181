"""Leakage tests for B-4 Adaption Use A (synthetic/adapted rows never enter validation)."""

from __future__ import annotations

import json
import pathlib
import sys

import pandas as pd
import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from fireline.adaption.use_a_ignition import (
    compare_raw_vs_adapted,
    extract_features_from_adapted_jsonl,
    render_train_jsonl,
)

FROZEN_PARQUET = REPO_ROOT / "data" / "processed" / "ignition_table.parquet"


def test_rendered_use_a_jsonl_excludes_all_val_blocks(tmp_path: pathlib.Path) -> None:
    out = tmp_path / "train_only.jsonl"
    info = render_train_jsonl(FROZEN_PARQUET, out)

    df = pd.read_parquet(FROZEN_PARQUET)
    val_blocks = set(df.loc[df["split"] == "val", "block_id"].unique())
    expected_train_rows = int((df["split"] == "train").sum())
    assert info["train_rows_exported"] == expected_train_rows

    lines = [json.loads(ln) for ln in out.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == expected_train_rows
    for rec in lines:
        assert rec["block_id"] not in val_blocks
        for vb in val_blocks:
            assert vb not in rec["prompt"]


def test_parser_recovers_all_rendered_train_rows(tmp_path: pathlib.Path) -> None:
    out = tmp_path / "train_only.jsonl"
    render_train_jsonl(FROZEN_PARQUET, out)

    df = pd.read_parquet(FROZEN_PARQUET)
    raw_train = df.loc[df["split"] == "train"].reset_index(drop=True)
    val_blocks = set(df.loc[df["split"] == "val", "block_id"].unique())

    parsed_df, stats = extract_features_from_adapted_jsonl(
        out,
        forbidden_val_blocks=val_blocks,
        fallback_raw_train=raw_train,
    )
    assert stats["dropped_unparseable"] == 0
    assert stats["val_block_violations"] == 0
    assert len(parsed_df) == len(raw_train)


def test_parser_aborts_if_val_block_appears_in_adapted_output(tmp_path: pathlib.Path) -> None:
    df = pd.read_parquet(FROZEN_PARQUET)
    raw_train = df.loc[df["split"] == "train"].reset_index(drop=True)
    val_block = sorted(df.loc[df["split"] == "val", "block_id"].unique())[0]

    bad_jsonl = tmp_path / "leaked.jsonl"
    bad_jsonl.write_text(
        json.dumps(
            {
                "prompt": f"Record block_id={val_block} temp_c=32.0 rel_humidity_pct=40.0 wind_speed_ms=5.0 rain_mm=0.0",
                "completion": "Classification: fire",
                "label": 1,
            }
        )
        + "\n",
        encoding="utf-8",
    )
    with pytest.raises(RuntimeError, match="Leakage violation"):
        extract_features_from_adapted_jsonl(
            bad_jsonl,
            forbidden_val_blocks={val_block},
            fallback_raw_train=raw_train,
        )


def test_compare_raw_vs_adapted_rejects_val_block_in_train() -> None:
    df = pd.read_parquet(FROZEN_PARQUET)
    val_row = df.loc[df["split"] == "val"].iloc[[0]].copy()
    with pytest.raises(AssertionError, match="Leakage"):
        compare_raw_vs_adapted(FROZEN_PARQUET, val_row)

def test_hidden_val_block_even_if_original_is_train(tmp_path):
    data = pd.read_parquet(FROZEN_PARQUET)
    train = data[data.split == "train"]
    forbidden = set(data[data.split == "val"].block_id)
    path = tmp_path / "output.jsonl"
    path.write_text(json.dumps({"block_id": train.iloc[0].block_id,
                                "original_prompt": "block_id=" + train.iloc[0].block_id,
                                "enhanced_prompt": "block_id=" + sorted(forbidden)[0]}))
    with pytest.raises(RuntimeError, match="Leakage"):
        extract_features_from_adapted_jsonl(path, forbidden_val_blocks=forbidden, fallback_raw_train=train)


def test_adaption_topics_rebuild_offline():
    from fireline.adaption.topics import benchmark, index_rows, route
    assert len(index_rows(True)) == 2 * len(index_rows(False))
    assert route([""]) == ["unknown"]
    assert all(row["query"] not in {text for _, text in index_rows()} for row in benchmark()["cases"])

def test_actual_sdk_columns_use_enhancement_but_keep_source_label(tmp_path):
    df = pd.read_parquet(FROZEN_PARQUET)
    train = df[df.split == "train"]
    path = tmp_path / "example.jsonl"
    render_train_jsonl(FROZEN_PARQUET, path)
    source = json.loads(path.read_text().splitlines()[0])
    path.write_text(json.dumps({"prompt": source["prompt"], "enhanced_prompt": source["prompt"],
                                "enhanced_completion": "untrusted", "label": 1 - source["label"]}))
    parsed, stats = extract_features_from_adapted_jsonl(
        path, forbidden_val_blocks=set(df[df.split == "val"].block_id), fallback_raw_train=train)
    assert stats["parsed_from_enhanced_prompt"] == 1
    assert parsed.iloc[0].label == source["label"]
