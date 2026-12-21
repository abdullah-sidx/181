"""End-to-end B-2 pipeline driver (`scripts/run_b2_pipeline.py`).

Generates dev world + weather (`data/processed/world_dev.npz` + `.meta.json`),
engineered features (`data/processed/features_dev.npz`), cleans the real cached
UCI Algerian Forest Fires CSV (`data/processed/algerian_cleaned.parquet`),
runs the chaos-cleaning round-trip, and writes `results/dev_data_quality_report.json`
plus `docs/DATA_QUALITY.md`.
"""

from __future__ import annotations

import json
import pathlib
import sys

import numpy as np
import yaml

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT))

from fireline.adaption.client import build_provenance_meta
from fireline.data.audit import profile_dataframe, profile_world_rasters, write_data_quality_markdown
from fireline.data.clean import clean_tabular_dataset
from fireline.data.devworld import generate_dev_world, save_dev_world
from fireline.data.ingest import load_any, load_stacked_region_csv
from fireline.features.build import build_world_features
from scripts.make_messy_data import write_messy_bundle


def main() -> int:
    cfg_path = REPO_ROOT / "configs" / "data_mapping.yaml"
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    raw_dir = REPO_ROOT / cfg["raw_root"]
    proc_dir = REPO_ROOT / cfg["processed_root"]

    # 1. Procedural dev world + diurnal weather -> World contract bundle (S1)
    world_arrays, weather_df, world_meta = generate_dev_world(cfg)
    npz_path, meta_path = save_dev_world(
        world_arrays,
        weather_df,
        world_meta,
        raw_dir=raw_dir,
        processed_dir=proc_dir,
    )
    print(f"Saved World contract: {npz_path.relative_to(REPO_ROOT)} + {meta_path.relative_to(REPO_ROOT)}")

    # 2. Engineered features
    feats = build_world_features(world_arrays, cell_size_m=float(cfg["grid"]["cell_size_m"]))
    feat_path = proc_dir / "features_dev.npz"
    np.savez_compressed(feat_path, **feats)
    print(f"Saved engineered features: {feat_path.relative_to(REPO_ROOT)} ({sorted(feats.keys())})")

    # 3. Real UCI Algerian Forest Fires tabular cleaning
    ign_cfg = cfg["ignition_source"]
    ign_path = REPO_ROOT / ign_cfg["path"]
    raw_ign_df, parse_report = load_stacked_region_csv(
        ign_path,
        region_headers=ign_cfg["region_headers"],
        expected_columns=int(ign_cfg["known_merged_token_fix"]["expected_columns"]),
        fix_merged_token=bool(ign_cfg["known_merged_token_fix"]["enabled"]),
    )
    # Apply explicit column mapping & unit overrides from configs/data_mapping.yaml
    col_map = {k.lower(): v for k, v in ign_cfg["columns"].items()}
    raw_ign_df = raw_ign_df.rename(
        columns={c: col_map.get(c.strip().lower(), c.strip().lower()) for c in raw_ign_df.columns}
    )
    # Rename wind_speed_kmh -> wind_speed_ms before cleaning with explicit unit override "km/h"
    if "wind_speed_kmh" in raw_ign_df.columns:
        raw_ign_df = raw_ign_df.rename(columns={"wind_speed_kmh": "wind_speed_ms"})
    # Build ISO date column from day/month/year
    raw_ign_df["date"] = (
        raw_ign_df["year"].astype(str).str.strip()
        + "-"
        + raw_ign_df["month"].astype(str).str.strip().str.zfill(2)
        + "-"
        + raw_ign_df["day"].astype(str).str.strip().str.zfill(2)
    )
    clean_ign_df, ign_clean_report = clean_tabular_dataset(
        raw_ign_df,
        mapping=ign_cfg,
        unit_overrides={"temp_c": "C", "wind_speed_ms": "km/h"},
        near_dup_tolerance=0.0,  # preserve distinct region-days even if weather coincides
    )
    ign_out = proc_dir / "algerian_cleaned.parquet"
    clean_ign_df.to_parquet(ign_out, index=False)
    print(f"Saved cleaned ignition table: {ign_out.relative_to(REPO_ROOT)} ({len(clean_ign_df)} rows)")

    # 4. Chaos test round-trip (inject -> load_any -> clean_tabular_dataset)
    clean_ref_p, messy_p, manifest_p = write_messy_bundle(raw_dir, seed=1337)
    manifest = json.loads(manifest_p.read_text(encoding="utf-8"))
    clean_ref = load_any(clean_ref_p).data
    messy_art = load_any(messy_p)
    cleaned_chaos, chaos_clean_report = clean_tabular_dataset(
        messy_art.data,
        mapping=ign_cfg,
        unit_overrides=None,  # test auto unit detection!
        near_dup_tolerance=1e-3,
    )
    row_recovery = round(len(cleaned_chaos) / max(len(clean_ref), 1), 4)
    chaos_summary = {
        "clean_rows": int(len(clean_ref)),
        "messy_rows": int(len(messy_art.data)),
        "cleaned_rows": int(len(cleaned_chaos)),
        "row_recovery_rate": row_recovery,
        "loader_meta": messy_art.meta,
        "faults_injected": manifest["faults_injected"],
        "unit_inferences": chaos_clean_report["unit_inferences"],
        "header_renames": chaos_clean_report["header_renames"],
        "repairs": chaos_clean_report["repairs"],
    }
    print(
        f"Chaos test: {len(messy_art.data)} messy -> {len(cleaned_chaos)} clean "
        f"(ref={len(clean_ref)}, recovery={row_recovery}, loader={messy_art.meta})"
    )

    # 5. Write dev_data_quality_report.json + docs/DATA_QUALITY.md
    report = {
        **build_provenance_meta(
            data_provenance=str(cfg.get("data_provenance", "dev")),
            seed_info={"devworld_seed": cfg["devworld"]["seed"], "chaos_seed": 1337},
            config_obj=cfg,
        ),
        "world_profile": profile_world_rasters(world_arrays),
        "features_keys": sorted(feats.keys()),
        "ignition_parse_report": parse_report,
        "ignition_clean_report": ign_clean_report,
        "ignition_profile_clean": profile_dataframe(
            clean_ign_df, name="algerian_cleaned", bounds=ign_cfg.get("bounds")
        ),
        "chaos_cleaning_report": chaos_summary,
    }
    out_json = REPO_ROOT / "results" / "dev_data_quality_report.json"
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, indent=2, default=str) + "\n", encoding="utf-8")
    out_md = REPO_ROOT / "docs" / "DATA_QUALITY.md"
    write_data_quality_markdown(report, out_md)
    print(f"Saved {out_json.relative_to(REPO_ROOT)} and {out_md.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
