# Adaption AI Integration (`ADAPTION_INTEGRATION.md`)

The completed Adaption smoke dataset now powers an offline simulation topic index. Run `python scripts/tasks.py topic "almost empty tank"`. The Copilot task compares a character TF-IDF index fitted on original prompts against the same index with enhanced prompts. Inspect every prediction in [the report](results/adaption_copilot.json). This small diagnostic measures retrieval only.

Ignition adaptation and synthetic generation were still running at last check. AutoScientist was not launched because the installed SDK exposed no verified preflight quote. Template checks measure formatting consistency only.

---

## 1. Verified SDK Surface (`adaption==0.21.0`)

Verified live against the installed package and account API key (no secrets committed):
- `client.datasets.upload_file(path, name=..., column_mapping=...)` — full create → upload → complete flow.
- `client.datasets.adapt(dataset_id, ..., estimate=True|False)` — replaces deprecated `.run()`; returns `estimated_credits_consumed` and `estimated_minutes` on `estimate=True`.
- `client.datasets.augment(dataset_id, ..., estimate=True|False)` — retrieves/adds rows into a new dataset.
- `client.datasets.invent(..., dataset_prompt=..., rows=..., estimate=True|False)` — generates synthetic instruction/preference data.
- `client.datasets.wait_for_completion(dataset_id)` & `wait_for_evaluation(dataset_id)` / `get_evaluation(dataset_id)`.
- `client.datasets.download(dataset_id, file_format=...)`.
- `client.autoscientist.{list_models, recommend_hyperparams, create, get, wait_for_completion, download, cancel}` — **17 models verified live**, including small fast options: `Qwen/Qwen3.5-2B`, `Qwen/Qwen3.5-4B`, `Qwen/Qwen3-4B-Base`, `google/gemma-3-4b-pt`.

See `DECISIONS.md` (`D-006`) for every plan-vs-SDK delta discovered during `B-1`.

---

## 2. Mapping to Organiser Evaluation Criteria

| Organiser Criterion | FIRELINE Use-Case | SDK Capability | Planned Evidence Artifact |
|---|---|---|---|
| **Dataset optimization and augmentation** | **Use A (`B-4`):** Clean, deduplicate, rephrase/augment wildfire ignition training split (**never** validation). | `datasets.upload_file`, `datasets.adapt`, `datasets.augment`, `datasets.get_evaluation` | `results/adaption_ignition.json`, `docs/adaption/run_log.md` |
| **Synthetic data generation** | **Use B (`B-6`):** Rare extreme-weather / multi-spot-fire incident scenarios (wind reversal, exhausted water). | `datasets.invent` | `results/adaption_copilot.json`, `docs/adaption/run_log.md` |
| **AI model training and fine-tuning** | **Use B (`B-6`):** Fine-tune Incident Commander Copilot on planner decision logs + synthetic edge cases. | `autoscientist.create` (small model, LoRA/SFT) | `results/adaption_copilot.json` |
| **Model testing and performance evaluation** | Raw vs. adapted ignition model (spatial-block holdout: ROC-AUC, PR-AUC, Brier); Copilot vs. base vs. template fallback (action agreement, constraint validity, groundedness). | `datasets.get_evaluation` + local evaluator | `results/adaption_ignition.json`, `results/adaption_copilot.json` |
| **Custom AI model development** | Physics-guided ignition predictor + receding-horizon ensemble planner + domain-fine-tuned Copilot. | Combined pipeline | `src/fireline/{ml,planner,adaption}/` |

---

## 3. Credit Caps & Split Policy (`configs/adaption.yaml`)

Per `docs/team/COORDINATION.md` §7 and `docs/team/ADDENDUM_DATA_PHASES.md`:
- **Budget:** `1,250` credits per participant account (datasets belong to the creating account).
- **Person B key:** `smoke_test_cap: 50`, `use_a_total_cap: 900`, **`use_a_dev_phase_cap: 495`** (≤ 55% before Hour-12 core-data swap so credits remain for the core/supplementary rerun!).
- **Person A key:** `use_b_total_cap: 1000` (Incident Commander Copilot fine-tune in `B-6`).
- **Guardrail:** `AdaptionService.run_adapt_with_guard()` refuses to launch any billed run whose `estimate=True` cost exceeds the configured cap.

---

## 4. Offline-Fallback Policy

The core wildfire simulator, planner, evaluation harness, and unit tests **never require network access or `ADAPTION_API_KEY`**:
- Unit tests inject `tests/fixtures/adaption_mock.py`.
- Adapted datasets and raw evaluation payloads are cached and committed under `data/processed/`, `docs/adaption/`, and `results/adaption_*.json`.
- Incident Commander Copilot falls back to a deterministic template briefing (`src/fireline/adaption/fallback.py`, lands in `B-6`) whenever offline.
Run python scripts/tasks.py watch for a read-only check of both existing jobs. Completed outputs and any traceable ignition comparison are staged under scratch/adaption for review. This command never submits training, rewrites committed evidence or adds synthetic records to validation.
