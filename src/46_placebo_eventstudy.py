"""
46_placebo_eventstudy.py
------------------------
Anti-p-hacking battery for the three-city salience result (script 45).

1. PLACEBO CUTOFFS: re-estimate the triple-diff restricting the sample to
   PRE-2021 elections only, with fake "post" dates (2013, 2017.5). If the
   2021 result reflects a genuine break rather than a differential trend,
   the placebo tripleD should be ~0.
2. EVENT STUDY: election-by-election tmin x treated interaction (Modena as
   base, first election as reference period) - shows the full timing of
   the treated-vs-control gradient gap with no functional-form choice on
   "post".

Sample and spec as script 45 (7 same-day national elections, all cities at
the H3 tmin standard, controls x city x post, SEs clustered by section).

Outputs: outputs_step8/step_PLACEBO.csv
         outputs_step8/step_EVENTSTUDY.csv
         figures/fig_eventstudy_threecity.png / .pdf
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "outputs_step8")

COMMON = ["POL2008", "EU2009", "POL2013", "POL2018", "EU2019",
          "POL2022", "EU2024"]
KEEP = ["city", "sezione", "election", "year", "tmin", "reddito_k", "dist",
        "share_right_radical", "share_right_broad", "share_left_pd"]


def load_panel():
    bo = pd.read_csv(os.path.join(ROOT, "data_raw", "elezioni",
                                  "sezioni_panel_historical.csv"))
    bo = bo[(bo["level"] == "sezione") & bo["election"].isin(COMMON)].copy()
    bo["sezione"] = bo["sezione"].astype(int)
    bo["city"] = "BO"
    mo = pd.read_csv(os.path.join(ROOT, "data_raw", "emilia", "modena",
                                  "modena_panel_tmin.csv"))
    mo = mo[mo["election"].isin(COMMON)].copy()
    mo["city"] = "MO"
    mo = mo.rename(columns={"tmin_walk_h3": "tmin"})
    mi = pd.read_csv(os.path.join(ROOT, "data_raw", "milano",
                                  "milano_panel_tmin.csv"))
    mi = mi[mi["election"].isin(COMMON)].copy()
    mi["city"] = "MI"
    mi = mi.rename(columns={"tmin_walk_h3": "tmin"})
    p = pd.concat([bo[KEEP], mo[KEEP], mi[KEEP]], ignore_index=True)
    p = p.dropna(subset=["tmin", "reddito_k", "dist"])
    p["unit"] = p["city"] + "_" + p["sezione"].astype(str)
    p["el_city"] = p["election"] + "_" + p["city"]
    p["T"] = (p["city"] != "MO").astype(int)
    p["tmin_r"] = p.groupby("city")["tmin"].transform(
        lambda s: s.rank(pct=True))
    p["tmin_z"] = p.groupby("city")["tmin"].transform(
        lambda s: (s - s.mean()) / s.std())
    return p


panel = load_panel()

# ── 1. placebo cutoffs (pre-2021 sample only) ──────────────────────────────
PRE = ["POL2008", "EU2009", "POL2013", "POL2018", "EU2019"]
rows = []
for cutoff, post_els in [
        (2013.0, ["POL2013", "POL2018", "EU2019"]),
        (2017.5, ["POL2018", "EU2019"]),
        (2021.0, ["POL2022", "EU2024"])]:          # the real one, reference
    sub = panel if cutoff == 2021.0 else panel[panel["election"].isin(PRE)]
    d0 = sub.copy()
    d0["post"] = d0["election"].isin(post_els).astype(int)
    for y in ["share_right_radical", "share_right_broad"]:
        for tvar in ["tmin_r", "tmin_z", "tmin"]:
            for contrast, cities in [("BO vs MO", ["BO", "MO"]),
                                     ("MI vs MO", ["MI", "MO"]),
                                     ("BO+MI vs MO", ["BO", "MI", "MO"])]:
                d = d0[d0["city"].isin(cities)].dropna(subset=[y])
                f = (f"{y} ~ C(el_city) + {tvar}*post*T "
                     f"+ reddito_k*C(city)*post + dist*C(city)*post")
                r = smf.ols(f, data=d).fit(
                    cov_type="cluster", cov_kwds={"groups": d["unit"]})
                k = f"{tvar}:post:T"
                rows.append(dict(
                    cutoff=cutoff,
                    kind="REAL" if cutoff == 2021.0 else "placebo",
                    outcome=y, tmin_scale=tvar, contrast=contrast,
                    N=int(r.nobs), tripleD=100 * r.params[k],
                    se=100 * r.bse[k], p=r.pvalues[k]))
plac = pd.DataFrame(rows)
plac.to_csv(os.path.join(OUT, "step_PLACEBO.csv"), index=False)
print(plac[plac.outcome == "share_right_radical"].to_string(
    index=False, float_format=lambda x: f"{x:.4f}"))

# ── 2. event study: tmin_r x T x election (base: MO gradient path) ─────────
es_rows = []
for contrast, cities in [("BO", ["BO", "MO"]), ("MI", ["MI", "MO"])]:
    d = panel[panel["city"].isin(cities)].dropna(
        subset=["share_right_radical"]).copy()
    d["el"] = pd.Categorical(d["election"], categories=COMMON, ordered=True)
    f = ("share_right_radical ~ C(el_city) + tmin_r*C(el) + tmin_r:T "
         "+ tmin_r:C(el):T + reddito_k*C(city)*C(el) + dist*C(city)*C(el)")
    r = smf.ols(f, data=d).fit(cov_type="cluster",
                               cov_kwds={"groups": d["unit"]})
    for e in COMMON[1:]:
        k = f"tmin_r:C(el)[T.{e}]:T"
        es_rows.append(dict(
            treated=contrast, election=e,
            year={"EU2009": 2009, "POL2013": 2013, "POL2018": 2018,
                  "EU2019": 2019, "POL2022": 2022, "EU2024": 2024}[e],
            gap=100 * r.params[k], se=100 * r.bse[k], p=r.pvalues[k]))
es = pd.DataFrame(es_rows)
es.to_csv(os.path.join(OUT, "step_EVENTSTUDY.csv"), index=False)
print()
print(es.to_string(index=False, float_format=lambda x: f"{x:.3f}"))

fig, ax = plt.subplots(figsize=(8, 4.6))
ax.axhline(0, color="0.4", lw=0.8)
ax.axvline(2020.5, color="0.6", lw=0.9, ls="--")
for treated, col, off in [("BO", "#b03a2e", -0.12), ("MI", "#1f4e79", 0.12)]:
    s = es[es.treated == treated]
    ax.errorbar(s["year"] + off, s["gap"], yerr=1.96 * s["se"], fmt="o",
                color=col, capsize=3, ms=5,
                label=f"{treated} vs Modena")
ax.annotate("15MC (2021)", xy=(2020.7, ax.get_ylim()[1] * 0.9),
            fontsize=8.5, color="0.35")
ax.set_xlabel("elezione (nazionali same-day)", fontsize=9.5)
ax.set_ylabel("gap del gradiente destra radicale vs Modena\n"
              "(pp per rango pct di tmin; base POL2008)", fontsize=9)
ax.set_title("Event study: gradiente trattate vs controllo, "
             "elezione per elezione", fontsize=10.5)
ax.legend(fontsize=9, frameon=False, loc="upper left")
ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout()
for ext in ("png", "pdf"):
    fig.savefig(os.path.join(ROOT, "figures",
                             f"fig_eventstudy_threecity.{ext}"), dpi=200)
print("saved figures/fig_eventstudy_threecity.png/.pdf")
