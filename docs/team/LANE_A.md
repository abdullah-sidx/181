# LANE A: Simulation, Agents, Planner, Evaluation (Person A)

## Paste this into your Antigravity agent first
```
You are the Lane A engineer on FIRELINE (OOTY HACKS 2026, 24h; this session = hours 0-12, then handoff
to Claude Code). Read docs/team/COORDINATION.md fully, then this file. Work through the checklist IN ORDER.
Only edit files your lane owns. After each item: run tests, tick the box, update status/A.md, then
git add -A && git commit -m "<given message>" && git pull --rebase origin main && git push origin lane-a.
Never invent dataset facts. Every metric is code-generated. If blocked >15 min, use the fixture/fallback,
log it in status/A.md, move on. The judge is an AI reading the repo, so make every claim verifiable
through committed artifacts and tests.
Model use: strongest reasoning model for A-2 and A-4; faster model for everything else.
```

## Simulator spec (A-2)
Cell states: unburned, burning, burned, suppressed/wet, firebreak, non-flammable.
Rothermel-inspired rate of spread: `ROS = base_ROS(fuel) * wind_factor * slope_factor * moisture_damping`.
- `wind_factor ~ exp(k * U * cos(theta))`, where theta is the angle between wind-toward and spread direction.
- `slope_factor ~ exp(a * tan(slope))` upslope, reduced downslope.
- `moisture_damping` goes to 0 at extinction moisture.

Spread uses 8 neighbours with diagonal distance 100*sqrt(2) m, converted to a per-10-min ignition probability.
Burn duration depends on fuel load. Weather varies per step. A batch dimension K runs ensemble rollouts in one vectorised pass.
RNG streams are keyed by `(scenario, seed, step)` so policies never perturb fire randomness (common random numbers).

## Checklist

### A-0 Joint scaffold (0:00-0:30, with Person B)
- [x] Split: A creates `pyproject.toml`, `requirements*.txt`, `Makefile`, `scripts/tasks.py` (targets: setup, data, train, simulate, evaluate, test, verify, all), `src/fireline/**/__init__.py`. B creates `.gitignore`, `.env.example`, `CLAUDE.md`/`AGENTS.md`, data inventory.
- [x] Create branch `lane-a`; confirm push access
- [x] Review S0 contracts together *(pushed on `main`; ready for Lane B review)*
- Commit: `chore(scaffold): project skeleton, task runner and dependency files`

### A-1 Contracts and synthetic world fixture (0:30-1:15)
- [x] `src/fireline/contracts.py`: `World`, `WeatherSeries`, `UnitSpec`, `RolloutResult`, `DecisionRecord` dataclasses (exactly as in COORDINATION section 2) + `validate_world()`
- [x] `tests/fixtures/synthetic_world.py`: 64x64 world with a hill, a ridge, a river/non-flammable strip, mixed fuels, assets, and a wind series with an optional mid-run shift
- [x] Merge to `main` (**S0**) *(pushed directly to `origin/main`)*
- Commit: `feat(contracts): frozen world/rollout/decision schemas and synthetic fixture world`

### A-2 Vectorised spread engine (1:15-3:45) [reasoning model]
- [x] `sim/{states,rothermel,weather,engine}.py` per the spec above; `rollout()` and `burn_probability_map()` match the contract
- [x] Config-driven coefficients in `configs/sim.yaml`, each with a comment saying whether it is dataset-derived or an assumption
- [x] `tests/test_sim_invariants.py`: determinism; no spread into non-flammable; downwind > upwind; upslope > downslope; wetter fuel slower; firebreak halts spread; CRN holds (same seed gives the same fire irrespective of policy calls)
- [x] Benchmark test: 100 steps x 32 ensemble < 5 s
- [x] `figures/sim_smoke.png` (burn scar shaped by wind and slope; the script generates it)
- [x] Merge to `main` (**S2**) *(pushed directly to `origin/main`, unblocking B-5)*
- Commit: `feat(sim): vectorised physics-based fire spread engine with invariant tests`

### A-3 Agents and baselines (3:45-5:00)
- [x] Read B's `docs/DATA_INVENTORY.md`; write `configs/units.yaml` strictly from dataset specs, flagging any gap as an assumption *(core specs arrive at hour 12; 3 generic dummy types flagged `assumption: true` per ADDENDUM)*
- [x] `agents/{units,policies,runner}.py`: movement limits, capacity, cooldowns, suppression effect, range, resource and travel accounting
- [x] Baselines: B0 no intervention, B1 greedy nearest-active-fire
- [x] Identical-initial-condition runner (same world, same ignition, same CRN seed)
- [x] `tests/test_agents.py`: constraints never violated (speed, cooldown, capacity)
- Commit: `feat(agents): multi-agent firefighting units, constraints and baseline policies`

### A-4 Receding-horizon planner (5:00-7:15) [reasoning model]
- [x] `planner/threat.py`: each step run K perturbed rollouts (wind and moisture uncertainty) -> per-cell P(burn), arrival time
- [x] `planner/assign.py`: score = `P(burn) * value * urgency - travel_cost`; assignment via `scipy.optimize.linear_sum_assignment`; respect speed, capacity, cooldown
- [x] `planner/policy.py`: actions = direct attack on head/flank, or pre-emptive wet line/firebreak on predicted corridors; hysteresis against target thrashing; replan every step with live weather
- [x] Write decision logs to `results/decision_logs/` in the contract schema. **Push the first rough logs by ~6:30 (S3) so B can start the Copilot converter** *(committed locally; push pending 403)*
- [x] 10-seed sweep vs B1; honest delta reported even if mixed *(B0=944.3 ha, B1=14.7 ha, optimised_rh=16.9 ha, containment 132 min vs 126 min)*
- [x] `tests/test_planner.py`: determinism, constraint compliance, log schema validity
- Commit: `feat(planner): receding-horizon threat-weighted optimiser with Hungarian assignment`

### A-5 Evaluation harness and ablations (7:15-9:15)
- [x] Scenarios in `configs/scenarios.yaml`: calm, wind_shift, heatwave_low_humidity, second_spot_fire; >= 30 paired seeds each
- [x] Metrics exactly as defined in COORDINATION section 2 (with the `censored` flag)
- [x] `evaluation/stats.py`: paired Wilcoxon, bootstrap 95% CI, effect sizes
- [x] Ablations: full vs no_ensemble, no_wind_forecast, greedy_assignment, direct_attack_only *(plus ADDENDUM sensitivity study: unit count, speed, capacity)*
- [x] Outputs: `results/comparison.json`, `results/ablations.json`, `results/sensitivity.json`, `figures/comparison_*.png` (include schema_version, data_provenance etc.)
- [x] Merge to `main` (**S4**) *(pushed directly to `origin/main`, unblocking B-6)*
- Commit: `feat(eval): paired baseline-vs-optimised evaluation with statistics, ablations and figures`

### A-6 Visual evidence for AI judges (9:15-10:00)
- [x] Script `viz/export_gif.py`: GIF/PNG strips of B1 vs Optimised, with risk-map overlay, wind arrows and unit trails
- [x] Short captions file `figures/CAPTIONS.md` (what each figure shows, which JSON backs it)
- [x] STRETCH (only after A-7, max 45 min): small Streamlit app that loads cached results/figures only *(`src/fireline/viz/app.py`; `streamlit` optional)*
- Commit: `feat(viz): deterministic figure and animation exports with captions`

### A-7 Real-data integration, robustness, performance (10:00-11:00)
- [x] Switch tests and eval from fixture to B's real `world_*.npz`; rerun everything; fix invariant or constraint failures
- [x] Edge cases: ignition on a boundary, no flammable path, all units on cooldown, zero wind, extreme wind
- [x] Runtime check for the full evaluation (document the time in `docs/`; keep under ~15 min)
- [x] Update `status/A.md` with weak spots and next-12h priorities
- Commit: `fix(sim): real-data integration, edge cases and runtime hardening`

### A-8 Joint finish (11:00-12:00, with Person B)
- [ ] Fresh-clone test together (temp directory, `python scripts/tasks.py all` then `verify`)
- [ ] Review README claims vs `results/*.json`
- [x] Confirm `CLAUDE.md` == `AGENTS.md` and `STATUS.md` is the handoff
- Commit: `docs: checkpoint verification and handoff notes (lane A)`

## If you finish early
Ablation depth (more planner variants), sensitivity analysis on the coefficients, a wind-forecast-error study, a scenario with limited units (resource-scarcity curve: burned area vs number of units). These are the figures an AI judge finds convincing.
