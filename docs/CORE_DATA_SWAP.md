# Hour-12 Core Data Swap Runbook (`docs/CORE_DATA_SWAP.md`)

This runbook moves FIRELINE from **development data** (`data_provenance: "dev"`) to the **organiser core datasets** (`data_provenance: "core"`) after the actual schema is known. The current pipeline generates the development world. Editing YAML alone cannot activate core data.

---

## Step-by-Step Swap Commands

1. **Drop organiser core files into `data/raw/core/`:**
   ```powershell
   # Place raw rasters, weather series, ignition history, and spec docs here:
   dir data\raw\core
   ```
2. **Inventory & profile the core files:**
   ```powershell
   python scripts/tasks.py profile --path data/raw/core
   ```
   Record every file's size, SHA-256, columns, units, and row count verbatim in `docs/DATA_INVENTORY.md`.
3. **Update config files (ONLY places with dataset-specific knowledge):**
   - `configs/data_mapping.yaml`: map source files -> roles (`elevation`, `fuel_type`, `fuel_load`, `moisture`, `wind_speed_ms`, `wind_dir_deg`, `temp_c`, `rel_humidity`, `ignition_label`), column names, explicit unit overrides, and nodata values.
   - `configs/units.yaml`: replace placeholder dummy unit types with organiser-specified parameters and change `assumption: false` for every grounded field.
   - `configs/sim.yaml`: update `calibrated_from: core` only for spread constants calibrated against organiser specs.
4. **Implement and validate the source adapter before running ingest.**

   Replace the procedural call in `scripts/run_b2_pipeline.py` with mapped ingest for the supplied schema. Check spatial registration, time order and units against the supplied specifications. Export a validated World and WeatherSeries. Update the development paths in `evaluation/run_eval.py` and `scripts/run_b5_propagation.py`. Pair interventions on the actual supplied weather and ignition sequence before applying any stress scenarios. Keep the historical ignition model separately tagged if the new data lacks labels. Check the resulting provenance in Copilot, logs and figures. Never relabel old development artifacts.

   ```powershell
   python scripts/tasks.py data
   python -c "from fireline.contracts import load_world, validate_world; w, wx = load_world('data/processed/world_core.npz'); print(validate_world(w, wx, require_standard_shape=True))"
   ```
5. **Re-run the full pipeline end-to-end:**
   ```powershell
   python scripts/tasks.py all
   python scripts/tasks.py verify
   ```
6. **Diff dev vs core results:**
   Compare `results/{comparison,ablations,sensitivity,ml_metrics,ml_propagation}.json` before and after the swap, explain deltas honestly in `docs/LIMITATIONS.md`, and refresh `README.md` via `python scripts/build_evidence.py`.

---

## What To Do If `X` Differs

| Core Data Difference | Exact Action |
|---|---|
| Grid size is not `64×64` or resolution ≠ `100 m` | Configure crop/resample window in `configs/data_mapping.yaml`; `src/fireline/data/align.py` resamples continuous fields by mean and categorical fields by mode. |
| Fuel moisture raster is missing | Set documented default/proxy in `configs/data_mapping.yaml` (e.g., derived from RH/elevation) and record in `docs/LIMITATIONS.md`. |
| Relative humidity is percent `[0, 100]` | Declare `"percent [0, 100]"` in `world_*.meta.json` (`contracts.load_world` converts explicitly to `[0, 1]` and logs `rel_humidity_converted_from`). |
| Wind direction is mathematical (toward) instead of meteorological (from) | Normalize in ingest mapping before saving `world_*.npz`; NEVER convert outside `src/fireline/sim/weather.py`. |
| New file format (e.g., GeoTIFF, xlsx, ASCII grid) | Add/confirm handler in `src/fireline/data/ingest.py` (`rasterio` optional for GeoTIFF with explicit error if absent). |
| Extra supplementary historical files arrive | Keep untouched holdout split strictly disjoint; add to `docs/DATA_INVENTORY.md` and seek a fresh quote and explicit credit approval before submitting anything. |

---

## Repeat the isolated rehearsal

Run `python scripts/tasks.py rehearse` and then `python scripts/tasks.py profile --path data/raw/core_mock`. The first command generates a deliberately different fixture, ingests and validates it, round-trips the world through scratch/rehearsal, computes a risk map and runs every dispatch policy with the decoded weather. The report is [swap_rehearsal.json](../results/swap_rehearsal.json). The fixture loader refuses incompatible extents or conflicting timestamps. Tests compare aligned values against the original dev reference. Weather interpolation is an offline repair for this fixture only.

Do not point the generator at organizer files. The fixture exercises an adapter pattern and the simulation contract. A new schema still requires actual source mapping, and the organizer-specific ignition model, full statistics and official fleet constraints are outside the mock test. Keep the standard development commands separate until those inputs exist.
