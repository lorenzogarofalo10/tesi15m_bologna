"""Regenerate English-labelled copies of three figures for the deck only.
Original Italian-language thesis figures are untouched."""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = "/Users/lorenzogarofalo/Desktop/tesi15m_bologna"
OUT8 = os.path.join(ROOT, "outputs_step8")
OUTDIR = os.path.join(ROOT, "figures", "en_deck")
os.makedirs(OUTDIR, exist_ok=True)

MARK = {"europee": "o", "politiche": "s", "amministrative": "^",
        "regionali": "D"}
EN_TYPE = {"europee": "European", "politiche": "national",
          "amministrative": "municipal", "regionali": "regional"}

# ── Figure 1: historical gradient 1994-2024 (broad right + PD), 2 panels ───
h = pd.read_csv(os.path.join(OUT8, "step_HISTORICAL_long_gradient.csv"))
fig, axes = plt.subplots(1, 2, figsize=(12, 4.8), sharex=True)
for ax, (out_var, col, ttl) in zip(axes, [
        ("share_right_broad", "#b03a2e",
         "(a) Broad right (Lega + MSI/AN/FdI + FI/PdL)"),
        ("share_left_pd", "#1f4e79", "(b) PDS/DS/PD lineage")]):
    ax.axhline(0, color="0.4", lw=0.8)
    ax.axvline(2020.5, color="0.6", lw=0.9, ls="--")
    s = h[h.outcome == out_var]
    for etype, m in MARK.items():
        for lvl, fill in [("sezione", "full"), ("zona", "none")]:
            ss = s[(s["type"] == etype) & (s["level"] == lvl)]
            if ss.empty:
                continue
            lab = EN_TYPE[etype] if lvl == "sezione" else None
            ax.errorbar(ss["year"], ss["rel_pct"], yerr=1.96 * ss["rel_se"],
                        fmt=m, color=col, capsize=2.5, ms=5, lw=1,
                        fillstyle=fill, label=lab)
    st = s[s["level"] == "sezione"].sort_values("year")
    ax.plot(st["year"], st["rel_pct"], color=col, lw=0.8, alpha=0.5)
    ax.axvspan(1993.5, 1997, color="0.92", zorder=0)
    ax.set_ylabel(r"$\beta$(tmin) / mean share (% per minute)", fontsize=8.5)
    ax.set_title(ttl, fontsize=10)
    ax.spines[["top", "right"]].set_visible(False)
axes[0].annotate("15MC adopted\n(2021)", xy=(2020.8, axes[0].get_ylim()[1] * .8),
                 fontsize=8, color="0.35")
axes[0].legend(fontsize=8, frameon=False, loc="best")
axes[1].annotate("hollow = zona level (18 obs, no controls):\n"
                 "pre-1997 sections not mappable (renumbering)",
                 xy=(0.02, 0.02), xycoords="axes fraction", fontsize=7,
                 color="0.35")
fig.suptitle("Accessibility-vote gradient, Bologna 1994-2024 (today's "
             "accessibility map; section level with extended controls "
             "from 1999, SEs clustered by statistical area)", fontsize=10.5)
fig.tight_layout()
fig.savefig(os.path.join(OUTDIR, "fig_gradient_1994_2024_en.png"), dpi=200)
print("saved fig 1")

# ── Figure 2: Bologna vs Modena gradient over time ──────────────────────────
bo = h[(h["level"] == "sezione")
       & (h["outcome"] == "share_right_radical")].sort_values("year")
mo = pd.read_csv(os.path.join(OUT8, "step_MODENA_gradient.csv"))
mo = mo[(mo["outcome"] == "share_right_radical")
        & (mo["measure"] == "h3")].sort_values("year")

fig, ax = plt.subplots(figsize=(8.2, 4.8))
ax.axhline(0, color="0.4", lw=0.8)
ax.axvline(2020.5, color="0.55", lw=1.0, ls="--")
ax.axvspan(2007.5, 2025.2, color="0.95", zorder=0)
for d, col, lab in [(bo, "#b03a2e", "Bologna (15MC since 2021)"),
                    (mo, "#7f8c8d", "Modena (control, H3 measure)")]:
    ax.errorbar(d["year"], d["rel_pct"], yerr=1.96 * d["rel_se"],
                fmt="o", color=col, capsize=2.5, ms=4.5, lw=1, label=lab)
    ax.plot(d["year"], d["rel_pct"], color=col, lw=1.0, alpha=0.6)
ax.annotate("Bologna adopts\nthe 15MC (2021)", xy=(2020.7, 1.55),
            fontsize=8.5, color="0.3")
ax.annotate("common BO-MO window", xy=(2008.2, -0.62), fontsize=8,
            color="0.45")
ax.set_xlabel("year", fontsize=9.5)
ax.set_ylabel("relative gradient, radical right\n"
              r"$\beta$(tmin) / mean share (% per minute)", fontsize=9.5)
ax.set_title("Walking accessibility and the radical-right vote:\n"
             "Bologna vs Modena, gradient by electoral section", fontsize=11)
ax.legend(fontsize=9, frameon=False, loc="upper left")
ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout()
fig.savefig(os.path.join(OUTDIR, "fig_bo_vs_mo_gradient_en.png"), dpi=200)
print("saved fig 2")

# ── Figure 3: event study, three-city test ─────────────────────────────────
es = pd.read_csv(os.path.join(OUT8, "step_EVENTSTUDY.csv"))
fig, ax = plt.subplots(figsize=(8, 4.6))
ax.axhline(0, color="0.4", lw=0.8)
ax.axvline(2020.5, color="0.6", lw=0.9, ls="--")
for treated, col, off in [("BO", "#b03a2e", -0.12), ("MI", "#1f4e79", 0.12)]:
    s = es[es.treated == treated]
    ax.errorbar(s["year"] + off, s["gap"], yerr=1.96 * s["se"], fmt="o",
                color=col, capsize=3, ms=5,
                label=f"{'Bologna' if treated=='BO' else 'Milan'} vs Modena")
ax.annotate("15MC (2021)", xy=(2020.7, ax.get_ylim()[1] * 0.9),
            fontsize=8.5, color="0.35")
ax.set_xlabel("election (same-day national races)", fontsize=9.5)
ax.set_ylabel("radical-right gradient gap vs Modena\n"
              "(pp per tmin percentile rank; baseline POL2008)", fontsize=9)
ax.set_title("Event study: treated-vs-control gradient,\n"
             "election by election", fontsize=10.5)
ax.legend(fontsize=9, frameon=False, loc="upper left")
ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout()
fig.savefig(os.path.join(OUTDIR, "fig_eventstudy_threecity_en.png"), dpi=200)
print("saved fig 3")
