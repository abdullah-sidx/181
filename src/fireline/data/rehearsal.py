"""Isolated integration fixture. Never reads or writes the organizer directory."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from fireline.agents.policies import GreedyNearestPolicy, StaticRiskPolicy, NoInterventionPolicy
from fireline.agents.runner import run_episode
from fireline.agents.units import instantiate_fleet
from fireline.contracts import World, WeatherSeries, build_results_metadata, load_world, save_world, validate_world
from fireline.data.align import align_raster, compute_slope_aspect
from fireline.data.ingest import load_any
from fireline.planner.policy import RecedingHorizonPolicy
from fireline.sim.engine import burn_probability_map

ROOT = Path(__file__).resolve().parents[3]
RAW = ROOT / "data/raw/core_mock"
CFG = ROOT / "configs/core_mock.yaml"
OUT = ROOT / "scratch/rehearsal"


def make_fixture(world, wx, directory, cfg):
    directory.mkdir(exist_ok=True, parents=True)
    layers = {}
    for role, field in cfg["rasters"].items():
        values = getattr(world, role)
        if role == "moisture":
            values = values * 100
        layers[field] = np.repeat(np.repeat(values[::-1], 2, axis=0), 2, axis=1)
    layers[cfg["rasters"]["elevation"]][2, 3] = np.nan
    np.savez_compressed(directory / "layers.npz", **layers)
    table = pd.DataFrame(dict(minute=np.arange(wx.n_steps) * world.step_min, wind_speed_ms=wx.wind_speed_ms * 3.6,
                              wind_dir_deg=wx.wind_dir_deg, temp_c=wx.temp_c * 1.8 + 32,
                              rel_humidity=wx.rel_humidity * 100))
    table.loc[3, "temp_c"] = np.nan
    table.loc[10, "rel_humidity"] = 999
    table = pd.concat([table, table.iloc[[5]]]).sample(frac=1, random_state=22)
    table.rename(columns=cfg["weather"]).to_csv(directory / "station.csv", index=False, sep=";")


def read_fixture(directory, cfg):
    if not cfg["fixture_only"] or any(n * cfg["cell_m"] != 6400 for n in cfg["shape"]):
        raise ValueError("Fixture extent mismatch")
    source = load_any(directory / "layers.npz").data
    layers = {}
    for role, field in cfg["rasters"].items():
        a = source[field]
        if list(a.shape) != cfg["shape"]:
            raise ValueError("Misregistered raster")
        cat = role in ("flammable", "road_mask", "water_mask", "fuel_type")
        v, _ = align_raster(a.astype(np.int32) if cat else a, kind="categorical" if cat else "continuous",
                            flip_north_south=cfg["south_first"])
        layers[role] = v.astype(bool) if cat and role != "fuel_type" else v
    layers["moisture"] /= 100
    slope, aspect = compute_slope_aspect(layers["elevation"])
    world = World(**layers, slope_rad=slope, aspect_rad=aspect, name="mock", data_provenance="dev")
    raw = load_any(directory / "station.csv").data.rename(columns={v:k for k,v in cfg["weather"].items()})
    table = raw.apply(pd.to_numeric, errors="coerce").drop_duplicates().sort_values("minute")
    if not np.array_equal(table.minute, np.arange(len(table)) * world.step_min):
        raise ValueError("Conflicting or missing time steps")
    table.loc[~table.rel_humidity.between(0, 100), "rel_humidity"] = np.nan
    repairs = {"duplicates": len(raw)-len(table), "weather_imputations": int(table.isna().sum().sum()),
               "missing_elevation": int(np.isnan(source[cfg["rasters"]["elevation"]]).sum())}
    table = table.interpolate(limit_area="inside")
    wx = WeatherSeries(table.wind_speed_ms.to_numpy()/3.6, table.wind_dir_deg.to_numpy(),
                       (table.temp_c.to_numpy()-32)/1.8, table.rel_humidity.to_numpy()/100)
    validate_world(world, wx, require_standard_shape=True)
    return world, wx, repairs


def main():
    cfg = yaml.safe_load(CFG.read_text(encoding="utf8"))
    source, original = load_world(ROOT / "data/processed/world_dev.npz")
    make_fixture(source, original, RAW, cfg)
    mapped, wx, repairs = read_fixture(RAW, cfg)
    path, _ = save_world(mapped, wx, OUT)
    world, wx = load_world(path)
    validate_world(world, wx, require_standard_shape=True)
    for field in cfg["rasters"]:
        np.testing.assert_allclose(getattr(world, field), getattr(source, field), atol=1e-5)
    for field in ("wind_dir_deg", "wind_speed_ms", "temp_c", "rel_humidity"):
        mask = np.ones(wx.n_steps, dtype=bool)
        if field in ("temp_c", "rel_humidity"):
            mask[3 if field == "temp_c" else 10] = False
        np.testing.assert_allclose(getattr(wx,field)[mask], getattr(original,field)[mask], atol=1e-4)
    candidates = np.argwhere(world.flammable)
    start = tuple(map(int, candidates[np.argmin(np.linalg.norm(candidates - [32,32], axis=1))]))
    risk = burn_probability_map(world, wx, [start], k=4, horizons_steps=(6,))[6]
    fleet = instantiate_fleet(world.shape)
    policy_cfg = yaml.safe_load((ROOT / "configs/scenarios.yaml").read_text(encoding="utf8"))["evaluation"]["planner"]
    rows = []
    for policy in [NoInterventionPolicy(), GreedyNearestPolicy(), StaticRiskPolicy(), RecedingHorizonPolicy(**policy_cfg)]:
        episode = run_episode(world=world, weather=wx, ignitions=[start], policy=policy, scenario="mock",
                              seed=22, n_steps=min(48,wx.n_steps), units=fleet)
        rows.append(episode.metrics_dict())
    meta = build_results_metadata(data_provenance="dev", seed_info={"seed":22, "ensemble":4},
                                  config_paths=[CFG, *[ROOT / f"configs/{k}.yaml" for k in ("sim","units_dev/units","scenarios")]])
    meta.update(repairs=repairs, fixture_only=True, source_shape=cfg["shape"], shape=world.shape,
                n_weather=wx.n_steps, ignition=start, expected_area_cells=float(risk.sum()), episodes=rows)
    (ROOT / "results/swap_rehearsal.json").write_text(json.dumps(meta,indent=2),encoding="utf8")
    print(repairs, world.shape, wx.n_steps)


if __name__ == "__main__":
    main()
