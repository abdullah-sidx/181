# Lane B Status (`status/B.md`)

**Branch:** `main` (work on `main` per updated `docs/team/COORDINATION.md` §3)  
**Owner:** Person B (Data, ML, Adaption AI, Evidence)  
**Last Updated:** 2026-12-19 (B-1 smoke eval COMPLETE + B-3 complete)

## Done
- [x] **B-0** Joint scaffold (Lane B files). Merged via PR #1 (`fe87af7`).
- [x] **B-1** Adaption SDK probe & live smoke test (**COMPLETE**):
  - `adaption==0.21.0` verified live, 17 AutoScientist models listed, `configs/adaption.yaml`, `client.py`, offline mock tests, `ADAPTION_INTEGRATION.md`.
  - Live smoke run `7d60d803-e6b5-4b18-931b-8a5617e91551` **SUCCEEDED (`5/5`, `100%`)**:
    - `score_before=7.0 -> score_after=8.4` (`+20.0%`, `grade B -> B`, `message_quality 6.4 -> 8.6`, `completion_quality 8.0 -> 8.2`; min completion dropped `7 -> 3`, noted honestly).
    - Downloaded output: `docs/adaption/smoke_output.jsonl` (`22,776` bytes).
- [x] **B-2** Dev world, config-driven ingest, cleaning, alignment, features & chaos test (`953bcd8`, **S1** `world_dev.npz` delivered on `main`).
- [x] **B-3** Ignition model & frozen spatio-temporal block splits:
  - Frozen `data/processed/ignition_table.parquet` (`train=183` across 6 blocks, `val=61` across `bejaia_m07` + `sba_m09`; zero overlap).
  - Baseline (`LogisticRegression`) vs. main (`GradientBoostingClassifier`) evaluated via `GroupKFold` CV + untouched `val` holdout for BOTH `weather_only` and `weather_plus_fwi`:
    - `weather_only`: LR VAL AUC `0.7634` (Brier `0.1971`) vs. GB VAL AUC **`0.8796`** (CI `[0.7725, 0.97]`, Brier **`0.1239`**).
    - `weather_plus_fwi`: LR VAL AUC `0.9828` (Brier `0.0539`) vs. GB VAL AUC `0.9806` (Brier `0.0329`).
  - Saved models in `data/processed/models/`, metrics in `results/ml_metrics.json` (`data_provenance: "dev"`), plot in `figures/ml_calibration.png`.
  - `tests/test_ml_leakage.py` passing (`21/21` total Lane B tests green).

## In Progress
- Waiting for user review before launching **B-4** (Adaption Use A).

## Next
- **B-4** Adaption Use A (train split ONLY — **183 rows**, `<= 495` dev-phase credit cap!): render structured text prompt/completion -> estimate -> adapt -> wait -> evaluate -> compare raw vs. adapted on untouched frozen `val` (`61` rows) -> `results/adaption_ignition.json`, `tests/test_adaption_leakage.py`.
- **B-7** Evidence pipeline & self-audit (`build_evidence.py`, `verify_submission.py`, `README.md`, `CORE_DATA_SWAP.md`, `METHODOLOGY.md`, `JUDGE_QUICKPATH.md`).
- *(Note: `B-5` needs Lane A's `A-2` engine `burn_probability_map()` and `B-6` needs Lane A's `A-4` decision logs; Lane A has not pushed to `origin/main` yet.)*

## Known Issues / Blockers
- `docs/problem/` is empty (problem statement file not yet copied into repo).
- `data/raw/core/` is empty (expected until Hour 12 per `ADDENDUM_DATA_PHASES.md`).
- **Sync alert:** `origin/main` has no Lane A commits yet (`S0`, `S2`, `S3` pending from Person A).
