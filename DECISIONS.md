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

## D-006 — Verified `adaption==0.21.0` SDK-vs-plan deltas (B-1 probe)
- **Date:** 2026-12-19 (B-1)
- **Context:** Earlier planning docs noted unverified SDK endpoint names. Verified directly against installed `adaption==0.21.0` and live read-only API calls.
- **Verified findings:**
  1. `client.datasets.run()` is **deprecated**; use `client.datasets.adapt(..., estimate=True|False)` (improves existing rows) and `client.datasets.augment(...)` (adds rows into a new dataset).
  2. `client.datasets.create()` expects `source=...` (not `file=...`). Local uploads use `client.datasets.upload_file(path, name=..., column_mapping=...)`.
  3. `client.datasets.list()` returns a `SyncCursor` (no `len()`; iterate over it).
  4. `adapt()` `estimate=True` returns `estimated_credits_consumed` / `estimatedCreditsConsumed` and `estimated_minutes` / `estimatedMinutes` (smoke test 5 rows = `1.0` credit, `~11 min` async).
  5. `adapt()` `column_mapping` accepts `{prompt, completion, chat, context, universal_prompt, image}` and `recipe_specification.recipes` accepts `{prompt_rephrase, deduplication, reasoning_traces}`. Therefore **Use A (B-4)** must render tabular wildfire ignition rows into a documented structured-text format rather than pretending native tabular columns map directly.
  6. `client.datasets.invent(...)` exists and supports `estimate=True|False`.
  7. `client.datasets.get_evaluation()` and `wait_for_evaluation()` exist.
  8. `client.autoscientist.list_models()` works **live on our account** and returned **17 models**, including small candidates (`Qwen/Qwen3.5-2B`, `Qwen/Qwen3.5-4B`, `Qwen/Qwen3-4B-Base`, `google/gemma-3-4b-pt`) with `sft`/`dpo` and `lora`/`full`.
  9. `client.datasets.adapt(input_id, estimate=False)` returns a **new output `dataset_id`** distinct from `input_id`; poll status/evaluation against the returned `dataset_id`.
- **Consequence:** `src/fireline/adaption/client.py` wraps only verified v0.21.0 signatures with strict cost-estimate-first caps.

## D-007 — Simplified git workflow: both lanes commit directly to `main`
- **Date:** 2026-12-19
- **Context:** Team chose to eliminate lane-branch merge overhead while keeping strict directory ownership.
- **Decision:** Both lanes work on `main`. Always run `git pull --rebase origin main` before `git push origin main`. Never force-push; stop and ask on any rebase conflict in another lane's files.
- **Consequence:** Simpler sync points; strict ownership boundaries in `COORDINATION.md` §1 prevent conflicts.


## D-008 Dispatch and evaluation
Quick paired trials on the development scenarios supported discounting threat by travel time beyond first-step reach. Retain the original score as no_delay_discount. Use static fuel and asset priorities as B2. Report mean of the worst ceiling-decile episodes and keep all seed outcomes. Scenarios and seeds were inspected during development, so these comparisons are exploratory.
## D-009 Adaption cost and evidence
The installed SDK and https://docs.adaptionlabs.ai/autoscientist/overview/ support training. list_models succeeded. Unlike datasets.adapt, autoscientist.create exposes no estimate flag or hard credit limit in this version. No training submitted. Keep invent status separate from training and preserve it across offline rebuilds. Use real cached enhanced prompts for a retrieval ablation.
## D-010 Causal dispatch and seed freeze
Only the current measurement enters policy calls. Planner rollouts use persistence plus assumed perturbations. Absolute scenario and seed are reserved for the physical simulator. On the pilot, greedy beat Hungarian but lost confirmation. Retain Hungarian, delay discount and preemption for the untouched comparison. Full evidence regeneration follows the implementation commit.
## D-011 Single water dose
The old suppression loop tested wetting eligibility after modifying burning cells, applying moisture twice to just-extinguished cells. Snapshot the mask before extinction. Stress water effectiveness by changing direct strength, moisture boost and wet ignition penalty together. Firebreaks retain their mechanical effect. Freeze configuration before fresh comparison on seeds 2000 through 2029.

## Release service verification

Installed Adaption SDK 0.21.0 exposes datasets.adapt and datasets.invent with estimate mode. The dataset response uses id for Invent and dataset_id for Adapt. The [AutoScientist create reference](https://docs.adaptionlabs.ai/api/python/resources/autoscientist/methods/create) and installed signature expose no estimate flag. The [estimate guide](https://docs.adaptionlabs.ai/tools/mcp/) confirms this. The installed client exposes autoscientist.create but no separate finetune_jobs client. Training-model listing and hyperparameter recommendations are available. Neither provides a binding training credit estimate. A preprocessing quote covers a different operation. No training request was submitted under the estimate-first approval.

Task Scheduler jobs now perform read-only checks and a verified tag-only freeze. See [operations](docs/OPERATIONS.md). The earlier private launcher could commit status changes. Its replacement cannot create a commit or push a branch.
