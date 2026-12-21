# Submission review

The organizer release is integrated. Inspect the [rubric traceability table](../README.md#rubric-traceability), [measurements](CORE_EVIDENCE.md), [checks](../results/causality.json) and [methods](RESULTS_AUDIT.md).

Remaining limits include correlated CAL01 checkpoints, no blind labels, high partial-observation censoring and an assumed portal file layout. No ranking or field-readiness claim is made.

## Historical development checkpoint

These subjective estimates compare checkpoint-pre-overnight with checkpoint-pre-blackout. They predate the organizer data and are not contest scores.

| Criterion | Before | After | Evidence under results/ | Reproduce with python scripts/tasks.py | Finding | Biggest gap then |
|---|---:|---:|---|---|---|---|
| Data integration | 6 | 7 | [swap_rehearsal.json](../results/swap_rehearsal.json) | rehearse | 72 weather steps | Organizer files missing |
| Predictive validation | 5 | 7 | [observations.json](../results/observations.json) | observations | AP 0.0574, Brier 0.0072294 | Probability error exceeds persistence |
| Simulation consistency | 6 | 6 | [physics.json](../results/physics.json) | physics | Axis ratio 0.96 vs 4.15 | Wind elongation too weak |
| Multi-unit coordination | 6 | 8 | [comparison.json](../results/comparison.json) | dev-evaluate | Shift decision p95 42.0 ms | No route network |
| Burned area and containment | 6 | 6 | [comparison.json](../results/comparison.json) | dev-evaluate | Spot 1238.8 ha, 100.0% censored | Failure to contain secondary starts |
| Resources and travel | 6 | 7 | [comparison.json](../results/comparison.json) | dev-evaluate | Spot travel 42.3 km | Longer trips under stress |
| Adaptation to weather | 5 | 7 | [comparison.json](../results/comparison.json) | dev-evaluate | Shift area 136.7 ha | Persistence misses sudden changes |
| Functional implementation | 7 | 8 | [sensitivity.json](../results/sensitivity.json) | dev-evaluate | 4 resource axes | Replay choices precomputed |
| Adaption data optimization | 4 | 7 | [adaption_ignition.json](../results/adaption_ignition.json) | adapted | 183 rows parsed | No improvement over serialization |
| Synthetic generation | 3 | 4 | [adaption_copilot.json](../results/adaption_copilot.json) | copilot | Invent failed, local trials added 630 actions per arm | No Invent output or gain over original accuracy |
| Training and fine-tuning | 2 | 4 | [adaption_copilot.json](../results/adaption_copilot.json) | copilot | 325 local training actions | No authorized AutoScientist quote |
| Model testing | 5 | 7 | [adaption_ignition.json](../results/adaption_ignition.json) | adapted | 61 real validation rows | Small correlated sample |
| Custom model development | 6 | 7 | [adaption_copilot.json](../results/adaption_copilot.json) | copilot | Action macro F1 0.592 | Action type only, no target selection |

## Three weakest starting areas

- Training gained an offline action classifier evaluated on a whole unseen scenario. It is a small diagnostic. No LLM was trained.
- The service failed. Credit here reflects a separate local experiment that matched training examples by seed and length. Neither variant beat original accuracy.
- Optimization gained label recovery, source-order alignment, a numeric serialization control and paired bootstrap intervals. The control explains the apparent change.

See [fairness](FAIRNESS.md), [observation scope](OBSERVATIONS.md) and [human decisions](NEEDS_FROM_HUMAN.md).
