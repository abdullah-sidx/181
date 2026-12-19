# FIRELINE — Agent & Handoff Instructions (CLAUDE.md / AGENTS.md)

**Project:** FIRELINE — Wildfire simulation & firefighting decision-support platform  
**Event:** OOTY HACKS 2026 (24h hackathon · Team **HackHere**)  
**Current Phase:** Single-PC overnight handoff. Development evidence only. Core integration pending.

> `CLAUDE.md` and `AGENTS.md` MUST stay byte-for-byte identical.

## Mandatory Reading Order
1. `docs/team/COORDINATION.md` — file ownership, frozen contracts, git workflow, sync points.
2. `docs/team/ADDENDUM_DATA_PHASES.md` — overrides conflicting parts of earlier docs (dev-first, hour-12 core swap).
3. `docs/team/LANE_A.md` / `docs/team/LANE_B.md` — lane-specific checklists.
4. `STATUS.md` (or `status/A.md` + `status/B.md`) and `DECISIONS.md` — current progress and rationale.

## Lane Ownership (Do Not Cross Without `docs/team/REQUESTS.md`)
- **Lane A (`lane-a`):** `src/fireline/{sim,agents,planner,evaluation,viz}/`, `configs/{sim,units,scenarios}.yaml`, `tests/{test_sim*,test_agents*,test_planner*,test_eval*}`, `results/{comparison,ablations}.json`, `results/decision_logs/`, `figures/`, `status/A.md`.
- **Lane B (`lane-b`):** `src/fireline/{data,features,ml,adaption}/`, `configs/{data,data_mapping,adaption}.yaml`, `tests/{test_data*,test_ml*,test_adaption*}`, `scripts/{build_evidence,verify_submission,make_messy_data}.py`, `results/{data_quality_report,ml_metrics,ml_propagation,adaption_*}.json`, `docs/{adaption,*.md}`, `README.md`, `ADAPTION_INTEGRATION.md`, `data/processed/`, `status/B.md`.
- **Shared (rebase first, touch minimally):** `pyproject.toml`, `Makefile`, `scripts/tasks.py`, `DECISIONS.md`, `src/fireline/contracts.py`.

## Non-Negotiable Engineering Rules
1. **No invented facts.** Never invent dataset column names, units, or firefighting unit-type parameters. Unknowns go in `configs/*.yaml` marked as assumptions and listed in `docs/LIMITATIONS.md`.
2. **Provenance tags everywhere.** Every file in `results/` carries `data_provenance` (`"dev"`, `"core"`, or `"core+dev"`), plus `schema_version`, `generated_at`, `git_commit`, `seed_info`, and `config_hash`.
3. **Zero hand-typed metrics.** Every number in `README.md` and docs is generated into `results/*.json` and injected by `scripts/build_evidence.py`.
4. **Adaption AI honesty & safety.**
   - Verify SDK method names against the **installed** `adaption` package and `docs.adaptionlabs.ai`. Log doc-vs-SDK deltas in `DECISIONS.md`.
   - Never commit `.env` or `ADAPTION_API_KEY`.
   - Always check/estimate cost before a run; log estimated vs. actual credits in `docs/adaption/run_log.md`.
   - Keep offline fallbacks so core simulation works without network access.
5. **Cross-platform commands.** Windows has no `make`. Every target must work via `python scripts/tasks.py <target>` and mirror in `Makefile`.
6. **Honest reporting.** Weak, negative, or mixed results are reported as-is. Limitations go in `docs/LIMITATIONS.md`.
7. **Git discipline.** Work directly on `main` (no lane branches). Always run `git pull --rebase origin main` before `git push origin main`. If rejected, pull-rebase and re-push. If a rebase conflict appears, stop and ask the user (never resolve conflicts in the other lane's files without asking). Never force-push. Never leave `main` with failing tests.

## Frozen Data & Raster Contracts (Summary — full spec in `docs/team/COORDINATION.md`)
- Grid: `64 × 64`, `100 m` cells (`1 cell = 1 ha`), `10 min` steps, `[row, col] = [y, x]`, row `0` = north, col `0` = west, SI units.
- Wind: `wind_dir_deg` = meteorological *from* direction, clockwise from north. Converted inside simulator only.
- Ignition split: spatial-block CV (`block_id`, `split in {train, val}`), frozen before any Adaption augmentation. Synthetic/adapted rows NEVER enter validation.

## Quick Commands (once A-0 `scripts/tasks.py` lands)
- `python scripts/tasks.py test` — run unit/invariant/leakage tests
- `python scripts/tasks.py all` — full reproducible pipeline
- `python scripts/tasks.py verify` — AI-grader self-audit (`scripts/verify_submission.py`)


## Overnight handoff
After the coordination files read docs/OVERNIGHT_LOG.md, docs/NEEDS_FROM_HUMAN.md, docs/SELF_AUDIT.md and docs/FAIRNESS.md. This checkout has one authorized maintainer across lanes. Follow docs/CORE_DATA_SWAP.md immediately upon verified arrival of organizer inputs. Never treat core_mock as organizer data. Run verify --final for the strict gate. Blank overnight spend means no new paid runs. Preserve the selection record in results/pilot.json from checkpoint-before-moisture. Rebuild evidence before verification. Check scratch/adaption/report.json for service status and keep unreviewed outputs local.
