# Lane A Status (`status/A.md`)

**Branch:** `main` (work directly on `main`; pull --rebase before every push)
**Owner:** Person A (Simulation, Agents, Planner, Evaluation, Visualization)
**Last Updated:** 2026-12-19 (A-5 complete on local main)

## Done
- [x] **A-0** Joint scaffold (`pyproject.toml`, `requirements*.txt`, `Makefile`, `scripts/tasks.py`, `src/fireline/**/__init__.py`).
- [x] **A-1** Frozen contracts (`src/fireline/contracts.py`) + synthetic 64x64 fixture world (`tests/fixtures/synthetic_world.py`).
- [x] **A-2** Vectorised spread engine (`src/fireline/sim/*`), `configs/sim.yaml`, `tests/test_sim_invariants.py`, `figures/sim_smoke.png`.
- [x] **A-3** Generic agents (`src/fireline/agents/*`), `configs/units.yaml` (3 generic dummy types flagged `assumption: true`), baselines B0/B1, `tests/test_agents.py`.
- [x] **A-4** Receding-horizon planner (`src/fireline/planner/*`), `tests/test_planner.py`, S3 decision logs.
- [x] **A-5** Paired evaluation harness (`configs/scenarios.yaml`, `src/fireline/evaluation/{stats,run_eval}.py`), 30 paired seeds x 4 scenarios + ablations + sensitivity study (unit count, speed, capacity), runtime 184.5s. Generated `results/{comparison,ablations,sensitivity}.json`, decision logs (`wind_shift_{0..2}.jsonl`, `second_spot_fire_{0..2}.jsonl`), and `figures/comparison_*.png`. All numbers `data_provenance: "dev"`.
  - Burned area means (n=30 paired seeds): `calm` B0=959.7 / B1=120.9 / RH=19.0 ha (p=0.0012); `wind_shift` B0=1174.9 / B1=492.0 / RH=42.0 ha (p=0.0004); `heatwave_low_humidity` B0=1363.0 / B1=750.9 / RH=123.2 ha (p<0.0001); `second_spot_fire` B0=1999.1 / B1=999.8 / RH=440.9 ha (p<0.0001).
  - Honest ablation note: on `second_spot_fire` (n=20), `no_ensemble` worsens to 846.9 ha (vs full 492.2 ha) and `direct_attack_only` worsens to 569.1 ha; `greedy_assignment` edges Hungarian slightly (466.8 vs 492.2 ha).

## In Progress
- **A-6** Visualization strips/GIF exports (`src/fireline/viz/export_gif.py`, `figures/CAPTIONS.md`).

## Next
- **A-7** Edge-case hardening tests, runtime notes, real-data check (`world_dev.npz` if ready).
- **A-8** Final checkpoint verification & handoff notes.

## Known Issues / Blockers
- **Git push check:** previously returned 403 (`remote: Permission to abdullah-sidx/181.git denied to mohammedayaad89-oss.`) and local `git config user.name` / `user.email` was unset (commits recorded with repo-local placeholder `FIRELINE Lane A <lane-a@fireline.local>` until user configures identity and confirms push access).
- `docs/team/COORDINATION.md` section 3 is already updated to work directly on `main`.
- `scripts/tasks.py` expects Lane B entrypoints: `fireline.data.pipeline` (`data`), `fireline.ml.train` (`train`), `fireline.data.audit` (`profile`), `scripts/verify_submission.py` (`verify`), `scripts/build_evidence.py` (optional at end of `all`).
- Hours 0-12 run on development data (`data_provenance: "dev"`). Organiser core datasets arrive at Hour 12.
