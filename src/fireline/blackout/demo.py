"""Offline presentation loop drawn directly from the blind probability exports."""

import numpy as np
import pandas as pd
from PIL import Image
from .data import ROOT, TARGETS


def main():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap

    df = pd.read_csv(ROOT / "outputs/blind_predictions_all.csv")
    cuts = sorted(df.cutoff_step.unique())
    images = []
    cmap = LinearSegmentedColormap.from_list(
        "fire", ["#142535", "#245568", "#0f9c9d", "#f7bc55", "#ff674a", "#fff6d6"]
    )
    for c in cuts:
        fig = plt.figure(figsize=(12, 7), dpi=100, facecolor="#07121e")

        def label(x, y, t, size, color="white", weight="normal", **kw):
            fig.text(x, y, t, fontsize=size, color=color, fontweight=weight, **kw)

        label(0.034, 0.927, "FIRELINE    /    THE BLACKOUT", 16, "#65e2ca", "bold")
        label(
            0.966,
            0.927,
            f"STEP  {c:02d}    /    {c*10//60:02d} h {c*10%60:02d} min elapsed",
            14,
            ha="right",
        )
        for j, title in enumerate(["Burning now", "Affected to date", "New in 30 min", "New in 60 min"]):
            x = 0.175 + j * 0.205
            label(x + 0.082, 0.854, title, 12, weight="bold", ha="center")
            for i, s in enumerate(["BLIND01", "BLIND02"]):
                y = 0.543 - 0.36 * i
                part = df[(df.scenario_id == s) & (df.cutoff_step == c)].sort_values("cell_id")
                v = part[TARGETS[j]].to_numpy()
                ax = fig.add_axes([x, y, 0.164, 0.281])
                im = ax.imshow(v.reshape(64, 64), vmin=0, vmax=1, cmap=cmap, interpolation="nearest")
                ax.axis("off")
                label(x + 0.082, y - 0.031, f"{v.sum():,.0f} ha", 11, "#cfe0ec", ha="center")
                if j == 0:
                    label(0.034, y + 0.145, s, 14, weight="bold")
                    label(0.034, y + 0.107, "Expected area", 10, "#97b5ca")
        label(0.034, 0.052, "Model estimates   /   No blind labels   /   North up", 11, "#97b5ca")
        bar = fig.colorbar(
            im,
            cax=fig.add_axes([0.61, 0.068, 0.34, 0.016]),
            orientation="horizontal",
            ticks=[0, 0.25, 0.5, 0.75, 1],
        )
        bar.ax.tick_params(colors="white", labelsize=9)
        label(0.78, 0.098, "Cell probability", 10, ha="center")
        fig.canvas.draw()
        images.append(
            Image.fromarray(np.asarray(fig.canvas.buffer_rgba())[:, :, :3].copy()).convert(
                "P", palette=Image.Palette.ADAPTIVE
            )
        )
        plt.close(fig)
    out = ROOT / "figures/forecast_loop.gif"
    images[0].save(out, save_all=True, append_images=images[1:], duration=2200, loop=0)
    with Image.open(out) as gif:
        assert gif.n_frames == len(cuts)
        for i in range(len(cuts)):
            gif.seek(i)
            gif.load()
    print(out.name, len(cuts), "checkpoints")


if __name__ == "__main__":
    main()
