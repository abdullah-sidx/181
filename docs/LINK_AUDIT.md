# GitHub evidence guide

Sizes and SHA-256 values use Git blobs at `submission-freeze`. Local line endings may differ. Each summary describes the rows in its adjacent CSV sample. Full files remain in place. Use raw view or clone for the originals.

| Full file | Bytes | Evidence | Sample |
|---|---:|---|---|
| `data/processed/ndws_test_subset.npz` | 366,256 | [Summary and SHA-256](../data/processed/ndws_test_subset.summary.md) | [CSV](../data/processed/ndws_test_subset.sample.csv) |
| `docs/adaption/use_a_ignition_adapted_output.jsonl` | 677,931 | [Summary and SHA-256](../docs/adaption/use_a_ignition_adapted_output.summary.md) | [CSV](../docs/adaption/use_a_ignition_adapted_output.sample.csv) |
| `docs/adaption/use_b_copilot_val.jsonl` | 463,070 | [Summary and SHA-256](../docs/adaption/use_b_copilot_val.summary.md) | [CSV](../docs/adaption/use_b_copilot_val.sample.csv) |
| `figures/b1_vs_optimised.gif` | 745,615 | [Summary and SHA-256](../figures/b1_vs_optimised.summary.md) | [CSV](../figures/b1_vs_optimised.sample.csv) |
| `figures/blackout.html` | 307,737 | [Summary and SHA-256](../figures/blackout.summary.md) | [CSV](../figures/blackout.sample.csv) |
| `figures/forecast_loop.gif` | 420,292 | [Summary and SHA-256](../figures/forecast_loop.summary.md) | [CSV](../figures/forecast_loop.sample.csv) |
| `figures/replay.html` | 1,278,395 | [Summary and SHA-256](../figures/replay.summary.md) | [CSV](../figures/replay.sample.csv) |
| `outputs/blind_predictions_BLIND01.csv` | 1,249,367 | [Summary and SHA-256](../outputs/blind_predictions_BLIND01.summary.md) | [CSV](../outputs/blind_predictions_BLIND01.sample.csv) |
| `outputs/blind_predictions_BLIND02.csv` | 1,249,367 | [Summary and SHA-256](../outputs/blind_predictions_BLIND02.summary.md) | [CSV](../outputs/blind_predictions_BLIND02.sample.csv) |
| `outputs/blind_predictions_all.csv` | 2,498,647 | [Summary and SHA-256](../outputs/blind_predictions_all.summary.md) | [CSV](../outputs/blind_predictions_all.sample.csv) |
| `results/blackout.json` | 633,166 | [Summary and SHA-256](../results/blackout.summary.md) | [CSV](../results/blackout.sample.csv) |
| `results/comparison.json` | 309,377 | [Summary and SHA-256](../results/comparison.summary.md) | [CSV](../results/comparison.sample.csv) |
| `results/core_comparison.json` | 948,981 | [Summary and SHA-256](../results/core_comparison.summary.md) | [CSV](../results/core_comparison.sample.csv) |

## Links at submission-freeze

The inventory covers local links in the README and Markdown files throughout docs. Counts include repeated links and embedded images. It excludes plain text filenames.

| Source | Original target | Links | New target |
|---|---|---:|---|
| README.md | `figures/blackout.html` | 2 | [blackout.preview.png](../figures/blackout.preview.png) |
| README.md | `outputs/blind_predictions_all.csv` | 1 | [blind_predictions_all.summary.md](../outputs/blind_predictions_all.summary.md) |
| README.md | `outputs/blind_predictions_BLIND01.csv` | 1 | [blind_predictions_BLIND01.summary.md](../outputs/blind_predictions_BLIND01.summary.md) |
| README.md | `outputs/blind_predictions_BLIND02.csv` | 1 | [blind_predictions_BLIND02.summary.md](../outputs/blind_predictions_BLIND02.summary.md) |
| README.md | `figures/forecast_loop.gif` | 1 | [blackout.preview.png](../figures/blackout.preview.png) |
| README.md | `results/core_comparison.json` | 2 | [core_comparison.summary.md](../results/core_comparison.summary.md) |
| README.md | `results/blackout.json` | 1 | [blackout.summary.md](../results/blackout.summary.md) |
| docs/DEMO_SCRIPT.md | `../figures/forecast_loop.gif` | 1 | [blackout.preview.png](../figures/blackout.preview.png) |
| docs/DEMO_SCRIPT.md | `../figures/blackout.html` | 1 | [blackout.preview.png](../figures/blackout.preview.png) |
| docs/DEMO_SCRIPT.md | `../outputs/blind_predictions_all.csv` | 1 | [blind_predictions_all.summary.md](../outputs/blind_predictions_all.summary.md) |
| docs/FAIRNESS.md | `../results/core_comparison.json` | 1 | [core_comparison.summary.md](../results/core_comparison.summary.md) |
| docs/JUDGE_QUICKPATH.md | `../figures/blackout.html` | 1 | [blackout.preview.png](../figures/blackout.preview.png) |
| docs/JUDGE_QUICKPATH.md | `../results/comparison.json` | 1 | [comparison.summary.md](../results/comparison.summary.md) |
| docs/JUDGE_QUICKPATH.md | `../figures/b1_vs_optimised.gif` | 1 | [b1_vs_optimised_strip.png](../figures/b1_vs_optimised_strip.png) |
| docs/RESULTS_AUDIT.md | `../results/core_comparison.json` | 1 | [core_comparison.summary.md](../results/core_comparison.summary.md) |
| docs/SELF_AUDIT.md | `../results/core_comparison.json` | 4 | [core_comparison.summary.md](../results/core_comparison.summary.md) |
| docs/SELF_AUDIT.md | `../results/blackout.json` | 1 | [blackout.summary.md](../results/blackout.summary.md) |
| docs/SELF_AUDIT.md | `../results/comparison.json` | 4 | [comparison.summary.md](../results/comparison.summary.md) |

## Offline dashboards

Open `figures/blackout.html` or `figures/replay.html` directly in a browser after cloning. The [Blackout screenshot](../figures/blackout.preview.png) and [historical replay screenshot](../figures/replay.preview.png) show the initial views. Play the original GIFs locally.

## Rebuilding generated evidence

Run `python scripts/tasks.py evidence` and then `python scripts/verify_submission.py --refresh-links --final`. The second command restores preview links in generated sections before verification. The frozen summaries describe the original exports only. Samples contain the first 50 rows or all rows for smaller tables. The two long-text samples use 40 rows to stay below 150 KB.
