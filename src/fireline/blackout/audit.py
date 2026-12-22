"""Independent operational replay with fixed calibration and poisoned future arrivals."""

import hashlib
import json
import numpy as np
import pandas as pd
from .data import ROOT, RESULTS, TARGETS, circular, report, load
from .model import Terrain, truth, select
from .filter import Filter, infer, observation_model
from .reliability import transform
from .forecast import score, validate, frame


def prior(env, d, cut, params, k):
    # This arm reads no packets. The reference table supplies six steps per hour.
    f = Filter(env, "CAL01", params, k, 1600 + cut)
    hourly = {}
    for h, g in d["weather"].groupby("hour"):
        hourly[h] = np.array(
            [
                g.wind_speed.median(),
                circular(g.wind_from_deg),
                g.temp_c.median(),
                g.humidity_pct.median(),
            ]
        )
    for t in range(cut):
        f.step(hourly[t // 6])
    return f.forecast(hourly[cut // 6])


def poison(d, scenario, cut):
    fake = dict(d)
    for name in ["thermal_packets", "weather_packets"]:
        data = d[name]
        extra = data[data.scenario_id == scenario].iloc[:64].copy()
        extra["event_step"] = 0
        extra["available_step"] = cut + 1
        extra["packet_id"] = ["poison-" + str(i) for i in range(len(extra))]
        if name == "thermal_packets":
            extra["source_id"] = "impossible"
            extra["thermal_value"] = -888.0
            extra["index_cell"] = 99999
        else:
            extra["wind_from_deg"] = 721.0
            extra["wind_speed"] = 999.0
            extra["temp_c"] = 500.0
        fake[name] = pd.concat([data, extra], ignore_index=True)
    return fake


def main():
    d = load()
    kernel = json.loads((RESULTS / "kernel.json").read_text())
    results = json.loads((RESULTS / "blackout.json").read_text())
    k = results["seed_info"]["k"]
    env = Terrain(d, kernel["model"])
    obs = observation_model(d)
    control, proof = [], []
    for row in d["checkpoints"].itertuples():
        c, s = row.cutoff_step, row.scenario_id
        if s == "CAL01":
            choice = select(kernel["grid"], kernel["cuts"].index(c))
            p = prior(env, d, c, choice, k)
            y = truth(d, c)
            control.append(
                dict(
                    cutoff_step=c,
                    scores={key: score(y[:, i], p[:, i], 150) for i, key in enumerate(TARGETS)},
                )
            )
            continue
        config = (s, c, obs, kernel["chosen"], k, 1600 + c)
        a, _ = infer(env, d, *config)
        b, _ = infer(env, poison(d, s, c), *config)
        validate(a, env.mask)
        if a.tobytes() != b.tobytes():
            raise AssertionError("A delayed packet changed a probability")
        b = transform(b, results["blind_temperature"])
        validate(b, env.mask)
        csv = frame(s, c, b).to_csv(index=False, float_format="%.8f", lineterminator="\n", header=False)
        expected = (ROOT / "outputs" / f"blind_predictions_{s}.csv").read_bytes()
        if csv.encode() not in expected:
            raise AssertionError("Replay differs from exported checkpoint")
        proof.append(
            dict(
                scenario=s,
                cutoff_step=c,
                raw_equal=True,
                export_equal=True,
                probability_sha256=hashlib.sha256(a.tobytes()).hexdigest(),
            )
        )
        print("Poison replay matched", s, c, flush=True)
    report(
        "causality",
        dict(
            proof=proof,
            reference_only=control,
            rock_cells=np.flatnonzero(~env.mask),
            reference_brier=[np.mean([x["scores"][t]["brier"] for x in control]) for t in TARGETS],
        ),
        dict(filter_base=1600, k=k, bootstrap=482, reps=150),
    )


if __name__ == "__main__":
    main()
