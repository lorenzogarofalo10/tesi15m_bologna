"""
48_deprived_zones_profile.py
-----------------------------
Multi-dimensional characterization of the six accessibility-deprived tail
areas (script 25) — requested by Colantone (meeting Jul/Aug 2026): don't
stop at income, profile these areas on IDISE (housing tenure, employment
stability, education, youth NEET, school dropout - ISTAT 2021 methodology)
and age structure, THEN connect the profile to how they vote.

Steps:
  1. Match the 6 asc_name areas to their IDISE_2021 ASC row(s) (exact-name
     join; some areas span >1 IDISE micro-ASC, aggregated pop-weighted).
  2. Pull age structure (share_anziani_65, share_minori_15) from the
     existing demografia parquet (script 14b), at h3 level, aggregated to
     the same 6 zones with the same population weights as script 25.
  3. Build the h3 -> electoral-section area-weighted crosswalk (same
     method as script 47) restricted to cells in the 6 zones' tail, and
     pull the radical/broad-right/PD vote share for the sections they
     mostly fall into (EU2024 + POL2022 + AMM2021, population-weighted).
  4. Compare every metric against the city-wide population-weighted mean.

Output: outputs_step8/step_DEPRIVED_ZONES_profile.csv
        outputs_step8/step_DEPRIVED_ZONES_profile.md (formatted table)
"""
import os

import geopandas as gpd
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "data_processed")
RAW = os.path.join(ROOT, "data_raw", "elezioni")
OUT = os.path.join(ROOT, "outputs_step8")
RUN = "bologna_res9_v1_home_incl"

ZONES = ["Villaggio della Barca", "Rigosa", "Ospedale Bellaria",
        "Mulino del Gomito", "Savena Abbandonato", "Roveri"]
IDISE_MATCH = {
    "Villaggio della Barca": ["Ducati-Villaggio Ina", "Villaggio Della Barca"],
    "Rigosa": ["Rigosa"],
    "Ospedale Bellaria": ["Ospedale Bellaria"],   # exact only, exclude the
                                                  # other two hospital ASCs
    "Mulino del Gomito": ["Mulino Del Gomito"],
    "Savena Abbandonato": ["Savena Abbandonato"],  # exact only
    "Roveri": ["Roveri"]}

# ── 1+2. accessibility, income, age structure by H3 cell ───────────────────
cells = gpd.read_file(os.path.join(D, f"{RUN}_results_h3_clean.gpkg"))[
    ["h3", "geometry"]]
tm = pd.read_parquet(os.path.join(D, f"{RUN}_tmin_panel.parquet"))[
    ["h3", "tmin_walk", "popolazione"]]
asc = pd.read_parquet(os.path.join(D, f"{RUN}_equity_asc.parquet"))[
    ["h3", "asc_name", "asc_code", "reddito_mediano_2023"]]
dem = pd.read_parquet(os.path.join(D, f"{RUN}_demografia.parquet"))[
    ["h3", "share_anziani_65", "share_minori_15"]]
df = cells.merge(tm, on="h3").merge(asc, on="h3", how="left").merge(
    dem, on="h3", how="left")
df = df[df["tmin_walk"].notna()].copy()
ok = df["reddito_mediano_2023"].notna()
df.loc[ok, "q"] = pd.qcut(df.loc[ok, "reddito_mediano_2023"].rank(method="first"),
                          5, labels=range(1, 6))
df["tail"] = (df["q"] == 1) & (df["tmin_walk"] > 15)
df["pop_w"] = df["popolazione"].fillna(0).clip(lower=0.01)

# ── IDISE by ASC name ────────────────────────────────────────────────────
idise = pd.read_excel(os.path.join(
    ROOT, "data_raw", "bologna", "Bologna_IDISE_2021-2",
    "Bologna_IDISE_2021_ASC.xlsx"))
idise = idise.dropna(subset=["ASC"])
DIS_LABELS = {
    "DIS1": "no casa proprietà", "DIS2": "fam. senza occupati/pensionati",
    "DIS3": "basso reddito equiv.", "DIS4": "tasso occupazione 25-64",
    "DIS5": "bassa intensità lavoro", "DIS6": "occupazione instabile",
    "DIS7": "basso titolo studio", "DIS8": "NEET 15-29",
    "DIS9": "abbandono scolastico"}
dis_cols = list(DIS_LABELS)

def wavg(vals, weights):
    """weighted average ignoring NaNs in vals (np.average does not)."""
    m = vals.notna()
    if m.sum() == 0:
        return np.nan
    return np.average(vals[m], weights=weights[m])


city_idise = {c: wavg(idise[c], idise["POP_TOT"]) for c in dis_cols}
city_idise["IDISE"] = wavg(idise["IDISE"], idise["POP_TOT"])

rows = []
for zone in ZONES:
    sub = df[(df["asc_name"] == zone)]
    tail_sub = sub[sub["tail"]]
    pop = sub["pop_w"].sum()
    m = idise[idise["ASC"].isin(IDISE_MATCH[zone])]
    idise_row = {c: wavg(m[c], m["POP_TOT"]) for c in dis_cols}
    idise_row["IDISE"] = wavg(m["IDISE"], m["POP_TOT"])
    rows.append(dict(
        zone=zone, pop_asc=int(pop),
        pop_tail=int(tail_sub["pop_w"].sum()),
        n_cells_tail=len(tail_sub),
        reddito_k=sub["reddito_mediano_2023"].mean() / 1000,
        tmin_walk=np.average(sub["tmin_walk"], weights=sub["pop_w"]),
        share_65=np.average(sub["share_anziani_65"].fillna(
            sub["share_anziani_65"].mean()), weights=sub["pop_w"]),
        share_15=np.average(sub["share_minori_15"].fillna(
            sub["share_minori_15"].mean()), weights=sub["pop_w"]),
        **idise_row))
rows.append(dict(
    zone="MEDIA CITTÀ (pesata pop.)", pop_asc=int(df["pop_w"].sum()),
    pop_tail=int(df.loc[df["tail"], "pop_w"].sum()),
    n_cells_tail=int(df["tail"].sum()),
    reddito_k=np.average(df["reddito_mediano_2023"].dropna(),
                         weights=df.loc[df["reddito_mediano_2023"].notna(),
                                       "pop_w"]) / 1000,
    tmin_walk=np.average(df["tmin_walk"], weights=df["pop_w"]),
    share_65=np.average(df["share_anziani_65"].dropna(),
                        weights=df.loc[df["share_anziani_65"].notna(), "pop_w"]),
    share_15=np.average(df["share_minori_15"].dropna(),
                        weights=df.loc[df["share_minori_15"].notna(), "pop_w"]),
    **{c: city_idise[c] for c in dis_cols}, IDISE=city_idise["IDISE"]))

prof = pd.DataFrame(rows)

# ── 3. vote share for the sections these zones fall into ───────────────────
sez = gpd.read_file(os.path.join(RAW, "sezioni_2021.geojson"))[
    ["sez_elet", "geometry"]].rename(columns={"sez_elet": "sezione"})
sez["sezione"] = sez["sezione"].astype(int)
c_m = df.set_geometry("geometry").to_crs(32632)
sez_m = sez.to_crs(32632)
c_m["hex_area"] = c_m.geometry.area
ov = gpd.overlay(c_m[["h3", "asc_name", "tail", "pop_w", "hex_area",
                     "geometry"]], sez_m, how="intersection")
ov["area_frac"] = ov.geometry.area / ov["hex_area"]
ov = ov[ov["area_frac"] > 0.01].copy()
ov["w"] = ov["pop_w"] * ov["area_frac"]

panel = pd.read_csv(os.path.join(RAW, "sezioni_panel_historical.csv"))
panel = panel[(panel["level"] == "sezione")
             & panel["election"].isin(["EU2024", "POL2022", "AMM2021"])]
panel["sezione"] = panel["sezione"].astype(int)
vote = panel.groupby("sezione")[
    ["share_right_radical", "share_right_broad", "share_left_pd"]].mean()

vote_rows = []
for zone in ZONES:
    zone_ov = ov[ov["asc_name"] == zone].merge(vote, on="sezione", how="left")
    zone_ov = zone_ov.dropna(subset=["share_right_radical"])
    if zone_ov["w"].sum() == 0:
        continue
    vote_rows.append(dict(
        zone=zone,
        share_right_radical=np.average(zone_ov["share_right_radical"],
                                       weights=zone_ov["w"]),
        share_right_broad=np.average(zone_ov["share_right_broad"],
                                     weights=zone_ov["w"]),
        share_left_pd=np.average(zone_ov["share_left_pd"], weights=zone_ov["w"])))
city_ov = ov.merge(vote, on="sezione", how="left").dropna(
    subset=["share_right_radical"])
vote_rows.append(dict(
    zone="MEDIA CITTÀ (pesata pop.)",
    share_right_radical=np.average(city_ov["share_right_radical"],
                                   weights=city_ov["w"]),
    share_right_broad=np.average(city_ov["share_right_broad"],
                                 weights=city_ov["w"]),
    share_left_pd=np.average(city_ov["share_left_pd"], weights=city_ov["w"])))
vote_df = pd.DataFrame(vote_rows)

full = prof.merge(vote_df, on="zone", how="left")
full.to_csv(os.path.join(OUT, "step_DEPRIVED_ZONES_profile.csv"), index=False)

# ── formatted markdown table ────────────────────────────────────────────────
md = ["# Profilo multidimensionale delle 6 zone della coda deprivata",
     "", "Fonte: IDISE 2021 (ISTAT/Censimento permanente, 9 componenti "
     "elementari), demografia per area statistica (script 14b), voto "
     "sezione-elettorale pesato per popolazione (EU2024+POL2022+AMM2021, "
     "overlay area-weighted script 47).", "",
     "| Zona | Pop. tot | Pop. oltre 15' | Reddito k€ | tmin | 65+ | <15 | "
     "IDISE | destra rad. | destra larga | PD |",
     "|---|---|---|---|---|---|---|---|---|---|---|"]
for _, r in full.iterrows():
    idise_s = f"{r['IDISE']:.0f}" if pd.notna(r["IDISE"]) else "n.d.⚠"
    md.append(
        f"| {r['zone']} | {r['pop_asc']:,} | {r['pop_tail']:,} | "
        f"{r['reddito_k']:.1f} | {r['tmin_walk']:.1f} | "
        f"{100*r['share_65']:.1f}% | {100*r['share_15']:.1f}% | "
        f"{idise_s} | {100*r['share_right_radical']:.1f}% | "
        f"{100*r['share_right_broad']:.1f}% | {100*r['share_left_pd']:.1f}% |")
md += ["", "IDISE: indice medio comunale = 100; valori >100 = disagio "
      "sopra la media comunale. Componenti (DIS1-9): " +
      ", ".join(f"{k}={v}" for k, v in DIS_LABELS.items()) + ".",
      "", "⚠ n.d. = IDISE non pubblicato dall'ISTAT per soglia minima di "
      "popolazione censita (Ospedale Bellaria: 123 residenti censiti, "
      "Roveri: 862, Savena Abbandonato: 1.003 - molto sotto le stime "
      "WorldPop usate nel resto della tesi). Dato di per sé informativo: "
      "sono aree talmente marginali da restare fuori dalle statistiche "
      "ufficiali di disagio."]
with open(os.path.join(OUT, "step_DEPRIVED_ZONES_profile.md"), "w") as f:
    f.write("\n".join(md))

print(full.to_string(index=False, float_format=lambda x: f"{x:.2f}"))
print("\nsaved step_DEPRIVED_ZONES_profile.csv/.md")
