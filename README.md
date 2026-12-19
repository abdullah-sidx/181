# FIRELINE — Wildfire Simulation & Firefighting Decision-Support Platform

> **IMPORTANT — Data Provenance (Hour-12 Checkpoint):** All metrics reported in this checkpoint were produced on **development data** (`data_provenance: "dev"`). Organiser core simulation datasets arrive at Hour 12 and are swapped in without code changes via [`docs/CORE_DATA_SWAP.md`](docs/CORE_DATA_SWAP.md). All unit types in [`configs/units.yaml`](configs/units.yaml) and spread constants in [`configs/sim.yaml`](configs/sim.yaml) are explicitly flagged as assumptions pending core specifications.

**Event:** OOTY HACKS 2026 (24h Hackathon · Team **HackHere**)

---

## Architecture

```mermaid
flowchart LR
    D["Data Ingest & Cleaning\n(data/, configs/data_mapping.yaml)"] --> W["World Contract\n(world_dev.npz + meta.json)"]
    W --> ML["Ignition Risk & Burn Prob\n(ml/, spatial-block CV)"]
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

| Scenario | B0 Burned (ha) | B1 Burned (ha) | RH Burned (ha) | p (RH vs B1) | B1 Assets Prot. | RH Assets Prot. | p (Assets) | RH Contain (min) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `calm` | 1487.2 | 967.3 | 99.9 | 4.11e-06 | 0.407 | 0.948 | 5.59e-09 | 211.7 |
| `wind_shift` | 1790.7 | 1530.0 | 1120.7 | 0.0002 | 0.239 | 0.582 | 2.05e-07 | 449.0 |
| `heatwave_low_humidity` | 1920.8 | 1812.8 | 1667.1 | 0.0008 | 0.214 | 0.427 | 9.31e-09 | 480.0 |
| `second_spot_fire` | 1849.7 | 1561.2 | 1685.8 | 0.5577 | 0.273 | 0.325 | 0.0040 | 480.0 |

### Planner Ablations (`data_provenance: "dev"`, `n=20` paired seeds, burned area ha)

| Scenario | `full` | `no_ensemble` | `no_wind_forecast` | `greedy_assignment` | `direct_attack_only` |
|---|---:|---:|---:|---:|---:|
| `wind_shift` | 1096.8 | 1207.5 | 1065.8 | 824.4 | 996.0 |
| `second_spot_fire` | 1684.4 | 1657.8 | 1675.0 | 1646.8 | 1635.8 |

### Resource Sensitivity (`wind_shift`, `n=12`, runtime `393.82s`)

| Unit Count | B1 Burned (ha) | RH Burned (ha) | B1 Assets Prot. | RH Assets Prot. |
|---:|---:|---:|---:|---:|
| 0 | 1790.4 | 1790.4 | 0.165 | 0.165 |
| 1 | 1786.5 | 1747.6 | 0.166 | 0.185 |
| 2 | 1748.0 | 1649.9 | 0.171 | 0.297 |
| 3 | 1666.0 | 1393.1 | 0.199 | 0.438 |
| 5 | 1588.1 | 987.5 | 0.205 | 0.617 |
| 7 | 1095.0 | 74.4 | 0.411 | 0.945 |

### Ignition Risk Model (`data_provenance: "dev"`, frozen spatial-block val `n=61`)

| Feature Set | Model | Val ROC-AUC | Val PR-AUC | Val Brier |
|---|---|---:|---:|---:|
| `weather_only` | `logistic_regression` | 0.7634 | 0.7822 | 0.1971 |
| `weather_only` | `gradient_boosting` | 0.8796 | 0.8062 | 0.1239 |
| `weather_plus_fwi` | `logistic_regression` | 0.9828 | 0.9839 | 0.0539 |
| `weather_plus_fwi` | `gradient_boosting` | 0.9806 | 0.9649 | 0.0329 |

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
| Use A: Ignition (B-4) | `running` | `a39c8d75-5914-4deb-a669-685e1a768246` | est. 2.0 credits; awaiting poll on Person B key for raw-vs-adapted delta |
| Use B: Copilot (B-6) | `offline ready / live invent_submitted` | `results/adaption_copilot.json` | fallback agreement 1.00, validity 1.00, grounding 1.00 |

### Data Quality & Chaos-Cleaning Report

- Source report: `results/data_quality_report.json` (`data_provenance: "dev"`)
- Chaos cleaning keys recorded: `clean_rows`, `messy_rows`, `cleaned_rows`, `row_recovery_rate`, `loader_meta`, `faults_injected`, `unit_inferences`, `header_renames`
<!-- END:EVIDENCE -->

---

## Key Limitations & Honest Findings
- **Development data only:** Core organiser datasets arrive at Hour 12 (`data_provenance: "dev"`). All results must be re-run after swapping into `data/raw/core/`.
- **Placeholder parameters:** All firefighting unit parameters (`configs/units.yaml`) and spread coefficients (`configs/sim.yaml`) are flagged as assumptions.
- **Mixed planner findings:** On `world_dev.npz`, `optimised_rh` beats `B1_greedy_nearest` strongly on burned area in `calm`, `wind_shift`, and `heatwave_low_humidity` and protects significantly more assets across all 4 scenarios — but on `second_spot_fire` both fleets saturate (burned area difference not significant), and in `wind_shift` ablations `greedy_assignment` outperformed Hungarian 1-to-1 matching (see injected table above and [`results/ablations.json`](results/ablations.json)). See [`docs/LIMITATIONS.md`](docs/LIMITATIONS.md) and [`STATUS.md`](STATUS.md).
- **Simulated propagation ground truth:** `results/ml_propagation.json` validates ensemble burn-probability maps against held-out simulated rollouts, not observed satellite perimeters.
- **Adaption AI pending items:** Live smoke test (B-1) succeeded (`7d60d803-e6b5-4b18-931b-8a5617e91551`). Use A (`dataset-a39c8d75-5914-4deb-a669-685e1a768246-1797702611055`) is submitted (`status: "running"`) and awaits polling with Person B's `ADAPTION_API_KEY`. Use B live fine-tune awaits Person A's `ADAPTION_API_KEY`; the deterministic template fallback is built, benchmarked, and committed.
