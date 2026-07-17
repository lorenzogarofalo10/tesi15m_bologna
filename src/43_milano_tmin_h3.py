"""
43_milano_tmin_h3.py
--------------------
Milan accessibility at the H3 address-weighted standard (as Bologna/Modena
scripts 40): tmin per section = civic-number-weighted mean over H3 res9
cells of the walking time to cover the 10 essential categories.

Milan is the best-instrumented city: official geocoded civic numbers
(ds634, WGS84) join EXACTLY on CODICE_VIA + number with the official
civici->sezione crosswalk (ds2741, europee 2024) - no OSM name matching.

Also attaches: distance from the Duomo, CAP (majority addr:postcode vote
from the pbf among the 25 nearest addressed objects to the section
centroid) and MEF-IRPEF income by CAP (script 07a, F205).

Requires: ORS Milano on :8082 (docker-compose-ors-milano.yml),
          docker/ors-docker/files/milano.osm.pbf.
Output:   data_raw/milano/milano_sezioni_access.csv
"""
import os
import sys
import time
from collections import Counter

import numpy as np
import pandas as pd
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
from taxonomy_bologna import CATEGORIES, TARGET_ESSENTIAL_10  # noqa: E402

RAW = os.path.join(ROOT, "data_raw", "milano")
PBF = os.path.join(ROOT, "docker", "ors-docker", "files", "milano.osm.pbf")
ORS = "http://localhost:8082"
K_NEAREST = 10
DUOMO = (45.4642, 9.1900)

assert requests.get(f"{ORS}/ors/v2/health", timeout=10).json()["status"] == \
    "ready", "ORS Milano not ready on :8082"

# ── civici: coordinates x sezione ───────────────────────────────────────────
cc = pd.read_csv(os.path.join(RAW, "civici_coordinate.csv"), sep=";",
                 decimal=",", low_memory=False)
cc = cc[(cc["STATOCIVICO"] == "Applicato") & (cc["DATA_SOPPRESSIONE"] == 0)]
cc = (cc.groupby(["CODICE_VIA", "NUMERO"])
      .agg(lat=("ETRF2000_Y", "mean"), lon=("ETRF2000_X", "mean"))
      .reset_index())
xw = pd.read_csv(os.path.join(RAW, "elezioni",
                              "milano_civici_sezioni_2024.csv"))
civ = xw.merge(cc, left_on=["CODICE_VIA", "CIVICO"],
               right_on=["CODICE_VIA", "NUMERO"], how="inner")
civ = civ.dropna(subset=["lat", "lon"])
print(f"{len(xw)} crosswalk civici -> {len(civ)} matched with coordinates "
      f"({len(civ)/len(xw):.1%}), {civ['SEZIONE'].nunique()} sezioni")

# ── H3 cells ────────────────────────────────────────────────────────────────
import h3  # noqa: E402

to_h3 = (lambda la, lo: h3.geo_to_h3(la, lo, 9)) if hasattr(h3, "geo_to_h3") \
    else (lambda la, lo: h3.latlng_to_cell(la, lo, 9))
cell_center = (lambda c: h3.h3_to_geo(c)) if hasattr(h3, "h3_to_geo") \
    else (lambda c: h3.cell_to_latlng(c))

civ["h3"] = [to_h3(la, lo) for la, lo in zip(civ["lat"], civ["lon"])]
cells = sorted(civ["h3"].unique())
centers = [cell_center(c) for c in cells]
print(f"{len(cells)} H3 res9 cells with civici")

# ── POIs from pbf (Bologna taxonomy) ────────────────────────────────────────
from pyrosm import OSM  # noqa: E402

osm = OSM(PBF)
pois = osm.get_pois(custom_filter={
    k: sorted({v for cat in CATEGORIES.values() for v in cat.get(k, ())})
    for k in sorted({k for cat in CATEGORIES.values() for k in cat})})
pois = pois.to_crs(4326)


def classify(row):
    for cat_name in CATEGORIES:
        for key, vals in CATEGORIES[cat_name].items():
            v = row.get(key)
            if isinstance(v, str) and v in vals:
                return cat_name
    return None


tagcols = [c for c in pois.columns
           if c in {k for cat in CATEGORIES.values() for k in cat}]
pois["category"] = pois[tagcols].apply(classify, axis=1)
pois = pois[pois["category"].notna()].to_crs(32632)
pois["geometry"] = pois.geometry.centroid
pois = pois.to_crs(4326)
pois["lat"], pois["lon"] = pois.geometry.y, pois.geometry.x
print(f"{len(pois)} classified POIs")


def haversine_km(lat1, lon1, lat2, lon2):
    lat1, lon1 = np.radians(lat1), np.radians(lon1)
    lat2, lon2 = np.radians(lat2), np.radians(lon2)
    a = (np.sin((lat2 - lat1) / 2) ** 2
         + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2)
    return 6371.0 * 2 * np.arcsin(np.sqrt(a))


def ors_matrix(src_latlon, dst_latlon):
    locations = ([[lo, la] for la, lo in src_latlon]
                 + [[lo, la] for la, lo in dst_latlon])
    ns = len(src_latlon)
    body = {"locations": locations, "sources": list(range(ns)),
            "destinations": list(range(ns, len(locations))),
            "metrics": ["duration"]}
    for _ in range(3):
        r = requests.post(f"{ORS}/ors/v2/matrix/foot-walking", json=body,
                          timeout=300)
        if r.ok:
            return np.array(r.json()["durations"], dtype=float) / 60.0
        time.sleep(5)
    raise RuntimeError(f"matrix failed: {r.status_code} {r.text[:200]}")


res = pd.DataFrame({"h3": cells})
for cat_name in TARGET_ESSENTIAL_10:
    sub = pois[pois["category"] == cat_name].reset_index(drop=True)
    slat, slon = sub["lat"].values, sub["lon"].values
    best = np.full(len(centers), np.nan)
    n_cand = 0
    # destinations selected PER CHUNK (nearest only): keeps the ORS graph
    # search local, otherwise dense Milan exceeds maximum_visited_nodes
    for i in range(0, len(centers), 20):
        chunk = centers[i:i + 20]
        cand_idx = set()
        for la, lo in chunk:
            d = haversine_km(la, lo, slat, slon)
            cand_idx.update(np.argsort(d)[:K_NEAREST])
        cand = sub.iloc[sorted(cand_idx)]
        n_cand = max(n_cand, len(cand))
        dst = list(zip(cand["lat"], cand["lon"]))
        dur = ors_matrix(chunk, dst)
        mins = np.nanmin(dur, axis=1)
        best[i:i + 20] = mins
    res[f"t_{cat_name}"] = best
    print(f"{cat_name:16s} max_cand/chunk={n_cand:4d} "
          f"median={np.nanmedian(best):5.1f} min", flush=True)

tcols = [f"t_{c}" for c in TARGET_ESSENTIAL_10]
res["tmin_cell"] = res[tcols].max(axis=1)

# ── sezione aggregation + covariates ────────────────────────────────────────
w = civ.groupby(["SEZIONE", "h3"]).size().rename("n_civ").reset_index()
w = w.merge(res[["h3", "tmin_cell"]], on="h3").dropna(subset=["tmin_cell"])
agg = (w.groupby("SEZIONE")
       .apply(lambda g: np.average(g["tmin_cell"], weights=g["n_civ"]),
              include_groups=False)
       .rename("tmin_walk_h3").reset_index()
       .rename(columns={"SEZIONE": "sezione"}))
cent = (civ.groupby("SEZIONE")[["lat", "lon"]].mean().reset_index()
        .rename(columns={"SEZIONE": "sezione"}))
agg = agg.merge(cent, on="sezione")
agg["dist"] = haversine_km(agg["lat"], agg["lon"], DUOMO[0], DUOMO[1])

# CAP by majority addr:postcode vote near the section centroid
post = osm.get_data_by_custom_criteria(
    custom_filter={"addr:postcode": True}, filter_type="keep",
    keep_nodes=True, keep_ways=True, keep_relations=False,
    tags_as_columns=["addr:postcode"])
post = post.set_geometry(post.geometry.centroid).to_crs(4326)
post["pc"] = post["addr:postcode"].astype(str).str.extract(r"^(20\d{3})")[0]
post = post.dropna(subset=["pc"])
plat, plon, pcap = (post.geometry.y.values, post.geometry.x.values,
                    post["pc"].values)
caps = []
for la, lo in zip(agg["lat"], agg["lon"]):
    nn = np.argsort(haversine_km(la, lo, plat, plon))[:25]
    caps.append(Counter(pcap[nn]).most_common(1)[0][0])
agg["cap"] = caps

irpef = pd.read_csv(os.path.join(ROOT, "data_processed", "milano",
                                 "irpef_milano_clean.csv"))
irpef["cap"] = irpef["cap"].astype(str).str.zfill(5)
agg = agg.merge(irpef[["cap", "avg_reddito_compl"]], on="cap", how="left")
agg["reddito_k"] = agg["avg_reddito_compl"] / 1000.0
print(f"income matched: {agg['reddito_k'].notna().mean():.1%}")

agg.to_csv(os.path.join(RAW, "milano_sezioni_access.csv"), index=False)
print(agg["tmin_walk_h3"].describe().round(2).to_string())
print("share <=15 min:", (agg["tmin_walk_h3"] <= 15).mean().round(3))
print("saved milano_sezioni_access.csv")
