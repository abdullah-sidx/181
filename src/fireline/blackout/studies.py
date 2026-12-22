"""Matched replay experiments. Truth never enters an estimator."""

import json
import numpy as np
from .data import RESULTS, ROOT, load, report, TARGETS
from .dispatch import Network, stream
from .filter import Filter, observations, observation_model
from .forecast import validate
from .model import Terrain, weather, truth, select, summarize


def grid_step(env, mass, wx, params):
    # States ordered untouched, spent, then active ages from youngest to oldest.
    speed, deg, temp, rh = wx
    rad = np.radians(deg)
    wind = speed * np.array([params["north"] * np.cos(rad), -np.sin(rad)])
    logits = env.static + env.wind * (env.direction @ wind)
    factor = params["scale"] * np.clip(1 + 0.006 * (temp - 25) - 0.003 * (rh - 45), 0.65, 1.35)
    arrival = -np.expm1(-factor * np.logaddexp(0, logits))
    chance = mass[2:].sum(0)[:, None] * arrival
    hazard = -np.log1p(-chance[env.valid].clip(0, 1 - 1e-15))
    total = np.bincount(env.dest[env.valid], hazard, minlength=4096)
    new = mass[0] * (-np.expm1(-total))
    return np.vstack([mass[0] - new, mass[1] + mass[-1], new, mass[2:-1]])


def grid(env, s, params, wx, packets):
    mass = np.zeros((params["duration"] + 2, 4096))
    mass[0] = 1
    mass[0, env.start[s]] = 0
    mass[2, env.start[s]] = 1
    for t, w in enumerate(wx):
        if t in packets:
            idx, logs, trust, _ = packets[t]
            update = np.zeros((4096, 3))
            np.add.at(update, idx, logs * trust[:, None])
            likelihood = np.exp(update.T)
            mass[:2] *= likelihood[:2]
            mass[2:] *= likelihood[2]
            mass /= mass.sum(0)
        if t < len(wx) - 1:
            mass = grid_step(env, mass, w, params)
    safe = mass[0]
    affected = 1 - safe
    out = [np.minimum(affected, mass[2:].sum(0)), affected]
    for h in range(1, 7):
        mass = grid_step(env, mass, wx[-1], params)
        if h in (3, 6):
            out.append(safe - mass[0])
    return np.column_stack(out).clip(0, 1)


def replay(env, s, params, k, seed, wx, packets, arm):
    if arm == "grid":
        return grid(env, s, params, wx, packets)
    f = Filter(env, s, params, k, seed)
    for t, w in enumerate(wx):
        if arm == "particle":
            f.update(packets.get(t))
        if t < len(wx) - 1:
            f.step(w)
    if arm == "smoother":
        # Single ignition per cell makes the terminal ages a lossless path encoding.
        # Reconstruct each past state and condition the whole trajectory in one batch.
        for t, (idx, log, weight, _) in packets.items():
            age = f.age[:, idx] - (len(wx) - 1 - t)
            state = np.where(age < 0, 0, np.where(age < f.duration, 2, 1))
            ll = log[np.arange(len(idx)), state] * weight
            np.add.at(f.logw.T, f.tile[idx], 0.95 * ll.T)
    return f.forecast(wx[-1])


def twin(env, d, obs, params, s, seed, cut, shift, delta):
    net = Network(d, s, obs, seed)
    wx = stream(s)[: cut + 6].copy()
    wx[shift:, 1] = (wx[shift:, 1] + delta) % 360
    env.north_response = params["north"]
    rng = np.random.default_rng(seed)
    age = env.initial(1, s)
    duration = params["duration"]
    for t in range(cut + 6):
        if t <= cut:
            net.emit(t, age[0], duration)
        if t == cut:
            y = summarize(age[0], duration)
        env.spread(age, wx[t], duration, params["scale"], rng)
        if t + 1 in (cut + 3, cut + 6):
            y.append((age[0] >= 0) & ~y[1])
    return net.frame.assign(thermal_value=net.v), wx[: cut + 1], np.column_stack(y).astype(float)


def main():
    d = load()
    kernel = json.loads((RESULTS / "kernel.json").read_text())
    env = Terrain(d, kernel["model"])
    obs = observation_model(d)
    records = []
    cache = {}
    arms = ["particle", "smoother", "grid"]

    def compare(s, c, params, k, seed, wx, packets, y, **meta):
        scores = {}
        for arm in arms:
            p = replay(env, s, params, k, seed, wx, packets, arm)
            validate(p, env.mask)
            scores[arm] = np.mean((p - y) ** 2, axis=0)
            cache[f"{arm}_{len(records)}"] = p
        cache[f"truth_{len(records)}"] = y
        records.append(dict(scenario=s, cut=c, seed=seed, brier=scores, **meta))

    for i, c in enumerate(kernel["cuts"]):
        s = "CAL01"
        packets, _ = observations(d, s, c, observation_model(d, c))
        compare(
            s,
            c,
            select(kernel["grid"], i),
            96,
            1600 + c,
            weather(d, s, c),
            packets,
            truth(d, c),
            kind="cal",
        )
    for j in range(24):
        seed = 6200 + j
        s = ["BLIND01", "BLIND02"][j % 2]
        c = 42
        shift = [18, 36, 44][j // 2 % 3]
        delta = [-120, -60, 60, 120][j // 6]
        params = kernel["chosen"]
        frame, wx, y = twin(env, d, obs, params, s, seed, c, shift, delta)
        packets, _ = observations(dict(thermal_packets=frame), s, c, obs)
        compare(
            s,
            c,
            params,
            32,
            seed + 8000,
            wx,
            packets,
            y,
            kind="twin",
            shift=shift,
            degrees=delta,
            world_seed=seed,
        )
    summary = {
        kind: {a: float(np.mean([r["brier"][a] for r in records if r["kind"] == kind])) for a in arms}
        for kind in ["cal", "twin"]
    }
    winner = min(arms, key=lambda a: sum(row[a] for row in summary.values()))
    report(
        "estimators",
        dict(targets=TARGETS, summary=summary, selected=winner, records=records),
        dict(cal_particles=96, twin_particles=32, world_start=6200),
    )
    (ROOT / "scratch").mkdir(exist_ok=True)
    np.savez_compressed(ROOT / "scratch/study_arrays.npz", **cache)
    print(summary, winner)
    from .stress import main as stress

    stress()
    from .reliability import main as reliability

    reliability()
    from .transition_control import main as control

    control()
    from .failures import main as failures

    failures()
    from .sanity import main as sanity

    sanity()
    from .invent_stress import main as invent_stress

    invent_stress()
    from .wind_test import main as wind_test

    wind_test()


if __name__ == "__main__":
    main()
