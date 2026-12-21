# Panel walkthrough

Record the local viewer in a browser alongside a terminal at the repository root. Use the existing outputs for the recording. Reserve the full rebuild for a separate verification session.

**Opening · Show the blind map**

Open [the viewer](../figures/blackout.html). Select BLIND01 and New within 60 min. Move the checkpoint slider back and forth across the wind shift. Hover over an exposed cell, then switch to Affected to date.

> The bright band marks cells that have escaped the fire so far but could ignite during the next hour. The footprint includes older burns. Each map uses only measurements that had arrived by that checkpoint. The wind reading comes from this scenario.

**Explain uncertainty · Switch scenarios**

Select BLIND02 at the same checkpoint. Point to the wind direction. Show [coverage](../figures/blackout_trust.png), then [CAL01 reconstruction](../figures/blackout_maps.png).

> Some sensors go quiet. Others disagree. The filter weighs their evidence against simulated fire histories. Only the calibration scenario has released labels. These paired images compare held-out checkpoints to the organizer truth. The blind maps are predictions.

**Demonstrate decisions · Fleet replay**

Choose Fleet replay, rewind, and press Play. Pause on a white target ring. Show crew capacity, cooldown and the active-area estimate next to the simulated fire. Then show [the dispatch plot](../figures/core_dispatch.png).

> This is a separate simulated incident. We can reveal the hidden fire for playback while withholding it from dispatch. A crew can spend a charge on a false alarm. Full-state dispatch is a useful reference, and the partial-observation policy still struggles to contain many fires.

**Close · Reproduce the evidence**

Run `python scripts/tasks.py verify --final` in advance and show the completed terminal output. Open [the combined predictions](../outputs/blind_predictions_all.csv) and [the paired comparison](CORE_EVIDENCE.md). Finish with [the Adaption ablation](../ADAPTION_INTEGRATION.md).

> We replayed each blind checkpoint after injecting late packets and checked the output bytes. The repository includes the negative results too. Adaption improved text quality without improving the numeric ignition features. The containment core runs offline.
