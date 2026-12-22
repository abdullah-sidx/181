"""Isolate forecast wind convention from reconstruction using common random draws."""

import copy
import json
import numpy as np
from .data import RESULTS, TARGETS, load, report
from .filter import Filter, observations, observation_model
from .forecast import validate
from .model import Terrain, weather, truth, select
from .studies import twin
from .reliability import transform


def paired(f, wind):
    standard = copy.copy(f)
    standard.age = f.age.copy()
    standard.rng = copy.deepcopy(f.rng)
    original = f.forecast(wind)
    prior = f.env.north_response
    try:
        f.env.north_response = 1
        other = standard.forecast(wind)
    finally:
        f.env.north_response = prior
    np.testing.assert_array_equal(original[:, :2], other[:, :2])
    return original, other


def main():
    read = lambda key: json.loads((RESULTS / (key + ".json")).read_text())
    d = load()
    k, b, r, study = map(read, ["kernel", "blackout", "reliability", "estimators"])
    env = Terrain(d, k["model"])
    obs = observation_model(d)
    records = []
    differences = []
    for case in study["records"]:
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
        f = Filter(env, s, params, n, case["seed"])
        for t, w in enumerate(wx):
            f.update(packets.get(t))
            if t < c:
                f.step(w)
        baseline, physical = paired(f, wx[-1])
        np.testing.assert_allclose(np.mean((baseline - y) ** 2, 0), case["brier"]["particle"])
        outcomes = {}
        losses = []
        for arm, p in [
            ("skeleton", baseline),
            ("standard", physical),
            ("mixture", (baseline + physical) / 2),
        ]:
            p = transform(p, temp)
            validate(p, env.mask)
            loss = (p - y) ** 2
            losses.append(loss)
            outcomes[arm] = loss.mean(0)
        if case["kind"] == "cal":
            np.testing.assert_allclose(outcomes["skeleton"], r["folds"][i]["calibrated"])
            differences.append(np.array(losses).reshape(3, 8, 8, 8, 8, 4).mean((2, 4, 5)).reshape(3, 64))
        records.append(dict(kind=case["kind"], scenario=s, cut=c, seed=case["seed"], brier=outcomes))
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
        "wind_test",
        dict(targets=TARGETS, summary=summary, records=records),
        dict(bootstrap=829, draws=len(draw)),
    )


if __name__ == "__main__":
    main()
