# blackout.json

Full file: use raw view or clone. `results/blackout.json` (633,166 bytes).

SHA-256 `c9c6d4f4d02b7d7878d937512e45380ab5c5be6c00d754d1f167a31df1177cd0`

Git blob bytes are authoritative. A local checkout may translate line endings.

**80 rows** | [First 50 rows](blackout.sample.csv)

Sample columns in order are `step`, `method`, `target`, `brier`, `log_loss`, `auc`, `ap`, `ece`, `f1`, `iou`, `truth_cells`, `expected_cells`, `calibration`.

Top-level fields include `schema_version`, `generated_at`, `git_commit`, `seed_info`, `config_hash`, `data_provenance`, `archive_sha256`, `blind_temperature`, `scores`, `packets`, `files`, `observation_model`, `macro_brier`.

CAL01 has 5 held-out checkpoints. The sample flattens scores by method and target, omitting nested intervals. The full packet diagnostics cover 15 scenario-checkpoint pairs.

| Method | Mean active Brier | Mean affected Brier | New 30 min | New 60 min |
|---|---:|---:|---:|---:|
| open | 0.051529 | 0.047016 | 0.037186 | 0.060085 |
| latest | 0.153076 | 0.305859 | 0.043799 | 0.082666 |
| unweighted | 0.053416 | 0.041876 | 0.037386 | 0.059128 |
| belief | 0.047930 | 0.037874 | 0.036387 | 0.057534 |
