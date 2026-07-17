"""
41_fig_bo_vs_mo.py
------------------
Thesis figure: the accessibility-radical-right gradient over time in
Bologna (15MC adopter) vs Modena (control), relative scale (beta/mean
share, % per minute of tmin_walk). Bologna shown from 1999 (stable section
IDs); the shaded band marks the common estimation window with Modena.

Inputs: outputs_step8/step_HISTORICAL_long_gradient.csv   (script 30)
        outputs_step8/step_MODENA_gradient.csv            (script 36)
Output: figures/fig_bo_vs_mo_gradient.png / .pdf
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "outputs_step8")

bo = pd.read_csv(os.path.join(OUT, "step_HISTORICAL_long_gradient.csv"))
bo = bo[(bo["level"] == "sezione")
        & (bo["outcome"] == "share_right_radical")].sort_values("year")
mo = pd.read_csv(os.path.join(OUT, "step_MODENA_gradient.csv"))
mo = mo[(mo["outcome"] == "share_right_radical")
        & (mo["measure"] == "h3")].sort_values("year")

fig, ax = plt.subplots(figsize=(8.2, 4.8))
ax.axhline(0, color="0.4", lw=0.8)
ax.axvline(2020.5, color="0.55", lw=1.0, ls="--")
ax.axvspan(2007.5, 2025.2, color="0.95", zorder=0)

for d, col, lab in [(bo, "#b03a2e", "Bologna (15MC dal 2021)"),
                    (mo, "#7f8c8d", "Modena (controllo, misura H3)")]:
    ax.errorbar(d["year"], d["rel_pct"], yerr=1.96 * d["rel_se"],
                fmt="o", color=col, capsize=2.5, ms=4.5, lw=1, label=lab)
    ax.plot(d["year"], d["rel_pct"], color=col, lw=1.0, alpha=0.6)

ax.annotate("adozione 15MC\nBologna (2021)", xy=(2020.7, 1.55),
            fontsize=8.5, color="0.3")
ax.annotate("finestra comune BO-MO", xy=(2008.2, -0.62), fontsize=8,
            color="0.45")
ax.set_xlabel("anno", fontsize=9.5)
ax.set_ylabel("gradiente relativo destra radicale\n"
              "β(tmin) / quota media (% per minuto)", fontsize=9.5)
ax.set_title("Accessibilità pedonale e voto alla destra radicale:\n"
             "Bologna vs Modena, gradiente per sezione elettorale",
             fontsize=11)
ax.legend(fontsize=9, frameon=False, loc="upper left")
ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout()
for ext in ("png", "pdf"):
    fig.savefig(os.path.join(ROOT, "figures", f"fig_bo_vs_mo_gradient.{ext}"),
                dpi=200)
print("saved figures/fig_bo_vs_mo_gradient.png/.pdf")
