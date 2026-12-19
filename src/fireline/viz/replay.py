"""Produce an offline interactive comparison using the evaluation runner itself."""
import json
import sys
from pathlib import Path

import numpy as np
import yaml

from fireline.agents.policies import GreedyNearestPolicy, StaticRiskPolicy
from fireline.agents.runner import run_episode
from fireline.agents.units import instantiate_fleet
from fireline.evaluation.run_eval import SCENARIOS_PATH, FIGURES_DIR, build_scenario_inputs, load_base_world
from fireline.planner.policy import RecedingHorizonPolicy
from fireline.sim.engine import burn_probability_map


def generate(scenario, seed):
    config = yaml.safe_load(SCENARIOS_PATH.read_text(encoding="utf8"))
    params = config["evaluation"]
    steps = params["n_steps"]
    base, _ = load_base_world()
    world, weather, ign, spots = build_scenario_inputs(base, config["scenarios"][scenario], steps)
    risk = burn_probability_map(world, weather, ign, k=16, horizons_steps=(36,), seed_key=f"viz|{scenario}")[36]
    terrain = (world.elevation - world.elevation.min()) / max(float(np.ptp(world.elevation)), 1)
    data = dict(scenario=scenario, seed=seed, provenance=world.data_provenance,
                terrain=(terrain * 100).astype(int).ravel().tolist(),
                risk=(risk * 100).astype(int).ravel().tolist(),
                wind=weather.wind_dir_deg.tolist(), speed=weather.wind_speed_ms.tolist(),
                minutes=world.step_min, runs={})
    fleet = instantiate_fleet(world.shape)
    for count in sorted({len(fleet), max(1, len(fleet) // 2)}):
        data["runs"][count] = {}
        for policy in [RecedingHorizonPolicy(**params["planner"]), GreedyNearestPolicy(), StaticRiskPolicy()]:
            frames = []

            def capture(step, state, units):
                frames.append(dict(step=step, cells="".join(map(str, state.state[0].ravel())),
                                   area=int((state.arrival_step[0] >= 0).sum()),
                                   units=[[u.unit_id, *map(int, u.rc), u.water_left, u.cooldown_left] for u in units]))

            episode = run_episode(world=world, weather=weather, ignitions=ign, spot_ignitions=spots,
                                  policy=policy, seed=seed, n_steps=steps, scenario=scenario,
                                  units=fleet[:count], observe=capture, log_decisions=True)
            assert frames[-1]["area"] == episode.burned_area_ha
            for frame, record in zip(frames, episode.decision_records):
                frame["actions"] = [action["action"] for action in record.actions]
            data["runs"][count][policy.name] = frames
    return data


if __name__ == "__main__":
    payload = generate(sys.argv[1], int(sys.argv[2]))
    html = Path(__file__).with_suffix(".html").read_text(encoding="utf8")
    output = FIGURES_DIR / "replay.html"
    output.write_text(html.replace("/*DATA*/", json.dumps(payload, separators=(",", ":")).replace("<", r"\u003c")), encoding="utf8")
    print(output)
