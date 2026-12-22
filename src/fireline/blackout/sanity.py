"""Paired block uncertainty and blind wind-response diagnostics."""

import json
import numpy as np
import pandas as pd
from .data import ROOT, RESULTS, TARGETS, load, report
from .filter import observation_model, observations, infer
from .model import Terrain, weather, select, truth
from .reliability import transform
from .studies import replay


def bearing(v):
    return float(np.degrees(np.arctan2(v[1], -v[0])) % 360)


def angle(a, b):
    return abs((a - b + 180) % 360 - 180)


def center(p):
    return np.average(np.indices((64, 64)).reshape(2, -1), axis=1, weights=p)


def paired(losses):
    # Keep each block's complete time series together.
    blocks = np.array(losses).reshape(-1, 2, 8, 8, 8, 8).mean((0, 3, 5)).reshape(2, 64)
    rng = np.random.default_rng(744)
    draws = blocks[:, rng.integers(64, size=(4000, 64))].mean(2)
    means = blocks.mean(1)
    return dict(
        means=means,
        relative=1 - means[1] / means[0],
        ci95=np.percentile(1 - draws[1] / draws[0], [2.5, 97.5]),
        absolute_ci95=np.percentile(draws[0] - draws[1], [2.5, 97.5]),
    )


def main():
    read = lambda key: json.loads((RESULTS / (key + ".json")).read_text())
    kernel, b, rel = map(read, ["kernel", "blackout", "reliability"])
    d = load()
    env = Terrain(d, kernel["model"])
    losses = []
    folds = []
    k = b["seed_info"]["k"]
    for i, c in enumerate(kernel["cuts"]):
        params = select(kernel["grid"], i)
        obs = observation_model(d, c)
        forecasts = [
            infer(env, d, "CAL01", c, obs, params, k, 1600 + c, arm)[0] for arm in ["open", "belief"]
        ]
        y = truth(d, c)
        losses.append([(p[:, 1] - y[:, 1]) ** 2 for p in forecasts])
        fold = rel["folds"][i]
        train = [v for v in kernel["cuts"] if v != c]
        assert train == fold["train"] and c == fold["cut"]
        np.testing.assert_allclose(
            ((transform(forecasts[1], fold["temperature"]) - y) ** 2).mean(0), fold["calibrated"]
        )
        folds.append(
            dict(
                cut=c,
                fit=train,
                temperature=fold["temperature"],
                duration=params["duration"],
                scale=params["scale"],
                north=params["north"],
                emission_counts=obs["counts"],
            )
        )
    estimate = paired(losses)
    np.testing.assert_allclose(estimate["means"], [b["macro_brier"][a][1] for a in ["open", "belief"]])
    df = pd.read_csv(ROOT / "outputs/blind_predictions_all.csv")
    obs = observation_model(d)
    records = []
    for (s, c), g in df.groupby(["scenario_id", "cutoff_step"]):
        wx = weather(d, s, c)
        packets, _ = observations(d, s, c, obs)
        forecast = g[TARGETS].to_numpy()

        def at(w):
            return transform(
                replay(env, s, kernel["chosen"], k, 1600 + c, w, packets, "particle"),
                b["blind_temperature"],
            )

        actual = at(wx)
        np.testing.assert_allclose(forecast, np.floor(actual * 1e8) / 1e8, atol=1e-12, rtol=0)
        opposite = wx.copy()
        opposite[-1, 1] = (opposite[-1, 1] + 180) % 360
        other = at(opposite)
        # Recalibration jointly normalizes all outcomes, so current marginals can change too.
        wind = wx[-1, 1]
        down = (wind + 180) % 360
        effective = (-wind) % 360 if kernel["chosen"]["north"] == -1 else down
        shift = center(actual[:, 3]) - center(other[:, 3])
        front = center(forecast[:, 3]) - center(forecast[:, 0])
        dist = {
            t: dict(
                mean=a.mean(),
                q=np.quantile(a, [0.5, 0.9, 0.99]),
                zero=int((a == 0).sum()),
                one=int((a == 1).sum()),
                hist=np.histogram(a, np.linspace(0, 1, 11))[0],
            )
            for t, a in zip(TARGETS, forecast.T)
        }
        records.append(
            dict(
                scenario=s,
                cut=c,
                wind_from=wind,
                downwind=down,
                effective=effective,
                front=bearing(front),
                offset_cells=np.linalg.norm(front),
                wind_effect=bearing(shift),
                effect_cells=np.linalg.norm(shift),
                physical_error=angle(down, bearing(shift)),
                effective_error=angle(effective, bearing(shift)),
                front_error=angle(down, bearing(front)),
                expected=forecast.sum(0),
                cal_affected=kernel["truth"][kernel["cuts"].index(c)][1],
                distribution=dist,
            )
        )
        print(s, c, round(bearing(shift)), round(effective), flush=True)
    report(
        "release_audit",
        dict(relative_brier=estimate, folds=folds, blind=records),
        dict(filter_base=1600, block_seed=744, draws=4000, block_side=8),
    )


if __name__ == "__main__":
    main()
