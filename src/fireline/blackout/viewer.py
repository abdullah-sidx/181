"""Generate a self-contained map and replay without embedding raw packet tables."""

import json
import base64
import numpy as np
import pandas as pd
from .data import ROOT, RESULTS, load, TARGETS
from .model import Terrain
from .dispatch import apply, stream


def encode(x):
    return base64.b64encode(np.asarray(x, dtype=np.uint8).tobytes()).decode()


def payload():
    read = lambda name: json.loads((RESULTS / f"{name}.json").read_text())
    k, b, core = read("kernel"), read("blackout"), read("core_comparison")
    env = Terrain(load(), k["model"])
    params = k["chosen"]
    env.north_response = params["north"]
    seed = core["seed_info"]["seeds"][0]
    forecasts = {}
    xy = np.indices((64, 64)).reshape(2, -1)
    for (s, c), df in pd.read_csv(ROOT / "outputs/blind_predictions_all.csv").groupby(
        ["scenario_id", "cutoff_step"]
    ):
        audit = b["packets"][f"{s}_{c}"]
        delta = np.average(xy, axis=1, weights=df[TARGETS[3]]) - np.average(
            xy, axis=1, weights=df[TARGETS[0]]
        )
        wind_from = audit["wind"][1]
        downwind = (wind_from + 180) % 360
        forecasts[f"{s}_{c}"] = dict(
            maps=[encode(np.rint(255 * df[t])) for t in TARGETS],
            expected=[float(df[t].sum()) for t in TARGETS],
            wind=audit["wind"],
            compass=[
                downwind,
                (-wind_from) % 360 if params["north"] == -1 else downwind,
                np.degrees(np.arctan2(delta[1], -delta[0])) % 360,
            ],
            offset=float(np.linalg.norm(delta)),
            count=audit["packets"],
            last=audit["max_arrival"],
        )
    twins = {}
    for s, events in core["traces"].items():
        age = env.initial(1, s)
        start = np.full(4096, 255, int)
        stop = np.full(4096, 255, int)
        rng = np.random.default_rng(seed)
        wx = stream(s)
        duration = params["duration"]
        for t, rec in enumerate(events):
            start[age[0] == 0] = t
            stop[(age[0] >= duration) & (stop == 255)] = t
            apply(age, rec["targets"], duration)
            env.spread(age, wx[t], duration, params["scale"], rng)
        start[age[0] == 0] = len(events)
        expected = next(
            r
            for r in core["episodes"]
            if r["scenario"] == s and r["seed"] == seed and r["policy"] == "belief" and r["drop"] == 0
        )
        if int(sum(start != 255)) != expected["burned_area_ha"]:
            raise ValueError("Replay disagrees with experiment")
        twins[s] = dict(
            start=encode(start), stop=encode(stop), events=events, final=expected["burned_area_ha"]
        )
    return dict(cuts=k["cuts"], forecasts=forecasts, twins=twins, seed=seed)


def main():
    template = (ROOT / "src/fireline/blackout/view.html").read_text(encoding="utf-8-sig")
    (ROOT / "figures/blackout.html").write_text(
        template.replace("__PAYLOAD__", json.dumps(payload(), separators=(",", ":"))), encoding="utf8"
    )


if __name__ == "__main__":
    main()
