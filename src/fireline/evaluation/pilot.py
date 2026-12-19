"""Prespecified tuning set. Compare delay, assignment and preemption choices without test seeds."""
import json
from concurrent.futures import ProcessPoolExecutor

import yaml

from fireline.agents.runner import run_episode
from fireline.contracts import build_results_metadata
from fireline.evaluation.run_eval import (
    SCENARIOS_PATH, SIM_CONFIG_PATH, UNITS_CONFIG_PATH, RESULTS_DIR, load_base_world, build_scenario_inputs,
)
from fireline.planner.policy import RecedingHorizonPolicy


def main():
    cfg = yaml.safe_load(SCENARIOS_PATH.read_text(encoding="utf8"))
    ev = cfg["evaluation"]
    seeds = ev["pilot_seeds"]
    assert max(seeds) < ev["seed_start"]
    base, _ = load_base_world()
    variants = {"full": {}, "no_delay": {"discount_delay": False},
                "greedy": {"use_hungarian": False}, "direct": {"allow_preemptive": False}}
    report = build_results_metadata(data_provenance=base.data_provenance, seed_info={"seeds": seeds},
                                    config_paths=[SCENARIOS_PATH, SIM_CONFIG_PATH, UNITS_CONFIG_PATH])
    with ProcessPoolExecutor(max_workers=5) as pool:
        for key, params in variants.items():
            jobs = []
            for scenario, sc in cfg["scenarios"].items():
                world, wx, ign, spots = build_scenario_inputs(base, sc, ev["n_steps"])
                policy = RecedingHorizonPolicy(**ev["planner"], **params)
                jobs.extend(pool.submit(run_episode, world=world, weather=wx, ignitions=ign, policy=policy,
                                        seed=seed, scenario=scenario, n_steps=ev["n_steps"], spot_ignitions=spots)
                            for seed in seeds)
            rows = [job.result().metrics_dict() for job in jobs]
            report[key] = {"episodes": rows, "mean_ha": sum(r["burned_area_ha"] for r in rows) / len(rows)}
            print(key, report[key]["mean_ha"], flush=True)
    # Confirm only the pilot winner on disjoint validation seeds before locking dispatch.
    winner = min(variants, key=lambda k: report[k]["mean_ha"])
    valid = list(range(200, 212))
    assert set(valid).isdisjoint(seeds) and max(valid) < ev["seed_start"]
    report["seed_info"]["validation"] = valid
    report["confirmation"] = {}
    with ProcessPoolExecutor(max_workers=5) as pool:
        for key in dict.fromkeys(("full", winner)):
            jobs = []
            for scenario, sc in cfg["scenarios"].items():
                world, wx, ign, spots = build_scenario_inputs(base, sc, ev["n_steps"])
                policy = RecedingHorizonPolicy(**ev["planner"], **variants[key])
                jobs.extend(pool.submit(run_episode, world=world, weather=wx, ignitions=ign, policy=policy,
                                        seed=seed, scenario=scenario, n_steps=ev["n_steps"], spot_ignitions=spots)
                            for seed in valid)
            rows = [job.result().metrics_dict() for job in jobs]
            report["confirmation"][key] = {"episodes": rows, "mean_ha": sum(r["burned_area_ha"] for r in rows) / len(rows)}
            print(key, report["confirmation"][key]["mean_ha"], flush=True)
    (RESULTS_DIR / "pilot.json").write_text(json.dumps(report, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
