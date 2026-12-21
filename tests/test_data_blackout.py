import json
import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import average_precision_score, roc_auc_score
from fireline.blackout.data import clean, weather_at, IDS, ROOT, CFG, TARGETS
from fireline.blackout.model import Terrain
from fireline.blackout.filter import infer
from fireline.blackout.forecast import validate, score


def miniature():
    terrain = pd.DataFrame(
        dict(
            cell_id=IDS,
            x_m=np.arange(4096) % 64 * 100,
            y_m=np.arange(4096) // 64 * 100,
            elevation=100.0,
            elevation_unit="m",
            land_cover="grass",
            fuel_density=0.5,
            fuel_moisture=0.2,
        )
    )
    terrain.loc[1, ["elevation_unit", "fuel_density", "fuel_moisture"]] = ["ft", -999, np.nan]
    terrain.loc[2014, "land_cover"] = "rock"
    t, log = clean("terrain", pd.concat([terrain, terrain.iloc[:1]]))
    assert log["duplicates"] == 1 and log["feet_to_m"] == 1
    assert t.elevation[1] == pytest.approx(30.48)
    assert t.fuel_density_missing[1] and t.fuel_moisture_missing[1]
    assert t.fuel_density[1] == 0.5 and t.fuel_moisture[1] == pytest.approx(0.2)
    data = dict(
        terrain=t,
        scenario_catalog=pd.DataFrame(
            [dict(scenario_id="B", initial_ignition_cell="C2015", last_truth_step=72)]
        ),
        resources=None,
        weather=pd.DataFrame(
            [dict(hour=0, wind_speed=4, wind_from_deg=359, temp_c=20, humidity_pct=40)]
        ),
    )
    model = dict(coefficients=[2, -2, 0.04, 0.12, -0.005, 0], intercept=-1)
    return Terrain(data, model), data


def test_late_packet_poison_and_physical_constraints():
    env, d = miniature()
    base = dict(scenario_id="B", packet_id="a", event_step=0, available_step=1)
    wp = dict(**base, wind_speed=36, speed_unit="km/h", wind_from_deg=40, temp_c=21, humidity_pct=37)
    tp = dict(
        **base, source_id="D", cell_id="C2015", thermal_value=95, thermal_unit="pct", quality_hint=0.5
    )
    d["weather_packets"], _ = clean("weather_packets", pd.DataFrame([wp]))
    d["thermal_packets"], _ = clean("thermal_packets", pd.DataFrame([tp]))
    assert d["thermal_packets"].thermal_value[0] == 0.95
    assert d["weather_packets"].wind_speed[0] == 10
    assert weather_at(d["weather_packets"], d["weather"], "B", 0)[0][0, 0] == 4
    model = dict(sources=["D", "E", "F", "G"], emission=np.ones((4, 3, 2, 10)) * 0.1)

    def run():
        return infer(env, d, "B", 6, model, dict(duration=5, scale=0.9, north=1), 9, 28)[0]

    before = run()
    for k in ["thermal_packets", "weather_packets"]:
        x = d[k]
        d[k] = pd.concat(
            [
                x,
                x.assign(
                    available_step=7,
                    packet_id="later",
                    thermal_value=-800,
                    wind_speed=999,
                    wind_from_deg=721,
                    source_id="UNSEEN",
                    index_cell=99999,
                ),
            ]
        )
    after = run()
    assert before.tobytes() == after.tobytes()
    validate(after, env.mask)
    assert not after[2014].any()


def test_direction_wrap_needs_support_and_release_repairs():
    _, d = miniature()
    rows = [
        dict(
            packet_id=str(i),
            scenario_id="B",
            available_step=0,
            event_step=0,
            wind_speed=8,
            wind_from_deg=v,
            temp_c=20,
            humidity_pct=50,
            speed_unit="m/s",
        )
        for i, v in enumerate([39, 40, 41, 400, 721, -999])
    ]
    p, l = clean("weather_packets", pd.DataFrame(rows))
    series, check = weather_at(p, d["weather"], "B", 0)
    assert check == dict(wrapped=1, rejected=1) and series[0, 1] == pytest.approx(40)
    assert l["sentinels"]["wind_from_deg"] == 1
    p = pd.DataFrame(
        dict(
            packet_id=list("abc"),
            event_step=1,
            available_step=2,
            cell_id="C0000",
            thermal_value=[190, -999, None],
            thermal_unit="pct",
        )
    )
    out, l = clean("thermal_packets", p)
    assert l["unusable"] == 2 and out.thermal_value.iloc[0] == 1 and out.saturated.iloc[0]


def test_rank_metrics_and_consistency():
    rng = np.random.default_rng(54)
    y = rng.integers(2, size=4096)
    p = np.round(rng.random(4096), 2)
    m = score(y, p, 8)
    assert m["auc"] == pytest.approx(roc_auc_score(y, p))
    assert m["ap"] == pytest.approx(average_precision_score(y, p))
    for row in [
        [0.8, 0.6, 0, 0],
        [0, 0.5, 0.3, 0.2],
        [0, 0.9, 0.1, 0.4],
        [0, 0, -1, 0],
        [0, 0, 0, np.nan],
    ]:
        with pytest.raises(ValueError):
            validate(np.array([row]), np.array([True]))


def test_historical_groups_are_disjoint():
    k = json.loads((ROOT / "results/kernel.json").read_text())
    groups = [g for fold in k["model"]["validation_groups"] for g in fold]
    assert len(set(groups)) == len(groups) == 120
    assert len(k["cuts"]) == 5
