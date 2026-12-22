"""Fixed wind hypotheses through reconstruction and rollout, never fitted on blind outcomes."""

from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
import json
import numpy as np
from .data import RESULTS, TARGETS, load, report
from .filter import observations, observation_model
from .forecast import validate
from .model import Terrain, weather, truth, select
from .studies import twin, replay
from .reliability import transform

# (north component sign, angle multiplier, clockwise offset in degrees)
ARMS = dict(
    skeleton=(-1, 1, 0),
    standard=(1, 1, 0),
    flip_x=(1, -1, 0),
    swap_from_to=(1, 1, 180),
    math_from=(1, -1, 90),
    minus10=(-1, 1, -10),
    plus10=(-1, 1, 10),
)


def eligible(summary, arm):
    return arm != "skeleton" and all(
        summary[kind][arm]["delta"] < 0 and summary[kind][arm]["ci95"][1] < 0 for kind in ("cal", "twin")
    )


def convention(arm, wx, params):
    sign, mul, offset = ARMS[arm]
    w = wx.astype(float, copy=True)
    if mul != 1 or offset:
        w[:, 1] = (mul * w[:, 1] + offset) % 360
    return w, dict(params, north=sign)


@lru_cache(maxsize=1)
def inputs():
    read = lambda name: json.loads((RESULTS / (name + ".json")).read_text())
    d = load()
    k, b, r, study = map(read, ["kernel", "blackout", "reliability", "estimators"])
    return d, k, b, r, study, Terrain(d, k["model"]), observation_model(d)


def trial(case):
    d, k, b, r, study, env, obs = inputs()
    s, c = case["scenario"], case["cut"]
    if case["kind"] == "cal":
        i = k["cuts"].index(c)
        params = select(k["grid"], i)
        temp = r["folds"][i]["temperature"]
        wx = weather(d, s, c)
        packets, _ = observations(d, s, c, observation_model(d, c))
        y = truth(d, c)
        n = b["seed_info"]["k"]
    else:
        params = k["chosen"]
        temp = b["blind_temperature"]
        n = study["seed_info"]["twin_particles"]
        frame, wx, y = twin(
            env, d, obs, params, s, case["world_seed"], c, case["shift"], case["degrees"]
        )
        packets, _ = observations({"thermal_packets": frame}, s, c, obs)
    outcomes = {}
    losses = []
    for arm in ARMS:
        w, config = convention(arm, wx, params)
        raw = replay(env, s, config, n, case["seed"], w, packets, "particle")
        if arm == "skeleton":
            np.testing.assert_allclose(((raw - y) ** 2).mean(0), case["brier"]["particle"])
        p = transform(raw, temp)
        validate(p, env.mask)
        loss = (p - y) ** 2
        losses.append(loss)
        outcomes[arm] = loss.mean(0)
    blocks = None
    if case["kind"] == "cal":
        np.testing.assert_allclose(outcomes["skeleton"], r["folds"][i]["calibrated"])
        blocks = (
            np.array(losses).reshape(len(ARMS), 8, 8, 8, 8, 4).mean((2, 4, 5)).reshape(len(ARMS), 64)
        )
    return dict(kind=case["kind"], scenario=s, cut=c, seed=case["seed"], brier=outcomes), blocks


def main():
    cases = json.loads((RESULTS / "estimators.json").read_text())["records"]
    records, differences = [], []
    with ProcessPoolExecutor(max_workers=3) as pool:
        for rec, blocks in pool.map(trial, cases):
            records.append(rec)
            if blocks is not None:
                differences.append(blocks)
    rng = np.random.default_rng(829)
    summary = {}
    for kind in ["cal", "twin"]:
        selected = [x for x in records if x["kind"] == kind]
        arms = list(selected[0]["brier"])
        m = np.stack([[x["brier"][a] for x in selected] for a in arms])
        unit = np.mean(differences, 0) if kind == "cal" else m.mean(2)
        draw = rng.integers(unit.shape[1], size=(3000, unit.shape[1]))
        delta = unit - unit[0]
        summary[kind] = {
            a: dict(
                mean=m[i].mean(),
                targets=m[i].mean(0),
                delta=delta[i].mean(),
                ci95=np.percentile(delta[i, draw].mean(1), [2.5, 97.5]),
            )
            for i, a in enumerate(arms)
        }
        print(kind, {a: summary[kind][a]["mean"] for a in arms}, flush=True)
    report(
        "wind_conventions",
        dict(
            arms=ARMS,
            targets=TARGETS,
            summary=summary,
            records=records,
            eligible=[a for a in ARMS if eligible(summary, a)],
        ),
        dict(bootstrap=829, draws=len(draw), block_side=8),
    )


if __name__ == "__main__":
    main()
