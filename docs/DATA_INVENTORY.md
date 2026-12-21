# Release inventory

See [the generated source inventory](CORE_EVIDENCE.md#input-inventory) and [the machine-readable field names, SHA-256 digests, byte sizes and repair counters](../results/data_quality_report.json). The release adapter reads all files from the checksum-verified participant ZIP. The raw tables are deliberately excluded from version control. [Rebuild instructions](CORE_DATA_SWAP.md).

## Earlier development inventory

# Data Inventory (`docs/DATA_INVENTORY.md`)

Verbatim record of every problem statement file and dataset file present in this repository.
**Rule:** Never invent column names, units, or row counts. Hashes are SHA-256 prefixes (first 16 hex chars), computed by script.

---

## Status at B-2 (2026-12-19)

| Location | Status | Notes |
|---|---|---|
| `docs/problem/` | **Empty** (placeholder `.gitkeep` only) | Organiser problem statement file not yet dropped into repo. |
| `data/raw/core/` | **Empty** (placeholder `.gitkeep` only) | Per `docs/team/ADDENDUM_DATA_PHASES.md`, organiser core datasets arrive at Hour 12. |
| `data/raw/dev/` | **Populated (14 files)** | Procedural dev world, synthetic weather, UCI Algerian Forest Fires (CC BY 4.0), and seeded chaos bundle. |
| `data/processed/` | **Populated (4 files)** | `world_dev.npz` + `.meta.json` (**S1**), `features_dev.npz`, `algerian_cleaned.parquet`. |

## Core Datasets (Organiser-Provided — Hour 12+)

| File | Size (bytes) | SHA-256 | Format | Rows / Shape | Columns / Schema | Units | Provenance |
|---|---|---|---|---|---|---|---|
| *(none yet)* | — | — | — | — | — | — | `core` |

## Development & Supplementary Datasets (`data/raw/dev/`)

| File | Size (bytes) | SHA-256 | Format | Rows / Shape | Source / URL | Licence | Download / Gen Date | Provenance |
|---|---|---|---|---|---|---|---|---|
| `data/raw/dev/algerian_forest_fires.zip` | `14937` | `9a8b34893cd99a91...` | `.zip` | `1 CSV entry` | UCI ML #547 (archive.ics.uci.edu/static/public/547) | CC BY 4.0 | `2026-12-19` | `dev` |
| `data/raw/dev/algerian_forest_fires_raw.csv` | `14759` | `3be9ea1575c093cf...` | `.csv` | `249 lines` | UCI ML #547 (archive.ics.uci.edu/static/public/547) | CC BY 4.0 | `2026-12-19` | `dev` |
| `data/raw/dev/asset_value.npy` | `32896` | `084bbf16c49c2a57...` | `.npy` | `(64, 64) float64` | procedural (`devworld.py`) | MIT / project-generated | `2026-12-19` | `dev` |
| `data/raw/dev/chaos_clean_ref.csv` | `7338` | `17ca855a141449bc...` | `.csv` | `121 lines` | seeded chaos bundle (`make_messy_data.py`) | MIT / project-generated | `2026-12-19` | `dev` |
| `data/raw/dev/chaos_manifest.json` | `421` | `1b6d0cef58fcae36...` | `.json` | `17 lines` | seeded chaos bundle (`make_messy_data.py`) | MIT / project-generated | `2026-12-19` | `dev` |
| `data/raw/dev/chaos_messy.csv` | `8088` | `fe16156c1ffe47c8...` | `.csv` | `131 lines` | seeded chaos bundle (`make_messy_data.py`) | MIT / project-generated | `2026-12-19` | `dev` |
| `data/raw/dev/elevation.npy` | `32896` | `861eeca5bf26ecec...` | `.npy` | `(64, 64) float64` | procedural (`devworld.py`) | MIT / project-generated | `2026-12-19` | `dev` |
| `data/raw/dev/flammable.npy` | `4224` | `ff2ede96b2a94fb4...` | `.npy` | `(64, 64) bool` | procedural (`devworld.py`) | MIT / project-generated | `2026-12-19` | `dev` |
| `data/raw/dev/fuel_load.npy` | `32896` | `4c8e0c827c805f11...` | `.npy` | `(64, 64) float64` | procedural (`devworld.py`) | MIT / project-generated | `2026-12-19` | `dev` |
| `data/raw/dev/fuel_type.npy` | `16512` | `e516c1aa615a0deb...` | `.npy` | `(64, 64) int32` | procedural (`devworld.py`) | MIT / project-generated | `2026-12-19` | `dev` |
| `data/raw/dev/moisture.npy` | `32896` | `53a2eee06b51be52...` | `.npy` | `(64, 64) float64` | procedural (`devworld.py`) | MIT / project-generated | `2026-12-19` | `dev` |
| `data/raw/dev/road_mask.npy` | `4224` | `bfea42bd8a54722a...` | `.npy` | `(64, 64) bool` | procedural (`devworld.py`) | MIT / project-generated | `2026-12-19` | `dev` |
| `data/raw/dev/water_mask.npy` | `4224` | `1fc2fa2fdd832179...` | `.npy` | `(64, 64) bool` | procedural (`devworld.py`) | MIT / project-generated | `2026-12-19` | `dev` |
| `data/raw/dev/weather_dev.csv` | `2385` | `b47420f7a2ec864c...` | `.csv` | `72 rows` | synthetic diurnal (`devworld.py`) | MIT / project-generated | `2026-12-19` | `dev` |

## Processed Artifacts (`data/processed/`)

| File | Size (bytes) | SHA-256 | Format | Summary | Provenance |
|---|---|---|---|---|---|
| `data/processed/algerian_cleaned.parquet` | `17882` | `9cb4e37619e101df...` | `.parquet` | `244 rows × 17 cols` | `dev` |
| `data/processed/features_dev.npz` | `135990` | `6828a4c4a0935f03...` | `.npz` | `keys=9 (aspect_rad, curvature, dist_to_road_m, dist_to_water_m, dryness_index...)` | `dev` |
| `data/processed/world_dev.meta.json` | `1296` | `dc74c7c24b235be5...` | `.json` | `JSON metadata` | `dev` |
| `data/processed/world_dev.npz` | `132987` | `99c6c8b65eb9195f...` | `.npz` | `keys=14 (aspect_rad, asset_value, elevation, flammable, fuel_load...)` | `dev` |
