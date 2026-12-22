# What the results establish

The [core evidence tables](CORE_EVIDENCE.md) separate a labelled benchmark, blind predictions and controlled simulations. All are synthetic. The original development comparison remains in a collapsed section of the README and at the checkpoint-pre-blackout tag.

## Physical spread and calibration

The release adapters normalize units before estimating gradients. For each active source and burnable neighbor we compute signed uphill angle from the elevation difference divided by the actual edge length, project the wind vector along that edge and use the receptor's density and moisture. A standardized logistic regression learns transition odds from historical edges. Medians and scalers are fitted inside scenario-disjoint folds. The final deployment coefficients use all historical groups. Missing terrain moisture is recorded and included as a feature. The density flag is retained for audit because historical density has no corresponding missing examples.

For an edge with probability p, its ignition hazard is −log(1−p). We sum incoming hazards, scale by the selected time multiplier and a bounded temperature and humidity adjustment, then convert back with one minus the exponential survival probability. Neighbors update synchronously. Rock and grid boundaries block edges. Burn age advances until the selected duration. The model cannot cross multiple grid columns within a single update.

CAL01 supplies independent labels relative to the simulator. The earlier self-simulation validation could only show consistency. For each checkpoint, fit duration, time multiplier and north-response sign on the other checkpoints. Minimize the mean absolute log ratio of smoothed predicted to measured cell counts over the four targets plus twice the affected-mask Brier error. For final blind inference, use all CAL01 checkpoints. No BLIND labels were provided or inferred for model selection.

The initial physical convention sent the plume north during a phase when the labelled footprint grew south. The calibration grid therefore compares the standard north component and its reflection. Both retain the meteorological from direction, original cell IDs and east component. The selected reflection is an empirical benchmark correction. The source does not establish that its coordinates are wrong. The grid and loss were developed after examining CAL01, so leave-one-checkpoint-out scores are exploratory. They share a landscape, fire history and overlapping observations. This is neither an independent incident test nor a chronological backtest.

## Observation and forecast

Fit smoothed histograms by source and state using exact measurement-time matches to labelled calibration snapshots. States are unburned, spent and active. Compare quality-conditioned likelihoods against plain histograms by holding out individual calibration times within each training fold. Only use a split if it reduces out-of-fold negative log likelihood. The [observation report](CORE_EVIDENCE.md#observation-model) shows the test. The quality hint is not interpreted as a probability.

The operational inference function receives fitted parameters. It filters by scenario and arrival before processing readings, grouping by event time only after that filter. Late arrivals can revise the inferred past. No blind scenario borrows weather or observations from another. The [counterfactual replay](../results/causality.json) freezes the calibration model and injects impossible future packets into each scenario stream. It checks raw floating-point bytes and exported CSV bytes.

For a thermal observation, compare it with the mean from other sources in the same local space-time bin. Fall back to a neutral discrepancy in isolation. Pool discrepancies within larger regions and time windows, shrinking toward a common prior. Downweight disagreements, delayed measurements and saturation. Agreement can reward coordinated mistakes. The heatmap shows received coverage and relative weight, not a calibrated probability that a source is truthful.

The ensemble simulates full grids from the public ignition with uncertain spread rates and wind. Each tile carries local particle weights. Resample that tile systematically when effective sample size drops below half the ensemble. Localization helps prevent distant observations from collapsing the entire ensemble, but resampling can introduce seams and disrupt long-range correlations. For forecasts, each particle carries its own wind-change time, sign and magnitude, or persists. Compute new spread by intersecting future affected cells with each particle's currently untouched mask. A subsequent cooling event cannot erase a past ignition.

The reference control uses the hourly station baseline without live packets. The open-loop control uses scenario weather without thermal updates. The naive rule thresholds the last available thermal measurement and assumes no spread. The unweighted filter uses the same physical model and emissions without trust discounts. See the [calibration curves](../figures/blackout_calibration.png). The comparison uses uncalibrated probabilities. The deployed CSVs use the nested calibration procedure below.

## Containment

Full-state and observation-limited experiments share the same engine and action executor. The full-state optimizer is labelled oracle because it sees the current fire. It has no knowledge of future draws and is not a mathematical upper bound. The reported oracle gap is a paired area difference. The observation-limited policy cannot read the hidden grid, even when the viewer reveals it for review. [Fairness audit](FAIRNESS.md).

A twin uses the scenario's causal weather stream, sensor sampling locations, delays and coverage gaps. It generates measurements from the fitted emission distributions, injects occasional inverted readings and removes nested subsets of packets. No released thermal values drive the generated observations. Twins compare operational responses in a known environment. Their scores cannot substitute for withheld organizer labels. Increasing dropout generally hurts reconstruction, with some reversals at intermediate levels.

Area includes every cell ever ignited. Unfinished runs contribute the horizon to restricted mean containment time. Spared area is a proxy for protected assets. The baseline resource metric is charges spent, including misses. The belief controller often expends nearly the entire reservoir and still misses much of the perimeter. Large full-state mean gains partly reflect early extinguishment of a single ignition. The worst decile and high censoring rates show why those averages cannot stand alone.

## Statistics

Historical classifier intervals resample entire historical scenario groups. Checkpoint intervals resample square spatial blocks, retaining tied scores. We report average precision, ROC AUC, Brier, clipped natural-log loss, expected calibration error, F1 and IoU. Dispatch intervals resample paired seeds separately for each weather scenario. These descriptive intervals condition on the selected configuration, with no multiplicity adjustment. Nearby blocks may remain correlated and shared seeds do not create independent weather regimes.

## Competing estimators

Run `python scripts/tasks.py studies` after preprocessing and kernel fitting. The [paired comparison](CORE_EVIDENCE.md#matched-estimators) uses a common causal packet stream. The grid filter propagates independent age marginals, applies a local Bayesian update and persists the last wind. Independence can inflate fire spread when nearby arrivals are correlated. The smoother reweights complete unresampled trajectories by tile. Because cells never reignite, the terminal age determines each past state. The particle filter resamples tiles when effective sample size falls.

The smoother edges ahead on CAL01. Particles win under equal weighting of CAL01 and the twin suite. The twins reuse the simulator family, so this choice may favor particles. Training folds share terrain and incident history. Neither score establishes blind accuracy. The grid comparison also changes forecast uncertainty, so it measures the entire estimator package.

## Stress design

Each [paired case](../results/stress.json) holds the ignition, latent fire, packet draws and estimator seed fixed. Synthetic shifts vary in direction and happen before or after the forecast origin. The forecaster sees wind only through the cutoff. A heading error enters only the rollout. Sensor error mixes the learned thermal-bin distribution with its reflection. Alternating sector outages remove measurements before trust estimation. The combined stress produced the largest average degradation. The bootstrap describes this finite design, with repeated terrains and packet schedules. It cannot quantify geographic transfer.

## Calibration and deployment

The [reliability plot](CORE_EVIDENCE.md#held-out-calibration) pools held-out cells into equal-width probability bins. Marker area increases with bin count. ECE averages absolute prediction-frequency gaps weighted by count. A reliability curve can hide large local misses. The raw particle benchmark remains the comparison for estimator selection and dispatch.

To preserve nesting, separate each forecast into burning, spent, first ignition in the short window, first ignition in the remaining window and still untouched. Raise each mass to the inverse temperature, normalize and recombine. Structural zeroes stay zero. Each outer checkpoint is excluded when fitting the sensor model, spread parameters and temperature. Each inner prediction also excludes its own checkpoint. Select temperature by mean inner Brier. Some forecast windows overlap other observation histories on this same incident. These are retrospective development folds, with no geographic independence.

Every target improved on pooled Brier and ECE. The longest horizon saw only a marginal Brier gain. The export temperature uses all out-of-fold CAL01 predictions. Blind accuracy remains unknown. The pre-calibration exports are preserved at the checkpoint-pre-calibration tag.

## Where forecasts fail

The largest mean Brier error occurred at step 54. The expected area of new spread over the following hour differed from the observed total by +174.4 ha. At step 66 the difference was -90.5 ha. A uniform downward adjustment would worsen an existing underestimate. These are held-out CAL01 results after calibration.

![Signed forecast errors across checkpoints](../figures/calibration_errors.png)

Each block spans 4 cells on each side. The ring marks the block and target with the highest mean squared error in that row. Opposite errors can cancel within a block. Signed area is expected minus observed. See [the case records](../results/failure_cases.json).

| Step | Mean Brier | Active | Affected | New 30 min | New 60 min | New 60 min bias (ha) | Worst block target |
|---|---|---|---|---|---|---|---|
| 18 | 0.01443 | 0.01284 | 0.01072 | 0.01255 | 0.02160 | +27.4 | new_affected_3 |
| 30 | 0.02914 | 0.02760 | 0.02084 | 0.02493 | 0.04319 | +120.3 | new_affected_6 |
| 42 | 0.05206 | 0.04949 | 0.03929 | 0.04299 | 0.07645 | +145.0 | burning_now |
| 54 | 0.06494 | 0.06810 | 0.05829 | 0.04976 | 0.08359 | +174.4 | new_affected_6 |
| 66 | 0.05837 | 0.06716 | 0.05666 | 0.04714 | 0.06253 | -90.5 | burning_now |

<!-- end failures -->

<!-- release checks -->
## Claim and validation ledger

| Claim | Fitted or specified using | Scored against | Primary evidence |
|---|---|---|---|
| Transition AUROC and AP | Historical training scenarios, with fold-specific scaling and imputation | Untouched historical scenario groups | [Kernel](../results/kernel.json) |
| Reconstruction gain | Other CAL01 checkpoints for emissions and spread | Held-out CAL01 affected cells versus the open loop with scenario weather | [Paired losses](../results/release_audit.json) |
| Temperature calibration | Nested inner fits excluding the outer checkpoint | Outer checkpoint labels versus unchanged particle marginals | [Reliability](../results/reliability.json) |
| Estimator ranking | Shared physics and observation assumptions | Separate CAL01 and simulator-generated cases, before temperature adjustment | [Estimator study](../results/estimators.json) |
| Containment, consumption and travel | Release fleet and physics fitted on CAL01 | Matched synthetic episodes against observed static, nearest and oracle arms | [Trial records](../results/core_comparison.summary.md) |
| Blind files | All CAL01 folds and historical groups | Schema, replay and internal consistency only. No released labels | [Arrival checks](../results/causality.json) |
| Development rewrite | Training rows only | Frozen development holdout versus raw and serialized inputs | [Development ablation](../results/adaption_ignition.json) |

### Paired reconstruction uncertainty

The open-loop simulator receives scenario weather and no thermal updates. Its mean affected-state Brier score was 0.047016. The uncalibrated trust-weighted filter scored 0.037874. One minus their filter-to-baseline ratio gives 19.4% relative error reduction, with a paired 95% interval of 12.6% to 25.9%. The absolute Brier improvement interval is 0.00566 to 0.01277.

Resample 8 × 8 spatial blocks with replacement for 4,000 draws. Retain each block's entire checkpoint history in both arms. This conditions on fitted forecasts and the chosen spatial scale. It omits between-incident variation and tuning uncertainty.

### Outer folds

Every scored checkpoint is omitted from emission counts, source-quality model selection and spread selection. Temperature uses the same outer exclusion and a further inner holdout. Held-out observations available by the decision time remain valid inputs. This retrospective split can train on later checkpoints in the same incident.

| Held out | Fit steps | Duration | Scale | North sign | Temperature | Emission matches |
|---|---|---|---|---|---|---|
| 18 | 30, 42, 54, 66 | 6 | 0.8 | -1 | 1.5 | 1845 |
| 30 | 18, 42, 54, 66 | 6 | 0.9 | -1 | 1.5 | 1964 |
| 42 | 18, 30, 54, 66 | 6 | 0.9 | -1 | 1.5 | 1847 |
| 54 | 18, 30, 42, 66 | 6 | 0.9 | -1 | 1.5 | 1831 |
| 66 | 18, 30, 42, 54 | 5 | 0.95 | -1 | 1.5 | 1785 |

## Blind sanity checks

Expected affected cells are sums of probabilities. CAL01 supplies a scale comparison only. A scenario may legitimately diverge from this curve. Each posterior is reconstructed separately, so monotonicity across releases is a diagnostic.

| Scenario | Step | Burning | Affected | CAL01 affected | New short | New long |
|---|---|---|---|---|---|---|
| BLIND01 | 18 | 97.8 | 143.6 | 170 | 94.2 | 226.2 |
| BLIND01 | 30 | 237.5 | 470.8 | 569 | 182.2 | 400.6 |
| BLIND01 | 42 | 388.4 | 1137.2 | 1211 | 273.0 | 581.2 |
| BLIND01 | 54 | 546.2 | 2109.6 | 2060 | 327.7 | 649.1 |
| BLIND01 | 66 | 455.2 | 3008.1 | 2920 | 198.6 | 360.2 |
| BLIND02 | 18 | 101.6 | 152.0 | 170 | 94.1 | 220.0 |
| BLIND02 | 30 | 254.0 | 583.1 | 569 | 169.5 | 383.0 |
| BLIND02 | 42 | 405.7 | 1241.4 | 1211 | 265.3 | 553.3 |
| BLIND02 | 54 | 509.0 | 2135.1 | 2060 | 320.9 | 644.0 |
| BLIND02 | 66 | 428.1 | 3049.8 | 2920 | 191.5 | 356.2 |

### Wind and front direction

Bearings are clockwise from north. Front points from the current burning centroid toward expected new spread over the next hour. A short displacement makes this bearing unstable. To isolate wind response, reverse only the final forecast wind and subtract that counterfactual spread centroid from the original. This uses identical posterior histories and random draws. The response is a sensitivity test.

| Incident | Step | From ° | Physical downwind ° | Fitted downwind ° | Front ° | Offset cells | Response ° | Physical gap ° |
|---|---|---|---|---|---|---|---|---|
| BLIND01 | 18 | 80.2 | 260.2 | 279.8 | 257.4 | 0.5 | 279.6 | 19.4 |
| BLIND01 | 30 | 237.1 | 57.1 | 122.9 | 140.9 | 2.2 | 131.2 | 74.1 |
| BLIND01 | 42 | 247.9 | 67.9 | 112.1 | 71.6 | 1.5 | 116.0 | 48.1 |
| BLIND01 | 54 | 148.7 | 328.7 | 211.3 | 289.6 | 3.6 | 213.8 | 114.9 |
| BLIND01 | 66 | 162.8 | 342.8 | 197.2 | 41.6 | 5.6 | 189.4 | 153.4 |
| BLIND02 | 18 | 80.1 | 260.1 | 279.9 | 344.0 | 0.3 | 277.8 | 17.7 |
| BLIND02 | 30 | 317.8 | 137.8 | 42.2 | 15.3 | 1.0 | 40.1 | 97.7 |
| BLIND02 | 42 | 316.5 | 136.5 | 43.5 | 128.3 | 0.9 | 38.3 | 98.2 |
| BLIND02 | 54 | 174.1 | 354.1 | 185.9 | 160.0 | 2.5 | 185.0 | 169.2 |
| BLIND02 | 66 | 170.8 | 350.8 | 189.2 | 64.1 | 5.6 | 179.8 | 170.9 |

The wind response follows the benchmark-specific reflected axis within 9.4°. It differs from physical downwind by over a right angle in 6 of 10 cases. Terrain, previously burned cells and boundaries can also displace the front. These outputs are unsuitable for physical wind guidance. No blind labels establish which convention generalizes.

### Probability distributions

Each entry shows mean, median and upper decile across all cells. See [histograms and endpoint counts](../results/release_audit.json).

| Incident | Step | burning_now | affected_now | new_affected_3 | new_affected_6 |
|---|---|---|---|---|---|
| BLIND01 | 18 | 0.024 / 0.000 / 0.019 | 0.035 / 0.000 / 0.024 | 0.023 / 0.000 / 0.072 | 0.055 / 0.000 / 0.247 |
| BLIND01 | 30 | 0.058 / 0.000 / 0.239 | 0.115 / 0.000 / 0.557 | 0.044 / 0.000 / 0.195 | 0.098 / 0.000 / 0.437 |
| BLIND01 | 42 | 0.095 / 0.000 / 0.385 | 0.278 / 0.016 / 1.000 | 0.067 / 0.000 / 0.260 | 0.142 / 0.018 / 0.498 |
| BLIND01 | 54 | 0.133 / 0.000 / 0.486 | 0.515 / 0.573 / 1.000 | 0.080 / 0.000 / 0.283 | 0.158 / 0.000 / 0.536 |
| BLIND01 | 66 | 0.111 / 0.000 / 0.421 | 0.734 / 0.955 / 1.000 | 0.048 / 0.000 / 0.201 | 0.088 / 0.000 / 0.368 |
| BLIND02 | 18 | 0.025 / 0.000 / 0.010 | 0.037 / 0.000 / 0.014 | 0.023 / 0.000 / 0.071 | 0.054 / 0.000 / 0.222 |
| BLIND02 | 30 | 0.062 / 0.000 / 0.237 | 0.142 / 0.000 / 0.818 | 0.041 / 0.000 / 0.181 | 0.094 / 0.000 / 0.415 |
| BLIND02 | 42 | 0.099 / 0.000 / 0.419 | 0.303 / 0.004 / 1.000 | 0.065 / 0.000 / 0.255 | 0.135 / 0.000 / 0.506 |
| BLIND02 | 54 | 0.124 / 0.000 / 0.464 | 0.521 / 0.599 / 1.000 | 0.078 / 0.000 / 0.284 | 0.157 / 0.000 / 0.538 |
| BLIND02 | 66 | 0.105 / 0.000 / 0.400 | 0.745 / 0.975 / 1.000 | 0.047 / 0.000 / 0.199 | 0.087 / 0.000 / 0.384 |

### Test a physical forecast direction

Freeze the assimilated particles, wind readings and future random draws. Change only the north component during the forecast or average both conventions before applying the same fold temperature. Raw current-state probabilities agree exactly before joint calibration. Positive differences mean higher error than skeleton-v1. Intervals resample CAL01 spatial blocks with their full histories or complete twin worlds.

| Suite | Rollout | Mean Brier | Paired change | 95% interval |
|---|---|---|---|---|
| cal | skeleton | 0.043787 | +0.000000 | [+0.000000, +0.000000] |
| cal | standard | 0.044709 | +0.000922 | [-0.000367, +0.002358] |
| cal | mixture | 0.043819 | +0.000032 | [-0.000598, +0.000723] |
| twin | skeleton | 0.046055 | +0.000000 | [+0.000000, +0.000000] |
| twin | standard | 0.047761 | +0.001707 | [+0.001017, +0.002423] |
| twin | mixture | 0.046479 | +0.000424 | [+0.000137, +0.000715] |

Neither alternative improves both suites. The CAL01 differences are inconclusive. The twins reuse the fitted generator, which favors the original convention. This test cannot establish the correct coordinate convention for a real incident. [Forecast-only experiment](../results/wind_test.json).

<!-- end release checks -->
