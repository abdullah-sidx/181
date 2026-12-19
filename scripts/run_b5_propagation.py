"""CLI driver for B-5 propagation & vulnerability validation (`scripts/run_b5_propagation.py`)."""

from __future__ import annotations

import pathlib
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from fireline.ml.propagation import run_propagation_validation


def main() -> int:
    payload = run_propagation_validation(
        REPO_ROOT / "data" / "processed" / "world_dev.npz",
        output_json=REPO_ROOT / "results" / "ml_propagation.json",
        output_fig=REPO_ROOT / "figures" / "burn_probability_maps.png",
        ensemble_k=32,
        n_truth_seeds=5,
        data_provenance="dev",
    )
    print("Wrote results/ml_propagation.json and figures/burn_probability_maps.png")
    for h_label, metrics in payload["summary_by_horizon"].items():
        print(
            f"  {h_label} ({metrics['steps']} steps): "
            f"IoU={metrics['iou_mean']:.4f} F1={metrics['f1_mean']:.4f} Brier={metrics['brier_mean']:.4f}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
