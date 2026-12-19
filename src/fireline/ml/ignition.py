"""Ignition probability modeling with frozen block-CV splits (`src/fireline/ml/ignition.py`).

Honesty & leakage guarantees:
- Splits by contiguous spatio-temporal `block_id` (`region x month`), never random row split.
  (UCI Algerian Forest Fires lacks per-row lat/lon; documented in `docs/LIMITATIONS.md`.)
- `data/processed/ignition_table.parquet` is written ONCE and never silently regenerated
  once frozen, so B-4 Adaption experiments compare apples-to-apples against the exact same holdout.
- Evaluates BOTH `weather_only` (forecast-deployable) and `weather_plus_fwi` (includes
  derived Canadian FWI indices) separately to prevent silent proxy optimism.
- Reports ROC-AUC, PR-AUC, Brier score, calibration curve bins, and bootstrap 95% CIs.
"""

from __future__ import annotations

import json
import pathlib
from typing import Any, Mapping, Sequence

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from fireline.adaption.client import build_provenance_meta

WEATHER_FEATURES = ["temp_c", "rel_humidity_pct", "wind_speed_ms", "rain_mm"]
FULL_FEATURES = WEATHER_FEATURES + ["ffmc", "dmc", "dc", "isi", "bui", "fwi"]
FROZEN_VAL_BLOCKS = ("bejaia_m07", "sba_m09")


def _region_slug(region: str) -> str:
    low = str(region).strip().lower()
    if "bejaia" in low:
        return "bejaia"
    if "sidi" in low:
        return "sba"
    return "".join(ch if ch.isalnum() else "_" for ch in low).strip("_")


def build_and_freeze_ignition_table(
    cleaned_parquet: pathlib.Path,
    output_parquet: pathlib.Path,
    *,
    val_blocks: Sequence[str] = FROZEN_VAL_BLOCKS,
    force: bool = False,
) -> pd.DataFrame:
    """Create `ignition_table.parquet` with `block_id` and frozen `split` (`train`/`val`).

    If `output_parquet` already exists and `force=False`, loads and returns it untouched
    so the train/val split remains frozen forever after B-3.
    """
    if output_parquet.exists() and not force:
        return pd.read_parquet(output_parquet)

    df = pd.read_parquet(cleaned_parquet).copy()
    df["month"] = df["month"].astype(int)
    df["label"] = df["label"].astype(int)
    df["block_id"] = df["region"].map(_region_slug) + "_m" + df["month"].astype(str).str.zfill(2)
    val_set = set(val_blocks)
    df["split"] = np.where(df["block_id"].isin(val_set), "val", "train")

    # Sanity checks before freezing
    train_blocks = set(df.loc[df["split"] == "train", "block_id"])
    actual_val_blocks = set(df.loc[df["split"] == "val", "block_id"])
    if train_blocks & actual_val_blocks:
        raise RuntimeError(f"Block overlap detected before freeze: {train_blocks & actual_val_blocks}")
    if len(actual_val_blocks) == 0 or df.loc[df["split"] == "val", "label"].nunique() < 2:
        raise RuntimeError("Validation split must contain both fire and non-fire classes.")

    output_parquet.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(output_parquet, index=False)
    return df


def make_models(seed: int = 42) -> dict[str, Pipeline]:
    """Return baseline (logistic regression) and main (gradient boosting) pipelines."""
    return {
        "logistic_regression": Pipeline(
            [
                ("scaler", StandardScaler()),
                ("clf", LogisticRegression(random_state=seed, max_iter=1000, C=1.0)),
            ]
        ),
        "gradient_boosting": Pipeline(
            [
                (
                    "clf",
                    GradientBoostingClassifier(
                        random_state=seed,
                        n_estimators=120,
                        learning_rate=0.05,
                        max_depth=3,
                        subsample=0.85,
                    ),
                ),
            ]
        ),
    }


def _bootstrap_ci(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    metric_fn: Any,
    *,
    n_boot: int = 1000,
    seed: int = 42,
) -> list[float]:
    rng = np.random.default_rng(seed)
    n = len(y_true)
    vals: list[float] = []
    for _ in range(n_boot):
        idx = rng.integers(0, n, size=n)
        yt = y_true[idx]
        if len(np.unique(yt)) < 2:
            continue
        vals.append(float(metric_fn(yt, y_prob[idx])))
    if not vals:
        return [float("nan"), float("nan")]
    lo, hi = np.percentile(vals, [2.5, 97.5])
    return [round(float(lo), 4), round(float(hi), 4)]


def compute_binary_metrics(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    *,
    n_bins: int = 5,
    seed: int = 42,
) -> dict[str, Any]:
    """Compute ROC-AUC, PR-AUC, Brier score, calibration curve bins, and bootstrap 95% CIs."""
    y_true = np.asarray(y_true, dtype=int)
    y_prob = np.clip(np.asarray(y_prob, dtype=np.float64), 0.0, 1.0)
    roc = float(roc_auc_score(y_true, y_prob))
    pr = float(average_precision_score(y_true, y_prob))
    brier = float(brier_score_loss(y_true, y_prob))
    frac_pos, mean_pred = calibration_curve(y_true, y_prob, n_bins=n_bins, strategy="quantile")
    return {
        "n_samples": int(len(y_true)),
        "positive_rate": round(float(y_true.mean()), 4),
        "roc_auc": round(roc, 4),
        "roc_auc_ci95": _bootstrap_ci(y_true, y_prob, roc_auc_score, seed=seed),
        "pr_auc": round(pr, 4),
        "brier": round(brier, 4),
        "brier_ci95": _bootstrap_ci(y_true, y_prob, brier_score_loss, seed=seed),
        "calibration_curve": {
            "mean_predicted_prob": [round(float(x), 4) for x in mean_pred],
            "fraction_of_positives": [round(float(x), 4) for x in frac_pos],
        },
    }


def evaluate_model_with_block_cv(
    df: pd.DataFrame,
    feature_cols: list[str],
    model_name: str,
    *,
    seed: int = 42,
    save_model_path: pathlib.Path | None = None,
) -> tuple[dict[str, Any], np.ndarray, np.ndarray]:
    """Fit ONLY on `split == 'train'`, run GroupKFold CV on train blocks, evaluate on frozen `val`."""
    train_df = df.loc[df["split"] == "train"].reset_index(drop=True)
    val_df = df.loc[df["split"] == "val"].reset_index(drop=True)

    # Leakage assertion inside training path itself
    assert not (set(train_df["block_id"]) & set(val_df["block_id"])), "block_id leakage!"

    X_train = train_df[feature_cols].to_numpy(dtype=np.float64)
    y_train = train_df["label"].to_numpy(dtype=int)
    groups = train_df["block_id"].to_numpy()

    X_val = val_df[feature_cols].to_numpy(dtype=np.float64)
    y_val = val_df["label"].to_numpy(dtype=int)

    n_blocks = int(len(np.unique(groups)))
    gkf = GroupKFold(n_splits=n_blocks)
    oof_probs = np.zeros(len(train_df), dtype=np.float64)
    fold_rocs: list[float] = []
    fold_briers: list[float] = []

    for tr_idx, te_idx in gkf.split(X_train, y_train, groups):
        pipe = make_models(seed=seed)[model_name]
        pipe.fit(X_train[tr_idx], y_train[tr_idx])
        probs = pipe.predict_proba(X_train[te_idx])[:, 1]
        oof_probs[te_idx] = probs
        if len(np.unique(y_train[te_idx])) == 2:
            fold_rocs.append(float(roc_auc_score(y_train[te_idx], probs)))
        fold_briers.append(float(brier_score_loss(y_train[te_idx], probs)))

    # Fit final model on ALL train blocks (zero val rows touched)
    final_model = make_models(seed=seed)[model_name]
    final_model.fit(X_train, y_train)
    val_probs = final_model.predict_proba(X_val)[:, 1]

    if save_model_path is not None:
        save_model_path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(final_model, save_model_path)

    result = {
        "model": model_name,
        "features": feature_cols,
        "train_cv_oof": compute_binary_metrics(y_train, oof_probs, seed=seed),
        "train_cv_fold_roc_mean": round(float(np.mean(fold_rocs)), 4) if fold_rocs else None,
        "train_cv_fold_brier_mean": round(float(np.mean(fold_briers)), 4),
        "frozen_val_holdout": compute_binary_metrics(y_val, val_probs, seed=seed),
    }
    return result, y_val, val_probs


def plot_calibration_curves(
    curves: list[tuple[str, np.ndarray, np.ndarray, float]],
    out_path: pathlib.Path,
) -> pathlib.Path:
    """Save clean offline matplotlib calibration diagram."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(6.8, 5.2), dpi=150)
    ax.plot([0, 1], [0, 1], "k--", linewidth=1.1, label="Perfectly calibrated")
    for label, y_true, y_prob, brier in curves:
        frac_pos, mean_pred = calibration_curve(y_true, y_prob, n_bins=5, strategy="quantile")
        ax.plot(mean_pred, frac_pos, marker="o", linewidth=1.8, label=f"{label} (Brier={brier:.3f})")
    ax.set_xlabel("Mean predicted ignition probability")
    ax.set_ylabel("Observed fraction of fire days")
    ax.set_title("Ignition Probability Calibration — Frozen Block Holdout (dev data)")
    ax.set_xlim(-0.02, 1.02)
    ax.set_ylim(-0.02, 1.02)
    ax.grid(True, alpha=0.3)
    ax.legend(loc="upper left", fontsize=8.5)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def run_ignition_benchmark(
    ignition_parquet: pathlib.Path,
    *,
    models_dir: pathlib.Path,
    metrics_json: pathlib.Path,
    calibration_png: pathlib.Path,
    seed: int = 42,
    data_provenance: str = "dev",
) -> dict[str, Any]:
    """Run baseline + main models across `weather_only` and `weather_plus_fwi` feature sets."""
    df = pd.read_parquet(ignition_parquet)
    def artifact_path(path):
        try:
            return path.resolve().relative_to(metrics_json.resolve().parents[1]).as_posix()
        except ValueError:
            return path.name

    feature_sets: dict[str, list[str]] = {
        "weather_only": WEATHER_FEATURES,
        "weather_plus_fwi": FULL_FEATURES,
    }
    experiments: dict[str, Any] = {}
    plot_items: list[tuple[str, np.ndarray, np.ndarray, float]] = []

    for fs_name, cols in feature_sets.items():
        experiments[fs_name] = {}
        for model_name in ("logistic_regression", "gradient_boosting"):
            model_path = models_dir / f"ignition_{fs_name}_{model_name}.joblib"
            res, y_val, val_probs = evaluate_model_with_block_cv(
                df,
                cols,
                model_name,
                seed=seed,
                save_model_path=model_path,
            )
            experiments[fs_name][model_name] = res
            plot_items.append(
                (
                    f"{fs_name} / {model_name.replace('_', ' ')}",
                    y_val,
                    val_probs,
                    res["frozen_val_holdout"]["brier"],
                )
            )

    plot_calibration_curves(plot_items, calibration_png)

    payload: dict[str, Any] = {
        **build_provenance_meta(
            data_provenance=data_provenance,
            seed_info={"seed": seed, "cv": "GroupKFold_by_block_id"},
            config_obj={"feature_sets": feature_sets, "val_blocks": sorted(df.loc[df["split"] == "val", "block_id"].unique().tolist())},
        ),
        "dataset": {
            "path": artifact_path(ignition_parquet),
            "total_rows": int(len(df)),
            "train_rows": int((df["split"] == "train").sum()),
            "val_rows": int((df["split"] == "val").sum()),
            "train_blocks": sorted(df.loc[df["split"] == "train", "block_id"].unique().tolist()),
            "val_blocks": sorted(df.loc[df["split"] == "val", "block_id"].unique().tolist()),
            "blocking_note": "UCI Algerian Forest Fires lacks per-row lat/lon; blocked by region x month (see docs/LIMITATIONS.md).",
        },
        "experiments": experiments,
        "calibration_figure": artifact_path(calibration_png),
    }
    metrics_json.parent.mkdir(parents=True, exist_ok=True)
    metrics_json.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload
