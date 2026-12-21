# The Blackout

The [participant briefing](bonus_blackout.pdf) adds partial observability to Mission 01. Preserve the same grid, spacing, time step and unit constraints. This is a synthetic benchmark.

Use CAL01 for development. Process BLIND01 and BLIND02 at the supplied checkpoints. Only observations whose available_step is at most cutoff_step may enter a reconstruction. event_step identifies measurement time. Distinguish missing observations from evidence of no fire. Track sensor reliability, forecast spread and coordinate containment under uncertainty.

For each cell, estimate the probability of burning now and of having been affected by now. Also predict the joint event that the cell is currently unaffected and becomes affected within the next 30 or 60 minutes. Core operation must work offline.

The CSV layout is a team assumption documented in [the format note](../../outputs/FORMAT_NOTE.md). The organizer brief does not specify filenames or column order.
