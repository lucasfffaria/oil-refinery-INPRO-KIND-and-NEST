#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
plot_model.py -- draws sections of the geometry READ DIRECTLY FROM THE MCNP
DECK (evaluates the cells on a grid, like the MCNP plotter) and marks the
source and the receptors.  Serves as a visual check and as a basis for the
geometry figure of the manuscript.

Usage: python tools/plot_model.py [deck]
       (default deck: decks/prod/P_PST_Rp60_Wp60.i)
Output: results/figures/M1_geometry.png
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_geometry import read_deck, parse_surfaces, parse_cells, \
    membership  # noqa

ROOT = Path(__file__).resolve().parents[1]
MAT_COLOR = {0: "#ffffff", 1: "#eef5fb", 2: "#9e9e9e", 3: "#c8b38a",
             4: "#37474f", 5: "#e53935", 6: "#fb8c00", 7: "#78909c",
             8: "#8e24aa", 9: "#fdd835", 10: "#26a69a"}
MAT_LABEL = {1: "air", 2: "concrete", 3: "soil", 4: "steel",
             5: "HP turbine (source)", 6: "MSRs (source)",
             7: "generator (steel)", 8: "PST tube bundle (source)",
             9: "main-steam lines (source)", 10: "LP turbines (source)"}


def raster(cells, surfs, plane, fixed, ext_a, ext_b, n=700):
    a = np.linspace(*ext_a, n)
    b = np.linspace(*ext_b, int(n * (ext_b[1] - ext_b[0]) /
                                (ext_a[1] - ext_a[0])) or 2)
    A, B = np.meshgrid(a, b)
    if plane == "z":
        x, y, z = A, B, np.full_like(A, fixed)
    elif plane == "x":
        x, y, z = np.full_like(A, fixed), A, B
    else:
        x, y, z = A, np.full_like(A, fixed), B
    m = membership(cells, surfs, x.ravel(), y.ravel(), z.ravel())
    img = np.zeros(A.size, dtype=int)
    for cid, mask in m.items():
        img[mask] = cells[cid]["mat"]
    return a, b, img.reshape(A.shape)


def main():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import ListedColormap
    from matplotlib.patches import Patch

    deck = sys.argv[1] if len(sys.argv) > 1 else \
        str(ROOT / "decks" / "prod" / "P_PST_Rp60_Wp60.i")
    cl, sl, dl = read_deck(deck)
    surfs, cells = parse_surfaces(sl), parse_cells(cl)
    mats = sorted(MAT_COLOR)
    lut = {m: i for i, m in enumerate(mats)}
    cmap = ListedColormap([MAT_COLOR[m] for m in mats])

    views = [("z", 1650.0, (-4000, 4000), (-2200, 4600),
              "(a) Plan, z = 16.5 m (turbines)", "x (m)", "y (m)"),
             ("z", 380.0, (-4000, 4000), (-2200, 4600),
              "(b) Plan, z = 3.8 m (PST)", "x (m)", "y (m)"),
             ("x", -2100.0, (-2200, 4600), (-200, 3200),
              "(c) Section, x = -21 m (N-16 cavity: HP turbine + MSRs)",
              "y (m)", "z (m)"),
             ("x", 0.0, (-2200, 4600), (-200, 3200),
              "(d) Section, x = 0 (TB + PST building)", "y (m)", "z (m)"),
             ("y", 0.0, (-4000, 4000), (-200, 3200),
              "(e) Section, y = 0 (turbine-generator axis)", "x (m)", "z (m)")]
    fig = plt.figure(figsize=(10, 11))
    gs = fig.add_gridspec(3, 2, height_ratios=[1.35, 0.85, 0.85])
    axs = [fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1]),
           fig.add_subplot(gs[1, 0]), fig.add_subplot(gs[1, 1]),
           fig.add_subplot(gs[2, :])]
    for ax, (pl, fx, ea, eb, title, xl, yl) in zip(axs, views):
        a, b, img = raster(cells, surfs, pl, fx, ea, eb)
        idx = np.vectorize(lut.get)(img)
        ax.imshow(idx, origin="lower", cmap=cmap, vmin=0, vmax=len(mats) - 1,
                  extent=(a[0] / 100, a[-1] / 100, b[0] / 100, b[-1] / 100),
                  interpolation="nearest", aspect="equal")
        ax.set_title(title, fontsize=9)
        ax.set_xlabel(xl)
        ax.set_ylabel(yl)
        if pl == "z":
            ax.annotate("refinery (+y)", xy=(0, 44.5), ha="center",
                        fontsize=8, color="tab:green")
            ax.plot([0], [41.0], "v", color="tab:green", ms=6)
    used = sorted(set(c["mat"] for c in cells.values()) - {0})
    fig.legend(handles=[Patch(color=MAT_COLOR[m], label=MAT_LABEL.get(m, m))
                        for m in used], fontsize=8, loc="lower center",
               ncol=4, framealpha=0.9, bbox_to_anchor=(0.5, 0.0))
    fig.suptitle(Path(deck).stem + " -- geometry read from the MCNP deck",
                 fontsize=10)
    fig.tight_layout(rect=(0, 0.04, 1, 0.97))
    out = ROOT / "results" / "figures"
    out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / "M1_geometry.png", dpi=170)
    print("saved:", out / "M1_geometry.png")


if __name__ == "__main__":
    main()
