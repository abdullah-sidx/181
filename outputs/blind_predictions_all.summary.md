# blind_predictions_all.csv

Full file: use raw view or clone. `outputs/blind_predictions_all.csv` (2,498,647 bytes).

SHA-256 `eaa59cc6e7fa8e9320e79a80b8d36ae20ba7d1844aec73efad80db244634f9ed`

Git blob bytes are authoritative. A local checkout may translate line endings.

**40,960 rows** | [First 50 rows](blind_predictions_all.sample.csv)

Sample columns in order are `scenario_id`, `cutoff_step`, `cell_id`, `burning_now`, `affected_now`, `new_affected_3`, `new_affected_6`.


Each row identifies one scenario, forecast cutoff and grid cell. The last four columns are probabilities for current burning, cumulative affected state and newly affected cells over three and six steps. Sums give expected cell counts.

| Scenario | Step | Cells | Burning | Affected | New 30 min | New 60 min |
|---|---:|---:|---:|---:|---:|---:|
| BLIND01 | 18 | 4096 | 97.77 | 143.61 | 94.16 | 226.21 |
| BLIND01 | 30 | 4096 | 237.52 | 470.82 | 182.18 | 400.56 |
| BLIND01 | 42 | 4096 | 388.44 | 1137.20 | 272.95 | 581.24 |
| BLIND01 | 54 | 4096 | 546.25 | 2109.62 | 327.69 | 649.12 |
| BLIND01 | 66 | 4096 | 455.21 | 3008.05 | 198.59 | 360.21 |
| BLIND02 | 18 | 4096 | 101.62 | 151.97 | 94.09 | 219.98 |
| BLIND02 | 30 | 4096 | 253.96 | 583.07 | 169.45 | 382.99 |
| BLIND02 | 42 | 4096 | 405.72 | 1241.42 | 265.30 | 553.27 |
| BLIND02 | 54 | 4096 | 508.95 | 2135.09 | 320.88 | 643.97 |
| BLIND02 | 66 | 4096 | 428.13 | 3049.84 | 191.54 | 356.17 |
