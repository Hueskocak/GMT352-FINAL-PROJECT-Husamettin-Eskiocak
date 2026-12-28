"""GMT 352 · Final report maps: loudest outdoor Lden per 10 m cell and the official priority classes.

Usage: python make_maps.py DATA_DIR OUT_DIR FIGURE_DIR
"""
import sys
from pathlib import Path

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

DATA, OUT, FIG = map(Path, sys.argv[1:4])
plt.rcParams.update({"font.family": "Liberation Sans", "font.size": 9})
g = np.load(OUT / "grid_states_END.npz")
a, b, c, d, e, f = g["transform"]
wid = g["ward_id"]
H, W = wid.shape
extent = (c, c + a * W, f + e * H, f)
wards = gpd.read_file(DATA / "ons/hounslow_wards_2022_bfc.geojson").to_crs(27700)
p = pd.read_csv(OUT / "priority_scores_END.csv")
fac = gpd.read_file(OUT / "sensitive_facilities.gpkg").to_crs(27700)
care = fac[fac.facility_type != "school"]
bx = wards.total_bounds
halo = [pe.withStroke(linewidth=2.4, foreground="white")]


def furniture(ax):
    ax.set_xlim(bx[0] - 250, bx[2] + 250); ax.set_ylim(bx[1] - 250, bx[3] + 250)
    ax.set_aspect("equal"); ax.set_axis_off()
    x0, y0 = bx[2] - 2400, bx[1] + 150
    ax.plot([x0, x0 + 2000], [y0, y0], color="black", lw=2, solid_capstyle="butt")
    ax.text(x0 + 1000, y0 + 130, "2 km", ha="center", va="bottom")
    ax.annotate("N", xy=(x0 + 2250, y0 + 900), xytext=(x0 + 2250, y0 + 60), ha="center", va="bottom", fontweight="bold",
                arrowprops=dict(arrowstyle="-|>", color="black", lw=1.2))


# Map 1: loudest of road, rail and aircraft
stack = np.stack([np.where(np.isfinite(g[f"level_{s}_Lden"]), g[f"level_{s}_Lden"], -1) for s in ("ROAD", "RAIL", "AIRCRAFT")])
lev = stack.max(0).astype(float)
lev[(wid == 0) | (lev < 0)] = np.nan
cols = ["#e9e9e6", "#fde3b5", "#fbb464", "#ef7b35", "#c93d1f", "#7a1212"]
edges = [0, 55, 60, 65, 70, 75, 100]
fig, ax = plt.subplots(figsize=(7.2, 4.75))
ax.imshow(lev, extent=extent, cmap=ListedColormap(cols), norm=BoundaryNorm(edges, len(cols)), interpolation="nearest")
wards.boundary.plot(ax=ax, color="#333333", lw=0.6)
furniture(ax)
labels = ["Below 55", "55–60", "60–65", "65–70", "70–75", "75 or more"]
ax.legend(handles=[Patch(facecolor=k, edgecolor="#888", lw=.4, label=l) for k, l in zip(cols, labels)],
          title="Loudest source, Lden (dB)", loc="upper left", frameon=False, alignment="left")
fig.savefig(FIG / "map_noise_lden.png", dpi=260, bbox_inches="tight", pad_inches=0.03); plt.close(fig)

# Map 2: official priority classes with rank numbers
w = wards.merge(p[["ward_code", "rank", "score", "priority_level"]], left_on="WD22CD", right_on="ward_code")
pal = {"First review": "#c93d1f", "Second review": "#f6b26b", "Routine review": "#ececea"}
fig, ax = plt.subplots(figsize=(7.2, 4.75))
w.plot(ax=ax, color=w.priority_level.map(pal), edgecolor="#333333", lw=0.7)
for _, r in w.iterrows():
    q = r.geometry.representative_point()
    dy = -650 if r["WD22NM"] == "Chiswick Homefields" else 0     # keep the number clear of the care site symbol
    ax.text(q.x, q.y + dy, str(r["rank"]), ha="center", va="center", fontsize=11, fontweight="bold", color="black", path_effects=halo, zorder=5)
ex = care.ALL_Lnight_state == "E"
ax.scatter(care[ex].geometry.x, care[ex].geometry.y, marker="^", s=46, c="#1f4e9c", edgecolor="white", lw=.7, zorder=6)
ax.scatter(care[~ex].geometry.x, care[~ex].geometry.y, marker="^", s=40, facecolor="white", edgecolor="#1f4e9c", lw=1.1, zorder=6)
furniture(ax)
hd = [Patch(facecolor=pal[k], edgecolor="#333", lw=.5, label=k) for k in pal]
hd += [Line2D([], [], marker="^", ls="", ms=7, color="#1f4e9c", label="Care site at 50 dB Lnight or more"),
       Line2D([], [], marker="^", ls="", ms=6.5, markerfacecolor="white", markeredgecolor="#1f4e9c", label="Care site below 50 dB Lnight")]
ax.legend(handles=hd, title="Class (number = official rank)", loc="lower left", bbox_to_anchor=(0.44, 0.075), frameon=False, alignment="left")
fig.savefig(FIG / "map_priority.png", dpi=260, bbox_inches="tight", pad_inches=0.03); plt.close(fig)
