# Submission review

The organizer release is integrated. Inspect the [rubric traceability table](../README.md#rubric-traceability), [measurements](CORE_EVIDENCE.md), [checks](../results/causality.json) and [methods](RESULTS_AUDIT.md).

Remaining limits include correlated CAL01 checkpoints, no blind labels, high partial-observation censoring and an assumed portal file layout. No ranking or field-readiness claim is made.

## Both missions | Independent dispatch challenge

These are subjective engineering scores out of ten. They are independent of the organizers. The initial scores reflect validation breadth, observed performance and deployment gaps. The after column scores the available alternatives, with no changes to primary mission benchmarks.

| Criterion | Before | After | Evidence and limitation |
|---|---:|---:|---|
| Core / preprocessing | 9 | 9 | [data_quality_report](../results/data_quality_report.json) · 10 input tables with hashes and repair counts. Some missing values still require assumptions. |
| Core / predictive validation | 8 | 8 | [kernel](../results/kernel.json) · Grouped AUROC 0.8322. Synthetic edges only. |
| Core / simulation consistency | 7 | 7 | [kernel](../results/kernel.json) · 30 spread settings. North response depends on benchmark calibration. |
| Core / allocation and coordination | 7 | 7 | [core_comparison](../results/core_comparison.summary.md) · Full-state oracle 203.6 ha on CAL01. Early state visibility matters. |
| Core / area and containment time | 5 | 5 | [core_comparison](../results/core_comparison.summary.md) · Belief policy still burning in 86.7% of CAL01 trials at nominal coverage. |
| Core / consumption and distance | 5 | 6 | [core_comparison](../results/core_comparison.summary.md) · CAL01 belief used 55.4 charges versus 54.1 for observed static. |
| Core / adaptability | 7 | 7 | [stress](../results/stress.json) · Combined stress increased macro Brier by 0.00902. |
| Core / implementation and explanation | 9 | 9 | [causality](../results/causality.json) · 10 checkpoint replays. Portal format still assumed. |
| Blackout / state reconstruction | 8 | 8 | [estimators](../results/estimators.json) · Particle CAL01 macro Brier 0.04493. Smoother wins CAL01 alone. |
| Blackout / sensor reliability | 7 | 7 | [blackout](../results/blackout.summary.md) · Active Brier 0.04793 vs 0.05342 unweighted. Shared bias remains possible. |
| Blackout / per-cell forecasts | 8 | 8 | [reliability](../results/reliability.json) · Nested new-spread Brier 0.03548 and 0.05747. One incident. |
| Blackout / arrival discipline | 9 | 9 | [causality](../results/causality.json) · 10 exported slices matched delayed-packet replay. |
| Blackout / uncertain containment | 5 | 5 | [core_comparison](../results/core_comparison.summary.md) · CAL01 nominal belief gap to oracle +2619.7 ha. |
| Adaption / utilization and evaluation | 6 | 6 | [adaption_ignition](../results/adaption_ignition.json) · 183 development records. Invent retry supplied stress prompts. No Copilot fine-tuning quote. |

### Testing changes for the lowest scores

The larger ensemble targets missed fronts. The reserve rule preserves charges for likely active cells. Interception limits pursuit of weak contacts beyond immediate reach. The latter rules start after initial attack and use the original ensemble size. Every variant faces the same world seeds and packet schedules.

A point requires a paired interval entirely below zero on the targeted metric and no worsening of mean area, capped time or censoring. The targets are capped time for containment, consumption or travel for resources, and burned area for uncertain containment. Unchanged scores indicate insufficient evidence. The comparison is exploratory and intervals have no multiplicity adjustment.

[Episode data](../results/panel_review.json) include 72 matched cases. Differences below are relative to the original belief policy. Intervals resample whole seeds across scenarios and outage settings. Negative favors the variant. Minutes count unresolved runs through the horizon.

| Policy | Censored | Area change ha | Minutes change | Charges change | Travel change m |
|---|---:|---:|---:|---:|---:|
| baseline | 88.9% | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |
| ensemble | 94.4% | +129.64 [-81.76, +485.55] | +37.78 [+0.00, +113.33] | -0.03 [-0.19, +0.15] | -304.93 [-854.67, +204.54] |
| reserve | 88.9% | -6.58 [-21.92, +6.80] | +0.00 [+0.00, +0.00] | -0.38 [-0.71, -0.11] | +2233.87 [+1608.26, +2826.50] |
| intercept | 88.9% | -0.97 [-2.31, +0.21] | +0.00 [+0.00, +0.00] | +0.29 [+0.18, +0.40] | -480.59 [-729.00, -243.55] |

Reproduce with `python scripts/tasks.py review` then `python scripts/tasks.py evidence`. The primary exports and dispatch remain unchanged.

## Historical development checkpoint

These subjective estimates compare checkpoint-pre-overnight with checkpoint-pre-blackout. They predate the organizer data and are not contest scores.

| Criterion | Before | After | Evidence under results/ | Reproduce with python scripts/tasks.py | Finding | Biggest gap then |
|---|---:|---:|---|---|---|---|
| Data integration | 6 | 7 | [swap_rehearsal.json](../results/swap_rehearsal.json) | rehearse | 72 weather steps | Organizer files missing |
| Predictive validation | 5 | 7 | [observations.json](../results/observations.json) | observations | AP 0.0574, Brier 0.0072294 | Probability error exceeds persistence |
| Simulation consistency | 6 | 6 | [physics.json](../results/physics.json) | physics | Axis ratio 0.96 vs 4.15 | Wind elongation too weak |
| Multi-unit coordination | 6 | 8 | [comparison.json](../results/comparison.summary.md) | dev-evaluate | Shift decision p95 42.0 ms | No route network |
| Burned area and containment | 6 | 6 | [comparison.json](../results/comparison.summary.md) | dev-evaluate | Spot 1238.8 ha, 100.0% censored | Failure to contain secondary starts |
| Resources and travel | 6 | 7 | [comparison.json](../results/comparison.summary.md) | dev-evaluate | Spot travel 42.3 km | Longer trips under stress |
| Adaptation to weather | 5 | 7 | [comparison.json](../results/comparison.summary.md) | dev-evaluate | Shift area 136.7 ha | Persistence misses sudden changes |
| Functional implementation | 7 | 8 | [sensitivity.json](../results/sensitivity.json) | dev-evaluate | 4 resource axes | Replay choices precomputed |
| Adaption data optimization | 4 | 7 | [adaption_ignition.json](../results/adaption_ignition.json) | adapted | 183 rows parsed | No improvement over serialization |
| Synthetic generation | 3 | 4 | [adaption_copilot.json](../results/adaption_copilot.json) | copilot | Invent failed, local trials added 630 actions per arm | No Invent output or gain over original accuracy |
| Training and fine-tuning | 2 | 4 | [adaption_copilot.json](../results/adaption_copilot.json) | copilot | 325 local training actions | No authorized AutoScientist quote |
| Model testing | 5 | 7 | [adaption_ignition.json](../results/adaption_ignition.json) | adapted | 61 held-out development rows | Small correlated sample |
| Custom model development | 6 | 7 | [adaption_copilot.json](../results/adaption_copilot.json) | copilot | Action macro F1 0.592 | Action type only, no target selection |

## Three weakest starting areas

- Training gained an offline action classifier evaluated on a whole unseen scenario. It is a small diagnostic. No LLM was trained.
- The service failed. Credit here reflects a separate local experiment that matched training examples by seed and length. Neither variant beat original accuracy.
- Optimization gained label recovery, source-order alignment, a numeric serialization control and paired bootstrap intervals. The control explains the apparent change.

See [fairness](FAIRNESS.md), [observation scope](OBSERVATIONS.md) and [human decisions](NEEDS_FROM_HUMAN.md).
