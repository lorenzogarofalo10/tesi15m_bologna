"""
45_threecity_test.py
--------------------
Three-city test of the 15MC-salience hypothesis: Bologna and Milan both
adopted the 15-minute-city agenda around 2021; Modena did not. If the
post-2021 steepening of the accessibility -> radical-right gradient is
salience-driven, it should appear in BOTH treated cities and not in the
control.

Sample: the 7 national elections held the same day in all three cities
  pre : POL2008, EU2009, POL2013, POL2018, EU2019
  post: POL2022, EU2024
(regionali excluded: Lombardia and Emilia-Romagna vote in different years)

All cities at the H3 address-weighted tmin standard. For each treated
city T in {BO, MI}: y ~ C(el_city) + tmin*post*T + controls x city x post
on the T+MO subsample; plus a pooled model with treated = BO|MI. Scales:
raw minutes, within-city percentile rank, within-city z.

Output: outputs_step8/step_THREECITY.csv
"""
import os

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "outputs_step8")

COMMON = ["POL2008", "EU2009", "POL2013", "POL2018", "EU2019",
          "POL2022", "EU2024"]
KEEP = ["city", "sezione", "election", "year", "tmin", "reddito_k", "dist",
        "share_right_radical", "share_right_broad", "share_left_pd"]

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
mi["election"] = mi["election"].astype(str)
mi = mi[mi["election"].isin(COMMON)].copy()
mi["city"] = "MI"
mi = mi.rename(columns={"tmin_walk_h3": "tmin"})

panel = pd.concat([bo[KEEP], mo[KEEP], mi[KEEP]], ignore_index=True)
panel = panel.dropna(subset=["tmin", "reddito_k", "dist"])
panel["post"] = (panel["year"] >= 2021).astype(int)
panel["unit"] = panel["city"] + "_" + panel["sezione"].astype(str)
panel["el_city"] = panel["election"] + "_" + panel["city"]
panel["tmin_z"] = panel.groupby("city")["tmin"].transform(
    lambda s: (s - s.mean()) / s.std())
panel["tmin_r"] = panel.groupby("city")["tmin"].transform(
    lambda s: s.rank(pct=True))
print(panel.groupby("city").agg(n=("unit", "nunique"),
                                elections=("election", "nunique"),
                                tmin_mean=("tmin", "mean")).round(2)
      .to_string())

rows = []
for y in ["share_right_radical", "share_right_broad", "share_left_pd"]:
    for tvar, label in [("tmin_r", "pct rank"), ("tmin_z", "z"),
                        ("tmin", "raw minutes")]:
        for contrast, sub in [
                ("BO vs MO", panel[panel["city"].isin(["BO", "MO"])]),
                ("MI vs MO", panel[panel["city"].isin(["MI", "MO"])]),
                ("BO+MI vs MO", panel)]:
            d = sub.dropna(subset=[y]).copy()
            d["T"] = (d["city"] != "MO").astype(int)
            f = (f"{y} ~ C(el_city) + {tvar}*post*T "
                 f"+ reddito_k*C(city)*post + dist*C(city)*post")
            r = smf.ols(f, data=d).fit(cov_type="cluster",
                                       cov_kwds={"groups": d["unit"]})
            k = f"{tvar}:post:T"
            rows.append(dict(
                outcome=y, tmin_scale=label, contrast=contrast,
                N=int(r.nobs),
                delta_post_MO=100 * r.params[f"{tvar}:post"],
                tripleD=100 * r.params[k], se=100 * r.bse[k],
                p=r.pvalues[k]))
res = pd.DataFrame(rows)
res.to_csv(os.path.join(OUT, "step_THREECITY.csv"), index=False)
print(res.to_string(index=False, float_format=lambda x: f"{x:.4f}"))
