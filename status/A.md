# Lane A Status (`status/A.md`)

**Branch:** `main` (work directly on `main`; pull --rebase before every push)
**Owner:** Person A (Simulation, Agents, Planner, Evaluation, Visualization)
**Last Updated:** 2026-12-19 (All Lane A tasks A-0 through A-7 + stretch viewer pushed to `origin/main`; only joint A-8 remains waiting on Lane B's B-7)

## Done
- [x] **A-0** Joint scaffold (`pyproject.toml`, `requirements-a.txt`, `requirements-b.txt`, `requirements.txt`, `Makefile`, `scripts/tasks.py`, `src/fireline/**/__init__.py`, `tests/test_sim_scaffold.py`).
- [x] **A-1** Frozen contracts (`src/fireline/contracts.py`) + synthetic 64x64 fixture world (`tests/fixtures/synthetic_world.py`) + `tests/test_sim_contracts.py`.
- [x] **A-2** Vectorised Rothermel-inspired spread engine (`src/fireline/sim/{states,rothermel,weather,engine,smoke}.py`), `configs/sim.yaml` (all constants marked `calibrated_from: assumption`; includes `fuel_type: 4` for `world_dev`), `tests/test_sim_invariants.py` (incl. 100×32 < 5s benchmark), `figures/sim_smoke.png`.
- [x] **A-3** Generic agents (`src/fireline/agents/{units,policies,runner}.py`), `configs/units.yaml` (3 generic placeholder types flagged `assumption: true`; zero hardcoded unit types), baselines `B0_no_intervention` and `B1_greedy_nearest`, `tests/test_agents.py`.
- [x] **A-4** Receding-horizon planner (`src/fireline/planner/{threat,assign,policy,sweep}.py`), `tests/test_planner.py`, decision logs in `results/decision_logs/`.
- [x] **A-5** Paired evaluation harness (`configs/scenarios.yaml`, `src/fireline/evaluation/{stats,run_eval}.py`), 30 paired CRN seeds × 4 scenarios + ablations + sensitivity study (unit count, speed, water capacity).
- [x] **A-6** Side-by-side visual evidence (`src/fireline/viz/export_gif.py` -> `figures/b1_vs_optimised_strip.png`, `figures/b1_vs_optimised.gif`), `figures/CAPTIONS.md`, and optional cached-results Streamlit viewer (`src/fireline/viz/app.py`, `tests/test_eval_viz_app.py`).
- [x] **A-7** Integrated Lane B's `data/processed/world_dev.npz`: fixed `rel_humidity` percent→fraction normalization & nested `grid` metadata in `contracts.py`; added `fuel_type: 4` in `configs/sim.yaml`; logged cross-lane requests in `docs/team/REQUESTS.md`; added edge-case & `world_dev` integration tests (`tests/test_eval_edge_cases.py`, 38/38 Lane A + adaption tests passing). Full evaluation runtime on `world_dev.npz`: **393.8 s (~6.6 min)** (under 15 min budget).
- [x] **A-8 (Lane A side)** Verified `CLAUDE.md == AGENTS.md` (SHA-256 match). Completed B-6 offline Copilot + fallback, B-7 evidence pipeline/audit/docs (`README.md`, `scripts/build_evidence.py`, `scripts/verify_submission.py`, `docs/CORE_DATA_SWAP.md`, `docs/METHODOLOGY.md`, `docs/JUDGE_QUICKPATH.md`), wired `scripts/tasks.py`, and built root `STATUS.md`. `scripts/verify_submission.py --skip-pytest` PASSED and `40/40` tests pass.

## Remaining Live API / Joint Items (Require `.env` Key)
- **B-4 poll:** `results/adaption_ignition.json` run `dataset-a39c8d75-5914-4deb-a669-685e1a768246-1797702611055` is `running`; poll and evaluate raw-vs-adapted using Person B's `ADAPTION_API_KEY`.
- **B-6 live fine-tune:** execute `invent`/AutoScientist using Person A's `ADAPTION_API_KEY` (offline fallback & converter already complete and benchmarked).
- **Fresh-clone smoke:** run `python scripts/tasks.py all && python scripts/tasks.py verify` in a clean temp directory with full `requirements.txt` (incl. Lane B's pandas/pyarrow/sklearn deps).

## Measured Results on `data/processed/world_dev.npz` (`data_provenance: "dev"`, `n=30` paired seeds)
Exact values generated into `results/comparison.json`, `results/ablations.json`, `results/sensitivity.json`:
- **`calm`:** burned B0=`1487.2`, B1=`967.3`, RH=`99.9` ha (`p=4.1e-6`); assets protected RH=`0.948` vs B1=`0.407` (`p=5.6e-9`); containment RH=`211.7` vs B1=`434.7` min.
- **`wind_shift`:** burned B0=`1790.7`, B1=`1530.0`, RH=`1120.7` ha (`p=2.1e-4`); assets protected RH=`0.582` vs B1=`0.239` (`p=2.0e-7`).
- **`heatwave_low_humidity`:** burned B0=`1920.8`, B1=`1812.8`, RH=`1667.1` ha (`p=7.7e-4`); assets protected RH=`0.427` vs B1=`0.214` (`p=9.3e-9`).
- **`second_spot_fire`:** burned B0=`1849.7`, B1=`1561.2`, RH=`1685.8` ha (`p=0.5577`, mixed); assets protected RH=`0.325` vs B1=`0.273` (`p=0.0040`).
- **Sensitivity (`wind_shift`, `n=12`):** RH widens its lead strongly over B1 as fleet size increases (7 units: ~70 ha vs ~1100 ha) and speed increases (1.5×: ~45 ha vs ~1170 ha), and remains strongly ahead across water capacities 0.5×–2.0×.

## Weak Spots / Honest Limitations (Handoff to Claude Code, Hours 12–24)
1. **All spread & unit parameters are placeholders (`assumption: true` / `calibrated_from: assumption`).** Must be recalibrated / replaced with organiser core specs during the Hour-12 swap (`docs/CORE_DATA_SWAP.md`).
2. **Hungarian 1-to-1 matching vs greedy assignment:** On `world_dev.npz` `wind_shift` ablations (`n=20`), `greedy_assignment` (`824.4 ha`) beat `full` Hungarian (`1096.8 ha`) and `direct_attack_only` (`996.0 ha`) slightly outperformed `full`. When a large fast front overwhelms 5 units, forcing 1-to-1 assignment onto secondary/pre-emptive cells dilutes force concentration. Consider multi-unit clustering on the highest-threat corridor for Hours 12–24.
3. **`second_spot_fire` burned area:** RH protected more assets (`0.325` vs `0.273`, `p=0.0040`) but had slightly higher total burned area (`1685.8` vs `1561.2` ha, `p=0.558`). Both fleets were saturated (censored at 480 min horizon).
4. **Cross-lane integration:** `world_dev.npz` stores `rel_humidity` in percent `[0, 100]` (declared in `world_dev.meta.json`), converted explicitly in `contracts.py`. See `docs/team/REQUESTS.md`.

## Blockers / Pending Actions
- **Push resolved:** All Lane A commits are pushed live to `origin/main` (Lane B already landed **B-5** at `714f835`). Global and local git identity are now configured as `mohammedayaad89-oss <mohammedayaad89@gmail.com>`.
- **Waiting on Lane B for A-8 finish:** `scripts/build_evidence.py`, `scripts/verify_submission.py`, `README.md`, and joint fresh-clone test.
- **Note:** `scripts/tasks.py test` runs `pytest` across all tests; `test_data_pipeline.py`, `test_chaos_cleaning.py`, `test_ml_leakage.py`, and `test_adaption_leakage.py` require Lane B's dependencies in `requirements-b.txt`.
Single-PC update. Quick run passed with isolated outputs. Added B2, travel-delay ablation, paired episode audit and separate resource counts. Full evaluation pending.
