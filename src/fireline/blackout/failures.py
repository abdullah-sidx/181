"""Out-of-fold residuals aggregated to protect original cell-level labels."""

import json
import numpy as np
from .data import ROOT, RESULTS, report, TARGETS
from .reliability import transform


def blocks(x):
    return x.reshape(16, 4, 16, 4, 4).mean((1, 3))


def main():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    study = json.loads((RESULTS / "reliability.json").read_text())
    rows = []
    fig, axes = plt.subplots(len(study["folds"]), 4, figsize=(9, 10), layout="constrained")
    with np.load(ROOT / "scratch/study_arrays.npz") as data:
        for i, f in enumerate(study["folds"]):
            p = transform(data[f"particle_{i}"], f["temperature"])
            y = data[f"truth_{i}"]
            err = p - y
            bias = blocks(err)
            loss = blocks(err**2)
            peak = np.unravel_index(np.argmax(loss), loss.shape)
            rows.append(
                dict(
                    cut=f["cut"],
                    macro=np.mean(err**2),
                    brier=np.mean(err**2, 0),
                    bias_ha=err.sum(0),
                    peak=dict(
                        block=peak[:2], target=TARGETS[peak[2]], brier=loss[peak], bias=bias[peak]
                    ),
                )
            )
            for j, ax in enumerate(axes[i]):
                im = ax.imshow(bias[:, :, j], vmin=-1, vmax=1, cmap="RdBu_r", interpolation="nearest")
                ax.set_xticks([])
                ax.set_yticks([])
                if j == peak[2]:
                    ax.scatter(
                        peak[1], peak[0], s=110, facecolors="none", edgecolors="black", linewidth=1.4
                    )
                if j == 0:
                    ax.set_ylabel(f"Step {f['cut']}", rotation=0, labelpad=34, va="center")
                if i == 0:
                    ax.set_title(["Burning", "Affected", "New 30 min", "New 60 min"][j])
    fig.suptitle("CAL01    /    Forecast error by block", fontsize=17)
    fig.colorbar(
        im,
        ax=axes,
        orientation="horizontal",
        shrink=0.8,
        aspect=40,
        label="Underprediction (blue)                  Predicted minus observed                  Overprediction (red)",
    )
    fig.savefig(ROOT / "figures/calibration_errors.png", dpi=140)
    plt.close(fig)
    report(
        "failure_cases",
        dict(
            records=rows,
            targets=TARGETS,
            block_side_cells=4,
            largest_cut=max(rows, key=lambda r: r["macro"])["cut"],
        ),
        dict(filter_offset=1600),
    )
    for r in rows:
        print(r["cut"], round(r["macro"], 4), r["bias_ha"].round(), r["peak"]["target"])


if __name__ == "__main__":
    main()
