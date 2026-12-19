<!-- {"schema_version": "1.0.0", "data_provenance": "dev", "seed_info": {"split_rule": "hold out entire second_spot_fire scenario", "train_rows": 65, "val_rows": 144}, "generated_at": "2026-12-19T21:02:41.275651+00:00", "git_commit": "fc1a45a", "config_hash": "37b5462f833a3917"} -->
# Incident Commander Copilot — Sample Offline Briefings

> **Mode:** Deterministic template fallback (`src/fireline/adaption/fallback.py`). Provenance: `dev`. All facts are extracted verbatim from `results/decision_logs/*.jsonl`.

### Incident Briefing — `second_spot_fire` (seed 2000, step 2, t+20 min)
- **Fire Status:** 9 burning cell(s), 9 burned total, 0 wet/suppressed, 0 firebreak cell(s), front centroid at (28.8, 23.7).
- **Weather:** wind 8.5 m/s from 270 deg, temp 32.3 C, RH 0.20.
- **Forecast:** steady (~8.5 m/s from 270 deg at +5 steps).
- **Fleet:** 5/5 available (0 on cooldown).
- **Top Threat:** direct cell [30, 23] (P(burn)=1.00).
- **Orders:**
  - `U1`: **suppress** at `(30, 24)` (score `9.86`, reason `HEAD_DIRECT_ATTACK`)
  - `U2`: **suppress** at `(29, 25)` (score `1.32`, reason `HEAD_DIRECT_ATTACK`)
  - `U3`: **suppress** at `(30, 23)` (score `0.29`, reason `HEAD_DIRECT_ATTACK`)
  - `U4`: **suppress** at `(28, 25)` (score `1.91`, reason `HEAD_DIRECT_ATTACK`)
  - `U5`: **firebreak** at `(32, 25)` (score `0.90`, reason `PROTECT_ASSET_CORRIDOR`)
