# Adaption AI Run Log (`docs/adaption/run_log.md`)
Every Adaption API run (estimate, IDs, parameters, latency, credits, evaluation summary).

## 2026-12-19T14:20:56.901910+00:00 — `fireline-b1-smoke` (estimate_only)
- **dataset_id:** `41c54c05-6e45-4956-8f1b-452013dce582`
- **estimated_credits:** `None`
- **elapsed_seconds:** `1.34`
- **estimate_response:** `{"run_id": null, "dataset_id": null, "estimated_minutes": 11.0, "estimated_credits_consumed": 1.0, "estimate": true, "blueprint": null, "multimodal_pricing_applied": false, "credit_multiplier": null, "estimatedMinutes": 11, "estimatedCreditsConsumed": 1, "multimodalPricingApplied": false}`

## 2026-12-19T14:21:47.713941+00:00 — `fireline-b1-smoke` (submitted_async)
- **dataset_id:** `41c54c05-6e45-4956-8f1b-452013dce582`
- **estimated_credits:** `1.0`
- **elapsed_seconds:** `0.0`
- **estimate_response:** `{"run_id": null, "dataset_id": null, "estimated_minutes": 11.0, "estimated_credits_consumed": 1.0, "estimate": true, "blueprint": null, "multimodal_pricing_applied": false, "credit_multiplier": null, "estimatedMinutes": 11, "estimatedCreditsConsumed": 1, "multimodalPricingApplied": false}`

## Completion — `7d60d803-e6b5-4b18-931b-8a5617e91551` (SUCCEEDED)
- **status:** `succeeded` (5/5 rows, 100%)
- **estimated_credits:** `1.0` (actual billing visible in dashboard; smoke cap `50`)
- **grade:** `B -> B` | **score:** `7.0 -> 8.4` | **improvement_percent:** `20.0%`
- **message_quality:** `6.4 -> 8.6` (`+34.4%`, percentile `14.1 -> 28.9`)
- **completion_quality:** `8.0 -> 8.2` (`+2.5%`, percentile `4.5 -> 9.4`; min dropped `7 -> 3`, max rose `9 -> 10`)
- **downloaded_output:** `docs/adaption/smoke_output.jsonl` (5 rows)

## 2026-12-19T17:49:30.304116+00:00 — Use A `fireline-use-a-ignition-dev` (estimate_only)
- **input_dataset_id:** `b746f99c-e9b1-42e3-a237-7c0e05912179` (183 train rows ONLY; val blocks excluded: `['bejaia_m07', 'sba_m09']`)
- **output_dataset_id:** `None` | **run_id:** `None`
- **estimated_credits:** `2.0` (dev-phase cap `495.0`, <= 55% of Use A total cap `900`)
- **estimate_minutes:** `13.0`

## 2026-12-19T17:50:10.738100+00:00 — Use A `fireline-use-a-ignition-dev` (submitted_async)
- **input_dataset_id:** `b746f99c-e9b1-42e3-a237-7c0e05912179` (183 train rows ONLY; val blocks excluded: `['bejaia_m07', 'sba_m09']`)
- **output_dataset_id:** `a39c8d75-5914-4deb-a669-685e1a768246` | **run_id:** `dataset-a39c8d75-5914-4deb-a669-685e1a768246-1797702611055`
- **estimated_credits:** `2.0` (dev-phase cap `495.0`, <= 55% of Use A total cap `900`)
- **estimate_minutes:** `13.0`

## 2026-12-19T18:09:40.970128+00:00 — Use B (`fireline-use-b-copilot`) PROBE (0 credits)
- **datasets.invent estimate (100 rows):** `10.0` credits
- **autoscientist models available:** `17` (preferred: `['google/gemma-3-4b-pt', 'Qwen/Qwen3.5-2B', 'Qwen/Qwen3.5-4B']`)
- **fine_tune_status:** deferred to Person A's API key (COORDINATION.md §7) / Hours 12–24 post-core-swap.

## 2026-12-19T18:33:33.701307+00:00 — Use B `fireline-use-b-copilot-rare-scenarios` (invent submitted live)
- **dataset_id:** `ec823433-e35f-4dd0-bb5d-a6b96749a680`
- **status:** `running`
- **rows_requested:** `100`
- **estimated_credits:** `10.0` (available before: `997.0`, remaining est.: `987.0`)
## Single-PC status check
Read-only get_status returned running for both existing jobs. Estimates are recorded above. Actual debits remain unconfirmed. AutoScientist list_models succeeded but a binding training estimate was unavailable. No new billable job submitted.

## 2026-12-19T20:55:00.156480+00:00 — Use A (`a39c8d75-5914-4deb-a669-685e1a768246`) COMPLETED
- **status:** `succeeded` (183 rows)
- **quality:** `C -> B` | score `6.0 -> 8.6` (`43.3%`)
- **parse_stats:** `{"total_adapted_rows": 183, "parsed_from_enhanced_prompt": 183, "parsed_from_original_prompt": 0, "dropped_unparseable": 0, "dropped_missing_label": 0, "val_block_violations": 0}`
- **raw_vs_adapted_deltas:** `{"logistic_regression": {"roc_auc": 0.0, "pr_auc": 0.0, "brier": 0.0001}, "gradient_boosting": {"roc_auc": 0.0, "pr_auc": 0.0, "brier": 0.0}}`
Use A completion reported quality and status. Actual debit unavailable. The estimated amount is retained as an estimate. Synthetic generation remains pending.

## 2026-12-20 · Invent terminal status

The watcher recorded failure at 02:49 IST. A repeat read-only check at 07:23 IST confirmed an internal processing issue with no identified cause. The [cached status](invent_status.json) records no row count. The estimate at submission was 10 credits. Actual debit or refund is unknown. No retry, evaluation job or fine-tuning job was submitted overnight.

## 2026-12-22 · Organizer release
No new jobs. The pre-approval was an unfilled placeholder. No estimate was requested, no data were transferred to the service and no new job debit was initiated. Previously completed development evidence remains separate. The historical edge classifier has no adapted counterpart.

## Release follow-up

The cached fire-day rewrites contain weather records, with no per-edge features or organizer transition IDs. The Invent status has no completed rows. No fresh quote or debit was requested. The spending ceiling was unspecified and the launch window elapsed. No organizer data left the workstation for a service job.

## December 22 ? New aggregate authorization

The revised ceiling is 400 credits total for this round. The Invent preflight returned 997 available and quoted 10 credits for a single retry. The transition adaptation quoted 96 credits. Total reserved is 106 credits. Both requests were accepted. No other paid requests were made. No final debit is inferred from a quote or a balance snapshot. The provider dashboard is needed to reconcile actual charges.

Only training examples from the grouped split were uploaded. The initial JSONL transfer timed out. A lossless compressed Parquet copy of the same records passed a round-trip equality check and was accepted. The first estimate attempt met a temporary conflict during ingestion. A successful quote preceded the sole adaptation launch. Neither the original tables nor the service output are published.

The Copilot training route exists, but no training-specific estimate was available via the installed SDK or documented estimate tools. No fine-tune was launched. See [the decision record](../../DECISIONS.md).

The retry subsequently reached succeeded. The full requested sample was downloaded and checked locally. See the [profile audit](../CORE_EVIDENCE.md#invent-stress-profiles). A final billing receipt was unavailable.

A later estimate-only API request reported 891 available credits, down 106 from the initial 997. This matches the combined estimates. The available balance may include reservations and does not establish individual settled charges. No additional generation was launched.

The transition rewrite completed. A conflicting identifier halted scoring. We excluded that pair from both arms before evaluating. [Grouped results and uncertainty](../ADAPTION_INTEGRATION.md) are inconclusive.
