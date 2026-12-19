"""Unit tests for B-5 burn-probability & vulnerability validation."""

from __future__ import annotations

import json
import pathlib
import sys

import numpy as np

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from fireline.contracts import load_world
from fireline.sim.engine import burn_probability_map


def test_burn_probability_monotonicity_and_bounds() -> None:
    world, weather = load_world(REPO_ROOT / "data" / "processed" / "world_dev.npz")
    pm = burn_probability_map(world, weather, [[30, 24]], k=8, horizons_steps=(6, 18, 36), seed_key="t_b5")
    for h in (6, 18, 36):
        arr = pm[h]
        assert arr.shape == (64, 64)
        assert np.all((arr >= 0.0) & (arr <= 1.0))
        # Non-flammable cells must never burn
        assert np.all(arr[~world.flammable] == 0.0)
    assert np.all(pm[18] >= pm[6] - 1e-6)
    assert np.all(pm[36] >= pm[18] - 1e-6)


def test_ml_propagation_json_and_figure_exist() -> None:
    p = REPO_ROOT / "results" / "ml_propagation.json"
    assert p.exists()
    data = json.loads(p.read_text(encoding="utf-8"))
    for key in ("schema_version", "data_provenance", "generated_at", "git_commit", "seed_info", "config_hash"):
        assert key in data
    assert data["data_provenance"] == "dev"
    assert "simulated" in data["ground_truth_caveat"].lower()
    for h_label in ("+1h", "+3h", "+6h"):
        m = data["summary_by_horizon"][h_label]
        assert 0.0 <= m["iou_mean"] <= 1.0
        assert 0.0 <= m["f1_mean"] <= 1.0
        assert 0.0 <= m["brier_mean"] <= 1.0
    assert (REPO_ROOT / "figures" / "burn_probability_maps.png").exists()
