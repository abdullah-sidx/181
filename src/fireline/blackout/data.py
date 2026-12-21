"""Release ingestion. No temporal filling of delayed packets during cleaning."""

import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd
import yaml
from scipy.ndimage import convolve
from fireline.contracts import World, WeatherSeries, save_world, build_results_metadata
from fireline.data.align import compute_slope_aspect

ROOT = Path(__file__).resolve().parents[3]
CONFIGS = [ROOT / "configs" / x for x in ("data_mapping.yaml", "units.yaml")]
CFG, UNITS = [yaml.safe_load(p.read_text(encoding="utf8"))["blackout"] for p in CONFIGS]
A = CFG["assumptions"]
TARGETS = CFG["targets"]
CACHE = ROOT / "data/processed/blackout"
RESULTS = ROOT / "results"
IDS = np.array([f"C{i:04d}" for i in range(4096)])


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def report(name, payload, seeds, directory=RESULTS):
    directory.mkdir(exist_ok=True, parents=True)
    out = build_results_metadata(data_provenance="core", seed_info=seeds, config_paths=CONFIGS)
    out.update(archive_sha256=CFG["sha256"], **payload)
    (directory / (name + ".json")).write_text(
        json.dumps(out, indent=2, allow_nan=False, default=lambda x: x.tolist()) + "\n", encoding="utf8"
    )


def extract():
    archive = ROOT / CFG["archive"]
    if not archive.exists():
        inventory = json.loads((RESULTS/"data_quality_report.json").read_text(encoding="utf8"))
        files = [(name, ROOT/"data/raw"/group/(name+".csv"))
                 for group in ("core", "bonus") for name in CFG[group]]
        for name,path in files:
            if not path.is_file() or digest(path)!=inventory["files"][name]["sha256"]:
                raise ValueError(f"Missing or changed organizer input {name}. See data/README.md")
        yield from files
        return
    if digest(archive) != CFG["sha256"]:
        raise ValueError("Unexpected release checksum")
    with ZipFile(archive) as z:
        for group in ("core", "bonus"):
            folder = ROOT / "data/raw" / group
            folder.mkdir(exist_ok=True, parents=True)
            for key in CFG[group]:
                filename = key + ".csv"
                raw = z.read(("core_reference/" if group == "core" else "") + filename)
                path = folder / filename
                if path.exists() and path.read_bytes() != raw:
                    raise ValueError(f"Source mismatch {filename}")
                path.write_bytes(raw)
                yield key, path


def angle(x):
    return (x + 180) % 360 - 180


def circular(x):
    return np.degrees(np.angle(np.mean(np.exp(1j * np.radians(x))))) % 360


def weather_at(packets, baseline, scenario, cutoff):
    # Directions are resolved after filtering so later arrivals cannot change earlier forecasts.
    p = available(packets, scenario, cutoff)
    values, counts = [], {"wrapped": 0, "rejected": 0}
    by_step = dict(tuple(p.groupby("event_step")))
    for t in range(cutoff + 1):
        if t in by_step:
            g = by_step[t]
            dirs = g.wind_from_deg.dropna().to_numpy()
            valid = dirs[(dirs >= 0) & (dirs < 360)]
            bad = dirs[(dirs < 0) | (dirs >= 360)]
            if len(valid) >= 3:
                good = bad[np.abs(angle(bad - circular(valid))) <= A["wrap_tolerance_deg"]]
                counts["wrapped"] += len(good)
                valid = np.r_[valid, good % 360]
                counts["rejected"] += len(bad) - len(good)
            else:
                counts["rejected"] += len(bad)
            obs = [
                g.wind_speed.median() if g.wind_speed.notna().any() else np.nan,
                circular(valid) if len(valid) else np.nan,
                g.temp_c.dropna().median(),
                g.humidity_pct.dropna().median(),
            ]
        else:
            obs = [np.nan] * 4
        if values:
            prior = values[-1]
        else:
            b = baseline[baseline.hour == A["hour_zero_step"]]
            prior = [
                b.wind_speed.median(),
                circular(b.wind_from_deg),
                b.temp_c.median(),
                b.humidity_pct.median(),
            ]
        values.append(np.where(np.isfinite(obs), obs, prior))
    return np.asarray(values), counts


def available(df, scenario, cutoff):
    p = df.loc[(df.available_step <= cutoff) & (df.scenario_id == scenario)].copy()
    if (p.event_step > p.available_step).any():
        raise ValueError("Observation predates measurement")
    return p.sort_values(["event_step", "available_step", "packet_id"])


def repair_terrain(t, log):
    t = t.sort_values("cell_id").reset_index(drop=True)
    if not (
        np.array_equal(t.cell_id, IDS)
        and np.array_equal(t.x_m, np.arange(4096) % 64 * 100)
        and np.array_equal(t.y_m, np.arange(4096) // 64 * 100)
    ):
        raise ValueError("Terrain registration")
    assert set(t.elevation_unit) <= {"m", "ft"}
    feet = t.elevation_unit == "ft"
    log["feet_to_m"] = int(feet.sum())
    t.loc[feet, "elevation"] *= 0.3048
    t["elevation_unit"] = "m"
    for k in ("fuel_density", "fuel_moisture"):
        miss = t[k].isna()
        t[k + "_missing"] = miss
        log[k + "_imputed"] = int(miss.sum())
        for cover in t.land_cover.unique():
            same = t.land_cover == cover
            v = t[k].where(same).to_numpy().reshape(64, 64)
            smooth = lambda x: convolve(x.astype(float), np.ones((5, 5)), mode="constant").ravel()
            count = smooth(np.isfinite(v))
            estimate = smooth(np.nan_to_num(v)) / np.maximum(count, 1)
            fill = np.where(count, estimate, np.nanmedian(v))
            t.loc[miss & same, k] = fill[miss & same]
    return t


def clean(key, df):
    d = df.drop_duplicates().copy()
    log = dict(
        rows=len(df),
        duplicates=len(df) - len(d),
        unique_rows=len(d),
        missing={k: int(v) for k, v in d.isna().sum().items() if v},
        sentinels={k: int(v) for k, v in (d == CFG["sentinel"]).sum().items() if v},
    )
    d = d.replace(CFG["sentinel"], np.nan)
    if "packet_id" in d:
        assert d.packet_id.is_unique and (d.available_step >= d.event_step).all()
    if key == "terrain":
        d = repair_terrain(d, log)
    if key == "historical_transitions":
        d["moisture_missing"] = d.moisture.isna().astype(int)  # medians fitted inside folds
    if key == "resources":
        assert list(d.columns) == UNITS["columns"] and d.start_cell.isin(IDS).all()
        d["cells_per_step"] = d.speed_m_per_min * UNITS["step_minutes"] / UNITS["cell_metres"]
        d["cooldown_steps"] = np.ceil(d.cooldown_min / UNITS["step_minutes"]).astype(int)
    if key == "thermal_packets":
        assert set(d.thermal_unit) <= {"fraction", "pct"}
        pct = d.thermal_unit == "pct"
        log["pct_to_fraction"] = int(pct.sum())
        d["thermal_value"] = d.thermal_value.astype(float)
        d.loc[pct, "thermal_value"] /= 100
        d["thermal_unit"] = "fraction"
        d["saturated"] = d.thermal_value > 1
        log["saturated"] = int(d.saturated.sum())
        d["thermal_value"] = d.thermal_value.clip(0, 1)
        log["unusable"] = int(d.thermal_value.isna().sum())
        d = d.dropna(subset=["thermal_value"])
        d["index_cell"] = d.cell_id.str[1:].astype(int)
    if "wind_speed" in d:
        assert set(d.speed_unit) <= {"km/h", "m/s"}
        km = d.speed_unit == "km/h"
        log["kmh_to_ms"] = int(km.sum())
        d["wind_speed"] = d.wind_speed.astype(float)
        d.loc[km, "wind_speed"] /= 3.6
        d["speed_unit"] = "m/s"
        for col, lo, hi in [
            ("wind_speed", 0, A["max_wind_ms"]),
            ("temp_c", *A["temperature_range"]),
            ("humidity_pct", 0, 100),
        ]:
            invalid = d[col].notna() & ~d[col].between(lo, hi)
            log[col + "_invalid"] = int(invalid.sum())
            d.loc[invalid, col] = np.nan
            d[col + "_missing"] = d[col].isna()
        if key == "weather":
            log["hour_median_fills"] = int(d.wind_speed.isna().sum())
            d.wind_speed = d.wind_speed.fillna(d.groupby("hour").wind_speed.transform("median"))
    log["retained"] = len(d)
    return d, log


def world(t):
    raster = lambda x: np.asarray(x, dtype=np.float32).reshape(64, 64)
    z = raster(t.elevation)
    slope, aspect = compute_slope_aspect(z, cell_size_m=100)
    fuel = raster(t.land_cover.map(CFG["cover"])).astype(int)
    return World(
        z,
        slope,
        aspect,
        fuel,
        raster(t.fuel_density) * A["density_to_load"],
        raster(t.fuel_moisture),
        fuel > 0,
        (fuel > 0).astype(float),
        name="core",
        data_provenance="core",
    )


def load():
    return {k: pd.read_parquet(CACHE / (k + ".parquet")) for k in CFG["core"] + CFG["bonus"]}


def prepare(dest=RESULTS):
    CACHE.mkdir(exist_ok=True, parents=True)
    tables, logs = {}, {}
    for key, path in extract():
        raw = pd.read_csv(path)
        tables[key], logs[key] = clean(key, raw)
        logs[key].update(bytes=path.stat().st_size, sha256=digest(path), columns=list(raw.columns))
        tables[key].to_parquet(CACHE / (key + ".parquet"), index=False)
    w = world(tables["terrain"])
    catalog = tables["scenario_catalog"]
    assert set(tables["sensor_sources"].source_id) == set(tables["thermal_packets"].source_id)
    assert set(tables["calibration_truth"].scenario_id) == {"CAL01"}
    for _, g in tables["calibration_truth"].groupby("cutoff_step"):
        assert np.array_equal(g.sort_values("cell_id").burnable, w.flammable.ravel())
    directions = {}
    for r in catalog.itertuples():
        wx, directions[r.scenario_id] = weather_at(
            tables["weather_packets"], tables["weather"], r.scenario_id, r.last_truth_step
        )
        weather = WeatherSeries(wx[:, 0], wx[:, 1] % 360, wx[:, 2], wx[:, 3] / 100)
        save_world(w, weather, CACHE, "core" if r.scenario_id == "CAL01" else r.scenario_id)
    report(
        "data_quality_report",
        dict(files=logs, directions=directions, burnable=int(w.flammable.sum())),
        {},
        dest,
    )
    print("Prepared", len(tables), "tables", directions)
