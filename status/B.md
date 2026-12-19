# Lane B Status (`status/B.md`)

**Branch:** `lane-b`  
**Owner:** Person B (Data, ML, Adaption AI, Evidence)  
**Last Updated:** 2026-12-19 (B-0 complete)

## Done
- [x] **B-0** Joint scaffold (Lane B files): `.gitignore`, `.env.example`, `CLAUDE.md` + identical `AGENTS.md`, `DECISIONS.md`, `docs/DATA_INVENTORY.md`, placeholder dirs (`docs/problem/`, `data/raw/dev/`, `data/raw/core/`, `data/processed/`, `docs/adaption/`). Branch `lane-b` created and pushed.

## In Progress
- *(none — waiting for user checkpoint review before starting B-1)*

## Next
- **B-1** Adaption SDK probe & smoke test (`pip install adaption`, inspect actual installed SDK signatures vs. `docs.adaptionlabs.ai`, build `src/fireline/adaption/client.py`, run live smoke test if `ADAPTION_API_KEY` is in local `.env`, offline mock fixture, `ADAPTION_INTEGRATION.md` skeleton).
- **B-2** Dev world generator, config-driven ingest/mapping/unit-detection, resample/crop, chaos-cleaning test, and `world_dev.npz` + `world_dev.meta.json` (**S1** target ~h3:00).

## Known Issues / Blockers
- `docs/problem/` is empty (problem statement file not yet copied into repo).
- `data/raw/core/` is empty (expected until Hour 12 per `ADDENDUM_DATA_PHASES.md`).
- `ADAPTION_API_KEY` not yet confirmed in local `.env` (needed for B-1 live smoke test).
- Waiting on Person A's `A-0` / `A-1` (`pyproject.toml`, `scripts/tasks.py`, `src/fireline/contracts.py`) for **S0** sync.
