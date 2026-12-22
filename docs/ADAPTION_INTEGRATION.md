# Adaption AI | Grouped transition holdout

**Mixed, inconclusive effect.** The [held-out transition evaluation](../results/edge_adaption.json) compared 9,599 matched training prompts after excluding 1 conflicting identifier from both arms. The 2,400 original holdout rows cover 24 unseen scenarios. Rewriting slightly improved ranking and worsened Brier error. Every paired 95% interval includes zero.

| Metric | Raw text | Adapted text | Adapted minus raw | 95% CI |
|---|---|---|---|---|
| Brier | 0.12666 | 0.12727 | +0.00060 | [-0.00094, +0.00211] |
| AUROC | 0.79387 | 0.79551 | +0.00165 | [-0.00340, +0.00698] |
| Average precision | 0.50454 | 0.51195 | +0.00741 | [-0.00364, +0.01725] |

Intervals resample entire validation scenarios over 1,200 draws. The structured model remains deployed. [Methods](../ADAPTION_INTEGRATION.md).
