# Lane A Status (`status/A.md`)

**Branch:** `main` (work directly on `main`; pull --rebase before every push)
**Owner:** Person A (Simulation, Agents, Planner, Evaluation, Visualization)
**Last Updated:** 2026-12-19 (A-3 complete on local main)

## Done
- [x] **A-0** Joint scaffold: `pyproject.toml`, `requirements-a.txt`, `requirements-b.txt`, `requirements.txt`, `Makefile`, `scripts/tasks.py`, `src/fireline/**/__init__.py`, `tests/test_sim_scaffold.py`.
- [x] **A-1** Frozen contracts (`src/fireline/contracts.py`) + synthetic 64x64 fixture world (`tests/fixtures/synthetic_world.py`) + contract tests (`tests/test_sim_contracts.py`).
- [x] **A-2** Vectorised Rothermel-inspired spread engine (`src/fireline/sim/{states,rothermel,weather,engine,smoke}.py`), `configs/sim.yaml` (`calibrated_from: assumption`), `tests/test_sim_invariants.py`, `figures/sim_smoke.png`.
- [x] **A-3** Generic agents (`src/fireline/agents/{units,policies,runner}.py`), `configs/units.yaml` (3 generic dummy types flagged `assumption: true`; zero hardcoded unit types in code), baselines B0/B1, `tests/test_agents.py`. 28/28 tests passing.

## In Progress
- **A-4** Receding-horizon planner (`planner/{threat,assign,policy}.py`) + decision logs (**S3**).

## Next
- **A-5** Evaluation harness, paired Wilcoxon + bootstrap CIs, ablations, sensitivity study (**S4**).
- **A-6** Visualization strips/GIF exports + `figures/CAPTIONS.md`.

## Known Issues / Blockers
- **Git push check:** previously returned 403 (`remote: Permission to abdullah-sidx/181.git denied to mohammedayaad89-oss.`) and local `git config user.name` / `user.email` was unset (commits recorded with repo-local placeholder `FIRELINE Lane A <lane-a@fireline.local>` until user configures identity and confirms push access).
- `docs/team/COORDINATION.md` section 3 is already updated to work directly on `main`.
- `scripts/tasks.py` expects Lane B entrypoints: `fireline.data.pipeline` (`data`), `fireline.ml.train` (`train`), `fireline.data.audit` (`profile`), `scripts/verify_submission.py` (`verify`), `scripts/build_evidence.py` (optional at end of `all`).
- Hours 0-12 run on development data (`data_provenance: "dev"`). Organiser core datasets arrive at Hour 12.
