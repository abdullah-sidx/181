"""10-seed sweep vs B1 + initial decision log generator (S3 deliverable)."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from fireline.agents.policies import GreedyNearestPolicy, NoInterventionPolicy
from fireline.agents.runner import run_episode, write_decision_log
from fireline.contracts import load_world
from fireline.planner.policy import RecedingHorizonPolicy
from tests.fixtures.synthetic_world import make_synthetic_world, make_weather_series

ROOT = Path(__file__).resolve().parents[3]


def run_10seed_sweep(log_dir: Path | None = None) -> dict[str, dict[str, float]]:
    dev_npz = ROOT / "data" / "processed" / "world_dev.npz"
    if dev_npz.exists():
        world, weather = load_world(dev_npz)
    else:
        world = make_synthetic_world()
        weather = make_weather_series(
            n_steps=72, wind_speed_ms=7.5, wind_dir_deg=270.0, wind_shift=True, shift_step=24, shift_dir_deg=195.0
        )

    out_logs = log_dir if log_dir is not None else ROOT / "results" / "decision_logs"
    out_logs.mkdir(parents=True, exist_ok=True)
    ign = [(32, 20)]
    scenario = "wind_shift_s3"
    seeds = list(range(10))

    policies = [
        NoInterventionPolicy(),
        GreedyNearestPolicy(),
        RecedingHorizonPolicy(name="optimised_rh", horizon_steps=12, ensemble_k=8),
    ]

    summary: dict[str, dict[str, float]] = {}
    for pol in policies:
        burned, assets_prot, travel, cont = [], [], [], []
        for s in seeds:
            save_log = (pol.name == "optimised_rh" and s in (0, 1, 2))
            ep = run_episode(
                world=world,
                weather=weather,
                ignitions=ign,
                policy=pol,
                seed=s,
                n_steps=48,
                scenario=scenario,
                log_decisions=save_log,
            )
            burned.append(ep.burned_area_ha)
            assets_prot.append(ep.assets_protected_ratio)
            travel.append(ep.travel_m)
            cont.append(ep.containment_time_min)
            if save_log:
                write_decision_log(ep.decision_records, out_logs / f"{scenario}_{s}.jsonl")

        summary[pol.name] = {
            "burned_ha_mean": float(np.mean(burned)),
            "burned_ha_std": float(np.std(burned)),
            "assets_protected_mean": float(np.mean(assets_prot)),
            "travel_m_mean": float(np.mean(travel)),
            "containment_min_mean": float(np.mean(cont)),
        }
        st = summary[pol.name]
        print(
            f"[sweep] {pol.name:20s} | burned={st['burned_ha_mean']:6.1f}±{st['burned_ha_std']:4.1f} ha "
            f"| assets_prot={st['assets_protected_mean']:.3f} | travel={st['travel_m_mean']:.0f} m "
            f"| containment={st['containment_min_mean']:.0f} min"
        )
    return summary


if __name__ == "__main__":
    run_10seed_sweep()
