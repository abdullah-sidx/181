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
