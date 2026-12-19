# Lane B Status (`status/B.md`)

**Branch:** `main` (work on `main` per updated `docs/team/COORDINATION.md` §3)  
**Owner:** Person B (Data, ML, Adaption AI, Evidence)  
**Last Updated:** 2026-12-19 (B-2 complete, S1 `world_dev.npz` delivered on `main`)

## Done
- [x] **B-0** Joint scaffold (Lane B files): `.gitignore`, `.env.example`, `CLAUDE.md` + identical `AGENTS.md`, `DECISIONS.md`, `docs/DATA_INVENTORY.md`, placeholder dirs. Merged via PR #1 (`fe87af7`).
- [x] **B-1** Adaption SDK probe & wrapper (`94fb810`): `adaption==0.21.0` verified live, 17 AutoScientist models listed, `configs/adaption.yaml`, `src/fireline/adaption/client.py`, offline mock tests (`7/7`), `ADAPTION_INTEGRATION.md`, async smoke run `7d60d803-e6b5-4b18-931b-8a5617e91551` submitted (`1.0` credit quoted).
- [x] **B-2** Dev world, config-driven ingest, cleaning, alignment, features & chaos test (per `ADDENDUM_DATA_PHASES.md`):
  - `configs/data_mapping.yaml` (zero dataset-specific code).
  - `src/fireline/data/ingest.py` (loader registry: `csv`, `tsv`, `json`, `jsonl`, `parquet`, `xlsx`, `npy`, `npz`, `.asc`, `.tif`/`.tiff`, unknown-format error, stacked-region CSV parser).
  - `src/fireline/data/align.py` (resample mean/mode, crop, flip, finite-diff slope/aspect, `validate_world_arrays`).
  - `src/fireline/data/clean.py` (header drift aliases, range-based unit detection + overrides, inline `F`/`K`/`°C`/`km/h`/`mph` conversion, mixed date normalization, swapped lat/lon repair, exact & near dedup, outlier & median imputation with exact counts).
  - `src/fireline/data/devworld.py` -> **S1 deliverable** `data/processed/world_dev.npz` + `data/processed/world_dev.meta.json`.
  - `src/fireline/features/build.py` -> `data/processed/features_dev.npz` (9 engineered feature arrays).
  - Cached real dev tabular dataset: **UCI Algerian Forest Fires** (`CC BY 4.0`, 244 rows, L171 `14.6 9` merged token repaired & logged) -> `data/processed/algerian_cleaned.parquet`.
  - Chaos generator `scripts/make_messy_data.py` + `tests/test_chaos_cleaning.py` (`130 messy -> 120 clean`, `recovery=1.0`, `cp1252` fallback + `;` delimiter sniffed).
  - `results/data_quality_report.json` (`data_provenance: "dev"`), `docs/DATA_QUALITY.md`, `docs/LIMITATIONS.md`, updated `docs/DATA_INVENTORY.md` with computed SHA-256 hashes.
  - All tests green: `17 passed` (`tests/test_adaption_client.py`, `tests/test_data_pipeline.py`, `tests/test_chaos_cleaning.py`).

## In Progress
- Polling async Adaption smoke run `7d60d803-e6b5-4b18-931b-8a5617e91551` (evaluation pending).
- Waiting for user review before starting **B-3**.

## Next
- **B-3** Ignition model & frozen spatial/block splits (`data/processed/ignition_table.parquet`, baseline logistic regression vs gradient boosting, ROC-AUC/PR-AUC/Brier/calibration -> `results/ml_metrics.json`, `figures/ml_calibration.png`, `tests/test_ml_leakage.py`).
- **B-4** Launch Adaption Use A (train split only, `<= 495` dev-phase credit cap!) as soon as B-3 split is frozen.
- Note for **S1**: `world_dev.npz` + `world_dev.meta.json` are now on `main` for Person A!

## Known Issues / Blockers
- `docs/problem/` is empty (problem statement file not yet copied into repo).
- `data/raw/core/` is empty (expected until Hour 12 per `ADDENDUM_DATA_PHASES.md`).
- UCI Algerian Forest Fires lacks per-row GPS `(lat, lon)`; B-3 will block by `region × time-block` (documented in `docs/LIMITATIONS.md`).
- Waiting on Person A's `A-0` / `A-1` / `A-2` on `main`.
