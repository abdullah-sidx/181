"""Unit detection, normalisation, and tabular cleaning with full repair logging.

Implements rules 2, 4, and 6 from `docs/team/ADDENDUM_DATA_PHASES.md`:
- Header drift normalization via aliases in `configs/data_mapping.yaml`.
- Value-range unit detection (`temp`: C/F/K, `wind`: m/s / km/h / mph, `rh`: frac / pct),
  always logged and overridable by config.
- Inline mixed unit parsing (e.g. `"95 F"`, `"18 km/h"`, `"10 mph"`, `"4.2 m/s"`).
- Mixed date format normalization to ISO `YYYY-MM-DD`.
- Swapped lat/lon detection & swap repair using configured geographic bounds.
- Exact & near-duplicate removal, impossible outlier repair, documented missing-value imputation.
"""

from __future__ import annotations

import re
from typing import Any, Mapping, Optional

import numpy as np
import pandas as pd

_UNIT_NUM_RE = re.compile(
    r"^\s*([-+]?\d+(?:\.\d+)?)\s*(°?\s*[cfkCFK]|km/h|kmh|kph|mph|m/s|ms|%)?\s*$"
)


def _canon_header(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(name).strip().lower()).strip("_")


def normalize_headers(
    df: pd.DataFrame,
    aliases: Mapping[str, list[str]],
) -> tuple[pd.DataFrame, dict[str, str]]:
    """Map drifted/whitespace/uppercase headers to canonical names using config aliases."""
    lookup: dict[str, str] = {}
    for canonical, candidates in aliases.items():
        lookup[_canon_header(canonical)] = canonical
        for c in candidates:
            lookup[_canon_header(c)] = canonical

    rename_map: dict[str, str] = {}
    for col in df.columns:
        key = _canon_header(col)
        target = lookup.get(key, key)
        if col != target:
            rename_map[col] = target
    out = df.rename(columns=rename_map)
    return out, rename_map


def convert_temperature_to_c(val: float, unit: str) -> float:
    u = unit.strip().lower().replace("°", "")
    if u in {"c", "celsius"}:
        return val
    if u in {"f", "fahrenheit"}:
        return (val - 32.0) * (5.0 / 9.0)
    if u in {"k", "kelvin"}:
        return val - 273.15
    raise ValueError(f"Unknown temperature unit: {unit!r}")


def convert_wind_to_ms(val: float, unit: str) -> float:
    u = unit.strip().lower()
    if u in {"m/s", "ms", "mps"}:
        return val
    if u in {"km/h", "kmh", "kph"}:
        return val / 3.6
    if u in {"mph"}:
        return val * 0.44704
    raise ValueError(f"Unknown wind unit: {unit!r}")


def infer_temperature_unit(series: pd.Series) -> tuple[str, str]:
    """Infer C / F / K from numeric range of temperature column."""
    vals = pd.to_numeric(series, errors="coerce").dropna()
    if vals.empty:
        return "C", "default_empty"
    med = float(vals.median())
    vmax = float(vals.max())
    if med > 200.0 or vmax > 200.0:
        return "K", f"inferred_from_range(median={med:.1f},max={vmax:.1f}>200)"
    if med > 55.0 or vmax > 65.0:
        return "F", f"inferred_from_range(median={med:.1f},max={vmax:.1f}>65)"
    return "C", f"inferred_from_range(median={med:.1f},max={vmax:.1f})"


def infer_wind_unit(series: pd.Series) -> tuple[str, str]:
    """Infer m/s vs km/h from numeric range (heuristic documented in ADDENDUM)."""
    vals = pd.to_numeric(series, errors="coerce").dropna()
    if vals.empty:
        return "m/s", "default_empty"
    p95 = float(np.percentile(vals, 95))
    vmax = float(vals.max())
    if p95 > 25.0 or vmax > 40.0:
        return "km/h", f"inferred_from_range(p95={p95:.1f},max={vmax:.1f})"
    return "m/s", f"inferred_from_range(p95={p95:.1f},max={vmax:.1f})"


def _parse_numeric_with_inline_unit(
    series: pd.Series,
    *,
    kind: str,  # "temp" | "wind" | "humidity" | "plain"
    default_unit: str,
) -> tuple[pd.Series, int]:
    """Parse values possibly carrying inline unit suffixes (`'95 F'`, `'18 km/h'`, `'10 mph'`)."""
    out = np.full(len(series), np.nan, dtype=np.float64)
    inline_conversions = 0
    for i, raw in enumerate(series.tolist()):
        if raw is None or (isinstance(raw, float) and np.isnan(raw)):
            continue
        s = str(raw).strip()
        if not s:
            continue
        m = _UNIT_NUM_RE.match(s)
        if not m:
            try:
                out[i] = float(s)
            except ValueError:
                out[i] = np.nan
            continue
        num = float(m.group(1))
        unit = (m.group(2) or "").strip()
        if kind == "temp":
            if unit:
                u = unit.lower().replace("°", "")
                if u != default_unit.lower():
                    inline_conversions += 1
                out[i] = convert_temperature_to_c(num, u)
            else:
                out[i] = convert_temperature_to_c(num, default_unit)
        elif kind == "wind":
            if unit:
                u = unit.lower()
                if u != default_unit.lower():
                    inline_conversions += 1
                out[i] = convert_wind_to_ms(num, u)
            else:
                out[i] = convert_wind_to_ms(num, default_unit)
        elif kind == "humidity":
            if unit == "%":
                out[i] = num
            else:
                out[i] = num
        else:
            out[i] = num
    return pd.Series(out, index=series.index, dtype=np.float64), inline_conversions


def _normalize_mixed_dates(series: pd.Series) -> tuple[pd.Series, int]:
    """Parse mixed ISO / DMY-slash / MDY-dash / named-month date strings into ISO YYYY-MM-DD."""
    out: list[Optional[str]] = []
    normalized = 0
    for raw in series.tolist():
        if raw is None or (isinstance(raw, float) and np.isnan(raw)) or not str(raw).strip():
            out.append(None)
            continue
        s = str(raw).strip()
        iso_ok = bool(re.match(r"^\d{4}-\d{2}-\d{2}$", s))
        if iso_ok:
            dt = pd.to_datetime(s, format="%Y-%m-%d", errors="coerce")
        elif re.match(r"^\d{1,2}/\d{1,2}/\d{4}$", s):
            dt = pd.to_datetime(s, format="%d/%m/%Y", errors="coerce")
            if pd.isna(dt):
                dt = pd.to_datetime(s, format="%m/%d/%Y", errors="coerce")
        elif re.match(r"^\d{1,2}-\d{1,2}-\d{4}$", s):
            dt = pd.to_datetime(s, format="%m-%d-%Y", errors="coerce")
            if pd.isna(dt):
                dt = pd.to_datetime(s, format="%d-%m-%Y", errors="coerce")
        else:
            dt = pd.to_datetime(s, errors="coerce", format="mixed")
        if pd.isna(dt):
            out.append(None)
        else:
            iso = dt.strftime("%Y-%m-%d")
            if not iso_ok:
                normalized += 1
            out.append(iso)
    return pd.Series(out, index=series.index), normalized


def clean_tabular_dataset(
    raw_df: pd.DataFrame,
    *,
    mapping: Mapping[str, Any],
    unit_overrides: Optional[Mapping[str, str]] = None,
    near_dup_tolerance: float = 1e-3,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Apply documented cleaning pipeline and return `(clean_df, repair_report)`."""
    report: dict[str, Any] = {
        "rows_in": int(len(raw_df)),
        "header_renames": {},
        "unit_inferences": {},
        "repairs": {
            "nodata_tokens_replaced": 0,
            "inline_unit_conversions": 0,
            "mixed_dates_normalized": 0,
            "swapped_lat_lon_fixed": 0,
            "exact_duplicates_removed": 0,
            "near_duplicates_removed": 0,
            "outliers_replaced_with_median": 0,
            "missing_values_imputed_median": 0,
            "labels_normalized": 0,
        },
        "missing_before": {},
        "missing_after": {},
    }

    df = raw_df.copy()
    aliases = mapping.get("aliases", {})
    df, renames = normalize_headers(df, aliases)
    report["header_renames"] = renames

    # Merge nodata tokens -> NaN
    nodata_set = {str(x).strip() for x in mapping.get("nodata_values", ["", "NA", "null", "NaN"])}
    nodata_count = 0
    for col in df.columns:
        if df[col].dtype == object or str(df[col].dtype).startswith("str"):
            s = df[col].astype(str).str.strip()
            mask = s.isin(nodata_set)
            nodata_count += int(mask.sum())
            df[col] = s.mask(mask, np.nan)
    report["repairs"]["nodata_tokens_replaced"] = nodata_count

    overrides = dict(unit_overrides or {})
    bounds = mapping.get("bounds", {})

    # Temperature normalization -> temp_c
    if "temp_c" in df.columns:
        # Infer unit strictly from entries WITHOUT explicit inline unit letters
        stripped_plain = df["temp_c"].dropna().astype(str).str.extract(r"^\s*([-+]?\d+(?:\.\d+)?)\s*$")[0]
        if "temp_c" in overrides and overrides["temp_c"] != "auto":
            t_unit, reason = overrides["temp_c"], "config_override"
        else:
            t_unit, reason = infer_temperature_unit(stripped_plain)
        report["unit_inferences"]["temp_c"] = {"unit": t_unit, "reason": reason}
        parsed, inline_n = _parse_numeric_with_inline_unit(df["temp_c"], kind="temp", default_unit=t_unit)
        df["temp_c"] = parsed
        report["repairs"]["inline_unit_conversions"] += inline_n

    # Wind normalization -> wind_speed_ms
    if "wind_speed_ms" in df.columns:
        stripped_plain = df["wind_speed_ms"].dropna().astype(str).str.extract(r"^\s*([-+]?\d+(?:\.\d+)?)\s*$")[0]
        if "wind_speed_ms" in overrides and overrides["wind_speed_ms"] != "auto":
            w_unit, reason = overrides["wind_speed_ms"], "config_override"
        else:
            w_unit, reason = infer_wind_unit(stripped_plain)
        report["unit_inferences"]["wind_speed_ms"] = {"unit": w_unit, "reason": reason}
        parsed, inline_n = _parse_numeric_with_inline_unit(df["wind_speed_ms"], kind="wind", default_unit=w_unit)
        df["wind_speed_ms"] = parsed
        report["repairs"]["inline_unit_conversions"] += inline_n

    # Relative humidity normalization -> rel_humidity_pct (0..100)
    if "rel_humidity_pct" in df.columns:
        parsed, inline_n = _parse_numeric_with_inline_unit(df["rel_humidity_pct"], kind="humidity", default_unit="%")
        vals = parsed.dropna()
        if not vals.empty and float(vals.max()) <= 1.0 and float(vals.median()) <= 1.0:
            parsed = parsed * 100.0
            report["unit_inferences"]["rel_humidity_pct"] = {"unit": "fraction->pct", "reason": "max<=1.0"}
        else:
            report["unit_inferences"]["rel_humidity_pct"] = {"unit": "pct", "reason": "range_0_100"}
        df["rel_humidity_pct"] = parsed
        report["repairs"]["inline_unit_conversions"] += inline_n

    # Coerce other numeric columns
    for col in ("rain_mm", "ffmc", "dmc", "dc", "isi", "bui", "fwi", "lat", "lon"):
        if col in df.columns:
            df[col], _ = _parse_numeric_with_inline_unit(df[col], kind="plain", default_unit="")

    # Date normalization
    if "date" in df.columns:
        df["date"], n_dates = _normalize_mixed_dates(df["date"])
        report["repairs"]["mixed_dates_normalized"] = n_dates

    # Swapped lat/lon check using configured geographic envelope
    if "lat" in df.columns and "lon" in df.columns and "lat" in bounds and "lon" in bounds:
        lat_lo, lat_hi = bounds["lat"]
        lon_lo, lon_hi = bounds["lon"]
        swapped = 0
        lat_vals = df["lat"].to_numpy(copy=True)
        lon_vals = df["lon"].to_numpy(copy=True)
        for i in range(len(df)):
            la, lo = lat_vals[i], lon_vals[i]
            if np.isnan(la) or np.isnan(lo):
                continue
            valid_now = (lat_lo <= la <= lat_hi) and (lon_lo <= lo <= lon_hi)
            valid_swapped = (lat_lo <= lo <= lat_hi) and (lon_lo <= la <= lon_hi)
            if not valid_now and valid_swapped:
                lat_vals[i], lon_vals[i] = lo, la
                swapped += 1
        df["lat"] = lat_vals
        df["lon"] = lon_vals
        report["repairs"]["swapped_lat_lon_fixed"] = swapped

    # Normalize binary fire label if present
    if "label_raw" in df.columns:
        raw_lbl = df["label_raw"].astype(str).str.strip().str.lower()
        norm_lbl = raw_lbl.map(
            lambda x: 1 if x in {"fire", "1", "true", "yes", "burned"} else (0 if x in {"not fire", "no fire", "0", "false", "no"} else np.nan)
        )
        report["repairs"]["labels_normalized"] = int(norm_lbl.notna().sum())
        df["label"] = norm_lbl

    # Missing counts before outlier/imputation
    numeric_cols = [c for c in ("temp_c", "rel_humidity_pct", "wind_speed_ms", "rain_mm", "ffmc", "dmc", "dc", "isi", "bui", "fwi", "lat", "lon") if c in df.columns]
    report["missing_before"] = {c: int(df[c].isna().sum()) for c in numeric_cols}

    # Exact duplicate removal
    dedup_keys = [c for c in ("region", "date", "temp_c", "rel_humidity_pct", "wind_speed_ms", "rain_mm", "lat", "lon") if c in df.columns]
    if dedup_keys:
        before = len(df)
        df = df.drop_duplicates(subset=dedup_keys, keep="first").reset_index(drop=True)
        report["repairs"]["exact_duplicates_removed"] = int(before - len(df))

    # Near-duplicate removal on numeric fingerprint within same date/region
    group_keys = [c for c in ("region", "date") if c in df.columns]
    near_cols = [c for c in ("temp_c", "rel_humidity_pct", "wind_speed_ms", "rain_mm") if c in df.columns]
    if group_keys and near_cols and near_dup_tolerance > 0:
        keep_mask = np.ones(len(df), dtype=bool)
        seen: dict[tuple, list[np.ndarray]] = {}
        for i in range(len(df)):
            gkey = tuple(df.at[i, k] for k in group_keys)
            vec = df.loc[i, near_cols].to_numpy(dtype=np.float64)
            if np.any(np.isnan(vec)):
                continue
            prev_list = seen.get(gkey, [])
            is_dup = any(np.all(np.abs(vec - p) <= near_dup_tolerance) for p in prev_list)
            if is_dup:
                keep_mask[i] = False
            else:
                prev_list.append(vec)
                seen[gkey] = prev_list
        near_removed = int((~keep_mask).sum())
        df = df.loc[keep_mask].reset_index(drop=True)
        report["repairs"]["near_duplicates_removed"] = near_removed

    # Impossible outlier detection -> replace with column median (computed from in-bounds values)
    outlier_repairs = 0
    for col in numeric_cols:
        if col not in bounds:
            continue
        lo, hi = bounds[col]
        valid = df[col].between(lo, hi)
        bad_mask = df[col].notna() & (~valid)
        n_bad = int(bad_mask.sum())
        if n_bad > 0:
            med = float(df.loc[valid, col].median()) if valid.any() else 0.0
            df.loc[bad_mask, col] = med
            outlier_repairs += n_bad
    report["repairs"]["outliers_replaced_with_median"] = outlier_repairs

    # Missing value imputation (documented median rule)
    imputed = 0
    for col in numeric_cols:
        miss_mask = df[col].isna()
        n_miss = int(miss_mask.sum())
        if n_miss > 0:
            med = float(df[col].median()) if df[col].notna().any() else 0.0
            df.loc[miss_mask, col] = med
            imputed += n_miss
    report["repairs"]["missing_values_imputed_median"] = imputed
    report["missing_after"] = {c: int(df[c].isna().sum()) for c in numeric_cols}
    report["rows_out"] = int(len(df))
    return df, report
