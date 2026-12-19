# Data Quality Report (`docs/DATA_QUALITY.md`)

- **Data provenance:** `dev`
- **Generated at:** `2026-12-19T14:36:14.833093+00:00`
- **Git commit:** `961b5e0`
- **Config hash:** `dae29136c89b`

## 1. Real Dev Tabular Source (UCI Algerian Forest Fires, CC BY 4.0)
- **Rows parsed:** `244`
- **Encoding:** `utf-8-sig`
- **Region headers detected:** `2`
- **Header rows skipped:** `2`
- **Blank rows skipped:** `1`
- **Merged-token repairs (missing comma):** `1`
  - Line `171` col `9`: `14.6 9` -> `['14.6', '9']`

## 2. World Raster Summary (`world_dev.npz`)
| Array | Shape | Dtype | NaNs | Min / True | Max | Mean / Frac |
|---|---|---|---|---|---|---|
| `aspect_rad` | `[64, 64]` | `float64` | `0` | `0.0008` | `6.283` | `3.4998` |
| `asset_value` | `[64, 64]` | `float64` | `0` | `0.0` | `85.0` | `4.625` |
| `elevation` | `[64, 64]` | `float64` | `0` | `180.05` | `502.43` | `299.9915` |
| `flammable` | `[64, 64]` | `bool` | `0` | `3884` | — | `0.9482` |
| `fuel_load` | `[64, 64]` | `float64` | `0` | `0.0` | `4.5` | `1.6984` |
| `fuel_type` | `[64, 64]` | `int32` | `0` | `0.0` | `4.0` | `1.7224` |
| `moisture` | `[64, 64]` | `float64` | `0` | `0.04` | `1.0` | `0.2833` |
| `rel_humidity` | `[72]` | `float64` | `0` | `23.58` | `59.61` | `35.9983` |
| `road_mask` | `[64, 64]` | `bool` | `0` | `72` | — | `0.0176` |
| `slope_rad` | `[64, 64]` | `float64` | `0` | `0.0002` | `0.2137` | `0.066` |
| `temp_c` | `[72]` | `float64` | `0` | `22.8` | `34.39` | `30.5181` |
| `water_mask` | `[64, 64]` | `bool` | `0` | `140` | — | `0.0342` |
| `wind_dir_deg` | `[72]` | `float64` | `0` | `217.3` | `323.48` | `284.9885` |
| `wind_speed_ms` | `[72]` | `float64` | `0` | `4.014` | `9.97` | `7.6362` |

## 3. Chaos-Test Fault Injection & Recovery
- **Clean input rows:** `120`
- **Messy input rows:** `130`
- **Cleaned output rows:** `120`
- **Row recovery rate:** `1.0`
- **Unit inferences logged:** `{"temp_c": {"unit": "C", "reason": "inferred_from_range(median=28.8,max=41.3)"}, "wind_speed_ms": {"unit": "m/s", "reason": "inferred_from_range(p95=13.0,max=13.7)"}, "rel_humidity_pct": {"unit": "pct", "reason": "range_0_100"}}`

| Repair Rule | Count |
|---|---|
| `nodata_tokens_replaced` | `8` |
| `inline_unit_conversions` | `26` |
| `mixed_dates_normalized` | `18` |
| `swapped_lat_lon_fixed` | `10` |
| `exact_duplicates_removed` | `6` |
| `near_duplicates_removed` | `4` |
| `outliers_replaced_with_median` | `8` |
| `missing_values_imputed_median` | `8` |
| `labels_normalized` | `130` |
