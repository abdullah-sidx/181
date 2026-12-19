# Results audit

## What changed

The planner divides target utility by one plus estimated travel steps beyond immediate action range. The assignment still accounts for travel cost, capability and target continuity. This avoids sending every free resource after a distant high-value fire head. Compare the full policy and no_delay_discount in [ablations](../results/ablations.json). Greedy assignment and direct attack alone beat the full planner during the secondary ignition ablation. The ensemble and wind perturbations show mixed effects.

## How to check the comparison

In [comparison.json](../results/comparison.json), group episodes by scenario and seed. All policies share initial world, weather, units, ignition schedule and spread draws. B2 scores burning cells by inverse distance multiplied by one plus normalized fuel and one plus normalized asset value. All dispatchers share the action executor. Planner rollouts cost additional computation. The paired tests use policy minus comparator. Negative burned-area differences favor the first policy. Intervals resample pairs. Tests are exploratory, with no correction for multiple comparisons. Scenario definitions informed development. The final comparison uses fresh seeds. See [fairness](FAIRNESS.md).

Area counts every cell ever ignited, including cells subsequently suppressed. Containment waits for the last scheduled ignition. Censored episodes contribute the horizon, so reduced mean time cannot establish how long uncontrolled fires ultimately last. Travel increases under heat and spot ignition. The legacy resource index adds water charges and firebreak cells. Interpret the separate units in the README instead.

## Validation boundaries

The ignition table groups by region and month because locations within regions are unavailable. Row bootstrap intervals condition on a small fixed holdout and can understate correlated uncertainty. The model estimates historical fire-day occurrence. It does not localize ignitions within this synthetic map.

The footprint scores compare simulated draws from the same spread law. [Analytical tests](../tests/test_sim_analytic.py) independently compute the flat, dry, windless one-step Poisson solution for cardinal, diagonal and convergent edges. This checks numerical implementation only. The separate [satellite experiment](OBSERVATIONS.md) uses real detections, with coarse resolution and assumed forcing.

The Copilot holds out the entire second ignition scenario. The template repeats the supplied actions. The separate topic test uses author-written questions after seeing the source prompts. Adding the Adaption paraphrases hurt retrieval on this small diagnostic. No fine-tuned model or operational safety claim follows.
