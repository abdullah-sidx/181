"""CLI driver for B-3 ignition modeling & frozen block-CV split (`scripts/run_b3_ignition.py`)."""

from __future__ import annotations

import json
import pathlib
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from fireline.ml.ignition import build_and_freeze_ignition_table, run_ignition_benchmark


def main() -> int:
    cleaned = REPO_ROOT / "data" / "processed" / "algerian_cleaned.parquet"
    frozen = REPO_ROOT / "data" / "processed" / "ignition_table.parquet"
    df = build_and_freeze_ignition_table(cleaned, frozen, force=False)
    print(
        f"Frozen ignition table: {frozen.relative_to(REPO_ROOT)} "
        f"(train={(df['split']=='train').sum()}, val={(df['split']=='val').sum()})"
    )

    payload = run_ignition_benchmark(
        frozen,
        models_dir=REPO_ROOT / "data" / "processed" / "models",
        metrics_json=REPO_ROOT / "results" / "ml_metrics.json",
        calibration_png=REPO_ROOT / "figures" / "ml_calibration.png",
        seed=42,
        data_provenance="dev",
    )
    print("Wrote results/ml_metrics.json and figures/ml_calibration.png")
    for fs_name, models in payload["experiments"].items():
        for m_name, res in models.items():
            ho = res["frozen_val_holdout"]
            cv = res["train_cv_oof"]
            print(
                f"  [{fs_name} / {m_name}] "
                f"CV AUC={cv['roc_auc']:.4f} Brier={cv['brier']:.4f} | "
                f"VAL AUC={ho['roc_auc']:.4f} (CI {ho['roc_auc_ci95']}) "
                f"PR-AUC={ho['pr_auc']:.4f} Brier={ho['brier']:.4f}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
