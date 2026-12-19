# Lane A Status (`status/A.md`)

**Branch:** `main` (work directly on `main`; pull --rebase before every push)
**Owner:** Person A (Simulation, Agents, Planner, Evaluation, Visualization)
**Last Updated:** 2026-12-19 (A-4 complete on local main)

## Done
- [x] **A-0** Joint scaffold: `pyproject.toml`, `requirements-a.txt`, `requirements-b.txt`, `requirements.txt`, `Makefile`, `scripts/tasks.py`, `src/fireline/**/__init__.py`, `tests/test_sim_scaffold.py`.
- [x] **A-1** Frozen contracts (`src/fireline/contracts.py`) + synthetic 64x64 fixture world (`tests/fixtures/synthetic_world.py`) + contract tests (`tests/test_sim_contracts.py`).
- [x] **A-2** Vectorised Rothermel-inspired spread engine (`src/fireline/sim/{states,rothermel,weather,engine,smoke}.py`), `configs/sim.yaml` (`calibrated_from: assumption`), `tests/test_sim_invariants.py`, `figures/sim_smoke.png`.
- [x] **A-3** Generic agents (`src/fireline/agents/{units,policies,runner}.py`), `configs/units.yaml` (3 generic dummy types flagged `assumption: true`), baselines B0/B1, `tests/test_agents.py`.
- [x] **A-4** Receding-horizon planner (`src/fireline/planner/{threat,assign,policy,sweep}.py`), `tests/test_planner.py`, S3 decision logs in `results/decision_logs/wind_shift_s3_{0,1,2}.jsonl`. Honest 10-seed sweep (single-cell ignition, 5-unit fleet): B0=944.3±133.7 ha, B1=14.7±8.5 ha (126 min), optimised_rh=16.9±8.8 ha (132 min) — on easy single-cell ignitions, immediate direct attack dominates slightly over pre-emptive line allocation.

## In Progress
- **A-5** Evaluation harness (`configs/scenarios.yaml`, `evaluation/{stats,run_eval}.py`), paired Wilcoxon + bootstrap CIs, ablations, **sensitivity study** (burned area vs unit count, speed, capacity), `results/{comparison,ablations,sensitivity}.json`, `figures/comparison_*.png` (**S4**).

## Next
- **A-6** Visualization strips/GIF exports + `figures/CAPTIONS.md`.
- **A-7** Real-data integration (swap to `world_dev.npz` if ready), edge-case tests, runtime hardening.

## Known Issues / Blockers
- **Git push check:** previously returned 403 (`remote: Permission to abdullah-sidx/181.git denied to mohammedayaad89-oss.`) and local `git config user.name` / `user.email` was unset (commits recorded with repo-local placeholder `FIRELINE Lane A <lane-a@fireline.local>` until user configures identity and confirms push access).
- `docs/team/COORDINATION.md` section 3 is already updated to work directly on `main`.
- `scripts/tasks.py` expects Lane B entrypoints: `fireline.data.pipeline` (`data`), `fireline.ml.train` (`train`), `fireline.data.audit` (`profile`), `scripts/verify_submission.py` (`verify`), `scripts/build_evidence.py` (optional at end of `all`).
- Hours 0-12 run on development data (`data_provenance: "dev"`). Organiser core datasets arrive at Hour 12.
