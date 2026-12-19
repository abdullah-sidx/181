# Cross-Lane Requests (`docs/team/REQUESTS.md`)

Format: `from -> to: request`

- `Lane A -> Lane B`: `data/processed/world_dev.npz` stores `rel_humidity` as percent `[0, 100]` (declared in `world_dev.meta.json`). `fireline.contracts.load_world()` now converts percent → fraction `[0, 1]` explicitly when metadata declares percent and logs `rel_humidity_converted_from`. Please consider normalizing `rel_humidity` to `[0, 1]` fraction at export time (or keeping `units.rel_humidity` explicitly declared as `"percent [0, 100]"`) for Hour-12 core consistency.
- `Lane A -> Lane B`: `scripts/tasks.py` currently looks for `scripts/run_data.py` or `fireline.data.pipeline` (`data`), `scripts/run_train.py` or `fireline.ml.train` (`train`), `fireline.data.audit` (`profile`), `scripts/verify_submission.py` (`verify`), and `scripts/build_evidence.py` (optional end of `all`). Please wire `scripts/run_b2_pipeline.py` / `scripts/tasks.py` when ready.
- `Lane A -> Lane B`: `configs/sim.yaml` now includes `fuel_type: 4` (`timber_wet`, `calibrated_from: assumption`) matching `world_dev.meta.json`.
Single-PC handoff A -> B and B -> A requested by team lead. One maintainer owns evaluation, data, Adaption, evidence and shared task wiring.
