# Incident Commander Copilot — Sample Offline Briefings

> **Mode:** Deterministic template fallback (`src/fireline/adaption/fallback.py`). Provenance: `dev`. All facts are extracted verbatim from `results/decision_logs/*.jsonl`.

### Incident Briefing — `second_spot_fire` (seed 2, step 2, t+20 min)
- **Fire Status:** 6 burning cell(s), 6 burned total, 0 wet/suppressed, 0 firebreak cell(s), front centroid at (29.0, 24.2).
- **Weather:** wind 8.5 m/s from 270 deg, temp 32.3 C, RH 0.20.
- **Forecast:** steady (~8.5 m/s from 270 deg at +5 steps).
- **Fleet:** 5/5 available (0 on cooldown).
- **Top Threat:** direct cell [30, 25] (P(burn)=1.00).
- **Orders:**
  - `U1`: **suppress** at `(28, 24)` (score `12.56`, reason `HEAD_DIRECT_ATTACK`)
  - `U2`: **suppress** at `(30, 25)` (score `17.06`, reason `HEAD_DIRECT_ATTACK`)
  - `U3`: **suppress** at `(30, 24)` (score `15.76`, reason `HEAD_DIRECT_ATTACK`)
  - `U4`: **suppress** at `(28, 25)` (score `12.42`, reason `HEAD_DIRECT_ATTACK`)
  - `U5`: **suppress** at `(29, 23)` (score `10.84`, reason `HEAD_DIRECT_ATTACK`)

### Incident Briefing — `wind_shift` (seed 2, step 2, t+20 min)
- **Fire Status:** 6 burning cell(s), 6 burned total, 0 wet/suppressed, 0 firebreak cell(s), front centroid at (28.8, 24.8).
- **Weather:** wind 9.0 m/s from 270 deg, temp 33.3 C, RH 0.20.
- **Forecast:** steady (~9.0 m/s from 270 deg at +5 steps).
- **Fleet:** 5/5 available (0 on cooldown).
- **Top Threat:** direct cell [30, 23] (P(burn)=1.00).
- **Orders:**
  - `U1`: **suppress** at `(29, 25)` (score `12.61`, reason `HEAD_DIRECT_ATTACK`)
  - `U2`: **suppress** at `(29, 24)` (score `14.53`, reason `HEAD_DIRECT_ATTACK`)
  - `U3`: **suppress** at `(30, 23)` (score `21.61`, reason `HEAD_DIRECT_ATTACK`)
  - `U4`: **suppress** at `(28, 26)` (score `8.99`, reason `HEAD_DIRECT_ATTACK`)
  - `U5`: **suppress** at `(29, 26)` (score `10.67`, reason `HEAD_DIRECT_ATTACK`)

### Incident Briefing — `wind_shift_s3` (seed 2, step 2, t+20 min)
- **Fire Status:** 2 burning cell(s), 2 burned total, 0 wet/suppressed, 0 firebreak cell(s), front centroid at (32.0, 20.5).
- **Weather:** wind 7.5 m/s from 270 deg, temp 32.3 C, RH 0.25.
- **Forecast:** steady (~7.5 m/s from 270 deg at +5 steps).
- **Fleet:** 5/5 available (0 on cooldown).
- **Top Threat:** direct cell [32, 21] (P(burn)=1.00).
- **Orders:**
  - `U1`: **wet_line** at `(31, 24)` (score `0.86`, reason `PROTECT_ASSET_CORRIDOR`)
  - `U2`: **suppress** at `(32, 21)` (score `7.66`, reason `HEAD_DIRECT_ATTACK`)
  - `U3`: **suppress** at `(32, 20)` (score `4.51`, reason `HEAD_DIRECT_ATTACK`)
  - `U4`: **firebreak** at `(32, 22)` (score `1.87`, reason `PROTECT_ASSET_CORRIDOR`)
  - `U5`: **firebreak** at `(33, 24)` (score `3.05`, reason `PROTECT_ASSET_CORRIDOR`)
