# Architectural & Engineering Decisions (DECISIONS.md)

Chronological log of significant decisions, trade-offs, and verified mismatches (e.g., Adaption docs vs. installed SDK).

---

## D-001 — Dual-lane ownership split (`lane-a` / `lane-b`)
- **Date:** 2026-12-19 (T0 / B-0)
- **Context:** Two engineers working concurrently in 24h hackathon with separate Antigravity agents.
- **Decision:** Strict directory ownership per `docs/team/COORDINATION.md` section 1. Person A owns sim/agents/planner/eval/viz (`lane-a`); Person B owns data/features/ml/adaption/evidence (`lane-b`).
- **Consequence:** Minimizes merge conflicts; shared contracts freeze at S0 (`src/fireline/contracts.py`).

## D-002 — Development-data-first architecture & Hour-12 core swap
- **Date:** 2026-12-19 (T0 / B-0)
- **Context:** Organiser core simulation datasets and detailed specs arrive at Hour 12 (`docs/team/ADDENDUM_DATA_PHASES.md`).
- **Decision:** Hours 0–12 run on reproducible dev data tagged `data_provenance: "dev"`. Zero dataset-specific code; all schemas, units, and unit types live in `configs/data_mapping.yaml` and `configs/units.yaml`. Include a seeded chaos-cleaning test and `docs/CORE_DATA_SWAP.md` runbook.
- **Consequence:** Hour-12 swap targets ~2 hours without rewriting simulation, planner, or ML code.

## D-003 — Cross-platform task runner (`scripts/tasks.py` + `Makefile`)
- **Date:** 2026-12-19 (T0 / B-0)
- **Context:** Local dev environment is Windows PowerShell 5.1 (Python 3.11.9, `make` not installed); AI graders / CI typically run on Linux.
- **Decision:** Lane A implements `scripts/tasks.py` as the primary cross-platform runner and mirrors targets in `Makefile`.
- **Consequence:** Identical reproducible workflow on both Windows and Linux.

## D-004 — Adaption AI credit split & conservative spending
- **Date:** 2026-12-19 (T0 / B-0)
- **Context:** Each participant receives 1,250 credits via referral link. Datasets belong to the creating account.
- **Decision:** Person B's key runs Use A (ignition data optimisation), spending **at most ~55% of Use A cap** before Hour 12 to reserve credits for the core/supplementary rerun after Hour 12. Person A's key runs Use B (Copilot fine-tune).
- **Consequence:** Neither account is drained before core data arrives; offline fallbacks remain intact.

## D-005 — Visual evidence over live frontend for Hour-12 checkpoint
- **Date:** 2026-12-19 (T0 / B-0)
- **Context:** Evaluation is automated (AI/LLM model reading the repo).
- **Decision:** Prioritize committed PNG/GIF exports with captions, `results/*.json`, `README.md` rubric traceability, and `docs/JUDGE_QUICKPATH.md` over a live dashboard. Streamlit UI is a capped stretch goal (45 min after A-7).
- **Consequence:** Maximum verifiable evidence per engineering hour.
