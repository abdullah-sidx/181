<!-- {"schema_version": "1.0.0", "data_provenance": "dev", "seed_info": {"split_rule": "hold out entire second_spot_fire scenario", "train_rows": 57, "val_rows": 134}, "generated_at": "2026-12-19T20:54:47.313414+00:00", "git_commit": "c8d869c", "config_hash": "b01cc5f4a17e8373"} -->
# Incident Commander Copilot — Sample Offline Briefings

> **Mode:** Deterministic template fallback (`src/fireline/adaption/fallback.py`). Provenance: `dev`. All facts are extracted verbatim from `results/decision_logs/*.jsonl`.

### Incident Briefing — `second_spot_fire` (seed 1000, step 2, t+20 min)
- **Fire Status:** 5 burning cell(s), 5 burned total, 0 wet/suppressed, 0 firebreak cell(s), front centroid at (28.8, 22.6).
- **Weather:** wind 8.5 m/s from 270 deg, temp 32.3 C, RH 0.20.
- **Forecast:** steady (~8.5 m/s from 270 deg at +5 steps).
- **Fleet:** 5/5 available (0 on cooldown).
- **Top Threat:** preemptive cell [31, 23] (P(burn)=1.00).
- **Orders:**
  - `U1`: **suppress** at `(29, 23)` (score `12.03`, reason `HEAD_DIRECT_ATTACK`)
  - `U2`: **suppress** at `(29, 22)` (score `1.31`, reason `HEAD_DIRECT_ATTACK`)
  - `U3`: **suppress** at `(30, 21)` (score `-0.28`, reason `HEAD_DIRECT_ATTACK`)
  - `U4`: **suppress** at `(28, 24)` (score `2.36`, reason `HEAD_DIRECT_ATTACK`)
  - `U5`: **firebreak** at `(31, 23)` (score `0.96`, reason `PROTECT_ASSET_CORRIDOR`)
