"""Ensemble burn-probability & vulnerability validation (`src/fireline/ml/propagation.py`).

Uses Lane A's vectorised spread engine (`fireline.sim.engine.burn_probability_map` and
`rollout`) on `data/processed/world_dev.npz`.

Honesty notice (per `docs/team/LANE_B.md` B-5):
Held-out ground-truth footprints are **simulated** by the stochastic spread engine using
distinct held-out `seed_key` values (NOT observed satellite fire perimeters).
"""

from __future__ import annotations

import json
import pathlib
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from fireline.adaption.client import build_provenance_meta
from fireline.contracts import load_world
from fireline.sim.engine import burn_probability_map, rollout

HORIZONS_STEPS = (6, 18, 36)  # +1h, +3h, +6h at 10-min steps


def _binary_metrics(prob_map: np.ndarray, truth_mask: np.ndarray, flammable: np.ndarray, threshold: float = 0.5) -> dict[str, float]:
    """Compute IoU, F1, and Brier score across flammable cells."""
    p = np.asarray(prob_map, dtype=np.float64)[flammable]
    t = np.asarray(truth_mask, dtype=bool)[flammable]
    pred = p >= threshold
    inter = float(np.logical_and(pred, t).sum())
    union = float(np.logical_or(pred, t).sum())
    tp = inter
    fp = float(np.logical_and(pred, ~t).sum())
    fn = float(np.logical_and(~pred, t).sum())
    iou = inter / union if union > 0 else 1.0
    f1 = (2.0 * tp) / (2.0 * tp + fp + fn) if (2.0 * tp + fp + fn) > 0 else 1.0
    brier = float(np.mean((p - t.astype(np.float64)) ** 2))
    return {
        "iou": round(iou, 4),
        "f1": round(f1, 4),
        "brier": round(brier, 4),
        "truth_burned_ha": int(t.sum()),
        "pred_burned_ha_p50": int(pred.sum()),
    }


def _plot_maps(
    prob_maps: dict[int, np.ndarray],
    vuln_6h: np.ndarray,
    truth_6h: np.ndarray,
    out_path: pathlib.Path,
) -> pathlib.Path:
    """Save 4-panel figure: +1h, +3h, +6h P(burn), and +6h vulnerability (P x asset)."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(1, 4, figsize=(16.5, 4.2), dpi=150)

    panels = [
        (prob_maps[6], "P(burn) at +1h (6 steps)", "inferno", 0.0, 1.0),
        (prob_maps[18], "P(burn) at +3h (18 steps)", "inferno", 0.0, 1.0),
        (prob_maps[36], "P(burn) at +6h (36 steps)", "inferno", 0.0, 1.0),
        (vuln_6h, "Vulnerability at +6h\nP(burn) × Asset Value", "magma", 0.0, float(max(vuln_6h.max(), 1.0))),
    ]
    for ax, (data, title, cmap, vmin, vmax) in zip(axes, panels):
        im = ax.imshow(data, cmap=cmap, vmin=vmin, vmax=vmax, origin="upper")
        if "6h" in title and "P(burn) at" in title:
            ax.contour(truth_6h.astype(float), levels=[0.5], colors=["cyan"], linewidths=1.0)
        ax.set_title(title, fontsize=10)
        ax.set_xlabel("col (east)")
        ax.set_ylabel("row (south)")
        fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)

    fig.suptitle(
        "Ensemble Burn Probability & Vulnerability — Simulated Truth Contour (cyan, dev data)",
        fontsize=11.5,
        y=1.02,
    )
    fig.tight_layout()
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out_path


def run_propagation_validation(
    world_npz: pathlib.Path,
    *,
    output_json: pathlib.Path,
    output_fig: pathlib.Path,
    ensemble_k: int = 32,
    n_truth_seeds: int = 5,
    data_provenance: str = "dev",
) -> dict[str, Any]:
    """Validate ensemble burn-probability forecasts against held-out simulated truth."""
    world, weather = load_world(world_npz)
    flammable = np.asarray(world.flammable, dtype=bool)
    assets = np.asarray(world.asset_value, dtype=np.float64)

    ignitions_cases = [
        {"name": "central_west", "rc": [[30, 24]]},
        {"name": "southwest_flank", "rc": [[38, 18]]},
        {"name": "north_ridge", "rc": [[18, 36]]},
    ]

    case_results: list[dict[str, Any]] = []
    agg_by_h: dict[str, dict[str, list[float]]] = {
        str(h): {"iou": [], "f1": [], "brier": []} for h in HORIZONS_STEPS
    }
    plot_bundle: tuple[dict[int, np.ndarray], np.ndarray, np.ndarray] | None = None

    for case in ignitions_cases:
        cname = case["name"]
        ign_rc = case["rc"]
        prob_maps = burn_probability_map(
            world,
            weather,
            ign_rc,
            k=ensemble_k,
            horizons_steps=HORIZONS_STEPS,
            seed_key=f"b5_ens_{cname}",
        )
        # Validate against multiple held-out simulation truth seeds
        per_horizon: dict[str, dict[str, Any]] = {}
        first_truth_6h: np.ndarray | None = None
        for h_step in HORIZONS_STEPS:
            h_ious, h_f1s, h_briers = [], [], []
            for s in range(n_truth_seeds):
                truth_res = rollout(
                    world,
                    weather,
                    ign_rc,
                    n_steps=h_step,
                    seed_key=f"b5_truth_{cname}_s{s}",
                    ensemble_k=1,
                )
                truth_mask = (truth_res.arrival_step[0] >= 0) & (truth_res.arrival_step[0] <= h_step)
                if h_step == 36 and s == 0:
                    first_truth_6h = truth_mask
                m = _binary_metrics(prob_maps[h_step], truth_mask, flammable, threshold=0.5)
                h_ious.append(m["iou"])
                h_f1s.append(m["f1"])
                h_briers.append(m["brier"])
                agg_by_h[str(h_step)]["iou"].append(m["iou"])
                agg_by_h[str(h_step)]["f1"].append(m["f1"])
                agg_by_h[str(h_step)]["brier"].append(m["brier"])

            vuln = prob_maps[h_step] * assets
            per_horizon[str(h_step)] = {
                "horizon_hours": round(h_step * world.step_min / 60.0, 2),
                "iou_mean": round(float(np.mean(h_ious)), 4),
                "f1_mean": round(float(np.mean(h_f1s)), 4),
                "brier_mean": round(float(np.mean(h_briers)), 4),
                "expected_burned_ha": round(float(prob_maps[h_step].sum()), 2),
                "total_expected_asset_exposure": round(float(vuln.sum()), 2),
            }

        if plot_bundle is None and first_truth_6h is not None:
            plot_bundle = (prob_maps, prob_maps[36] * assets, first_truth_6h)

        case_results.append({"case": cname, "ignitions_rc": ign_rc, "horizons": per_horizon})

    summary_by_horizon: dict[str, dict[str, float]] = {}
    for h_step in HORIZONS_STEPS:
        bucket = agg_by_h[str(h_step)]
        summary_by_horizon[f"+{int(h_step * world.step_min // 60)}h"] = {
            "steps": h_step,
            "iou_mean": round(float(np.mean(bucket["iou"])), 4),
            "f1_mean": round(float(np.mean(bucket["f1"])), 4),
            "brier_mean": round(float(np.mean(bucket["brier"])), 4),
        }

    assert plot_bundle is not None
    _plot_maps(plot_bundle[0], plot_bundle[1], plot_bundle[2], output_fig)

    payload: dict[str, Any] = {
        **build_provenance_meta(
            data_provenance=data_provenance,
            seed_info={"ensemble_k": ensemble_k, "n_truth_seeds": n_truth_seeds, "horizons_steps": list(HORIZONS_STEPS)},
            config_obj={"world": world_npz.name, "cases": ignitions_cases},
        ),
        "ground_truth_caveat": "Truth footprints are simulated from the stochastic spread engine using held-out seeds, NOT observed satellite perimeters.",
        "vulnerability_definition": "vulnerability(r, c) = P(burn at horizon) * asset_value(r, c)",
        "world_path": world_npz.name,
        "figure_path": "figures/burn_probability_maps.png",
        "summary_by_horizon": summary_by_horizon,
        "cases": case_results,
    }
    output_json.parent.mkdir(parents=True, exist_ok=True)
    output_json.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload
