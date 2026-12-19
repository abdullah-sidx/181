"""Dataset profiler & quality report writer (`src/fireline/data/audit.py`)."""

from __future__ import annotations

import hashlib
import json
import pathlib
from typing import Any, Mapping, Optional

import numpy as np
import pandas as pd


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def profile_dataframe(
    df: pd.DataFrame,
    *,
    name: str,
    bounds: Optional[Mapping[str, list[float]]] = None,
) -> dict[str, Any]:
    """Profile missingness, exact duplicates, dtypes, and out-of-bounds counts."""
    missing = {col: int(df[col].isna().sum()) for col in df.columns}
    missing_pct = {
        col: round(100.0 * cnt / max(len(df), 1), 2) for col, cnt in missing.items()
    }
    outlier_counts: dict[str, int] = {}
    if bounds:
        for col, (lo, hi) in bounds.items():
            if col in df.columns:
                num = pd.to_numeric(df[col], errors="coerce")
                bad = num.notna() & (~num.between(lo, hi))
                outlier_counts[col] = int(bad.sum())
    return {
        "name": name,
        "rows": int(len(df)),
        "cols": int(df.shape[1]),
        "columns": list(df.columns),
        "exact_duplicates": int(df.duplicated().sum()),
        "missing_counts": missing,
        "missing_pct": missing_pct,
        "outlier_counts": outlier_counts,
    }


def profile_world_rasters(arrays: Mapping[str, np.ndarray]) -> dict[str, Any]:
    """Summarize min/max/mean/nan counts for every raster & weather series in a World."""
    summary: dict[str, Any] = {}
    for key, arr in sorted(arrays.items()):
        a = np.asarray(arr)
        if a.dtype == bool:
            summary[key] = {
                "shape": list(a.shape),
                "dtype": str(a.dtype),
                "true_count": int(a.sum()),
                "true_fraction": round(float(a.mean()), 4),
            }
        else:
            af = a.astype(np.float64)
            summary[key] = {
                "shape": list(a.shape),
                "dtype": str(a.dtype),
                "nan_count": int(np.isnan(af).sum()),
                "min": round(float(np.nanmin(af)), 4),
                "max": round(float(np.nanmax(af)), 4),
                "mean": round(float(np.nanmean(af)), 4),
            }
    return summary


def write_data_quality_markdown(report: Mapping[str, Any], out_path: pathlib.Path) -> None:
    """Render concise human/LLM-readable `docs/DATA_QUALITY.md` strictly from JSON report."""
    lines = [
        "# Data Quality Report (`docs/DATA_QUALITY.md`)\n",
        f"\n- **Data provenance:** `{report.get('data_provenance', 'dev')}`\n",
        f"- **Generated at:** `{report.get('generated_at', 'n/a')}`\n",
        f"- **Git commit:** `{report.get('git_commit', 'n/a')}`\n",
        f"- **Config hash:** `{report.get('config_hash', 'n/a')}`\n",
        "\n## 1. Real Dev Tabular Source (UCI Algerian Forest Fires, CC BY 4.0)\n",
    ]
    ign = report.get("ignition_parse_report", {})
    repairs = ign.get("merged_token_repairs", [])
    lines.append(f"- **Rows parsed:** `{ign.get('rows_parsed', 0)}`\n")
    lines.append(f"- **Encoding:** `{ign.get('encoding', 'n/a')}`\n")
    lines.append(f"- **Region headers detected:** `{len(ign.get('region_headers_seen', []))}`\n")
    lines.append(f"- **Header rows skipped:** `{ign.get('header_rows_skipped', 0)}`\n")
    lines.append(f"- **Blank rows skipped:** `{ign.get('blank_rows_skipped', 0)}`\n")
    lines.append(f"- **Merged-token repairs (missing comma):** `{len(repairs)}`\n")
    for r in repairs:
        lines.append(f"  - Line `{r['line']}` col `{r['col_index']}`: `{r['original']}` -> `{r['split_into']}`\n")

    lines.append("\n## 2. World Raster Summary (`world_dev.npz`)\n")
    lines.append("| Array | Shape | Dtype | NaNs | Min / True | Max | Mean / Frac |\n")
    lines.append("|---|---|---|---|---|---|---|\n")
    for key, info in report.get("world_profile", {}).items():
        if "true_count" in info:
            lines.append(
                f"| `{key}` | `{info['shape']}` | `{info['dtype']}` | `0` | `{info['true_count']}` | — | `{info['true_fraction']}` |\n"
            )
        else:
            lines.append(
                f"| `{key}` | `{info['shape']}` | `{info['dtype']}` | `{info['nan_count']}` | `{info['min']}` | `{info['max']}` | `{info['mean']}` |\n"
            )

    chaos = report.get("chaos_cleaning_report", {})
    if chaos:
        lines.append("\n## 3. Chaos-Test Fault Injection & Recovery\n")
        lines.append(f"- **Clean input rows:** `{chaos.get('clean_rows', 'n/a')}`\n")
        lines.append(f"- **Messy input rows:** `{chaos.get('messy_rows', 'n/a')}`\n")
        lines.append(f"- **Cleaned output rows:** `{chaos.get('cleaned_rows', 'n/a')}`\n")
        lines.append(f"- **Row recovery rate:** `{chaos.get('row_recovery_rate', 'n/a')}`\n")
        lines.append(f"- **Unit inferences logged:** `{json.dumps(chaos.get('unit_inferences', {}))}`\n")
        lines.append("\n| Repair Rule | Count |\n|---|---|\n")
        for k, v in chaos.get("repairs", {}).items():
            lines.append(f"| `{k}` | `{v}` |\n")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("".join(lines), encoding="utf-8")
