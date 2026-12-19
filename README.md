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
| `calm` | 1487.2 | 967.3 | 1060.7 | 50.2 | 3.88e-06 | 0.407 | 0.965 | 3.73e-09 | 153.3 |
| `wind_shift` | 1790.7 | 1530.0 | 1590.8 | 170.3 | 1.92e-06 | 0.239 | 0.921 | 1.86e-09 | 235.7 |
| `heatwave_low_humidity` | 1920.8 | 1812.8 | 1789.1 | 598.3 | 1.86e-09 | 0.214 | 0.791 | 1.86e-09 | 365.0 |
| `second_spot_fire` | 1849.7 | 1561.2 | 1664.3 | 1119.5 | 2.37e-05 | 0.273 | 0.510 | 1.86e-09 | 477.7 |

### Operational tradeoffs

Times include the horizon for censored episodes. Tail area averages the worst ceiling-decile of runs. Water is in simulated charges.

| Scenario | Dispatch | Worst decile ha | Mean min | Censored | Water | Firebreak cells | Travel km |
|---|---|---:|---:|---:|---:|---:|---:|
| calm | B1_greedy_nearest | 1480.7 | 434.7 | 86.7% | 64.2 | 0.8 | 23.52 |
| calm | B2_static_risk | 1476.3 | 446.0 | 90.0% | 65.7 | 0.7 | 24.54 |
| calm | optimised_rh | 109.0 | 153.3 | 0.0% | 17.7 | 1.0 | 15.53 |
| wind_shift | B1_greedy_nearest | 1760.3 | 469.0 | 96.7% | 69.7 | 0.7 | 23.86 |
| wind_shift | B2_static_risk | 1772.3 | 480.0 | 100.0% | 70.7 | 0.7 | 26.40 |
| wind_shift | optimised_rh | 734.7 | 235.7 | 13.3% | 29.6 | 1.5 | 21.88 |
| heatwave_low_humidity | B1_greedy_nearest | 1925.7 | 480.0 | 100.0% | 71.1 | 0.4 | 26.13 |
| heatwave_low_humidity | B2_static_risk | 1929.7 | 480.0 | 100.0% | 70.3 | 0.6 | 27.74 |
| heatwave_low_humidity | optimised_rh | 1537.7 | 365.0 | 50.0% | 45.4 | 3.7 | 31.35 |
| second_spot_fire | B1_greedy_nearest | 1840.7 | 480.0 | 100.0% | 70.1 | 0.7 | 27.63 |
| second_spot_fire | B2_static_risk | 1829.0 | 480.0 | 100.0% | 70.9 | 1.0 | 27.19 |
| second_spot_fire | optimised_rh | 1537.7 | 477.7 | 96.7% | 54.6 | 2.5 | 41.72 |

### Planner Ablations (`data_provenance: "dev"`, `n=20` paired seeds, burned area ha)

| Scenario | `full` | `no_delay_discount` | `no_ensemble` | `no_wind_forecast` | `greedy_assignment` | `direct_attack_only` |
|---|---:|---:|---:|---:|---:|---:|
| `wind_shift` | 158.9 | 1096.8 | 238.8 | 162.7 | 134.7 | 156.0 |
| `second_spot_fire` | 1151.6 | 1684.4 | 1141.3 | 1161.4 | 1205.3 | 1034.2 |

### Resource Sensitivity (`wind_shift`, `n=12`, runtime `98.52s`)

| Unit Count | B1 Burned (ha) | RH Burned (ha) | B1 Assets Prot. | RH Assets Prot. |
|---:|---:|---:|---:|---:|
| 0 | 1790.4 | 1790.4 | 0.165 | 0.165 |
| 1 | 1786.5 | 1735.5 | 0.166 | 0.188 |
| 2 | 1748.0 | 1350.2 | 0.171 | 0.407 |
| 3 | 1666.0 | 664.6 | 0.199 | 0.760 |
| 5 | 1588.1 | 200.1 | 0.205 | 0.899 |
| 7 | 1095.0 | 58.3 | 0.411 | 0.956 |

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
| Use A: Ignition (B-4) | `running` | `a39c8d75-5914-4deb-a669-685e1a768246` | est. 2.0 credits; raw vs adapted results in ignition JSON when available |
| Use B: Copilot (B-6) | `offline ready / live not_launched` | `results/adaption_copilot.json` | template consistency only, agreement 1.00, validity 1.00, grounding 1.00 |

Offline simulation topic retrieval on 15 author-written queries scored 93.3% with original prompts and 86.7% after adding Adaption rewrites. Synthetic invent job status is `running`.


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
