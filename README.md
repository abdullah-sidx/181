# FIRELINE — Wildfire Simulation & Firefighting Decision-Support Platform

> **IMPORTANT — Data Provenance (Hour-12 Checkpoint):** All metrics reported in this checkpoint were produced on **development data** (`data_provenance: "dev"`). Organiser files are absent. Final integration requires a source-specific adapter and validation per [`docs/CORE_DATA_SWAP.md`](docs/CORE_DATA_SWAP.md). All unit types in [`configs/units.yaml`](configs/units.yaml) and spread constants in [`configs/sim.yaml`](configs/sim.yaml) are explicitly flagged as assumptions pending core specifications.

**Event:** OOTY HACKS 2026 (24h Hackathon · Team **HackHere**)

---

## Replay the response offline

Open [figures/replay.html](figures/replay.html) locally after cloning. Switch fleet size and policy, scrub to the spot ignition, then compare remaining water and affected area at the cutoff. Regenerate another incident with `python scripts/tasks.py replay --scenario wind_shift --seed 1`. The initial risk overlay excludes future spot fires.

## Review the evidence

[Quick path](docs/JUDGE_QUICKPATH.md) | [Results audit](docs/RESULTS_AUDIT.md) | [Paired episodes](results/comparison.json)

The planner discounts threats a unit cannot reach this step. On the development scenarios it reduces average burned area against nearest-fire and static risk dispatch. A second ignition often remains active at the horizon. Resource and travel tradeoffs appear below.

![Paired area comparison](figures/comparison_burned_area.png)

## Architecture

```mermaid
flowchart LR
    D["Data Ingest & Cleaning\n(data/, configs/data_mapping.yaml)"] --> W["World Contract\n(world_dev.npz + meta.json)"]
    W --> ML["Ignition Risk & Burn Prob\n(ml/, region-month CV)"]
    W --> SIM["Vectorised Fire Engine\n(sim/, CRN, Rothermel-inspired)"]
    SIM --> PL["Receding-Horizon Planner\n(planner/, ensemble + Hungarian)"]
    PL --> AG["Generic Units & Baselines\n(agents/, configs/units.yaml)"]
    AG --> EV["Evaluation & Sensitivity\n(evaluation/, Wilcoxon + bootstrap CI)"]
    PL --> CP["Copilot & Offline Fallback\n(adaption/copilot.py, fallback.py)"]
    EV --> R["results/*.json & figures/*.png"]
    ML --> R
    CP --> R
    R --> BE["build_evidence.py + verify_submission.py"]
```

---

## Quickstart (Cross-Platform)

### Windows (PowerShell)
```powershell
python scripts/tasks.py setup
python scripts/tasks.py test
python scripts/tasks.py all
python scripts/tasks.py verify
```

### Linux / macOS
```bash
make setup
make test
make all
make verify
```

*(Optional cached-results viewer: `pip install streamlit && streamlit run src/fireline/viz/app.py`)*

---

## Rubric Traceability Table

| Criterion | Implementation Module(s) | Command | Committed Artifact(s) |
|---|---|---|---|
| Data quality, chaos cleaning & grid alignment | [`src/fireline/data/clean.py`](src/fireline/data/clean.py), [`src/fireline/data/align.py`](src/fireline/data/align.py), [`scripts/make_messy_data.py`](scripts/make_messy_data.py) | `python scripts/tasks.py data` | [`results/data_quality_report.json`](results/data_quality_report.json), [`docs/DATA_QUALITY.md`](docs/DATA_QUALITY.md), [`tests/test_chaos_cleaning.py`](tests/test_chaos_cleaning.py) |
| Hour-12 core-data swap readiness | [`configs/data_mapping.yaml`](configs/data_mapping.yaml), [`configs/units.yaml`](configs/units.yaml), [`src/fireline/contracts.py`](src/fireline/contracts.py) | `python scripts/tasks.py profile --path data/raw/dev` | [`docs/CORE_DATA_SWAP.md`](docs/CORE_DATA_SWAP.md) |
| Physics-based vectorised wildfire simulator | `src/fireline/sim/{states,weather,rothermel,engine,smoke}.py`, [`configs/sim.yaml`](configs/sim.yaml) | `python scripts/tasks.py simulate` | [`figures/sim_smoke.png`](figures/sim_smoke.png), [`tests/test_sim_invariants.py`](tests/test_sim_invariants.py) |
| Generic multi-agent constraints & baselines | `src/fireline/agents/{units,policies,runner}.py`, [`configs/units.yaml`](configs/units.yaml) | `python scripts/tasks.py test` | [`tests/test_agents.py`](tests/test_agents.py) |
| Receding-horizon planner & statistical eval | `src/fireline/planner/`, `src/fireline/evaluation/` | `python scripts/tasks.py evaluate` | [`results/comparison.json`](results/comparison.json), [`results/ablations.json`](results/ablations.json), [`results/sensitivity.json`](results/sensitivity.json), [`figures/comparison_burned_area.png`](figures/comparison_burned_area.png), [`figures/comparison_sensitivity.png`](figures/comparison_sensitivity.png) |
| Ignition risk & burn-probability validation | `src/fireline/ml/` | `python scripts/tasks.py train` | [`results/ml_metrics.json`](results/ml_metrics.json), [`results/ml_propagation.json`](results/ml_propagation.json), [`figures/ml_calibration.png`](figures/ml_calibration.png), [`figures/burn_probability_maps.png`](figures/burn_probability_maps.png) |
| Visual replay & AI-judge captions | [`src/fireline/viz/export_gif.py`](src/fireline/viz/export_gif.py) | `python -m fireline.viz.export_gif` | [`figures/b1_vs_optimised_strip.png`](figures/b1_vs_optimised_strip.png), [`figures/b1_vs_optimised.gif`](figures/b1_vs_optimised.gif), [`figures/CAPTIONS.md`](figures/CAPTIONS.md) |
| Adaption AI integration & offline Copilot | `src/fireline/adaption/{client,copilot,fallback}.py`, [`scripts/run_b6_copilot.py`](scripts/run_b6_copilot.py) | `python scripts/tasks.py copilot` | [`ADAPTION_INTEGRATION.md`](ADAPTION_INTEGRATION.md), [`results/adaption_smoke.json`](results/adaption_smoke.json), [`results/adaption_ignition.json`](results/adaption_ignition.json), [`results/adaption_copilot.json`](results/adaption_copilot.json), [`results/copilot_briefings.md`](results/copilot_briefings.md) |
| Reproducibility, audit & secret hygiene | [`scripts/build_evidence.py`](scripts/build_evidence.py), [`scripts/verify_submission.py`](scripts/verify_submission.py) | `python scripts/tasks.py verify` | [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md), [`docs/JUDGE_QUICKPATH.md`](docs/JUDGE_QUICKPATH.md), [`STATUS.md`](STATUS.md) |

---

## Measured Results (Injected Automatically — Zero Hand-Typed Numbers)

<!-- BEGIN:EVIDENCE -->
### Planner vs Baselines (`data_provenance: "dev"`, `data/processed/world_dev.npz`, `n=30` paired CRN seeds)

| Scenario | B0 Burned (ha) | B1 Burned (ha) | B2 Burned (ha) | RH Burned (ha) | p (RH vs B1) | B1 Assets Prot. | RH Assets Prot. | p (Assets) | RH Contain (min) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `calm` | 1486.3 | 986.5 | 1212.2 | 47.8 | 1.73e-06 | 0.390 | 0.967 | 1.86e-09 | 156.0 |
| `wind_shift` | 1797.0 | 1568.9 | 1546.0 | 151.8 | 1.73e-06 | 0.222 | 0.932 | 1.86e-09 | 239.0 |
| `heatwave_low_humidity` | 1919.5 | 1786.9 | 1750.0 | 835.5 | 1.86e-09 | 0.224 | 0.715 | 1.86e-09 | 406.7 |
| `second_spot_fire` | 1851.2 | 1610.6 | 1594.8 | 1111.1 | 1.73e-06 | 0.264 | 0.512 | 1.86e-09 | 476.0 |

### Operational tradeoffs

Times include the horizon for censored episodes. Tail area averages the worst ceiling-decile of runs. Water is in simulated charges.

| Scenario | Dispatch | Mean ha | Worst decile ha | Mean min | Censored | Water | Break cells | Resource index | Travel km | Assets saved | Decision ms mean / p95 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| calm | B0_no_intervention | 1486.3 | 1646.3 | 480.0 | 100.0% | 0.0 | 0.0 | 0.0 | 0.00 | 19.0% | 0.02 / 0.03 |
| calm | B1_greedy_nearest | 986.5 | 1405.7 | 448.3 | 90.0% | 66.4 | 11.7 | 78.1 | 24.42 | 39.0% | 0.36 / 0.71 |
| calm | B2_static_risk | 1212.2 | 1451.0 | 480.0 | 100.0% | 71.3 | 11.6 | 82.9 | 26.34 | 30.8% | 0.57 / 0.99 |
| calm | optimised_rh | 47.8 | 87.7 | 156.0 | 0.0% | 19.0 | 0.9 | 20.0 | 15.55 | 96.7% | 43.64 / 60.20 |
| wind_shift | B0_no_intervention | 1797.0 | 1835.0 | 480.0 | 100.0% | 0.0 | 0.0 | 0.0 | 0.00 | 16.4% | 0.02 / 0.04 |
| wind_shift | B1_greedy_nearest | 1568.9 | 1737.7 | 480.0 | 100.0% | 71.2 | 9.0 | 80.2 | 26.23 | 22.2% | 0.39 / 0.71 |
| wind_shift | B2_static_risk | 1546.0 | 1734.7 | 480.0 | 100.0% | 71.3 | 7.9 | 79.2 | 27.68 | 25.8% | 0.58 / 0.99 |
| wind_shift | optimised_rh | 151.8 | 662.3 | 239.0 | 10.0% | 30.2 | 2.0 | 32.3 | 21.84 | 93.2% | 47.89 / 66.80 |
| heatwave_low_humidity | B0_no_intervention | 1919.5 | 1940.3 | 480.0 | 100.0% | 0.0 | 0.0 | 0.0 | 0.00 | 15.3% | 0.02 / 0.03 |
| heatwave_low_humidity | B1_greedy_nearest | 1786.9 | 1918.3 | 480.0 | 100.0% | 71.1 | 8.2 | 79.3 | 26.69 | 22.4% | 0.38 / 0.70 |
| heatwave_low_humidity | B2_static_risk | 1750.0 | 1861.3 | 480.0 | 100.0% | 70.2 | 6.7 | 76.9 | 28.83 | 25.8% | 0.60 / 0.96 |
| heatwave_low_humidity | optimised_rh | 835.5 | 1616.7 | 406.7 | 63.3% | 50.3 | 5.1 | 55.4 | 34.32 | 71.5% | 49.36 / 60.21 |
| second_spot_fire | B0_no_intervention | 1851.2 | 1877.7 | 480.0 | 100.0% | 0.0 | 0.0 | 0.0 | 0.00 | 16.1% | 0.02 / 0.04 |
| second_spot_fire | B1_greedy_nearest | 1610.6 | 1846.7 | 480.0 | 100.0% | 70.6 | 9.1 | 79.7 | 27.49 | 26.4% | 0.38 / 0.71 |
| second_spot_fire | B2_static_risk | 1594.8 | 1817.0 | 480.0 | 100.0% | 70.0 | 7.7 | 77.7 | 28.65 | 30.9% | 0.68 / 1.23 |
| second_spot_fire | optimised_rh | 1111.1 | 1618.7 | 476.0 | 93.3% | 52.9 | 2.5 | 55.4 | 42.37 | 51.2% | 49.28 / 56.22 |

### Planner Ablations (`data_provenance: "dev"`, `n=20` paired seeds, burned area ha)

| Scenario | `full` | `no_delay_discount` | `no_ensemble` | `no_wind_uncertainty` | `greedy_assignment` | `direct_attack_only` |
|---|---:|---:|---:|---:|---:|---:|
| `wind_shift` | 124.3 | 983.2 | 149.9 | 111.7 | 174.3 | 91.8 |
| `second_spot_fire` | 1029.2 | 1683.1 | 1101.5 | 1075.8 | 1071.1 | 1147.5 |

### Resource Sensitivity (`wind_shift`, `n=12`, runtime `256.22s`)

Each value changes one factor. Negative differences favor forecast dispatch. Crossings are limited to sampled values.

| Factor | Value | B1 ha | B2 ha | Planner ha | Difference vs best ha |
|---|---:|---:|---:|---:|---:|
| unit_count | 0 | 1787.5 | 1787.5 | 1787.5 | +0.0 |
| unit_count | 1 | 1780.3 | 1780.2 | 1728.8 | -51.3 |
| unit_count | 2 | 1732.3 | 1737.9 | 1458.9 | -273.4 |
| unit_count | 3 | 1693.3 | 1678.8 | 659.2 | -1019.6 |
| unit_count | 5 | 1511.1 | 1546.2 | 87.6 | -1423.5 |
| unit_count | 7 | 1063.3 | 1083.4 | 52.5 | -1010.8 |
| speed_multiplier | 0.5 | 1693.4 | 1682.9 | 1522.2 | -160.8 |
| speed_multiplier | 0.75 | 1640.9 | 1651.0 | 1006.4 | -634.5 |
| speed_multiplier | 1.0 | 1511.1 | 1546.2 | 87.6 | -1423.5 |
| speed_multiplier | 1.5 | 948.7 | 1199.4 | 38.8 | -909.8 |
| strength_multiplier | 0.0 | 1719.5 | 1709.5 | 580.8 | -1128.8 |
| strength_multiplier | 0.25 | 1719.5 | 1714.3 | 563.6 | -1150.8 |
| strength_multiplier | 0.5 | 1708.5 | 1686.2 | 293.1 | -1393.2 |
| strength_multiplier | 0.75 | 1616.9 | 1657.8 | 93.8 | -1523.1 |
| strength_multiplier | 1.0 | 1511.1 | 1546.2 | 87.6 | -1423.5 |
| capacity_multiplier | 0.25 | 1597.3 | 1583.6 | 699.6 | -884.0 |
| capacity_multiplier | 0.5 | 1521.8 | 1569.5 | 163.0 | -1358.8 |
| capacity_multiplier | 1.0 | 1511.1 | 1546.2 | 87.6 | -1423.5 |
| capacity_multiplier | 2.0 | 1512.2 | 1544.9 | 87.7 | -1424.5 |

- unit_count ties or losses at 0
- speed_multiplier ties or losses at no tested value
- strength_multiplier ties or losses at no tested value
- capacity_multiplier ties or losses at no tested value

### Independent satellite transfer test

On 64 Next Day Wildfire Spread test patches, 1,763 of 244,585 known, previously inactive pixels had next-day detections. Average precision was 0.0574 versus 0.0367 for a neighborhood rule. Brier was 0.0072294 versus 0.0072081 for persistence. Ranking improved but probability error worsened.

This coarse terrain-only experiment uses assumed weather and fuels. Cumulative ignition and daily satellite detections differ.

### Ignition Risk Model (`data_provenance: "dev"`, frozen region-month val `n=61`)

| Feature Set | Model | Val ROC-AUC [95% CI] | Val PR-AUC | Val Brier [95% CI] |
|---|---|---:|---:|---:|
| `weather_only` | `logistic_regression` | 0.7634 [0.6299, 0.871] | 0.7822 | 0.1971 [0.1504, 0.2519] |
| `weather_only` | `gradient_boosting` | 0.8796 [0.7725, 0.97] | 0.8062 | 0.1239 [0.0617, 0.1992] |
| `weather_plus_fwi` | `logistic_regression` | 0.9828 [0.9548, 1.0] | 0.9839 | 0.0539 [0.0265, 0.0841] |
| `weather_plus_fwi` | `gradient_boosting` | 0.9806 [0.9387, 1.0] | 0.9649 | 0.0329 [0.0001, 0.0818] |

### Ensemble Burn-Probability Validation (`data_provenance: "dev"`, simulated truth caveat)

| Horizon | Steps | IoU (mean) | F1 (mean) | Brier (mean) |
|---|---:|---:|---:|---:|
| `+1h` | 6 | 0.6828 | 0.7836 | 0.0015 |
| `+3h` | 18 | 0.8163 | 0.8932 | 0.0077 |
| `+6h` | 36 | 0.8951 | 0.9427 | 0.0207 |

### Adaption AI Evidence Summary

| Use Case | Status | ID / Artifact | Measured Result |
|---|---|---|---|
| Smoke test (B-1) | `succeeded` | `7d60d803-e6b5-4b18-931b-8a5617e91551` | score 7.0 -> 8.4 (+20.0%, grade B->B) |
| Use A: Ignition (B-4) | `succeeded` | `a39c8d75-5914-4deb-a669-685e1a768246` | est. 2.0 credits. Text quality 6.0 to 8.6 |
| Use B: Copilot (B-6) | `offline ready / live not_launched` | `results/adaption_copilot.json` | template consistency only, agreement 1.00, validity 1.00, grounding 1.00 |

Offline simulation topic retrieval on 15 author-written queries scored 93.3% with original prompts and 86.7% after adding Adaption rewrites. Synthetic invent job status is `running`.

- logistic_regression adapted minus raw on frozen validation = `{'roc_auc': 0.0, 'pr_auc': 0.0, 'brier': 0.0001}`. Paired 95% intervals = `{'roc_auc': [0.0, 0.0], 'pr_auc': [0.0, 0.0], 'brier': [5.468620326367496e-05, 0.00023780902099822197]}`. Maximum change vs serialization control = 0.
- gradient_boosting adapted minus raw on frozen validation = `{'roc_auc': 0.0, 'pr_auc': 0.0, 'brier': 0.0}`. Paired 95% intervals = `{'roc_auc': [0.0, 0.0], 'pr_auc': [0.0, 0.0], 'brier': [0.0, 0.0]}`. Maximum change vs serialization control = 0.

### Data Quality & Chaos-Cleaning Report

- Source report: `results/data_quality_report.json` (`data_provenance: "dev"`)
- Chaos cleaning keys recorded: `clean_rows`, `messy_rows`, `cleaned_rows`, `row_recovery_rate`, `loader_meta`, `faults_injected`, `unit_inferences`, `header_renames`
<!-- END:EVIDENCE -->

---

## Key Limitations & Honest Findings
- **Development data only:** Core organiser datasets arrive at Hour 12 (`data_provenance: "dev"`). All results must be re-run after swapping into `data/raw/core/`.
- **Placeholder parameters:** All firefighting unit parameters (`configs/units.yaml`) and spread coefficients (`configs/sim.yaml`) are flagged as assumptions.
- The delayed spot fire remains difficult to contain. Travel increases under heat and secondary ignition. See [results audit](docs/RESULTS_AUDIT.md).
- Forecasts use simulated reference footprints. The weather-only model estimates fire-day occurrence on the historical dataset.
- Live Adaption evidence and current limitations are in [integration notes](ADAPTION_INTEGRATION.md).
