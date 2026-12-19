<!-- {"schema_version": "1.0.0", "data_provenance": "dev", "seed_info": {"split_rule": "val_seeds=[2]", "train_rows": 129, "val_rows": 63}, "generated_at": "2026-12-19T19:57:44.528846+00:00", "git_commit": "61149f6", "config_hash": "674411457c285654"} -->
# Incident Commander Copilot — Sample Offline Briefings

> **Mode:** Deterministic template fallback (`src/fireline/adaption/fallback.py`). Provenance: `dev`. All facts are extracted verbatim from `results/decision_logs/*.jsonl`.

### Incident Briefing — `second_spot_fire` (seed 2, step 2, t+20 min)
- **Fire Status:** 6 burning cell(s), 6 burned total, 0 wet/suppressed, 0 firebreak cell(s), front centroid at (29.0, 24.2).
- **Weather:** wind 8.5 m/s from 270 deg, temp 32.3 C, RH 0.20.
- **Forecast:** steady (~8.5 m/s from 270 deg at +5 steps).
- **Fleet:** 5/5 available (0 on cooldown).
- **Top Threat:** direct cell [30, 25] (P(burn)=1.00).
- **Orders:**
  - `U1`: **suppress** at `(30, 25)` (score `11.37`, reason `HEAD_DIRECT_ATTACK`)
  - `U2`: **suppress** at `(30, 24)` (score `2.23`, reason `HEAD_DIRECT_ATTACK`)
  - `U3`: **suppress** at `(29, 23)` (score `-0.96`, reason `HEAD_DIRECT_ATTACK`)
  - `U4`: **suppress** at `(28, 25)` (score `2.46`, reason `HEAD_DIRECT_ATTACK`)
  - `U5`: **firebreak** at `(32, 26)` (score `0.85`, reason `PROTECT_ASSET_CORRIDOR`)

### Incident Briefing — `wind_shift` (seed 2, step 2, t+20 min)
- **Fire Status:** 6 burning cell(s), 6 burned total, 0 wet/suppressed, 0 firebreak cell(s), front centroid at (28.8, 24.8).
- **Weather:** wind 9.0 m/s from 270 deg, temp 33.3 C, RH 0.20.
- **Forecast:** steady (~9.0 m/s from 270 deg at +5 steps).
- **Fleet:** 5/5 available (0 on cooldown).
- **Top Threat:** direct cell [30, 23] (P(burn)=1.00).
- **Orders:**
  - `U1`: **suppress** at `(30, 23)` (score `13.31`, reason `HEAD_DIRECT_ATTACK`)
  - `U2`: **suppress** at `(29, 26)` (score `1.92`, reason `HEAD_DIRECT_ATTACK`)
  - `U3`: **suppress** at `(29, 24)` (score `0.31`, reason `HEAD_DIRECT_ATTACK`)
  - `U4`: **suppress** at `(28, 26)` (score `1.96`, reason `HEAD_DIRECT_ATTACK`)
  - `U5`: **suppress** at `(29, 25)` (score `0.95`, reason `HEAD_DIRECT_ATTACK`)
