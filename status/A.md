# Lane A Status (`status/A.md`)

**Branch:** `lane-a`
**Owner:** Person A (Simulation, Agents, Planner, Evaluation, Visualization)
**Last Updated:** 2026-12-19 (A-1 complete locally; push blocked on 403)

## Done
- [x] **A-0** Joint scaffold: `pyproject.toml`, `requirements-a.txt`, `requirements-b.txt`, `requirements.txt`, `Makefile`, `scripts/tasks.py`, `src/fireline/**/__init__.py`, `tests/test_sim_scaffold.py`. Created branch `lane-a`.
- [x] **A-1** Frozen contracts (`src/fireline/contracts.py`: `World`, `WeatherSeries`, `UnitSpec`, `RolloutResult`, `DecisionRecord`, `validate_world`, `validate_weather`, `save_world`, `load_world`, `build_results_metadata`) + synthetic 64x64 fixture world (`tests/fixtures/synthetic_world.py`) + contract tests (`tests/test_sim_contracts.py`, 6/6 tests passing).

## In Progress
- **A-2** Vectorised spread engine (`sim/{states,rothermel,weather,engine}.py`, `configs/sim.yaml`, `tests/test_sim_invariants.py`, `figures/sim_smoke.png`).

## Next
- **A-3** Agents, `configs/units.yaml` (>= 3 generic dummy types flagged `assumption: true`), baselines B0/B1.
- **A-4** Receding-horizon planner (`planner/{threat,assign,policy}.py`) + decision logs (**S3**).

## Known Issues / Blockers
- **Git push blocked (403):** `remote: Permission to abdullah-sidx/181.git denied to mohammedayaad89-oss.` Also local `git config user.name` / `user.email` was unset (commits recorded with repo-local placeholder `Lane A <lane-a@fireline.local>` until user configures identity and grants push access).
- `origin/lane-b` has B-0 (`8bf4390`), not yet merged to `main`. Once A-1 (`contracts.py`) is pushed to `lane-a`, S0 review can merge both to `main`.
- `scripts/tasks.py` expects Lane B entrypoints: `fireline.data.pipeline` (`data`), `fireline.ml.train` (`train`), `fireline.data.audit` (`profile`), `scripts/verify_submission.py` (`verify`), `scripts/build_evidence.py` (optional at end of `all`).
- Hours 0-12 run on development data (`data_provenance: "dev"`). Organiser core datasets arrive at Hour 12.
