# comparison.json

Full file: use raw view or clone. `results/comparison.json` (309,377 bytes).

SHA-256 `02fe533cef2c0b7212088048344a38f539e40b25e3dd9240736b7d2c789ff9b3`

Git blob bytes are authoritative. A local checkout may translate line endings.

**480 rows** | [First 50 rows](comparison.sample.csv)

Sample columns in order are `policy`, `scenario`, `seed`, `burned_area_ha`, `containment_time_min`, `censored`, `water_used`, `firebreak_cells`, `resource_use`, `suppression_actions`, `travel_m`, `assets_protected_ratio`, `assets_burned_value`, `data_provenance`.

Top-level fields include `schema_version`, `generated_at`, `git_commit`, `seed_info`, `config_hash`, `data_provenance`, `world_source`, `n_steps`, `scenarios`.

One simulated episode per row. Time includes the horizon for censored runs. Results are grouped by scenario and policy. Values show means except the censored fraction. These are development scenarios.

| Scenario | Policy | Runs | Area ha | Minutes | Censored | Travel m | Resource use |
|---|---|---:|---:|---:|---:|---:|---:|
| calm | B0_no_intervention | 30 | 1452.433 | 480.000 | 1.000 | 0.000 | 0.000 |
| calm | B1_greedy_nearest | 30 | 795.500 | 393.000 | 0.733 | 22584.382 | 67.100 |
| calm | B2_static_risk | 30 | 1019.833 | 445.333 | 0.900 | 25418.505 | 75.333 |
| calm | optimised_rh | 30 | 39.833 | 145.000 | 0.000 | 14845.290 | 17.567 |
| wind_shift | B0_no_intervention | 30 | 1791.600 | 480.000 | 1.000 | 0.000 | 0.000 |
| wind_shift | B1_greedy_nearest | 30 | 1525.300 | 471.333 | 0.967 | 26023.898 | 78.167 |
| wind_shift | B2_static_risk | 30 | 1568.100 | 480.000 | 1.000 | 27451.102 | 79.800 |
| wind_shift | optimised_rh | 30 | 136.700 | 226.333 | 0.067 | 21123.321 | 31.000 |
| heatwave_low_humidity | B0_no_intervention | 30 | 1919.500 | 480.000 | 1.000 | 0.000 | 0.000 |
| heatwave_low_humidity | B1_greedy_nearest | 30 | 1827.000 | 480.000 | 1.000 | 26291.431 | 79.400 |
| heatwave_low_humidity | B2_static_risk | 30 | 1787.200 | 480.000 | 1.000 | 27756.492 | 78.533 |
| heatwave_low_humidity | optimised_rh | 30 | 824.767 | 408.667 | 0.667 | 33565.635 | 57.600 |
| second_spot_fire | B0_no_intervention | 30 | 1847.467 | 480.000 | 1.000 | 0.000 | 0.000 |
| second_spot_fire | B1_greedy_nearest | 30 | 1648.133 | 480.000 | 1.000 | 26619.600 | 80.433 |
| second_spot_fire | B2_static_risk | 30 | 1683.100 | 480.000 | 1.000 | 28439.643 | 78.767 |
| second_spot_fire | optimised_rh | 30 | 1238.800 | 480.000 | 1.000 | 42326.719 | 57.767 |
