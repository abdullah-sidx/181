# Rebuilding the organizer experiments

Keep the original archive at the repository root as `PS1_THE_BLACKOUT_Wind_Shift_Datasets.zip`. Do not unpack a different archive over these files. Its expected SHA-256 is in [the release mapping](../configs/data_mapping.yaml). The release is participant material and is deliberately excluded from Git.

After `python scripts/tasks.py setup` run the following from the root.

```sh
python scripts/tasks.py data
python scripts/tasks.py train
python scripts/tasks.py forecast
python scripts/tasks.py evaluate
python scripts/tasks.py evidence
python scripts/tasks.py verify --final
```

The shortcut `python scripts/tasks.py all` rebuilds both experiments, the delayed-packet audit, viewer, reports and tests. The final integrity gate is separate. For iteration use `python scripts/tasks.py blackout --quick`. The quick command writes reports, figures and predictions under scratch and may refresh the private local data cache.

The adapter accepts only the configured ZIP members and refuses a checksum mismatch or changed local source file. It extracts core references under data/raw/core and the other tables under data/raw/bonus. Normalized tables and serialized worlds reside under data/processed/blackout. The serialized weather arrays are retrospective diagnostics. Checkpoint inference always starts from the delayed tables and applies a cutoff.

The input inventory records raw file hashes, duplicate counts and repair counters. Transition moisture is deliberately left missing until per-fold fitting. The weather prior interprets hour zero as simulation start and uses one table hour per six steps. At an event time, aggregate valid station values with medians and circular wind means. Missing fields carry forward from the last observation. The first missing observation falls back to the reference hour. Accept an out-of-range wind direction modulo a turn only when a quorum of valid contemporaneous measurements supports it within the configured angular tolerance. Always discard sentinel values first.

The earlier procedural experiment remains reproducible through dev-data, dev-train, dev-evaluate and the historical targets. The mock rehearsal is independent. Neither contributes to organizer scores.
