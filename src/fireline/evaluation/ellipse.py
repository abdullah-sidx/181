"""Literature diagnostic, separate from the operational spread law."""
import json
import math
from pathlib import Path

import numpy as np
import yaml

from fireline.contracts import World, WeatherSeries, build_results_metadata
from fireline.sim.engine import rollout

ROOT = Path(__file__).resolve().parents[3]


def reference_ratio(midflame_ms):
    """ELMFIRE technical reference, modified Anderson ellipse. Effective midflame mph."""
    if not math.isfinite(midflame_ms) or midflame_ms < 0:
        raise ValueError("Nonnegative finite speed required")
    mph = min(midflame_ms / .44704, 30.)  # reference already saturated beyond this
    return min(8., .936 * math.exp(.1147 * mph) + .461 * math.exp(-.0692 * mph) - .397)


def main():
    config = ROOT / "configs/transfer.yaml"
    assumptions = yaml.safe_load(config.read_text(encoding="utf8"))
    z = np.zeros((64, 64), dtype=np.float32)
    world = World(z, z, z, np.full_like(z, assumptions["fuel_type"], dtype=np.int32),
                  z + assumptions["fuel_load"], z + assumptions["moisture"], z == 0, z)
    n, steps = 32, 20
    report = build_results_metadata(data_provenance="dev", seed_info={"key": "ellipse", "members": n},
                                    config_paths=[config, ROOT / "configs/sim.yaml"])
    report["rows"] = []
    for wind in (0, 2, 4, 6):
        wx = WeatherSeries(*(np.array([v], dtype=np.float32) for v in
                             (wind, 270, assumptions["temp_c"], assumptions["rel_humidity"])))
        masks = rollout(world, wx, [(32, 32)], steps, "ellipse", ensemble_k=n).burned_final
        widths, rates = [], []
        for mask in masks:
            r, c = np.nonzero(mask)
            widths.append((np.ptp(c) + 1) / (np.ptp(r) + 1))
            rates.append((c.max() - 32) * world.cell_size_m / (steps * world.step_min))
        report["rows"].append(dict(wind_ms=wind, reference_lb=reference_ratio(wind),
                                   mean_axis_ratio=float(np.mean(widths)), head_m_min=float(np.mean(rates))))
    # Anderson INT-122, grass model 1 table. A scale comparison only.
    # A synchronous Moore update advances at most one column per interval.
    report["rate_check"] = {
        "source": "Anderson 1982 INT-122, grass group, model 1",
        "wind_mph": 5, "moisture_pct": 8, "reference_chains_hour": 78,
        "reference_m_min": 78 * 20.1168 / 60,
        "axis_ceiling_m_min": world.cell_size_m / world.step_min,
    }
    print(report["rows"])
    (ROOT / "results/physics.json").write_text(json.dumps(report, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
