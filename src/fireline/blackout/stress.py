"""Paired perturbations of the chosen estimator on the same synthetic worlds."""

import json
import numpy as np
from .data import RESULTS, TARGETS, load, report
from .studies import Terrain, twin, replay, observations, observation_model, validate


def main():
    d = load()
    kernel = json.loads((RESULTS / "kernel.json").read_text())
    study = json.loads((RESULTS / "estimators.json").read_text())
    env = Terrain(d, kernel["model"])
    obs = observation_model(d)
    wrong = dict(obs, emission=0.65 * obs["emission"] + 0.35 * obs["emission"][..., ::-1])
    rows = []
    for case in study["records"]:
        if case["kind"] != "twin":
            continue
        s, c, seed = case["scenario"], case["cut"], case["world_seed"]
        params = kernel["chosen"]
        frame, wx, y = twin(env, d, obs, params, s, seed, c, case["shift"], case["degrees"])
        west = frame.index_cell % 64 < 32
        # Alternating half-grid outages, excluding packets before computing trust.
        outage = frame[west == (frame.event_step // 8 % 2 == 0)]
        biased = wx.copy()
        biased[-1, 1] += 90
        scores = {"matched": case["brier"]["particle"]}
        for arm, data, model, w in [
            ("rotated_forecast", frame, obs, biased),
            ("sensor_bias", frame, wrong, wx),
            ("sector_outage", outage, obs, wx),
            ("combined", outage, wrong, biased),
        ]:
            packets, _ = observations(dict(thermal_packets=data), s, c, model)
            p = replay(
                env,
                s,
                params,
                study["seed_info"]["twin_particles"],
                case["seed"],
                w,
                packets,
                "particle",
            )
            validate(p, env.mask)
            scores[arm] = ((p - y) ** 2).mean(0)
        rows.append(dict(world_seed=seed, brier=scores))
    rng = np.random.default_rng(912)
    idx = rng.integers(len(rows), size=(2000, len(rows)))
    summary = {}
    for arm in rows[0]["brier"]:
        raw = np.array([r["brier"][arm] for r in rows])
        diff = raw - np.array([r["brier"]["matched"] for r in rows])
        summary[arm] = dict(
            mean=raw.mean(0), delta=diff.mean(), ci95=np.percentile(diff[idx].mean((1, 2)), [2.5, 97.5])
        )
        print(arm, raw.mean(), diff.mean())
    report(
        "stress",
        dict(
            targets=TARGETS,
            summary=summary,
            records=rows,
            design=dict(rotation_deg=90, inverted_mass=0.35, sector_steps=8),
        ),
        dict(resamples=len(idx), bootstrap=912),
    )


if __name__ == "__main__":
    main()
