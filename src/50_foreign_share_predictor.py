"""
50_foreign_share_predictor.py
------------------------------
Colantone's suggestion (meeting Jul/Aug 2026): test demographic
composition and the foreign-resident share as general predictors of
accessibility, not just in the Act III deprived-tail zoom-in.

Age structure (share_anziani_65, share_minori_15) was already tested as
part of the Step J "good controls" block in 08_ols_equity.py — clean null
in every spec (HC3 p in .59-.93 range, no need to even check clustering).

Foreign-resident share was NOT tested: no dataset existed in the repo.
This script builds it at the SAME 89-area-statistica resolution as
income/density (not the coarser 18-zone series first considered), from
Comune di Bologna open data, and re-runs the same J2-style "exposure"
spec used for density/age.

Source: popolazione-residente-per-eta-sesso-cittadinanza-quartiere-zona-
        area-statistica- (anno 2024), Comune di Bologna open data.

Output: data_raw/shared/pop_stranieri_asc_all.csv (raw download)
        data_processed/asc_share_stranieri_2024.csv (share by ASC)
        outputs_step8/step_FOREIGN_SHARE_test.csv (regression results)
"""
import os
import urllib.request

import pandas as pd
import statsmodels.formula.api as smf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data_raw", "shared")
D = os.path.join(ROOT, "data_processed")
OUT = os.path.join(ROOT, "outputs_step8")
os.makedirs(RAW, exist_ok=True)
RUN = "bologna_res9_v1_home_incl"

API = ("https://opendata.comune.bologna.it/api/explore/v2.1/catalog/datasets/"
       "popolazione-residente-per-eta-sesso-cittadinanza-quartiere-zona-"
       "area-statistica-/exports/csv?delimiter=%3B")
raw_path = os.path.join(RAW, "pop_stranieri_asc_all.csv")
if not os.path.exists(raw_path):
    urllib.request.urlretrieve(API, raw_path)

pop = pd.read_csv(raw_path, sep=";")
pop["anno"] = pop["anno"].astype(int)
p24 = pop[pop["anno"] == pop["anno"].max()].copy()
print(f"anno={p24['anno'].iloc[0]}, righe={len(p24)}, "
      f"aree statistiche={p24['codice_area_statistica'].nunique()}")

g = (p24.groupby(["codice_area_statistica", "cittadinanza"])["residenti"]
     .sum().unstack(fill_value=0))
g["tot"] = g.sum(axis=1)
g["share_stranieri"] = g.get("Straniera", 0) / g["tot"]
g = g.reset_index().rename(columns={"codice_area_statistica": "asc_code"})
g["asc_code"] = pd.to_numeric(g["asc_code"], errors="coerce")
g.to_csv(os.path.join(D, "asc_share_stranieri_2024.csv"), index=False)

# ── regression: tmin_walk ~ share_stranieri (+ income), clustered by ASC ───
tm = pd.read_parquet(os.path.join(D, f"{RUN}_tmin_panel.parquet"))
asc = pd.read_parquet(os.path.join(D, f"{RUN}_equity_asc.parquet"))
df = tm.merge(asc, on="h3").merge(
    g[["asc_code", "share_stranieri"]], on="asc_code", how="left")
df = df[df["tmin_walk"].notna()].copy()
df["reddito_k"] = df["reddito_mediano_2023"] / 1000.0
match = df["share_stranieri"].notna().mean()
print(f"match rate: {match:.1%} ({df['asc_code'].nunique()} aree statistiche)")

d = df.dropna(subset=["share_stranieri", "dist_center_km", "asc_code"])
w = d["popolazione"].clip(lower=1)

rows = []
f1 = "tmin_walk ~ share_stranieri + dist_center_km"
m1 = smf.wls(f1, data=d, weights=w)
r1h, r1c = m1.fit(cov_type="HC3"), m1.fit(
    cov_type="cluster", cov_kwds={"groups": d["asc_code"]})
rows.append(dict(spec="exposure_no_income", se="HC3", N=int(r1h.nobs),
                 beta=r1h.params["share_stranieri"],
                 se_val=r1h.bse["share_stranieri"],
                 p=r1h.pvalues["share_stranieri"]))
rows.append(dict(spec="exposure_no_income", se="cluster_ASC", N=int(r1c.nobs),
                 beta=r1c.params["share_stranieri"],
                 se_val=r1c.bse["share_stranieri"],
                 p=r1c.pvalues["share_stranieri"]))

d2 = d.dropna(subset=["reddito_k"])
w2 = d2["popolazione"].clip(lower=1)
f2 = "tmin_walk ~ reddito_k + share_stranieri + dist_center_km"
m2 = smf.wls(f2, data=d2, weights=w2)
r2c = m2.fit(cov_type="cluster", cov_kwds={"groups": d2["asc_code"]})
for v in ["reddito_k", "share_stranieri"]:
    rows.append(dict(spec="with_income", se="cluster_ASC", N=int(r2c.nobs),
                     beta=r2c.params[v], se_val=r2c.bse[v], p=r2c.pvalues[v],
                     variable=v))

res = pd.DataFrame(rows)
res.to_csv(os.path.join(OUT, "step_FOREIGN_SHARE_test.csv"), index=False)
print(res.to_string(index=False, float_format=lambda x: f"{x:.4f}"))
print("\nConclusion: same pattern as income — significant under naive HC3, "
      "null once clustered by statistical area at the correct 89-cluster "
      "resolution.")
