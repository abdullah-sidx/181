# Lane B Status (`status/B.md`)

**Branch:** `main` (work on `main` per updated `docs/team/COORDINATION.md` §3)  
**Owner:** Person B (Data, ML, Adaption AI, Evidence)  
**Last Updated:** 2026-12-19 (B-4 Use A live run submitted async)

## Done
- [x] **B-0** Joint scaffold (Lane B files). Merged via PR #1 (`fe87af7`).
- [x] **B-1** Adaption SDK probe & live smoke test (**COMPLETE**): `7d60d803-e6b5-4b18-931b-8a5617e91551` **SUCCEEDED (`5/5`, `score 7.0 -> 8.4`, `+20.0%`)**, downloaded `docs/adaption/smoke_output.jsonl`.
- [x] **B-2** Dev world, config-driven ingest, cleaning, alignment, features & chaos test (`953bcd8`, **S1** `world_dev.npz` delivered on `main`).
- [x] **B-3** Ignition model & frozen spatio-temporal block splits (`01d0ac6`, `train=183`, `val=61`, `weather_only` GB VAL AUC `0.8796`, Brier `0.1239`).
- [x] **B-4 (launched async)** Adaption Use A (train-split only):
  - `src/fireline/adaption/use_a_ignition.py`, `scripts/run_b4_use_a.py`, `tests/test_adaption_leakage.py` (`4/4` passing).
  - Rendered **183 train rows ONLY** (`bejaia_m07`, `sba_m09` strictly excluded) to `docs/adaption/use_a_ignition_train_input.jsonl`.
  - Cost quote: **`2.0` credits** (≤ `495` dev-phase cap; `~13 min` async).
  - Live run submitted: `input=b746f99c-e9b1-42e3-a237-7c0e05912179`, `output=a39c8d75-5914-4deb-a669-685e1a768246`, `run_id=dataset-a39c8d75-5914-4deb-a669-685e1a768246-1797702611055`.
  - Logged to `results/adaption_ignition.json` (`data_provenance: "dev"`) and `docs/adaption/run_log.md`.

## In Progress
- Waiting for Use A output `a39c8d75-5914-4deb-a669-685e1a768246` (~13 min async) — run `python scripts/run_b4_use_a.py --fetch` once ready.
- Waiting for user review before starting **B-7** (evidence pipeline, `CORE_DATA_SWAP.md`, `verify_submission.py`, `README.md`).

## Next
- **B-7** Evidence pipeline & self-audit (`docs/CORE_DATA_SWAP.md`, `scripts/build_evidence.py`, `scripts/verify_submission.py`, `README.md`, `docs/METHODOLOGY.md`, `docs/JUDGE_QUICKPATH.md`) — unblocked right now while Use A cooks!
- Poll & finalize **B-4** once `a39c8d75-5914-4deb-a669-685e1a768246` succeeds.
- **B-5** (needs Lane A `A-2` `burn_probability_map()`) & **B-6** (needs Lane A `A-4` decision logs).

## Known Issues / Blockers
- `docs/problem/` is empty (problem statement file not yet copied into repo).
- `data/raw/core/` is empty (expected until Hour 12 per `ADDENDUM_DATA_PHASES.md`).
- **Sync alert:** `origin/main` still has no Lane A commits yet (`A-0`..`A-4` pending from Person A).
