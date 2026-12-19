# FIRELINE Methodology (`docs/METHODOLOGY.md`)

## 1. Frozen Spatial & Physical Contracts (`src/fireline/contracts.py`)
- Standard grid: `64 × 64`, `100 m` cells (`1 cell = 1 ha`), `10 min` time steps, `[row, col] = [y, x]`, row `0` = north, col `0` = west.
- Wind convention: `wind_dir_deg` is meteorological **FROM** direction clockwise from north; converted to wind-toward unit vector exclusively inside `src/fireline/sim/weather.py`.
- All spread parameters live in `configs/sim.yaml` with `calibrated_from: dev|assumption|core`; all firefighting unit parameters live in `configs/units.yaml` with `assumption: true|false`.

## 2. Vectorised Wildfire Spread Simulator (`src/fireline/sim/`)
- Six cell states: `UNBURNED`, `BURNING`, `BURNED`, `SUPPRESSED` (wet), `FIREBREAK`, `NON_FLAMMABLE`.
- Rothermel-inspired rate of spread: `ROS = base_ROS(fuel) * exp(k * U * cos(theta)) * exp(a * tan(slope)) * eta_M(moisture)`.
  - Moisture damping polynomial decreases monotonically from `1.0` (dry) to `0.0` at extinction moisture.
  - 8-neighbour Poisson ignition hazard scales inversely by orthogonal (`100 m`) and diagonal (`100 * sqrt(2) m`) cell distances.
- **Common Random Numbers (CRN):** Spread RNG is keyed strictly by `(seed_key, "spread", step)` via `blake2b`, independent of policy calls so comparing policies is strictly paired.
- **Performance:** Fully vectorised across ensemble dimension `K` (`100 steps × 32 ensemble < 5 s`).

## 3. Multi-Agent Firefighting & Receding-Horizon Planner (`src/fireline/agents/`, `src/fireline/planner/`)
- Units enforce speed limits, water capacity, cooldown timers, suppression radius/strength, and optional firebreak capability strictly from `configs/units.yaml`.
- Baselines: `B0_no_intervention` and `B1_greedy_nearest`.
- Optimised policy (`RecedingHorizonPolicy`):
  1. Runs `K` perturbed lookahead rollouts on a **planner-only RNG stream** (never peeks at true future spread randomness).
  2. Computes per-cell `threat_score = P(burn) * value * urgency` and extracts spatially diverse direct-attack and pre-emptive corridor candidates.
  3. Solves unit-to-target assignment with `scipy.optimize.linear_sum_assignment` (Hungarian) plus target hysteresis and capability fit.
  4. Logs factual per-step `DecisionRecord` JSONL traces for auditability and Copilot training.

## 4. Statistical Evaluation & Sensitivity (`src/fireline/evaluation/`)
- 4 scenarios (`calm`, `wind_shift`, `heatwave_low_humidity`, `second_spot_fire`), `n=30` paired CRN seeds each.
- Metrics follow `COORDINATION.md` §2 exactly (`burned_area_ha`, `containment_time_min` with `censored` flag, `resource_use`, `travel_m`, `assets_protected_ratio`).
- Two-sided paired Wilcoxon signed-rank tests, percentile bootstrap 95% CIs (`n_boot=2000`), Cohen's $d_z$, rank-biserial correlation, and Cliff's delta.
- Component ablations (`no_ensemble`, `no_wind_forecast`, `greedy_assignment`, `direct_attack_only`) and resource sensitivity sweeps (unit count, speed multiplier, capacity multiplier) verify robustness across parameter shifts.

## 5. ML Risk Modeling & Validation (`src/fireline/ml/`)
- Ignition models (`LogisticRegression`, `GradientBoostingClassifier`) trained on frozen spatio-temporal blocks (`data/processed/ignition_table.parquet`; train `183`, val `61`, zero block overlap).
- Propagation validation (`results/ml_propagation.json`) evaluates ensemble `burn_probability_map()` footprints at `+1h`, `+3h`, and `+6h` (IoU, F1, Brier) against held-out simulated rollouts (**caveat:** truth is simulated, not observed satellite data).

## 6. Adaption AI Integration & Offline Fallback (`src/fireline/adaption/`)
- Verified SDK wrapper (`client.py`) performs cost estimates before every run, enforces credit caps, polls async jobs, and never commits `.env` or API keys.
- Use B (`copilot.py`, `fallback.py`) converts `results/decision_logs/*.jsonl` into held-out prompt/completion JSONL and ships a deterministic, zero-hallucination template briefing fallback verified for grounding and constraint validity.
