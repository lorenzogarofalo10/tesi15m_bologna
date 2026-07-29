"""
38_triple_diff.py
-----------------
Formal triple-difference: did the accessibility-vote gradient change after
2021 MORE in Bologna (15MC adopter) than in Modena (control)?

Sample: the same-day elections held in both cities
  POL2008, EU2009, POL2013, POL2018, EU2019, REG2020   (pre)
  POL2022, EU2024, REG2024                             (post)
(comunali are excluded: staggered calendars, city-specific civic lists).

Spec, estimated separately per outcome:
  y = a_{election x city} + b1 tmin + b2 tmin*post + b3 tmin*BO
      + b4 tmin*post*BO + (reddito_k + dist)*city*post + e
  SEs clustered by section-within-city. b4 is the triple-diff.

Two accessibility measures for Bologna:
  baseline  — the thesis H3-cell average per section (sezioni_panel.csv);
  symmetric — tmin recomputed at Bologna seggio points with exactly the
              Modena method (script 39), so both cities share origin type,
              POI logic, routing and aggregation.
Each runs on three tmin scales (raw minutes, within-city percentile rank,
within-city z), since the cities' tmin distributions differ.

Output: outputs_step8/step_TRIPLEDIFF.csv
"""
import os

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "outputs_step8")

COMMON = ["POL2008", "EU2009", "POL2013", "POL2018", "EU2019", "REG2020",
          "POL2022", "EU2024", "REG2024"]

# ── Bologna ─────────────────────────────────────────────────────────────────
bo = pd.read_csv(os.path.join(ROOT, "data_raw", "elezioni",
                              "sezioni_panel_historical.csv"))
bo = bo[(bo["level"] == "sezione") & bo["election"].isin(COMMON)].copy()
bo["sezione"] = bo["sezione"].astype(int)
bo_t = pd.read_csv(os.path.join(ROOT, "data_raw", "elezioni",
                                "sezioni_turnout_historical.csv"))
bo = bo.merge(bo_t[["sezione", "election", "turnout"]],
              on=["sezione", "election"], how="left")
bo["city"] = "BO"
bo = bo.rename(columns={"tmin": "tmin_walk"})

# ── Modena ──────────────────────────────────────────────────────────────────
mo = pd.read_csv(os.path.join(ROOT, "data_raw", "emilia", "modena",
                              "modena_panel_tmin.csv"))
mo["election"] = mo["election"].replace({"REG2010": "REG2010"})
mo = mo[mo["election"].isin(COMMON)].copy()
mo["city"] = "MO"

KEEP = ["city", "sezione", "election", "year", "turnout", "tmin_walk",
        "reddito_k", "dist", "share_right_radical", "share_right_broad",
        "share_left_pd"]

# symmetric-low: Bologna at seggio points (script 39)
bo_sym = pd.read_csv(os.path.join(ROOT, "data_raw", "elezioni",
                                  "bologna_sezioni_tmin_seggio.csv"))
bo2 = bo.merge(bo_sym[["sezione", "tmin_walk_seggio"]], on="sezione")
bo2["tmin_walk"] = bo2["tmin_walk_seggio"]

# symmetric-high: Modena upgraded to H3 address-weighted average (script 40)
# (modena_panel_tmin.csv already carries tmin_walk_h3 as of script 36; only
# merge it in if it isn't there, to avoid a _x/_y collision on rerun)
mo2 = mo.copy()
if "tmin_walk_h3" not in mo2.columns:
    mo_h3 = pd.read_csv(os.path.join(ROOT, "data_raw", "emilia", "modena",
                                     "modena_sezioni_tmin_h3.csv"))
    mo2 = mo2.merge(mo_h3[["sezione", "tmin_walk_h3"]], on="sezione")
mo2["tmin_walk"] = mo2["tmin_walk_h3"]

rows = []
for measure, bo_use, mo_use in [
        ("baseline (BO=H3, MO=seggio)", bo, mo),
        ("symmetric-low (both seggio)", bo2, mo),
        ("symmetric-high (both H3 avg)", bo, mo2)]:
    panel = pd.concat([bo_use[KEEP], mo_use[KEEP]], ignore_index=True)
    panel = panel.dropna(subset=["tmin_walk", "reddito_k", "dist"])
    panel["post"] = (panel["year"] >= 2021).astype(int)
    panel["BO"] = (panel["city"] == "BO").astype(int)
    panel["unit"] = panel["city"] + "_" + panel["sezione"].astype(str)
    panel["el_city"] = panel["election"] + "_" + panel["city"]
    panel["tmin_z"] = panel.groupby("city")["tmin_walk"].transform(
        lambda s: (s - s.mean()) / s.std())
    # percentile rank: robust to the fat tail of Modena's forese sections
    panel["tmin_r"] = panel.groupby("city")["tmin_walk"].transform(
        lambda s: s.rank(pct=True))
    print(f"[{measure}] N = {len(panel)}, units = {panel['unit'].nunique()}")

    for y in ["share_right_radical", "share_right_broad", "share_left_pd",
              "turnout"]:
        for tvar, label in [("tmin_z", "z (within-city sd)"),
                            ("tmin_r", "pct rank within city"),
                            ("tmin_walk", "raw minutes")]:
            d = panel.dropna(subset=[y])
            f = (f"{y} ~ C(el_city) + {tvar}*post*BO "
                 f"+ reddito_k*C(city)*post + dist*C(city)*post")
            r = smf.ols(f, data=d).fit(cov_type="cluster",
                                       cov_kwds={"groups": d["unit"]})
            b = {k: 100 * r.params[k] for k in
                 [tvar, f"{tvar}:post", f"{tvar}:BO", f"{tvar}:post:BO"]}
            rows.append(dict(
                measure=measure,
                outcome=y, tmin_scale=label, N=int(r.nobs),
                beta_tmin=b[tvar],
                delta_post_MO=b[f"{tvar}:post"],
                se_post_MO=100 * r.bse[f"{tvar}:post"],
                gap_BO_pre=b[f"{tvar}:BO"],
                tripleD_BO_post=b[f"{tvar}:post:BO"],
                se_tripleD=100 * r.bse[f"{tvar}:post:BO"],
                p_tripleD=r.pvalues[f"{tvar}:post:BO"]))
res = pd.DataFrame(rows)
res.to_csv(os.path.join(OUT, "step_TRIPLEDIFF.csv"), index=False)
print(res.to_string(index=False, float_format=lambda x: f"{x:.4f}"))
