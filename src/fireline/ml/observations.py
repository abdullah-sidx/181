"""Independent, coarse transfer check. Input is yesterday's mask and measured terrain only."""
import json
from pathlib import Path

import numpy as np
import yaml
from sklearn.metrics import average_precision_score
from scipy.ndimage import maximum_filter

from fireline.contracts import World, WeatherSeries, build_results_metadata
from fireline.data.align import compute_slope_aspect
from fireline.sim.engine import rollout

ROOT = Path(__file__).resolve().parents[3]
CONFIG = ROOT / "configs/transfer.yaml"
DATA = ROOT / "data/processed/ndws_test_subset.npz"


def forecast(elevation, previous, cfg, index):
    shape = previous.shape
    slope, aspect = compute_slope_aspect(elevation, cell_size_m=1000)
    world = World(elevation, slope, aspect, np.full(shape, cfg["fuel_type"], dtype=np.int32),
                  np.full(shape, cfg["fuel_load"], dtype=np.float32),
                  np.full(shape, cfg["moisture"], dtype=np.float32),
                  np.ones(shape, dtype=bool), np.zeros(shape, dtype=np.float32), cell_size_m=1000)
    wx = WeatherSeries(**{key: np.array([cfg[key]], dtype=np.float32) for key in
                          ("wind_speed_ms", "wind_dir_deg", "temp_c", "rel_humidity")})
    return rollout(world, wx, previous == 1, int(1440 / world.step_min),
                   f"ndws-test|{index}", ensemble_k=cfg["ensemble"]).burn_prob


def score(previous, today, prob):
    valid = (previous == 0) & np.isin(today, [0, 1])
    y, p = today[valid], prob[valid]
    # Exclude cells already burning, making persistence the all-negative baseline.
    near = maximum_filter((previous == 1).astype(float), size=(1, 3, 3), mode="constant")[valid]
    return {
        "eligible_cells": int(y.size), "new_detections": int(y.sum()),
        "prevalence": float(y.mean()), "brier": float(np.mean((y - p)**2)),
        "persistence_brier": float(np.mean(y**2)),
        "average_precision": float(average_precision_score(y, p)),
        "neighbor_average_precision": float(average_precision_score(y, near)),
        "calibration": [{"count": int(mask.sum()), "forecast": float(p[mask].mean()),
                         "observed": float(y[mask].mean())}
                        for mask in [p == 0, (p > 0) & (p <= .25), (p > .25) & (p <= .5), p > .5] if mask.any()]
    }


def main():
    cfg = yaml.safe_load(CONFIG.read_text(encoding="utf8"))
    with np.load(DATA, allow_pickle=False) as data:
        prev, z = data["PrevFireMask"], data["elevation"]
        assert len(prev) == cfg["sample_size"]
        prob = np.stack([forecast(elev, mask, cfg, i) for i, (elev, mask) in enumerate(zip(z, prev))])
        truth = data["FireMask"]
    result = build_results_metadata(data_provenance="dev", seed_info={"prefix": "ndws-test", "k": cfg["ensemble"]},
                                    config_paths=[CONFIG, ROOT / "configs/sim.yaml", DATA])
    result.update(source="Huot et al. Next Day Wildfire Spread / TheRootOf3, first test patches",
                  patches=len(prev), cell_m=1000, **score(prev, truth, prob))
    print(result)
    (ROOT / "results/observations.json").write_text(json.dumps(result, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
