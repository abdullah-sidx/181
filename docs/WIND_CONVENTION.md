# Wind convention decision

Retain skeleton-v1. No alternative lowers mean Brier with a paired 95% interval wholly below zero in both suites.

## Paired results

Entries show mean Brier across all targets, then change from the skeleton and the paired interval. Negative changes favor the alternative. Reproduce with `python scripts/tasks.py conventions` and `python scripts/tasks.py evidence`.

| Hypothesis | Sign, multiplier, offset (degrees) | CAL01 | Synthetic twins |
|---|---|---|---|
| Flip north/south (current) | -1, 1, 0 | 0.043787 / +0.000000 [+0.000000, +0.000000] | 0.046055 / +0.000000 [+0.000000, +0.000000] |
| Standard compass from | 1, 1, 0 | 0.066209 / +0.022422 [+0.014849, +0.030302] | 0.078617 / +0.032563 [+0.023177, +0.042374] |
| Flip east/west only | 1, -1, 0 | 0.084828 / +0.041041 [+0.033635, +0.048341] | 0.093727 / +0.047673 [+0.039184, +0.056496] |
| Interpret from as to | 1, 1, 180 | 0.062601 / +0.018815 [+0.013455, +0.024176] | 0.067159 / +0.021104 [+0.014144, +0.029559] |
| From east, counterclockwise | 1, -1, 90 | 0.074494 / +0.030707 [+0.024097, +0.037752] | 0.073345 / +0.027290 [+0.021566, +0.033412] |
| Current with negative offset | -1, 1, -10 | 0.043989 / +0.000203 [-0.000952, +0.001424] | 0.046671 / +0.000616 [-0.000287, +0.001532] |
| Current with positive offset | -1, 1, 10 | 0.045206 / +0.001420 [+0.000058, +0.002776] | 0.046334 / +0.000279 [-0.000684, +0.001317] |

## What changed in the test

The grid retains north at the top and east to the right. Multiply the reported angle by the multiplier and add the offset. For this transformed angle, the unit spread vector in row and column order is (sign times cosine, negative sine). Thus the skeleton itself is the vertical reflection of standard meteorological spread. The horizontal flip and the from/to swap are relative to standard. The offsets perturb the skeleton. No terrain or cell IDs move.

Unlike the earlier [rollout-only check](RESULTS_AUDIT.md#test-a-physical-forecast-direction), each candidate changes wind interpretation during both reconstruction and forecasting. All candidates reuse the same observations, seeds, duration, scale, sensor model and temperature within each case. Each CAL01 checkpoint is excluded from its own fitted parameters, including the nested calibration procedure. The candidate list is fixed and there is no retuning per arm.

Twin fires and synthetic packet values are generated once per seed under the original simulator. The scenario names identify weather and observation schedules. No submitted probability files or blind truth enter selection. The twins therefore test stability under a known generator and favor its convention. CAL01 is only one evolving incident.

Paired percentile intervals use 3,000 draws. CAL01 resamples 8 by 8 spatial blocks while retaining each block's full time series. The second suite resamples whole twin worlds. These exploratory intervals do not account for multiple comparisons or refitting.

See [per-case scores](../results/wind_conventions.json) and [blind direction limitations](RESULTS_AUDIT.md#wind-and-front-direction). The fitted sign is benchmark-specific. It does not establish a physical mapping error.
