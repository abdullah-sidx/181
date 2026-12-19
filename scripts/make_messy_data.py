"""Seeded chaos-fault generator for messy-data cleaning tests (`scripts/make_messy_data.py`).

Injects realistic data corruption into a clean tabular wildfire dataset:
- Header drift (whitespace, uppercase, alternate aliases)
- Missing values (`NA`, `null`, `-999`, empty string)
- Exact duplicates and near duplicates
- Mixed inline units (F / C / K for temperature; km/h / mph / m/s for wind)
- Mixed date formats (ISO, DMY, MDY)
- Swapped lat/lon coordinates
- Impossible physical outliers
- Non-comma delimiter (`;`) and `cp1252`/latin-1 encoding
"""

from __future__ import annotations

import json
import pathlib
from typing import Any

import numpy as np
import pandas as pd


def make_clean_reference(seed: int = 42, n_rows: int = 120) -> pd.DataFrame:
    """Create a deterministic clean reference table covering weather, coords, dates, and labels."""
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2025-06-01", periods=n_rows, freq="D").strftime("%Y-%m-%d")
    temp_c = np.round(rng.uniform(18.0, 42.0, size=n_rows), 1)
    rh = np.round(rng.uniform(18.0, 88.0, size=n_rows), 1)
    wind_ms = np.round(rng.uniform(1.5, 14.0, size=n_rows), 2)
    rain_mm = np.round(np.where(rng.random(n_rows) < 0.7, 0.0, rng.uniform(0.2, 18.0, size=n_rows)), 1)
    # Valid Algeria-envelope coords matching configs/data_mapping.yaml bounds
    lat = np.round(rng.uniform(35.0, 36.8, size=n_rows), 4)
    lon = np.round(rng.uniform(1.2, 5.8, size=n_rows), 4)
    label = np.where((temp_c > 31.0) & (rh < 45.0), "fire", "not fire")
    return pd.DataFrame(
        {
            "region": ["dev_a" if i < n_rows // 2 else "dev_b" for i in range(n_rows)],
            "date": list(dates),
            "temp_c": temp_c,
            "rel_humidity_pct": rh,
            "wind_speed_ms": wind_ms,
            "rain_mm": rain_mm,
            "lat": lat,
            "lon": lon,
            "label_raw": label,
        }
    )


def inject_messy_faults(
    clean_df: pd.DataFrame,
    *,
    seed: int = 1337,
) -> tuple[pd.DataFrame, dict[str, int]]:
    """Return `(messy_df, injected_fault_counts)` with drifted headers and stringified faults."""
    rng = np.random.default_rng(seed)
    df = clean_df.copy().astype(str)
    counts = {
        "missing_injected": 0,
        "exact_duplicates_injected": 0,
        "near_duplicates_injected": 0,
        "temp_unit_f_or_k_injected": 0,
        "wind_unit_kmh_or_mph_injected": 0,
        "mixed_dates_injected": 0,
        "swapped_lat_lon_injected": 0,
        "outliers_injected": 0,
    }

    n = len(df)
    idx_pool = rng.permutation(n)

    # 1. Mixed temperature inline units (F, K, and cp1252 degree symbol '°C')
    for i in idx_pool[:16]:
        tc = float(clean_df.at[i, "temp_c"])
        if i % 3 == 0:
            df.at[i, "temp_c"] = f"{tc * 9.0 / 5.0 + 32.0:.1f} F"
        elif i % 3 == 1:
            df.at[i, "temp_c"] = f"{tc + 273.15:.1f} K"
        else:
            df.at[i, "temp_c"] = f"{tc:.1f} °C"
        counts["temp_unit_f_or_k_injected"] += 1

    # 2. Mixed wind inline units (km/h and mph)
    for i in idx_pool[16:32]:
        ws = float(clean_df.at[i, "wind_speed_ms"])
        if i % 2 == 0:
            df.at[i, "wind_speed_ms"] = f"{ws * 3.6:.2f} km/h"
        else:
            df.at[i, "wind_speed_ms"] = f"{ws / 0.44704:.2f} mph"
        counts["wind_unit_kmh_or_mph_injected"] += 1

    # 3. Mixed date formats (DMY slash, MDY slash, verbose month)
    for k, i in enumerate(idx_pool[32:50]):
        dt = pd.to_datetime(clean_df.at[i, "date"])
        if k % 3 == 0:
            df.at[i, "date"] = dt.strftime("%d/%m/%Y")
        elif k % 3 == 1:
            df.at[i, "date"] = dt.strftime("%m-%d-%Y")
        else:
            df.at[i, "date"] = dt.strftime("%b %d, %Y")
        counts["mixed_dates_injected"] += 1

    # 4. Swapped lat/lon
    for i in idx_pool[50:60]:
        df.at[i, "lat"], df.at[i, "lon"] = df.at[i, "lon"], df.at[i, "lat"]
        counts["swapped_lat_lon_injected"] += 1

    # 5. Impossible outliers (not touching inline-unit rows)
    for i in idx_pool[60:64]:
        df.at[i, "rel_humidity_pct"] = "185"
        counts["outliers_injected"] += 1
    for i in idx_pool[64:68]:
        df.at[i, "rain_mm"] = "-45"
        counts["outliers_injected"] += 1

    # 6. Missing / nodata sentinel tokens
    tokens = ["NA", "null", "-999", ""]
    for k, i in enumerate(idx_pool[68:76]):
        df.at[i, "rain_mm"] = tokens[k % len(tokens)]
        counts["missing_injected"] += 1

    # 7. Exact duplicates
    dup_rows = df.iloc[idx_pool[76:82]].copy()
    counts["exact_duplicates_injected"] = len(dup_rows)

    # 8. Near duplicates (tiny jitter <= 1e-4)
    near_rows = clean_df.iloc[idx_pool[82:86]].copy()
    near_rows["temp_c"] = near_rows["temp_c"] + 0.0004
    near_rows = near_rows.astype(str)
    counts["near_duplicates_injected"] = len(near_rows)

    messy = pd.concat([df, dup_rows, near_rows], ignore_index=True)

    # 9. Header drift (uppercase, spaces, aliases)
    messy = messy.rename(
        columns={
            "temp_c": " Temperature ",
            "rel_humidity_pct": "RH_PCT",
            "wind_speed_ms": "Wind ",
            "rain_mm": "Precip_mm",
            "date": "Obs_Date",
            "lat": "Latitude",
            "lon": "Longitude",
            "label_raw": "Classes  ",
        }
    )
    return messy, counts


def write_messy_bundle(
    out_dir: pathlib.Path,
    *,
    seed: int = 1337,
) -> tuple[pathlib.Path, pathlib.Path, pathlib.Path]:
    """Write clean CSV, messy semicolon-delimited cp1252 CSV, and fault manifest."""
    out_dir.mkdir(parents=True, exist_ok=True)
    clean_df = make_clean_reference(seed=42, n_rows=120)
    messy_df, fault_counts = inject_messy_faults(clean_df, seed=seed)

    clean_path = out_dir / "chaos_clean_ref.csv"
    messy_path = out_dir / "chaos_messy.csv"
    manifest_path = out_dir / "chaos_manifest.json"

    clean_df.to_csv(clean_path, index=False)
    # Write semicolon-delimited cp1252 encoding to test delimiter sniffing & encoding fallback
    messy_df.to_csv(messy_path, index=False, sep=";", encoding="cp1252")
    manifest: dict[str, Any] = {
        "seed": seed,
        "clean_rows": int(len(clean_df)),
        "messy_rows": int(len(messy_df)),
        "delimiter": ";",
        "encoding": "cp1252",
        "faults_injected": fault_counts,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return clean_path, messy_path, manifest_path


if __name__ == "__main__":
    repo_root = pathlib.Path(__file__).resolve().parents[1]
    c_p, m_p, man_p = write_messy_bundle(repo_root / "data" / "raw" / "dev")
    print(f"Wrote {c_p}, {m_p}, {man_p}")
