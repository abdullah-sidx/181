# Lane B Status (`status/B.md`)

**Branch:** `main` (work on `main` per updated `docs/team/COORDINATION.md` §3)  
**Owner:** Person B (Data, ML, Adaption AI, Evidence)  
**Last Updated:** 2026-12-19 (B-5 complete; Lane A `A-0`..`A-7` synced from `origin/main` `1107dd0`)

## Done
- [x] **B-0** Joint scaffold (Lane B files).
- [x] **B-1** Adaption SDK probe & live smoke test (**SUCCEEDED** `5/5`, `score 7.0 -> 8.4`, `+20.0%`).
- [x] **B-2** Dev world, config-driven ingest, cleaning, alignment, features & chaos test (`S1` `world_dev.npz`).
- [x] **B-3** Ignition model & frozen spatio-temporal block splits (`weather_only` GB VAL AUC `0.8796`, Brier `0.1239`).
- [x] **B-4 (launched async)** Adaption Use A (`183` train-only rows; `output=a39c8d75-5914-4deb-a669-685e1a768246`, `2.0` credits quoted, last polled `running 0/183`).
- [x] **B-5** Propagation & vulnerability validation on Lane A's `world_dev.npz` + `burn_probability_map()`:
  - `src/fireline/ml/propagation.py`, `scripts/run_b5_propagation.py`, `tests/test_ml_propagation.py` (`2/2` passing).
  - `+1h` (6 steps): IoU `0.6828`, F1 `0.7836`, Brier `0.0015`.
  - `+3h` (18 steps): IoU `0.8163`, F1 `0.8932`, Brier `0.0077`.
  - `+6h` (36 steps): IoU `0.8951`, F1 `0.9427`, Brier `0.0207`.
  - Saved `results/ml_propagation.json` (`data_provenance: "dev"`, explicit simulated-truth caveat) and `figures/burn_probability_maps.png`.

## In Progress
- Polling Use A output `a39c8d75-5914-4deb-a669-685e1a768246` (`python scripts/run_b4_use_a.py --fetch`).
- Waiting for user review before starting **B-6** (Use B Copilot — Lane A's 9 decision log files are now on `main`!).

## Next
- **B-6** Convert Lane A's `results/decision_logs/*.jsonl` -> frozen train/val Copilot JSONL, `datasets.invent` estimate/run for rare edge scenarios, AutoScientist model/cost probe, held-out benchmark vs template fallback (`src/fireline/adaption/fallback.py`, `results/copilot_briefings.md`, `results/adaption_copilot.json`).
- **B-7** Wire `scripts/tasks.py` per `docs/team/REQUESTS.md`, write `docs/CORE_DATA_SWAP.md` (+ dev dry-run), `scripts/build_evidence.py`, `scripts/verify_submission.py`, `README.md` (with Rubric Traceability table & injected metrics), `docs/METHODOLOGY.md`, `docs/JUDGE_QUICKPATH.md`, complete `ADAPTION_INTEGRATION.md`.
- **B-8** Joint fresh-clone test + final Claude Code handoff `STATUS.md`.

## Known Issues / Blockers
- `docs/problem/` is empty (problem statement file not yet copied into repo).
- `data/raw/core/` is empty (expected until Hour 12 per `ADDENDUM_DATA_PHASES.md`).
- Use A async run `a39c8d75-5914-4deb-a669-685e1a768246` still processing (checked before B-5).
