# core_comparison.json

Full file: use raw view or clone. `results/core_comparison.json` (948,981 bytes).

SHA-256 `d8fb17e40b91b50b9b370e2e4e7cc0bc7e567957eda4d75127b68724071bb543`

Git blob bytes are authoritative. A local checkout may translate line endings.

**1,440 rows** | [First 50 rows](core_comparison.sample.csv)

Sample columns in order are `seed`, `scenario`, `policy`, `burned_area_ha`, `containment_time_min`, `censored`, `use`, `successful_actions`, `travel_m`, `protected_ratio`, `decision_ms`, `max_unit_actions`, `drop`.

Top-level fields include `schema_version`, `generated_at`, `git_commit`, `seed_info`, `config_hash`, `data_provenance`, `archive_sha256`, `episodes`, `twins`, `summary`, `dropout_brier`, `traces`.

One simulated episode per row. Time includes the horizon for censored runs. Results are grouped by scenario and policy. Values show means except the censored fraction. The full report also contains 360 twin records.

| Scenario | Policy | Runs | Area ha | Minutes | Censored | Travel m | Charges |
|---|---|---:|---:|---:|---:|---:|---:|
| CAL01 | none | 30 | 3324.633 | 720.000 | 1.000 | 0.000 | 0.000 |
| CAL01 | nearest | 30 | 1863.233 | 481.667 | 0.633 | 31325.363 | 37.333 |
| CAL01 | static | 30 | 1443.500 | 395.333 | 0.500 | 32105.232 | 30.400 |
| CAL01 | oracle | 30 | 203.567 | 139.667 | 0.067 | 25980.379 | 12.000 |
| CAL01 | observed (drop 0%) | 30 | 3313.633 | 720.000 | 1.000 | 40376.495 | 54.933 |
| CAL01 | observed_static (drop 0%) | 30 | 3313.033 | 720.000 | 1.000 | 48908.751 | 54.100 |
| CAL01 | belief (drop 0%) | 30 | 2823.233 | 632.667 | 0.867 | 43665.265 | 55.433 |
| CAL01 | observed (drop 25%) | 30 | 3312.200 | 720.000 | 1.000 | 42522.198 | 54.500 |
| CAL01 | observed_static (drop 25%) | 30 | 3311.900 | 720.000 | 1.000 | 52297.648 | 53.667 |
| CAL01 | belief (drop 25%) | 30 | 2825.533 | 632.667 | 0.867 | 44163.960 | 55.233 |
| CAL01 | observed (drop 50%) | 30 | 3300.400 | 720.000 | 1.000 | 46769.559 | 53.667 |
| CAL01 | observed_static (drop 50%) | 30 | 3317.700 | 720.000 | 1.000 | 57073.335 | 52.833 |
| CAL01 | belief (drop 50%) | 30 | 2837.833 | 632.667 | 0.867 | 43805.028 | 55.467 |
| CAL01 | observed (drop 75%) | 30 | 3319.133 | 720.000 | 1.000 | 57137.198 | 51.833 |
| CAL01 | observed_static (drop 75%) | 30 | 3323.500 | 720.000 | 1.000 | 66923.160 | 51.133 |
| CAL01 | belief (drop 75%) | 30 | 2846.333 | 632.667 | 0.867 | 43218.963 | 55.333 |
| BLIND01 | none | 30 | 3374.167 | 720.000 | 1.000 | 0.000 | 0.000 |
| BLIND01 | nearest | 30 | 1792.700 | 460.667 | 0.600 | 30945.467 | 35.800 |
| BLIND01 | static | 30 | 1312.200 | 355.000 | 0.433 | 31119.645 | 27.500 |
| BLIND01 | oracle | 30 | 182.733 | 136.000 | 0.067 | 25511.002 | 11.600 |
| BLIND01 | observed (drop 0%) | 30 | 3335.333 | 720.000 | 1.000 | 39744.627 | 55.033 |
| BLIND01 | observed_static (drop 0%) | 30 | 3351.367 | 720.000 | 1.000 | 50027.999 | 54.400 |
| BLIND01 | belief (drop 0%) | 30 | 3144.867 | 697.333 | 0.967 | 43882.471 | 55.367 |
| BLIND01 | observed (drop 25%) | 30 | 3353.067 | 720.000 | 1.000 | 42245.486 | 54.867 |
| BLIND01 | observed_static (drop 25%) | 30 | 3353.833 | 720.000 | 1.000 | 52076.584 | 54.133 |
| BLIND01 | belief (drop 25%) | 30 | 3155.433 | 697.333 | 0.967 | 43600.392 | 55.133 |
| BLIND01 | observed (drop 50%) | 30 | 3364.333 | 720.000 | 1.000 | 46510.986 | 54.000 |
| BLIND01 | observed_static (drop 50%) | 30 | 3361.833 | 720.000 | 1.000 | 56772.537 | 53.100 |
| BLIND01 | belief (drop 50%) | 30 | 3169.667 | 697.333 | 0.967 | 43292.906 | 55.167 |
| BLIND01 | observed (drop 75%) | 30 | 3360.900 | 720.000 | 1.000 | 56816.346 | 52.400 |
| BLIND01 | observed_static (drop 75%) | 30 | 3361.733 | 720.000 | 1.000 | 65970.061 | 51.467 |
| BLIND01 | belief (drop 75%) | 30 | 3174.133 | 697.333 | 0.967 | 43300.290 | 55.233 |
| BLIND02 | none | 30 | 3418.367 | 720.000 | 1.000 | 0.000 | 0.000 |
| BLIND02 | nearest | 30 | 1963.567 | 504.000 | 0.667 | 31975.654 | 39.000 |
| BLIND02 | static | 30 | 1497.433 | 398.667 | 0.500 | 32479.343 | 30.833 |
| BLIND02 | oracle | 30 | 74.400 | 115.333 | 0.033 | 24907.978 | 10.100 |
| BLIND02 | observed (drop 0%) | 30 | 3409.733 | 720.000 | 1.000 | 40443.371 | 54.867 |
| BLIND02 | observed_static (drop 0%) | 30 | 3404.700 | 720.000 | 1.000 | 47778.874 | 54.200 |
| BLIND02 | belief (drop 0%) | 30 | 3118.333 | 675.000 | 0.933 | 43435.437 | 55.400 |
| BLIND02 | observed (drop 25%) | 30 | 3404.467 | 720.000 | 1.000 | 42423.504 | 54.467 |
| BLIND02 | observed_static (drop 25%) | 30 | 3406.767 | 720.000 | 1.000 | 52426.632 | 53.333 |
| BLIND02 | belief (drop 25%) | 30 | 3133.033 | 675.000 | 0.933 | 43547.766 | 55.467 |
| BLIND02 | observed (drop 50%) | 30 | 3407.300 | 720.000 | 1.000 | 46133.654 | 53.700 |
| BLIND02 | observed_static (drop 50%) | 30 | 3401.500 | 720.000 | 1.000 | 54608.000 | 53.067 |
| BLIND02 | belief (drop 50%) | 30 | 3142.100 | 675.000 | 0.933 | 43783.083 | 55.433 |
| BLIND02 | observed (drop 75%) | 30 | 3409.567 | 720.000 | 1.000 | 57215.268 | 52.200 |
| BLIND02 | observed_static (drop 75%) | 30 | 3408.933 | 720.000 | 1.000 | 65819.095 | 51.267 |
| BLIND02 | belief (drop 75%) | 30 | 3126.000 | 675.000 | 0.933 | 43198.438 | 55.433 |
