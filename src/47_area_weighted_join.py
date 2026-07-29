"""
47_area_weighted_join.py
-------------------------
Fixes the cell-to-section join used throughout the electoral extension.

PROBLEM (found while prepping the Colantone meeting): script 26 assigns
each H3 cell to a section via CENTROID-IN-POLYGON (gpd.sjoin `within` on
cell centroids). With ~150m hexagons and section polygons of very unequal
size, small central sections can contain zero cell centroids even though
the hex grid physically covers them — the assignment is binary and
grid-alignment-dependent, not an error in the accessibility data itself.
Verified effect: only 302/437 Bologna sections (69%) entered the analysis
panel, with coverage ranging from 56% (Porto-Saragozza, small dense
sections) to 87% (Borgo Panigale-Reno, large peripheral sections) -
mechanical, not selective on the vote (checked: outcome means for
matched vs unmatched sections are statistically indistinguishable), but
still a real source of noise and an avoidable one.

FIX: proper areal-weighted (dasymetric) interpolation.
  1. Overlay the FULL hexagon polygons (not centroids) against the section
     polygons (gpd.overlay "intersection") - a hex straddling two sections
     contributes a fragment to each.
  2. Weight each fragment's contribution to a section by
     (fragment_area / total_hex_area) x (cell population), i.e. the
     population is assumed uniform within the hex and prorated by the
     area share that falls in each section.
  3. Aggregate to section exactly as before (population-weighted mean of
     tmin_walk, tail15, income, distance, slope, density, elderly share).

This regenerates data_raw/elezioni/sezioni_panel.csv (EU2024/POL2022/AMM2021
rows) which downstream scripts (30, 32, 38, 39, 45, 46) read for Bologna's
per-section accessibility. The old centroid-based file is preserved as
sezioni_panel_v1_centroid.csv for comparison.

Output: data_raw/elezioni/sezioni_panel.csv (overwritten, area-weighted)
        data_raw/elezioni/sezioni_panel_v1_centroid.csv (backup of the old one)
        outputs_step8/step_JOIN_comparison.csv (coverage + estimate comparison)
"""
import os
import shutil
import urllib.request

import geopandas as gpd
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "data_processed")
RAW = os.path.join(ROOT, "data_raw", "elezioni")
OUT = os.path.join(ROOT, "outputs_step8")
RUN = "bologna_res9_v1_home_incl"
API = ("https://opendata.comune.bologna.it/api/explore/v2.1/catalog/datasets/"
       "{}/exports/{}")


def fetch(dsid, name, fmt="csv"):
    path = os.path.join(RAW, name)
    if not os.path.exists(path):
        url = API.format(dsid, fmt) + ("?delimiter=%3B" if fmt == "csv" else "")
        urllib.request.urlretrieve(url, path)
    return path


# ── backup the old centroid-based panel ─────────────────────────────────────
old = os.path.join(RAW, "sezioni_panel.csv")
backup = os.path.join(RAW, "sezioni_panel_v1_centroid.csv")
if os.path.exists(old) and not os.path.exists(backup):
    shutil.copy(old, backup)
    print(f"backed up old panel -> {backup}")

# ── section polygons ─────────────────────────────────────────────────────────
sez = gpd.read_file(fetch("elezioni-amministrative-2021-sezioni-elettorali",
                          "sezioni_2021.geojson", "geojson"))
sez = sez[["sez_elet", "geometry"]].rename(columns={"sez_elet": "sezione"})
sez["sezione"] = sez["sezione"].astype(int)
print(f"{len(sez)} section polygons (universe)")

# ── accessibility grid (full hex polygons, not centroids) ──────────────────
cells = gpd.read_file(os.path.join(D, f"{RUN}_results_h3_clean.gpkg"))[
    ["h3", "geometry"]]
tm = pd.read_parquet(os.path.join(D, f"{RUN}_tmin_panel.parquet"))[
    ["h3", "tmin_walk", "popolazione",
     "slope_pct", "densita_ab_km2", "share_anziani_65"]]
asc = pd.read_parquet(os.path.join(D, f"{RUN}_equity_asc.parquet"))[
    ["h3", "reddito_mediano_2023", "dist_center_km", "asc_code"]]
c = cells.merge(tm, on="h3").merge(asc, on="h3")
c = c[c["tmin_walk"].notna()].copy()
print(f"{len(c)} hexagons with valid tmin_walk")

# ── areal overlay (projected CRS for correct area computation) ─────────────
c_m = c.to_crs(32632)
sez_m = sez.to_crs(32632)
c_m["hex_area"] = c_m.geometry.area

ov = gpd.overlay(c_m, sez_m, how="intersection", keep_geom_type=False)
ov["frag_area"] = ov.geometry.area
ov["area_frac"] = ov["frag_area"] / ov["hex_area"]
# drop slivers from overlay numerical noise
ov = ov[ov["area_frac"] > 0.01].copy()

covered = ov.groupby("h3")["area_frac"].sum()
print(f"hex coverage by sections: median {covered.median():.3f}, "
      f"{(covered < 0.95).sum()} hexes <95% covered (likely municipal edge)")

ov["pop_w"] = (ov["popolazione"] * ov["area_frac"]).clip(lower=0.01)


def agg(g):
    w = g["pop_w"]
    inc = g["reddito_mediano_2023"]
    return pd.Series({
        "tmin": np.average(g["tmin_walk"], weights=w),
        "tail15": np.average(g["tmin_walk"] > 15, weights=w),
        "reddito_k": np.average(inc.fillna(inc.median()), weights=w) / 1000,
        "dist": np.average(g["dist_center_km"], weights=w),
        "asc_mode": (g.groupby("asc_code")["pop_w"].sum().idxmax()
                    if g["asc_code"].notna().any() else np.nan),
        "slope": np.average(g["slope_pct"], weights=w),
        "density_k": np.average(g["densita_ab_km2"], weights=w) / 1000,
        "share_65": np.average(g["share_anziani_65"], weights=w),
        "n_cells": g["h3"].nunique(),
        "n_frags": len(g)})


acc = ov.groupby("sezione").apply(agg, include_groups=False).reset_index()
print(f"sections with accessibility: {len(acc)} / {len(sez)} "
      f"(was 302/437 with centroid join)")

# ── election outcomes (identical to script 26) ──────────────────────────────
def eu2024():
    li = pd.read_csv(fetch("elezioni-europee-2024-preferenze-alle-liste",
                           "europee2024_liste.csv"), sep=";")
    af = pd.read_csv(fetch("elezioni-europee-2024-dati-affluenza",
                           "europee2024_affluenza.csv"), sep=";")
    li = li.merge(af[["sezione", "elettori", "votanti"]], on="sezione")
    v = li["totale_voti_validi"]
    return pd.DataFrame({
        "sezione": li["sezione"],
        "turnout": li["votanti"] / li["elettori"],
        "share_right": (li["fratelli_d_italia"] + li["lega_salvini_premier"]) / v,
        "share_left": li["partito_democratico"] / v})


def pol2022():
    lo = pd.read_csv(fetch("elezioni-politiche-2022-camera-dei-deputati-plurinominale",
                           "politiche2022_camera_pluri.csv"), sep=";")
    af = pd.read_csv(fetch("elezioni-politiche-2022-affluenza-votanti-camera-dei-deputati",
                           "politiche2022_affluenza.csv"), sep=";")
    w = lo.pivot_table(index="sezione", columns="nome_lista",
                       values="voti_validi", aggfunc="sum").fillna(0)
    tot = w.sum(axis=1)
    right_cols = [c for c in w.columns
                  if "FRATELLI" in c.upper() or "LEGA" in c.upper()]
    left_cols = [c for c in w.columns if "PARTITO DEMOCRATICO" in c.upper()]
    out = pd.DataFrame({
        "sezione": w.index,
        "share_right": w[right_cols].sum(axis=1) / tot,
        "share_left": w[left_cols].sum(axis=1) / tot}).reset_index(drop=True)
    ac = [c for c in af.columns if "elettori" in c.lower()][0]
    vc = [c for c in af.columns if "votanti" in c.lower()][0]
    af2 = af.groupby("sezione").agg(el=(ac, "sum"), vo=(vc, "sum")).reset_index()
    out = out.merge(af2, on="sezione")
    out["turnout"] = out["vo"] / out["el"]
    return out[["sezione", "turnout", "share_right", "share_left"]]


def amm2021():
    si = pd.read_csv(fetch("elezioni-amministrative-2021-risultati-votazioni-candidati-sindaci",
                           "amministrative2021_sindaci.csv"), sep=";")
    af = pd.read_csv(fetch("elezioni-amministrative-2021-affluenza",
                           "amministrative2021_affluenza.csv"), sep=";")
    v = si["totale_voti_validi"]
    out = pd.DataFrame({
        "sezione": si["sezione"],
        "share_right": si["fabio_battistini"] / v,
        "share_left": si["matteo_lepore"] / v})
    ac = [c for c in af.columns if "elettori" in c.lower()][0]
    vc = [c for c in af.columns if "votanti" in c.lower()][0]
    af2 = af.groupby("sezione").agg(el=(ac, "sum"), vo=(vc, "sum")).reset_index()
    out = out.merge(af2, on="sezione")
    out["turnout"] = out["vo"] / out["el"]
    return out[["sezione", "turnout", "share_right", "share_left"]]


ELECTIONS = {"EU2024": eu2024, "POL2022_Camera": pol2022, "AMM2021_sindaco": amm2021}

panel_rows = []
for name, fn in ELECTIONS.items():
    e = fn()
    dd = e.merge(acc, on="sezione")
    dd["election"] = name
    panel_rows.append(dd)
    print(f"[{name}] sezioni matchate: {len(dd)}")

panel = pd.concat(panel_rows, ignore_index=True)
panel.to_csv(old, index=False)
print(f"saved {old} (area-weighted, overwritten)")

# ── comparison: does the headline estimate move? ────────────────────────────
def quick_ols(df, y="share_right", x="tmin"):
    dd = df.dropna(subset=[y, x, "asc_mode", "reddito_k", "dist"])
    m = smf.ols(f"{y} ~ {x} + reddito_k + dist", data=dd)
    r = m.fit(cov_type="cluster", cov_kwds={"groups": dd["asc_mode"]})
    return dict(N=int(r.nobs), beta=r.params[x], se=r.bse[x], p=r.pvalues[x])


rows = []
old_panel = pd.read_csv(backup)
for name in ELECTIONS:
    new_e = panel[panel["election"] == name]
    old_e = old_panel[old_panel["election"] == name]
    r_new = quick_ols(new_e)
    r_old = quick_ols(old_e)
    rows.append(dict(election=name, join="v2_area_weighted", **r_new))
    rows.append(dict(election=name, join="v1_centroid", **r_old))
comp = pd.DataFrame(rows)
comp.to_csv(os.path.join(OUT, "step_JOIN_comparison.csv"), index=False)
print()
print(comp.to_string(index=False, float_format=lambda x: f"{x:.4f}"))
