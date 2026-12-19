# ADDENDUM: Development data first, organiser core data at hour 12

**This overrides conflicting parts of COORDINATION.md, LANE_A.md and LANE_B.md. Both agents read it right after COORDINATION.md.**

## New reality
- Hours 0-12: we build and validate on **our own development data**. The 12h checkpoint is judged on that.
- Hour 12 onward: organisers release the **core datasets** and their specs. They are mandatory for the final submission.
- Therefore the real deliverable of hours 0-12 is a **pipeline that survives a data swap**, not a pipeline tuned to one dataset. The core-data swap must take about 2 hours, not 8.

## Rules for everything built in hours 0-12
1. **Provenance tagging.** Every file in `results/` carries `data_provenance: "dev"` (later `"core"` or `"core+dev"`). The README says in its first screen that checkpoint numbers are on development data.
2. **No dataset-specific code.** Column names, units, file formats and unit-type parameters live ONLY in config:
   - `configs/data_mapping.yaml`: source file -> role (elevation, fuel, moisture, wind, ignition label, ...), column names, units, nodata values.
   - `configs/units.yaml`: firefighting unit types with fields `speed_cells_per_step, water_capacity, cooldown_steps, suppression_radius_cells, suppression_strength, assumption: true|false`. Never hardcode unit types in code.
3. **Loader registry** (`data/ingest.py`): csv, tsv, json, parquet, xlsx, npy/npz, ASCII grid, and GeoTIFF (rasterio optional with a clear error if missing). Unknown format -> clear error naming the file, never a silent skip.
4. **Unit detection and normalisation** with explicit overrides: infer from value ranges (e.g. wind 0-40 vs 0-150 suggests m/s vs km/h; temp > 60 suggests F or K), log every inference, and let the mapping file override it.
5. **Resample and crop support** in `data/align.py`: if core rasters are not 64x64 @ 100 m, resample (mean for continuous, mode for categorical) or crop to a documented window. Test both.
6. **Chaos test for messy data** (the problem statement stresses missing values, duplicates, inconsistent measurements, heterogeneous formats):
   - `scripts/make_messy_data.py` takes a clean dev dataset and injects seeded faults: missing values, exact and near duplicates, mixed units (F/C, km/h, mph, m/s), mixed date formats, swapped lat/lon, impossible outliers, mixed delimiters/encodings, header drift.
   - `tests/test_chaos_cleaning.py` asserts the cleaning pipeline recovers the clean data within stated tolerances and reports every repair in `results/data_quality_report.json` with counts.
   This is our strongest "data quality and preprocessing effectiveness" evidence and it works before core data arrives.
7. **Core-data swap runbook** (`docs/CORE_DATA_SWAP.md`, Person B, finished by hour 11): exact commands for: drop files in `data/raw/core/` -> `python scripts/tasks.py profile --path data/raw/core` -> edit mapping/units yaml -> `ingest` -> `validate_world` -> rerun `all` -> diff dev vs core results -> refresh README. Include a "what to do if X differs" table (different grid size, missing fuel moisture, units in a new format, extra supplementary files).

## Development data plan (Person B, replaces the data part of B-2; confirm each source is still available and note its licence)
| Role | Dev source | Fallback |
|---|---|---|
| Terrain, fuel, moisture, assets (64x64 world) | **Procedural generator** `data/devworld.py`: seeded fractal terrain, fuel patches correlated with elevation/aspect, moisture from elevation/aspect, asset clusters. Fully offline and reproducible. | Optionally clip one real DEM tile (e.g. Copernicus DEM 30 m, public) and derive slope/aspect from it. Nice to have, not required. |
| Weather series | Synthetic diurnal series (temperature, humidity cycle, gusting wind, optional shift), or one Open-Meteo historical download cached under `data/raw/dev/` | Synthetic only |
| Ignition labels and history | Public small tabular fire datasets (e.g. UCI Algerian Forest Fires: labelled fire/no-fire with weather features; UCI Forest Fires), cached in `data/raw/dev/` with source URL, licence, download date and hash | Generate labelled ignition data from the simulator's weather/fuel model (clearly labelled synthetic) |

Cache everything small into the repo so the project runs offline. Record provenance in `docs/DATA_INVENTORY.md`.

## Changes to Lane A
- A-3: build `units.yaml` as flexible parameter sets (at least 3 dummy types with different speed/capacity/cooldown) flagged `assumption: true`. The planner and runner must treat unit types generically.
- A-5/A-7: results carry `data_provenance`. Add a **sensitivity study** (burned area vs unit count and vs unit speed/capacity) so conclusions don't depend on our dev parameters. This is the figure that survives the data swap.
- All calibration constants for spread live in `configs/sim.yaml`, each marked `calibrated_from: dev|assumption|core`.

## Changes to Lane B
- B-2: replace by: devworld generator + ingest/mapping/unit-detection + chaos tests (rules 2-6) + World contract outputs. Still deliver `world_dev.npz` by ~hour 3 (S1).
- B-3/B-4/B-5: unchanged in structure, run on dev data, tagged `dev`.
- B-4 credit rule: spend **at most ~55% of the Use A credit cap** now; keep the rest to rerun Use A on core and supplementary historical data after hour 12.
- B-6 (Copilot) is data-independent (trained on planner decision logs), so it is unaffected. Regenerate the decision logs after the swap and rerun cheaply if credits allow, else document that the Copilot was trained on dev-scenario logs.
- B-7: add `data_provenance` checks to `verify_submission.py`: the README must label dev vs core numbers correctly, and no `core` tag may appear before core data exists.

## Revised hours 12-24 (Claude Code)
| Hours | Work |
|---|---|
| 12-14 | **Core-data swap** per `docs/CORE_DATA_SWAP.md`: profile, mapping, units.yaml from real specs, ingest, validate, fix alignment issues. Update `docs/DATA_QUALITY.md` with the REAL data problems found. |
| 14-16 | Rerun the full pipeline on core data. Recalibrate spread coefficients against whatever the core data specifies. Rerun ignition model + validation. Diff dev vs core results and explain any change. |
| 16-18 | Rerun evaluation, ablations and the sensitivity study with real unit parameters; Adaption Use A on core/historical data (remaining credits); regenerate decision logs and Copilot evidence. |
| 18-21 | Fix planner weaknesses exposed by real data, polish figures, README (all numbers re-injected), demo script, `JUDGE_QUICKPATH.md`. |
| 21-22 | Feature freeze. Fresh-clone test, secret scan, provenance check. |
| 22-24 | Bug fixes only. |

## Hour-12 additions to the Definition of Done
- [ ] Chaos test passes and its repair report is committed
- [ ] `docs/CORE_DATA_SWAP.md` exists and was dry-run once on the dev data (rename the folder and run the steps)
- [ ] `configs/data_mapping.yaml` and `configs/units.yaml` are the only places with dataset-specific knowledge
- [ ] README states clearly: checkpoint results = dev data; core-data results land after the swap
