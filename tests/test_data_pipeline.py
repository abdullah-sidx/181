"""Unit tests for B-2 ingest registry, grid alignment, cleaning rules, world contract, and features."""

from __future__ import annotations

import json
import pathlib
import sys

import numpy as np
import pandas as pd
import pytest
import yaml

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from fireline.data.align import (
    align_raster,
    compute_slope_aspect,
    crop_raster,
    resample_raster,
    validate_world_arrays,
)
from fireline.data.clean import (
    convert_temperature_to_c,
    convert_wind_to_ms,
    infer_temperature_unit,
    infer_wind_unit,
)
from fireline.data.devworld import generate_dev_world
from fireline.data.ingest import UnsupportedFormatError, load_any
from fireline.features.build import build_world_features, wind_from_deg_to_uv


def test_loader_registry_formats(tmp_path: pathlib.Path) -> None:
    df = pd.DataFrame({"a": [1, 2], "b": ["x", "y"]})
    # CSV / TSV / JSON / JSONL / Parquet
    p_csv = tmp_path / "t.csv"
    df.to_csv(p_csv, index=False)
    assert len(load_any(p_csv).data) == 2

    p_tsv = tmp_path / "t.tsv"
    df.to_csv(p_tsv, index=False, sep="\t")
    assert len(load_any(p_tsv).data) == 2

    p_json = tmp_path / "t.json"
    p_json.write_text(json.dumps([{"a": 1}, {"a": 2}]), encoding="utf-8")
    assert len(load_any(p_json).data) == 2

    p_jsonl = tmp_path / "t.jsonl"
    p_jsonl.write_text('{"a": 1}\n{"a": 2}\n', encoding="utf-8")
    assert len(load_any(p_jsonl).data) == 2

    p_pq = tmp_path / "t.parquet"
    df.to_parquet(p_pq, index=False)
    assert len(load_any(p_pq).data) == 2

    # NPY / NPZ
    arr = np.arange(16, dtype=np.float64).reshape(4, 4)
    p_npy = tmp_path / "r.npy"
    np.save(p_npy, arr)
    assert np.array_equal(load_any(p_npy).data, arr)

    p_npz = tmp_path / "r.npz"
    np.savez(p_npz, elev=arr)
    assert "elev" in load_any(p_npz).data

    # ASCII grid (.asc) with nodata
    p_asc = tmp_path / "g.asc"
    p_asc.write_text(
        "ncols 2\nnrows 2\nxllcorner 0\nyllcorner 0\ncellsize 100\nNODATA_value -9999\n10 20\n-9999 40\n",
        encoding="utf-8",
    )
    asc_arr = load_any(p_asc).data
    assert asc_arr.shape == (2, 2)
    assert np.isnan(asc_arr[1, 0])
    assert asc_arr[1, 1] == 40.0


def test_loader_rejects_unknown_format_naming_file(tmp_path: pathlib.Path) -> None:
    bad = tmp_path / "mystery.xyz"
    bad.write_text("hello", encoding="utf-8")
    with pytest.raises(UnsupportedFormatError, match="mystery.xyz"):
        load_any(bad)


def test_resample_continuous_mean_and_categorical_mode() -> None:
    cont = np.arange(16, dtype=np.float64).reshape(4, 4)
    down_cont = resample_raster(cont, target_shape=(2, 2), kind="continuous")
    assert down_cont.shape == (2, 2)
    assert np.isclose(down_cont[0, 0], np.mean([0, 1, 4, 5]))
    assert np.isclose(down_cont[1, 1], np.mean([10, 11, 14, 15]))

    cat = np.array(
        [
            [1, 1, 2, 2],
            [1, 3, 2, 2],
            [0, 0, 4, 4],
            [0, 4, 4, 4],
        ],
        dtype=np.int32,
    )
    down_cat = resample_raster(cat, target_shape=(2, 2), kind="categorical")
    assert down_cat.tolist() == [[1, 2], [0, 4]]


def test_resample_non_integer_and_crop_and_flip() -> None:
    arr = np.linspace(0.0, 100.0, 100 * 100).reshape(100, 100)
    cropped = crop_raster(arr, (10, 20, 74, 84))
    assert cropped.shape == (64, 64)
    aligned, meta = align_raster(arr, target_shape=(64, 64), kind="continuous", flip_north_south=True)
    assert aligned.shape == (64, 64)
    assert "flip_north_south" in meta["ops"]
    with pytest.raises(ValueError):
        crop_raster(arr, (0, 0, 120, 64))


def test_slope_aspect_north_up_plane() -> None:
    # Elevation decreases going south (row increases) -> downslope faces south (pi rad)
    yy, _ = np.mgrid[0:16, 0:16].astype(np.float64)
    elev = 1000.0 - 10.0 * yy  # drops 10 m per 100 m cell going south
    slope, aspect = compute_slope_aspect(elev, cell_size_m=100.0)
    assert np.allclose(slope, np.arctan(0.1), atol=1e-6)
    assert np.allclose(aspect, np.pi, atol=1e-6)


def test_unit_inference_and_conversions() -> None:
    assert infer_temperature_unit(pd.Series([20, 25, 31]))[0] == "C"
    assert infer_temperature_unit(pd.Series([75, 86, 95]))[0] == "F"
    assert infer_temperature_unit(pd.Series([295, 300, 308]))[0] == "K"
    assert infer_wind_unit(pd.Series([2, 5, 11]))[0] == "m/s"
    assert infer_wind_unit(pd.Series([15, 28, 48]))[0] == "km/h"
    assert np.isclose(convert_temperature_to_c(68.0, "F"), 20.0)
    assert np.isclose(convert_temperature_to_c(293.15, "K"), 20.0)
    assert np.isclose(convert_wind_to_ms(36.0, "km/h"), 10.0)
    assert np.isclose(convert_wind_to_ms(10.0, "mph"), 4.4704)


def test_wind_from_convention_uv() -> None:
    # Wind FROM north (0 deg) blows SOUTH -> u=0, v=-speed
    u, v = wind_from_deg_to_uv(np.array([10.0]), np.array([0.0]))
    assert np.isclose(u[0], 0.0, atol=1e-6)
    assert np.isclose(v[0], -10.0, atol=1e-6)
    # Wind FROM west (270 deg) blows EAST -> u=+speed, v=0
    u2, v2 = wind_from_deg_to_uv(np.array([10.0]), np.array([270.0]))
    assert np.isclose(u2[0], 10.0, atol=1e-6)
    assert np.isclose(v2[0], 0.0, atol=1e-6)


def test_devworld_contract_and_determinism() -> None:
    cfg = yaml.safe_load((REPO_ROOT / "configs" / "data_mapping.yaml").read_text(encoding="utf-8"))
    a1, w1, _ = generate_dev_world(cfg)
    a2, w2, _ = generate_dev_world(cfg)
    assert validate_world_arrays(a1) == []
    assert np.array_equal(a1["elevation"], a2["elevation"])
    assert w1.equals(w2)


def test_features_optional_distance_layers() -> None:
    cfg = yaml.safe_load((REPO_ROOT / "configs" / "data_mapping.yaml").read_text(encoding="utf-8"))
    arrays, _, _ = generate_dev_world(cfg)
    feats = build_world_features(arrays, cell_size_m=100.0)
    assert "dist_to_road_m" in feats and "dist_to_water_m" in feats
    trimmed = {k: v for k, v in arrays.items() if k not in {"road_mask", "water_mask"}}
    feats_no_masks = build_world_features(trimmed, cell_size_m=100.0)
    assert "dist_to_road_m" not in feats_no_masks
    assert "dist_to_water_m" not in feats_no_masks
