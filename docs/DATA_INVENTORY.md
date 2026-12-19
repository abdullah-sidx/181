# Data Inventory (docs/DATA_INVENTORY.md)

Verbatim record of every problem statement file and dataset file present in this repository.
**Rule:** Never invent column names, units, or row counts. Update this file whenever a file is added to `docs/problem/`, `data/raw/dev/`, or `data/raw/core/`.

---

## Status at B-0 (2026-12-19)

| Location | Status | Notes |
|---|---|---|
| `docs/problem/` | **Empty** (placeholder `.gitkeep` only) | Organiser problem statement file not yet dropped into repo. |
| `data/raw/core/` | **Empty** (placeholder `.gitkeep` only) | Per `docs/team/ADDENDUM_DATA_PHASES.md`, organiser core datasets arrive at Hour 12. |
| `data/raw/dev/` | **Empty** (placeholder `.gitkeep` only) | Will be populated in `B-2` with procedural `devworld` outputs and verified public/synthetic ignition data. |
| `data/processed/` | **Empty** (placeholder `.gitkeep` only) | Will contain `world_dev.npz`, `world_dev.meta.json`, and `ignition_table.parquet` after `B-2`/`B-3`. |

## Core Datasets (Organiser-Provided — Hour 12+)

| File | Size (bytes) | SHA-256 | Format | Rows / Shape | Columns / Schema | Units | Provenance |
|---|---|---|---|---|---|---|---|
| *(none yet)* | — | — | — | — | — | — | `core` |

## Development & Supplementary Datasets (Hours 0–12)

| File | Size (bytes) | SHA-256 | Format | Rows / Shape | Source / URL | Licence | Download Date | Provenance |
|---|---|---|---|---|---|---|---|---|
| *(to be populated in B-2)* | — | — | — | — | — | — | — | `dev` |
