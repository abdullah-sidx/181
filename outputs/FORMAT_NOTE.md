# Blind prediction exchange

The release describes the targets without specifying a submission template. We use UTF-8 CSV with a header, in scenario, cutoff and cell order. The combined file is the concatenation of both scenario files in that order. No labels appear in these files.

The unique key is (scenario_id, cutoff_step, cell_id). Keep the C prefix and leading zeros. The four remaining columns are unconditional probabilities. burning_now is a subset of affected_now. new_affected_3 and new_affected_6 exclude all current or earlier ignitions. The shorter event is nested in the longer one. Rock has zero probability throughout.

Run `python scripts/convert_output.py --help` to produce a reordered, renamed or long-form copy after the portal publishes its specification. Keep the originals intact.

The final probabilities use a shared temperature fitted exclusively to out-of-fold CAL01 predictions. See [calibration validation](../docs/CORE_EVIDENCE.md#held-out-calibration).
