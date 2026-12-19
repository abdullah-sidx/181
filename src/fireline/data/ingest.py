"""Format-agnostic loader registry (`src/fireline/data/ingest.py`).

Supports: csv, tsv, json, jsonl, parquet, xlsx (optional openpyxl), npy, npz,
ASCII grid (.asc), and GeoTIFF (.tif/.tiff, optional rasterio).
Unknown formats raise `UnsupportedFormatError` naming the file (never silent skip).
"""

from __future__ import annotations

import csv
import json
import pathlib
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

import numpy as np
import pandas as pd


class UnsupportedFormatError(ValueError):
    """Raised when a file extension has no registered loader."""


class OptionalDependencyError(ImportError):
    """Raised when an optional dependency (rasterio / openpyxl) is required but missing."""


@dataclass
class LoadedArtifact:
    """Generic container returned by `load_any`."""

    path: pathlib.Path
    kind: str  # "table" | "raster" | "npz" | "json"
    data: Any
    meta: dict[str, Any] = field(default_factory=dict)


def _decode_text_with_fallback(path: pathlib.Path) -> tuple[str, str]:
    """Read bytes and decode trying common encodings, returning (text, encoding_used)."""
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace"), "utf-8-replace"


def _sniff_delimiter(sample_text: str, default: str = ",") -> str:
    """Infer delimiter among comma, semicolon, tab, and pipe."""
    lines = [ln for ln in sample_text.splitlines()[:15] if ln.strip()]
    if not lines:
        return default
    sample = "\n".join(lines)
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        return dialect.delimiter
    except csv.Error:
        counts = {d: sum(ln.count(d) for ln in lines[:5]) for d in (",", ";", "\t", "|")}
        best = max(counts, key=counts.get)
        return best if counts[best] > 0 else default


def _load_delimited(path: pathlib.Path, *, default_sep: str = ",") -> LoadedArtifact:
    text, encoding = _decode_text_with_fallback(path)
    sep = _sniff_delimiter(text, default=default_sep)
    from io import StringIO

    df = pd.read_csv(StringIO(text), sep=sep, dtype=str, keep_default_na=False)
    return LoadedArtifact(
        path=path,
        kind="table",
        data=df,
        meta={"encoding": encoding, "delimiter": sep, "rows": int(len(df))},
    )


def _load_csv(path: pathlib.Path) -> LoadedArtifact:
    return _load_delimited(path, default_sep=",")


def _load_tsv(path: pathlib.Path) -> LoadedArtifact:
    return _load_delimited(path, default_sep="\t")


def _load_json(path: pathlib.Path) -> LoadedArtifact:
    text, encoding = _decode_text_with_fallback(path)
    obj = json.loads(text)
    if isinstance(obj, list):
        return LoadedArtifact(
            path=path,
            kind="table",
            data=pd.DataFrame(obj),
            meta={"encoding": encoding, "rows": len(obj)},
        )
    return LoadedArtifact(path=path, kind="json", data=obj, meta={"encoding": encoding})


def _load_jsonl(path: pathlib.Path) -> LoadedArtifact:
    text, encoding = _decode_text_with_fallback(path)
    rows = [json.loads(ln) for ln in text.splitlines() if ln.strip()]
    return LoadedArtifact(
        path=path,
        kind="table",
        data=pd.DataFrame(rows),
        meta={"encoding": encoding, "rows": len(rows)},
    )


def _load_parquet(path: pathlib.Path) -> LoadedArtifact:
    df = pd.read_parquet(path)
    return LoadedArtifact(path=path, kind="table", data=df, meta={"rows": int(len(df))})


def _load_xlsx(path: pathlib.Path) -> LoadedArtifact:
    try:
        import openpyxl  # noqa: F401
    except ImportError as exc:
        raise OptionalDependencyError(
            f"Reading Excel file '{path}' requires optional package 'openpyxl'. "
            "Install it with `pip install openpyxl`."
        ) from exc
    df = pd.read_excel(path, engine="openpyxl")
    return LoadedArtifact(path=path, kind="table", data=df, meta={"rows": int(len(df))})


def _load_npy(path: pathlib.Path) -> LoadedArtifact:
    arr = np.load(path, allow_pickle=False)
    return LoadedArtifact(
        path=path,
        kind="raster",
        data=arr,
        meta={"shape": list(arr.shape), "dtype": str(arr.dtype)},
    )


def _load_npz(path: pathlib.Path) -> LoadedArtifact:
    with np.load(path, allow_pickle=False) as archive:
        arrays = {k: archive[k] for k in archive.files}
    return LoadedArtifact(
        path=path,
        kind="npz",
        data=arrays,
        meta={"keys": sorted(arrays.keys())},
    )


def _load_ascii_grid(path: pathlib.Path) -> LoadedArtifact:
    """Load ESRI ASCII grid (.asc): 6 header lines (ncols, nrows, xll..., yll..., cellsize, NODATA_value)."""
    text, encoding = _decode_text_with_fallback(path)
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    header: dict[str, float] = {}
    idx = 0
    while idx < len(lines) and idx < 6:
        parts = lines[idx].split()
        if len(parts) == 2 and parts[0].lower() in {
            "ncols",
            "nrows",
            "xllcorner",
            "yllcorner",
            "xllcenter",
            "yllcenter",
            "cellsize",
            "nodata_value",
        }:
            header[parts[0].lower()] = float(parts[1])
            idx += 1
        else:
            break
    if "ncols" not in header or "nrows" not in header:
        raise ValueError(f"ASCII grid '{path}' missing required ncols/nrows header.")
    values = []
    for ln in lines[idx:]:
        values.extend(float(tok) for tok in ln.split())
    nrows, ncols = int(header["nrows"]), int(header["ncols"])
    if len(values) != nrows * ncols:
        raise ValueError(
            f"ASCII grid '{path}' expected {nrows * ncols} values, got {len(values)}."
        )
    arr = np.asarray(values, dtype=np.float64).reshape(nrows, ncols)
    if "nodata_value" in header:
        arr = np.where(arr == header["nodata_value"], np.nan, arr)
    return LoadedArtifact(
        path=path,
        kind="raster",
        data=arr,
        meta={"encoding": encoding, "header": header, "shape": [nrows, ncols]},
    )


def _load_geotiff(path: pathlib.Path) -> LoadedArtifact:
    try:
        import rasterio
    except ImportError as exc:
        raise OptionalDependencyError(
            f"Reading GeoTIFF file '{path}' requires optional package 'rasterio'. "
            "Install it with `pip install rasterio`."
        ) from exc
    with rasterio.open(path) as src:
        arr = src.read(1).astype(np.float64)
        nodata = src.nodata
        if nodata is not None:
            arr = np.where(arr == nodata, np.nan, arr)
        meta = {
            "shape": list(arr.shape),
            "crs": str(src.crs) if src.crs else None,
            "transform": list(src.transform),
            "nodata": nodata,
            "res": list(src.res),
        }
    return LoadedArtifact(path=path, kind="raster", data=arr, meta=meta)


LOADER_REGISTRY: dict[str, Callable[[pathlib.Path], LoadedArtifact]] = {
    ".csv": _load_csv,
    ".tsv": _load_tsv,
    ".json": _load_json,
    ".jsonl": _load_jsonl,
    ".parquet": _load_parquet,
    ".pq": _load_parquet,
    ".xlsx": _load_xlsx,
    ".npy": _load_npy,
    ".npz": _load_npz,
    ".asc": _load_ascii_grid,
    ".tif": _load_geotiff,
    ".tiff": _load_geotiff,
}


def load_any(path: str | pathlib.Path) -> LoadedArtifact:
    """Dispatch file loading via `LOADER_REGISTRY`, raising clearly on unknown formats."""
    p = pathlib.Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Input file not found: '{p}'")
    ext = p.suffix.lower()
    loader = LOADER_REGISTRY.get(ext)
    if loader is None:
        supported = ", ".join(sorted(LOADER_REGISTRY.keys()))
        raise UnsupportedFormatError(
            f"Unsupported file format '{ext or '<none>'}' for file '{p}'. "
            f"Supported formats: {supported}."
        )
    return loader(p)


def load_stacked_region_csv(
    path: str | pathlib.Path,
    *,
    region_headers: list[str],
    expected_columns: int = 14,
    fix_merged_token: bool = True,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Parse stacked multi-region CSVs (e.g., UCI Algerian Forest Fires).

    Returns `(df_with_region_col, parse_report)` capturing exact skipped header lines
    and any single-space merged-token repairs (such as L171 `14.6 9`).
    """
    p = pathlib.Path(path)
    text, encoding = _decode_text_with_fallback(p)
    lines = text.splitlines()
    region_set = {h.strip().lower(): h.strip() for h in region_headers}

    current_region = "unknown"
    columns: Optional[list[str]] = None
    rows: list[dict[str, str]] = []
    report: dict[str, Any] = {
        "encoding": encoding,
        "region_headers_seen": [],
        "header_rows_skipped": 0,
        "blank_rows_skipped": 0,
        "merged_token_repairs": [],
        "malformed_rows_dropped": [],
    }

    for lineno, raw_line in enumerate(lines, start=1):
        stripped = raw_line.strip()
        if not stripped:
            report["blank_rows_skipped"] += 1
            continue
        low = stripped.lower()
        if low in region_set:
            current_region = region_set[low]
            report["region_headers_seen"].append({"line": lineno, "region": current_region})
            columns = None
            continue
        parts = [tok.strip() for tok in raw_line.split(",")]
        if columns is None:
            columns = parts
            report["header_rows_skipped"] += 1
            continue
        if len(parts) != expected_columns and fix_merged_token and len(parts) == expected_columns - 1:
            # Repair single missing comma where two numeric values were separated by whitespace (e.g. '14.6 9')
            repaired = False
            new_parts: list[str] = []
            for idx, tok in enumerate(parts):
                if not repaired and " " in tok:
                    sub = [s for s in tok.split() if s]
                    if len(sub) == 2:
                        try:
                            float(sub[0])
                            float(sub[1])
                            new_parts.extend(sub)
                            report["merged_token_repairs"].append(
                                {"line": lineno, "col_index": idx, "original": tok, "split_into": sub}
                            )
                            repaired = True
                            continue
                        except ValueError:
                            pass
                new_parts.append(tok)
            if len(new_parts) == expected_columns:
                parts = new_parts
        if len(parts) != expected_columns:
            report["malformed_rows_dropped"].append({"line": lineno, "ncols": len(parts), "raw": raw_line})
            continue
        rec = dict(zip(columns, parts))
        rec["region"] = current_region
        rows.append(rec)

    df = pd.DataFrame(rows)
    report["rows_parsed"] = int(len(df))
    return df, report
