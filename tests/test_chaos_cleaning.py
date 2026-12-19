"""Chaos cleaning recovery test (`tests/test_chaos_cleaning.py`).

Per `docs/team/ADDENDUM_DATA_PHASES.md` rule 6:
- Generates a seeded messy CSV (semicolon-delimited, cp1252, drifted headers, mixed units,
  mixed dates, swapped lat/lon, missing tokens, impossible outliers, exact & near duplicates).
- Runs `load_any` + `clean_tabular_dataset`.
- Asserts recovery within `configs/data_mapping.yaml` tolerances and non-zero repair counts.
"""

from __future__ import annotations

import pathlib
import sys

import numpy as np
import pandas as pd
import yaml

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT))

from fireline.data.clean import clean_tabular_dataset
from fireline.data.ingest import load_any
from scripts.make_messy_data import write_messy_bundle


def test_chaos_cleaning_recovers_reference(tmp_path: pathlib.Path) -> None:
    cfg = yaml.safe_load((REPO_ROOT / "configs" / "data_mapping.yaml").read_text(encoding="utf-8"))
    ign_cfg = cfg["ignition_source"]
    tol = cfg["chaos_tolerances"]

    clean_p, messy_p, _ = write_messy_bundle(tmp_path, seed=1337)
    clean_ref = pd.read_csv(clean_p)
    messy_art = load_any(messy_p)

    # Verify loader sniffed delimiter & encoding fallback
    assert messy_art.meta["delimiter"] == ";"
    assert messy_art.meta["encoding"] in {"cp1252", "latin-1"}

    cleaned, report = clean_tabular_dataset(
        messy_art.data,
        mapping=ign_cfg,
        unit_overrides=None,
        near_dup_tolerance=1e-3,
    )

    repairs = report["repairs"]
    assert repairs["inline_unit_conversions"] >= 16
    assert repairs["mixed_dates_normalized"] >= 10
    assert repairs["swapped_lat_lon_fixed"] >= 8
    assert repairs["exact_duplicates_removed"] >= 5
    assert repairs["near_duplicates_removed"] >= 3
    assert repairs["outliers_replaced_with_median"] >= 6
    assert repairs["nodata_tokens_replaced"] >= 6
    assert repairs["missing_values_imputed_median"] >= 6
    assert all(v == 0 for v in report["missing_after"].values())

    # Row count recovery
    recovery_rate = len(cleaned) / len(clean_ref)
    assert recovery_rate >= float(tol["min_row_recovery_rate"])

    # Join back on normalized ISO date & verify non-corrupted rows match tightly
    merged = clean_ref.merge(cleaned, on=["region", "date"], suffixes=("_ref", "_got"))
    assert len(merged) >= int(len(clean_ref) * 0.95)
    assert (merged["temp_c_ref"] - merged["temp_c_got"]).abs().median() <= float(tol["temp_c"])
    assert (merged["wind_speed_ms_ref"] - merged["wind_speed_ms_got"]).abs().median() <= float(tol["wind_speed_ms"])
    # Swapped lat/lon recovered across all rows
    assert np.allclose(merged["lat_ref"], merged["lat_got"], atol=float(tol["lat_lon_deg"]))
    assert np.allclose(merged["lon_ref"], merged["lon_got"], atol=float(tol["lat_lon_deg"]))
    # Zero out-of-bounds values remain
    lo_rh, hi_rh = ign_cfg["bounds"]["rel_humidity_pct"]
    assert merged["rel_humidity_pct_got"].between(lo_rh, hi_rh).all()
    lo_rain, hi_rain = ign_cfg["bounds"]["rain_mm"]
    assert merged["rain_mm_got"].between(lo_rain, hi_rain).all()
