# FIRELINE · The Blackout

**HackHere · OOTY HACKS 2026 · Mission 01 and bonus mission**

FIRELINE reconstructs a wildfire from delayed, contradictory sensor readings. It predicts which cells may ignite next and coordinates a limited fleet under uncertainty. The organizer data describe a synthetic benchmark. This software is for research and demonstration only.

**[Dashboard screenshot](figures/blackout.preview.png)** · Open `figures/blackout.html` locally after cloning. Compare BLIND01 and BLIND02 at each checkpoint. Hover over the map to inspect a cell. The compass distinguishes physical downwind, the fitted wind response and the expected spread center. Switch to Fleet replay to see how simulated crews respond to partial observations. The replay is a separate experiment. No browser server, API key or network is required.

**Prediction summaries** · [Combined forecasts](outputs/blind_predictions_all.summary.md) · [BLIND01](outputs/blind_predictions_BLIND01.summary.md) · [BLIND02](outputs/blind_predictions_BLIND02.summary.md) · [Format assumption](outputs/FORMAT_NOTE.md)

[File guide and checksums](docs/LINK_AUDIT.md) · [Briefing](docs/problem/bonus_blackout.md) · [Evidence manifest](submission_manifest.json) · [Method audit](docs/RESULTS_AUDIT.md) · [Demo script](docs/DEMO_SCRIPT.md) · [Limitations](docs/LIMITATIONS.md) · [References](docs/REFERENCES.md)

## Walking skeleton

The submitted CSVs retain the **skeleton-v1** calibrated particle forecasts. The [estimator comparison](docs/CORE_EVIDENCE.md#matched-estimators) uses raw probabilities. The smoother scored better on CAL01 but worse on the synthetic twins. No replacement has demonstrated lower mean Brier on both leave-one-checkpoint-out CAL01 and matched twin experiments against the deployed skeleton. A better combined average alone cannot replace it. The [wind convention test](docs/WIND_CONVENTION.md) also retained the skeleton. No alternative cleared both paired confidence intervals. The fitted north-south reflection is specific to this benchmark.

With authorized inputs, run `python scripts/tasks.py regenerate` before publication. This rebuilds all blind CSVs in temporary storage from the cleaned release and fitted kernel, refits the calibration temperature, and checks both sets against the approved hashes. A failed run preserves the submitted files. Run `python scripts/tasks.py verify` to validate the public checkout without raw files.

## Verify or reproduce

Use a fresh Python 3.11 environment. Setup installs the pinned runtime and test dependencies. The next command checks the committed evidence, output hashes, probability constraints, paired comparisons, tests and Git history offline.

```sh
python scripts/tasks.py setup
python scripts/tasks.py verify
```

For regeneration, place the unchanged organizer archive `PS1_THE_BLACKOUT_Wind_Shift_Datasets.zip` at the repository root. Raw inputs stay local. [Data placement and extracted-file alternative](data/README.md). Verification without the archive checks cached artifacts and reports that distinction. The quick run writes analysis to `scratch/blackout/`. The full run replaces generated evidence.

```sh
python scripts/tasks.py blackout --quick
python scripts/tasks.py verify --full
```

<!-- BEGIN:EVIDENCE -->
## Results at a glance

- **Blind delivery** · 40,960 probability rows across 10 scenario checkpoints. All forecasts reproduced byte for byte after injecting delayed observations. The organizers supplied no blind labels.
- **CAL01 reconstruction** · Thermal assimilation reduced mean affected-state Brier error from 0.0470 to 0.0379 (19.4%, paired spatial 95% interval 12.6% to 25.9%) against the open-loop simulator with scenario weather and no thermal packets. Both scores precede temperature scaling. The checkpoints share one evolving fire.
- **Probability calibration** uses nested CAL01 validation. [Compare reliability before and after calibration](docs/CORE_EVIDENCE.md#held-out-calibration). Blind exports use the calibrated probabilities.
- **Containment** · On simulated CAL01 trials, belief dispatch averaged 2823.2 ha affected versus 3313.0 ha for the observed static baseline. Still, 86.7% of belief runs reached the time limit with active fire.

![Offline wildfire dashboard](figures/blackout.preview.png)

## Bonus Mission · The Blackout

Each checkpoint starts from the supplied ignition. The filter selects packets by arrival time, then replays them in measurement order. It scores competing fire histories with sensor-specific thermal likelihoods, discounts conflict and delay, and resamples local regions. Future winds mix persistence with abrupt shifts. Each particle tracks whether a cell was already affected before forecasting new spread.

### Which estimator produced the CSVs?

The submitted forecasts use the **localized trust-weighted particle filter** with 96 particles and joint temperature 1.50. The comparison below averages Brier over targets and checkpoints before recalibration. Lower is better. [Blind growth, wind response and limitations](docs/RESULTS_AUDIT.md#blind-sanity-checks).

| Estimator | CAL01 held-out Brier | Matched twins Brier |
|---|---|---|
| Localized particles | 0.04493 | 0.04605 |
| Trajectory smoother | 0.04404 | 0.05557 |
| Bayesian grid | 0.12216 | 0.17647 |

### CAL01 probability scores

Mean Brier error across held-out checkpoints. Lower is better. The reference control uses hourly weather only. The latest-reading rule predicts no new spread.

| Method | Active | Affected | New 30 min | New 60 min |
|---|---|---|---|---|
| Reference only | 0.06287 | 0.09122 | 0.04133 | 0.07162 |
| Scenario weather | 0.05153 | 0.04702 | 0.03719 | 0.06008 |
| Latest thermal | 0.15308 | 0.30586 | 0.04380 | 0.08267 |
| Unweighted filter | 0.05342 | 0.04188 | 0.03739 | 0.05913 |
| Weighted filter | 0.04793 | 0.03787 | 0.03639 | 0.05753 |

![Held-out state reconstruction and forecast](figures/blackout_maps.png)

[Sensor coverage and trust](figures/blackout_trust.png) · [Calibration curves](figures/blackout_calibration.png) · [Per-checkpoint metrics and intervals](docs/CORE_EVIDENCE.md) · [Causality audit](results/causality.json)

## Mission 01 · Simulation and containment

The transition model used 12,000 deduplicated edges with whole scenarios held out. ROC AUC was 0.8322 [0.8232, 0.8409], average precision 0.5761 and Brier error 0.1165. The simulator combines incoming edge hazards using elevation, distance, wind, moisture and fuel. A benchmark-specific north–south response correction improved development fit. See [methods and limitations](docs/RESULTS_AUDIT.md).

The following **simulations** use 30 paired physical seeds per weather scenario. Scenario names identify the weather and sensor schedule. The oracle sees the current simulated fire. The belief planner sees delayed observations. Neither sees future spread. Differences are planner minus baseline in hectares with paired bootstrap intervals. Negative values favor the planner.

| Weather | Information | Area (ha) | vs nearest [95% CI] | vs static [95% CI] | Still burning |
|---|---|---|---|---|---|
| CAL01 | Full state | 203.6 | -1659.7 [-2177.0, -1148.1] | -1239.9 [-1747.7, -739.2] | 6.7% |
| CAL01 | Belief | 2823.2 | -490.4 [-887.9, -156.6] | -489.8 [-887.8, -155.2] | 86.7% |
| BLIND01 | Full state | 182.7 | -1610.0 [-2113.8, -1099.6] | -1129.5 [-1666.1, -645.2] | 6.7% |
| BLIND01 | Belief | 3144.9 | -190.5 [-438.6, -45.0] | -206.5 [-449.9, -62.2] | 96.7% |
| BLIND02 | Full state | 74.4 | -1889.2 [-2411.8, -1362.7] | -1423.0 [-1991.3, -883.3] | 3.3% |
| BLIND02 | Belief | 3118.3 | -291.4 [-625.8, -49.4] | -286.4 [-620.1, -45.4] | 93.3% |

Belief dispatch used more charges than the observation-only baselines and travelled farther than observed nearest dispatch. The large gap to the oracle shows the cost of incomplete information. No asset map was supplied. The protected fraction counts burnable cells spared.

**Stress test** · 360 twin and dropout combinations, 1,440 intervention and control episodes. The twins test internal consistency and share the simulator’s assumptions. Losses can be non-monotonic.

![Dropout and intervention comparisons](figures/core_dispatch.png)

[Every KPI, tail risk and oracle gap](docs/CORE_EVIDENCE.md) · [Episode summary](results/core_comparison.summary.md) · [Dispatch fairness](docs/FAIRNESS.md)

## Adaption AI

**Mixed, inconclusive effect.** The [held-out transition evaluation](results/edge_adaption.json) compared 9,599 matched training prompts after excluding 1 conflicting identifier from both arms. The 2,400 original holdout rows cover 24 unseen scenarios. Rewriting slightly improved ranking and worsened Brier error. Every paired 95% interval includes zero.

| Metric | Raw text | Adapted text | Adapted minus raw | 95% CI |
|---|---|---|---|---|
| Brier | 0.12666 | 0.12727 | +0.00060 | [-0.00094, +0.00211] |
| AUROC | 0.79387 | 0.79551 | +0.00165 | [-0.00340, +0.00698] |
| Average precision | 0.50454 | 0.51195 | +0.00741 | [-0.00364, +0.01725] |

Intervals resample entire validation scenarios over 1,200 draws. The structured model remains deployed. [Methods](ADAPTION_INTEGRATION.md).

The completed training-only rewrite processed 183 development examples. Adaption's text score rose from 6.0 to 8.6. The numeric features matched a serialization control, so the rewrite added no predictive signal. The Invent retry generated 100 fictional scenarios. We extracted stress conditions from the prompts and replayed them in the simulator. The prompt-weighted mix changed raw twin Brier by +0.00377 [95% paired interval +0.00277, +0.00490] versus matched input. [Stress profiles](docs/CORE_EVIDENCE.md#invent-stress-profiles).

The first Invent attempt failed. The separate local augmentation test did not improve original accuracy. Only training examples were sent for the transition rewrite. [Integration and ablations](ADAPTION_INTEGRATION.md) · [Run log](docs/adaption/run_log.md)

<details>
<summary>Earlier development experiments and Adaption ablations</summary>

The following results use the old procedural world or supplementary datasets. They are excluded from the organizer benchmarks above.

During the wind shift, forecast dispatch affected **136.7 ha** on average versus **1525.3 ha** for nearest-fire dispatch. With a second ignition, **100%** of planner runs were still burning at the cutoff.

**Development comparison** · 30 paired seeds per scenario (2000–2029). Each policy faced the same starting conditions and spread draws. Fleet and spread parameters remain assumptions.

| Scenario | Mean area (ha) | vs nearest (ha) [95% CI] | vs static risk (ha) [95% CI] | Planner still burning at cutoff |
|---|---:|---:|---:|---:|
| calm | 39.8 | -755.7 [-925.4, -572.8] | -980.0 [-1107.2, -829.7] | 0.0% |
| wind_shift | 136.7 | -1388.6 [-1499.4, -1249.8] | -1431.4 [-1509.8, -1344.5] | 6.7% |
| heatwave_low_humidity | 824.8 | -1002.2 [-1198.5, -793.4] | -962.4 [-1169.2, -746.3] | 66.7% |
| second_spot_fire | 1238.8 | -409.3 [-514.9, -312.8] | -444.3 [-569.6, -329.6] | 100.0% |

Negative area differences favor forecast dispatch. These are paired bootstrap intervals conditional on the development scenarios. The spot fire remains uncontained at the cutoff. Heat and secondary ignition increase travel relative to both active baselines. The planner costs more compute per decision. See [fairness](docs/FAIRNESS.md).

![Paired area results](figures/comparison_burned_area.png)

### Planner vs Baselines (`data_provenance: "dev"`, `data/processed/world_dev.npz`, `n=30` paired CRN seeds)

| Scenario | B0 Burned (ha) | B1 Burned (ha) | B2 Burned (ha) | RH Burned (ha) | p (RH vs B1) | B1 Assets Prot. | RH Assets Prot. | p (Assets) | RH Contain (min) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `calm` | 1452.4 | 795.5 | 1019.8 | 39.8 | 9.31e-06 | 0.499 | 0.970 | 1.86e-09 | 145.0 |
| `wind_shift` | 1791.6 | 1525.3 | 1568.1 | 136.7 | 3.73e-09 | 0.252 | 0.928 | 1.86e-09 | 226.3 |
| `heatwave_low_humidity` | 1919.5 | 1827.0 | 1787.2 | 824.8 | 1.86e-09 | 0.200 | 0.722 | 1.86e-09 | 408.7 |
| `second_spot_fire` | 1847.5 | 1648.1 | 1683.1 | 1238.8 | 1.30e-08 | 0.271 | 0.468 | 3.73e-09 | 480.0 |

### Operational tradeoffs

Runs still burning at the cutoff contribute the full horizon to mean time. Tail area averages the largest 10% of affected areas, rounding the number of runs up. Water is measured in simulated charges.

| Scenario | Dispatch | Mean ha | Worst decile ha | Mean min | Censored | Water | Break cells | Resource index | Travel km | Assets saved | Decision ms mean / p95 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| calm | B0_no_intervention | 1452.4 | 1561.0 | 480.0 | 100.0% | 0.0 | 0.0 | 0.0 | 0.00 | 19.1% | 0.01 / 0.02 |
| calm | B1_greedy_nearest | 795.5 | 1361.0 | 393.0 | 73.3% | 58.2 | 8.9 | 67.1 | 22.58 | 49.9% | 0.24 / 0.62 |
| calm | B2_static_risk | 1019.8 | 1382.0 | 445.3 | 90.0% | 65.4 | 10.0 | 75.3 | 25.42 | 38.7% | 0.41 / 0.92 |
| calm | optimised_rh | 39.8 | 62.3 | 145.0 | 0.0% | 16.6 | 0.9 | 17.6 | 14.85 | 97.0% | 24.02 / 40.01 |
| wind_shift | B0_no_intervention | 1791.6 | 1827.7 | 480.0 | 100.0% | 0.0 | 0.0 | 0.0 | 0.00 | 16.6% | 0.02 / 0.03 |
| wind_shift | B1_greedy_nearest | 1525.3 | 1759.0 | 471.3 | 96.7% | 69.8 | 8.3 | 78.2 | 26.02 | 25.2% | 0.27 / 0.61 |
| wind_shift | B2_static_risk | 1568.1 | 1752.3 | 480.0 | 100.0% | 71.1 | 8.7 | 79.8 | 27.45 | 24.6% | 0.34 / 0.78 |
| wind_shift | optimised_rh | 136.7 | 594.3 | 226.3 | 6.7% | 29.2 | 1.8 | 31.0 | 21.12 | 92.8% | 26.31 / 41.96 |
| heatwave_low_humidity | B0_no_intervention | 1919.5 | 1939.3 | 480.0 | 100.0% | 0.0 | 0.0 | 0.0 | 0.00 | 15.2% | 0.01 / 0.02 |
| heatwave_low_humidity | B1_greedy_nearest | 1827.0 | 1915.0 | 480.0 | 100.0% | 71.0 | 8.4 | 79.4 | 26.29 | 20.0% | 0.23 / 0.56 |
| heatwave_low_humidity | B2_static_risk | 1787.2 | 1895.0 | 480.0 | 100.0% | 70.8 | 7.7 | 78.5 | 27.76 | 24.4% | 0.36 / 0.84 |
| heatwave_low_humidity | optimised_rh | 824.8 | 1609.7 | 408.7 | 66.7% | 51.6 | 6.0 | 57.6 | 33.57 | 72.2% | 28.81 / 45.28 |
| second_spot_fire | B0_no_intervention | 1847.5 | 1873.7 | 480.0 | 100.0% | 0.0 | 0.0 | 0.0 | 0.00 | 16.2% | 0.01 / 0.02 |
| second_spot_fire | B1_greedy_nearest | 1648.1 | 1823.0 | 480.0 | 100.0% | 71.1 | 9.3 | 80.4 | 26.62 | 27.1% | 0.22 / 0.53 |
| second_spot_fire | B2_static_risk | 1683.1 | 1829.3 | 480.0 | 100.0% | 70.6 | 8.2 | 78.8 | 28.44 | 27.7% | 0.36 / 0.75 |
| second_spot_fire | optimised_rh | 1238.8 | 1625.3 | 480.0 | 100.0% | 55.3 | 2.5 | 57.8 | 42.33 | 46.8% | 29.91 / 45.61 |

### Planner Ablations (`data_provenance: "dev"`, `n=20` paired seeds, burned area ha)

| Scenario | `full` | `no_delay_discount` | `no_ensemble` | `no_wind_uncertainty` | `greedy_assignment` | `direct_attack_only` |
|---|---:|---:|---:|---:|---:|---:|
| `wind_shift` | 135.2 | 1160.5 | 184.8 | 107.7 | 236.9 | 148.4 |
| `second_spot_fire` | 1352.0 | 1667.5 | 1249.5 | 1326.2 | 1233.8 | 1252.2 |

### Resource Sensitivity (`wind_shift`, `n=12`, runtime `146.6s`)

Each value changes one factor. Negative differences favor forecast dispatch. Crossings are limited to sampled values. The water-strength sweep includes wetting. Mechanical firebreaks remain available.

| Factor | Value | B1 ha | B2 ha | Planner ha | Difference vs best ha |
|---|---:|---:|---:|---:|---:|
| unit_count | 0 | 1793.8 | 1793.8 | 1793.8 | +0.0 |
| unit_count | 1 | 1787.9 | 1790.5 | 1729.3 | -58.6 |
| unit_count | 2 | 1736.2 | 1723.4 | 1397.6 | -325.8 |
| unit_count | 3 | 1670.8 | 1630.2 | 495.2 | -1135.0 |
| unit_count | 5 | 1562.0 | 1600.3 | 96.5 | -1465.5 |
| unit_count | 7 | 1177.7 | 1310.2 | 51.4 | -1126.2 |
| speed_multiplier | 0.5 | 1715.5 | 1713.7 | 1546.2 | -167.4 |
| speed_multiplier | 0.75 | 1665.2 | 1690.8 | 880.2 | -785.0 |
| speed_multiplier | 1.0 | 1562.0 | 1600.3 | 96.5 | -1465.5 |
| speed_multiplier | 1.5 | 1338.8 | 1340.0 | 41.4 | -1297.4 |
| strength_multiplier | 0.0 | 1788.6 | 1783.4 | 1781.8 | -1.7 |
| strength_multiplier | 0.25 | 1780.2 | 1780.7 | 1714.7 | -65.6 |
| strength_multiplier | 0.5 | 1747.8 | 1748.7 | 1615.6 | -132.2 |
| strength_multiplier | 0.75 | 1718.3 | 1686.9 | 1030.6 | -656.3 |
| strength_multiplier | 1.0 | 1562.0 | 1600.3 | 96.5 | -1465.5 |
| capacity_multiplier | 0.25 | 1626.8 | 1629.4 | 867.2 | -759.6 |
| capacity_multiplier | 0.5 | 1599.3 | 1610.2 | 337.2 | -1262.2 |
| capacity_multiplier | 1.0 | 1562.0 | 1600.3 | 96.5 | -1465.5 |
| capacity_multiplier | 2.0 | 1559.8 | 1595.2 | 96.2 | -1463.7 |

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
| Use B: Copilot (B-6) | `offline ready / fine-tuning not_launched` | `results/adaption_copilot.json` | template consistency only, agreement 1.00, validity 1.00, grounding 1.00 |

Offline simulation topic retrieval on 15 author-written queries scored 93.3% with original prompts and 86.7% after adding Adaption rewrites. Synthetic invent job status is `failed`.

- logistic_regression adapted minus raw on frozen validation = `{'roc_auc': 0.0, 'pr_auc': 0.0, 'brier': 0.0001}`. Paired 95% intervals = `{'roc_auc': [0.0, 0.0], 'pr_auc': [0.0, 0.0], 'brier': [5.468620326367496e-05, 0.00023780902099822197]}`. Maximum change vs serialization control = 0.
- gradient_boosting adapted minus raw on frozen validation = `{'roc_auc': 0.0, 'pr_auc': 0.0, 'brier': 0.0}`. Paired 95% intervals = `{'roc_auc': [0.0, 0.0], 'pr_auc': [0.0, 0.0], 'brier': [0.0, 0.0]}`. Maximum change vs serialization control = 0.

### Held-out Copilot diagnostic

An offline random forest learned action types from 325 wind-shift orders. On 720 second-ignition orders it achieved 90.4% accuracy versus 34.6% for always holding. Macro F1 was 0.592. Classes absent from training were ['move']. This diagnostic does not select coordinates, control dispatch or generate explanations. No LLM was fine-tuned.

**Local augmentation experiment** · The Adaption Invent request failed. It supplied no training examples. The simulator produced separate wind-shift runs at normal and reduced capacity, matched by seed and decision count. All variants use the same unmodified secondary-ignition holdout. These are exploratory results.

| Training set | Actions | Accuracy | Available-unit accuracy | Macro F1 | Unseen classes |
|---|---:|---:|---:|---:|---|
| Original | 325 | 90.4% | 85.4% | 0.5922 | move |
| Extra ordinary runs | 955 | 86.1% | 78.8% | 0.5823 | move |
| Extra runs at 25% capacity | 955 | 88.9% | 83.0% | 0.5915 | None |

Reduced capacity broadened action coverage. Neither augmentation improved on the original accuracy.

### Wind-shape diagnostic

The shape test uses a uniform fuel bed. Footprints are much rounder than the modified Anderson reference. This is a failed shape check. See [research notes](docs/RESEARCH_NOTES.md).

| Wind m/s | Modified reference L/W | Simulated mean span ratio | Mean head advance m/min |
|---:|---:|---:|---:|
| 0 | 1.000 | 1.005 | 6.84 |
| 2 | 1.505 | 1.011 | 7.75 |
| 4 | 2.463 | 0.983 | 8.41 |
| 6 | 4.149 | 0.962 | 9.05 |

The grid permits at most 10.0 m/min along a cardinal axis. Anderson's illustrative short-grass case at 5 mph and 8% moisture reaches 26.2 m/min. The engine cannot represent that regime. This illustrates a resolution limit. Fuel conditions differ between cases.

### Data Quality & Chaos-Cleaning Report

- Source report: `results/dev_data_quality_report.json` (`data_provenance: "dev"`)
- Fault injection converted 120 source rows to 130. Cleaning returned 120. Row count recovery alone does not guarantee value recovery.
- Mock swap repairs = `{'duplicates': 1, 'weather_imputations': 2, 'missing_elevation': 1}`. [Rehearsal instructions](docs/CORE_DATA_SWAP.md).

</details>
<!-- END:EVIDENCE -->

## Rubric traceability

| Objective | Implementation | Inspect |
|---|---|---|
| Multisource data quality and integration | [Release adapter](src/fireline/blackout/data.py) | [Repairs and hashes](results/data_quality_report.json) |
| Predictive model and physical consistency | [Grouped ignition model and landscape](src/fireline/blackout/model.py) | [Folds and calibration grid](results/kernel.json) |
| Crew coordination, resources, travel and containment | [Assignment and common action rules](src/fireline/blackout/dispatch.py) | [KPI tables](docs/CORE_EVIDENCE.md) |
| Interactive visualization and adaptability | [Viewer generator](src/fireline/blackout/viewer.py) | [Dashboard screenshot](figures/blackout.preview.png) |
| Hidden state and unreliable sensors | [Localized particle filter](src/fireline/blackout/filter.py) | [Sensor diagnostics](results/blackout.summary.md) |
| Cell forecasts and arrival-time compliance | [Prediction pipeline](src/fireline/blackout/forecast.py) | [Counterfactual replay](results/causality.json) |
| Uncertain containment and observation loss | [Twin experiment](src/fireline/blackout/dispatch.py) | [Episode averages](results/core_comparison.summary.md) |
| Adaption AI, training, augmentation and evaluation | [Integration](ADAPTION_INTEGRATION.md) | [Ignition ablation](results/adaption_ignition.json) and [Copilot experiment](results/adaption_copilot.json) |
| Reproducibility and technical understanding | [Evidence checks](src/fireline/blackout/check.py) | [Technical review](docs/SELF_AUDIT.md) |
