#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
03_figures.py — figure del report (SVG vettoriali).
Palette: riferimento skill dataviz (blu #2a78d6 serie, rosso #e34948 evidenza,
ramp sequenziale blu per la mappa, divergente blu<->rosso per i residui).
"""
import json
import os
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import PolyCollection
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.cm import ScalarMappable

warnings.filterwarnings("ignore")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG = os.path.join(ROOT, "figures")
os.makedirs(FIG, exist_ok=True)

BLUE, RED = "#2a78d6", "#e34948"
GRAY_TXT, GRAY_MUT = "#0b0b0b", "#52514e"
SEQ = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 8.2,
    "axes.edgecolor": "#d8d7d2", "axes.linewidth": 0.8,
    "axes.labelcolor": GRAY_TXT, "text.color": GRAY_TXT,
    "xtick.color": GRAY_MUT, "ytick.color": GRAY_MUT,
    "axes.grid": True, "grid.color": "#e8e7e2", "grid.linewidth": 0.6,
    "axes.axisbelow": True, "svg.fonttype": "none",
})

cs = pd.read_csv(os.path.join(ROOT, "data_processed", "cross_section_2023_enriched.csv"))
res = json.load(open(os.path.join(ROOT, "output", "results.json")))

def style_ax(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)

# ----------------------------------------------------------------------------
# Fig. 1 — motorizzazione vs incidenti per abitante
# ----------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(4.5, 3.4), dpi=200)
size = cs.popolazione / cs.popolazione.max() * 620 + 8
other = cs.provincia != "Latina"
ax.scatter(cs.loc[other, "auto_per_100ab_2023"], cs.loc[other, "incidents_pc"],
           s=size[other], c=BLUE, alpha=.45, edgecolors="white", linewidths=.6)
li = cs.provincia == "Latina"
ax.scatter(cs.loc[li, "auto_per_100ab_2023"], cs.loc[li, "incidents_pc"],
           s=size[li], c=RED, edgecolors="white", linewidths=.8, zorder=5)
for name, dx, dy in [("Latina", 1.2, -0.12), ("Genova", 1.0, 0.05), ("Milano", 1.0, 0.08),
                     ("Roma", 1.0, 0.1), ("Valle d'Aosta/Vallée d'Aoste", -1.2, 0.22), ("Livorno", 1.0, 0.08),
                     ("Rimini", 1.0, 0.05), ("Nuoro", -1.0, -0.3)]:
    r = cs[cs.provincia == name].iloc[0]
    ha = "left" if dx > 0 else "right"
    ax.annotate("Aosta" if name.startswith("Valle") else name, (r.auto_per_100ab_2023, r.incidents_pc),
                xytext=(r.auto_per_100ab_2023 + dx, r.incidents_pc + dy),
                fontsize=7.2, ha=ha, color=(RED if name == "Latina" else GRAY_MUT))
ax.set_xlabel("Autovetture ogni 100 abitanti, 2023 (ACI)")
ax.set_ylabel("Incidenti con lesioni ogni 1.000 abitanti, 2023")
ax.set_title("Piu' auto registrate non significa piu' incidenti:\nla frequenza segue il traffico urbano, non il parco auto",
             fontsize=8.8, loc="left", pad=8)
style_ax(ax)
fig.tight_layout()
fig.savefig(os.path.join(FIG, "fig1_motorizzazione_incidenti.svg"))
plt.close(fig)

# ----------------------------------------------------------------------------
# Fig. 2 — frequenza (incidenti per auto) x mortalita' (morti pc, media 21-23)
# ----------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(4.5, 3.4), dpi=200)
x, y = cs.incidents_per_car, cs.deaths_pc_tri
mx, my = x.median(), y.median()
ax.axvline(mx, color="#c9c8c2", lw=.9, ls="--", zorder=1)
ax.axhline(my, color="#c9c8c2", lw=.9, ls="--", zorder=1)
ax.scatter(x[other], y[other], s=size[other], c=BLUE, alpha=.45,
           edgecolors="white", linewidths=.6)
ax.scatter(x[li], y[li], s=size[li], c=RED, edgecolors="white", linewidths=.8, zorder=5)
for name, dx, dy in [("Latina", 0.28, 0.05), ("Nuoro", 0.18, 0.28), ("Rieti", -0.85, -0.15),
                     ("Genova", -0.3, -0.6), ("Milano", 0.22, -0.25), ("Firenze", 0.2, 0.2),
                     ("Venezia", 0.2, 0.1), ("Rimini", 0.15, -0.55)]:
    r = cs[cs.provincia == name].iloc[0]
    ax.annotate(name, (r.incidents_per_car, r.deaths_pc_tri),
                xytext=(r.incidents_per_car + dx, r.deaths_pc_tri + dy),
                ha=("left" if dx > 0 else "right"),
                fontsize=7.2, color=(RED if name == "Latina" else GRAY_MUT))
qs = dict(fontsize=6.8, color="#8a897f", style="italic")
ax.text(.01, 1.005, "bassa frequenza / alta mortalita'", transform=ax.transAxes, va="bottom", **qs)
ax.text(.99, 1.005, "alta frequenza / alta mortalita'", transform=ax.transAxes, va="bottom", ha="right", **qs)
ax.text(.01, .02, "bassa freq. / bassa mort.", transform=ax.transAxes, **qs)
ax.text(.99, .02, "alta freq. / bassa mort.", transform=ax.transAxes, ha="right", **qs)
ax.set_xlabel("Incidenti ogni 1.000 autovetture, 2023 (linee = mediane)")
ax.set_ylabel("Morti ogni 100.000 abitanti (media 2021-23)")
ax.set_title("Frequenza e mortalita' sono dimensioni diverse: Latina ha\nmortalita' massima con frequenza appena sopra la mediana",
             fontsize=8.8, loc="left", pad=14)
style_ax(ax)
fig.tight_layout()
fig.savefig(os.path.join(FIG, "fig2_quadranti.svg"))
plt.close(fig)

# ----------------------------------------------------------------------------
# Fig. 3 — rischio residuo: osservato/atteso (PPML), incidenti e morti
# ----------------------------------------------------------------------------
fig, axes = plt.subplots(1, 2, figsize=(9.2, 3.5), dpi=200)
for ax, col, ttl in [(axes[0], "ratio_inc", "Incidenti 2023: osservato / atteso"),
                     (axes[1], "ratio_mor", "Morti (media 2021-23): osservato / atteso")]:
    d = pd.concat([cs.nlargest(8, col), cs.nsmallest(8, col)]).sort_values(col)
    vals = d[col] - 1
    colors = [RED if v > 0 else BLUE for v in vals]
    bars = ax.barh(d.provincia, vals, color=colors, height=.62,
                   edgecolor="white", linewidth=.5)
    for b, (_, r) in zip(bars, d.iterrows()):
        v = r[col] - 1
        ax.text(v + (0.012 if v > 0 else -0.012), b.get_y() + b.get_height() / 2,
                f"{r[col]:.2f}", va="center", ha=("left" if v > 0 else "right"),
                fontsize=6.8, color=GRAY_MUT)
        if r.provincia == "Latina":
            b.set_edgecolor(GRAY_TXT); b.set_linewidth(1.1)
    ax.axvline(0, color="#9b9a92", lw=.9)
    ax.set_title(ttl, fontsize=8.6, loc="left")
    ax.set_xlabel("Scostamento dal valore atteso (0 = come previsto)")
    ax.set_xlim(vals.min() - .22, vals.max() + .22)
    ax.grid(axis="y", visible=False)
    style_ax(ax)
fig.suptitle("Rischio residuo condizionale (modello Poisson PML: popolazione, auto, turismo, densita', reddito, macroarea)",
             fontsize=9.2, x=0.01, ha="left")
fig.tight_layout(rect=[0, 0, 1, 0.94])
fig.savefig(os.path.join(FIG, "fig3_rischio_residuo.svg"))
plt.close(fig)

# ----------------------------------------------------------------------------
# Fig. 4 — mappa: morti per 100.000 abitanti (media 2021-23)
# ----------------------------------------------------------------------------
gj = json.load(open(os.path.join(ROOT, "data_raw", "openpolis_limits_IT_provinces.geojson")))
val = cs.set_index("cod_prov").deaths_pc_tri
cmap = LinearSegmentedColormap.from_list("seq_blue", SEQ)
norm = Normalize(vmin=float(val.quantile(.02)), vmax=float(val.quantile(.98)))

fig, ax = plt.subplots(figsize=(4.6, 5.2), dpi=200)
lat_main = None
for feat in gj["features"]:
    code = int(feat["properties"]["prov_istat_code_num"])
    v = val.get(code, np.nan)
    color = cmap(norm(v)) if np.isfinite(v) else "#eeeeea"
    geom = feat["geometry"]
    polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    for poly in polys:
        ext = np.asarray(poly[0])
        ax.fill(ext[:, 0], ext[:, 1], facecolor=color, edgecolor="white", linewidth=.35)
        if code == 59 and (lat_main is None or len(ext) > len(lat_main)):
            lat_main = ext  # solo il poligono principale (esclude le isole ponziane)
ax.plot(lat_main[:, 0], lat_main[:, 1], color=RED, lw=1.5, zorder=6)
ax.annotate("Latina", (12.95, 41.35), xytext=(10.6, 40.55), fontsize=8.5, color=RED,
            ha="center", arrowprops=dict(arrowstyle="-", color=RED, lw=.9))
ax.set_aspect(1 / np.cos(np.deg2rad(42)))
ax.axis("off")
sm = ScalarMappable(norm=norm, cmap=cmap)
cb = fig.colorbar(sm, ax=ax, shrink=.55, pad=.01, aspect=22)
cb.ax.tick_params(labelsize=7)
cb.outline.set_visible(False)
cb.set_label("Morti / 100.000 ab. (media 2021-23)", fontsize=7.5)
ax.set_title("La mortalita' per abitante e' alta nelle province non\nmetropolitane; bassa nelle grandi citta'",
             fontsize=8.8, loc="left")
fig.tight_layout()
fig.savefig(os.path.join(FIG, "fig4_mappa_mortalita.svg"))
plt.close(fig)

print("Figure salvate in figures/:", sorted(os.listdir(FIG)))
