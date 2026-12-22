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

The reference control uses the hourly station baseline without live packets. The open-loop control uses scenario weather without thermal updates. The naive rule thresholds the last available thermal measurement and assumes no spread. The unweighted filter uses the same physical model and emissions without trust discounts. See the [calibration curves](../figures/blackout_calibration.png). No post-hoc probability transformation was fitted.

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
