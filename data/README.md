# Data access

The public checkout contains derived benchmark evidence. Run `python scripts/tasks.py verify` without credentials or organizer data. It checks the committed reports and predictions. Use a Git clone for the history scan.

## Authorized reproduction

Place the unchanged participant archive `PS1_THE_BLACKOUT_Wind_Shift_Datasets.zip` at the project root. Alternatively, supply the original files byte for byte in the following private directories.

- `data/raw/core/` holds terrain.csv, resources.csv, historical_transitions.csv and weather.csv from core_reference.
- `data/raw/bonus/` holds calibration_truth.csv, checkpoints.csv, scenario_catalog.csv, sensor_sources.csv, thermal_packets.csv and weather_packets.csv.

Run `python scripts/tasks.py verify --full` to rebuild the organizer experiments and run strict verification. It regenerates the checked-out evidence, so use a disposable clone if you need to preserve timing measurements. The source hashes are checked against the [inventory](../results/data_quality_report.json). Do not re-save the originals in a spreadsheet editor.

Raw inputs, the briefing PDF and normalized private tables are excluded from Git. Keep the local cache under data/processed/blackout private. Files under raw/dev and raw/core_mock belong to the older development and rehearsal experiments. Neither directory supplies organizer data.
