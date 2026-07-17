"""
39_bologna_seggio_tmin.py
-------------------------
Bologna tmin recomputed at SEGGIO POINTS with exactly the Modena method
(script 35), so that the two cities' accessibility measures are symmetric
for the triple-diff: same origin type (polling-place point), same POI base
logic, same ORS routing, same aggregation (max over the 10 essential
categories of walking time to the nearest provider).

Origins: the 81 polling places (plessi) from the 2021 open-data seggi
dataset, each covering several sections -> one tmin per sezione.
Supply: the thesis POI layer bologna_res9_15min_v1_pois.gpkg (step 01).
Routing: ORS Bologna on localhost:8080.

Output: data_raw/elezioni/bologna_sezioni_tmin_seggio.csv
"""
import os
import time

import geopandas as gpd
import numpy as np
import pandas as pd
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data_raw", "elezioni")
ORS = "http://localhost:8080"
K_NEAREST = 10
TARGET = ["Groceries", "Healthcare", "Education", "Civic services",
          "Daily services", "Transport", "Parks & green", "Sport & fitness",
          "Dining", "Culture"]

assert requests.get(f"{ORS}/ors/v2/health", timeout=10).json()["status"] == \
    "ready", "ORS Bologna not ready on :8080"

# ── seggi (81 plessi -> sezioni) ────────────────────────────────────────────
url = ("https://opendata.comune.bologna.it/api/explore/v2.1/catalog/datasets/"
       "elezioni-amministrative-2021-seggi-elettorali/exports/json")
plessi = pd.DataFrame(requests.get(url, timeout=60).json())
rows = []
for _, r in plessi.iterrows():
    for tok in str(r["sezione"]).replace(",", "-").split("-"):
        tok = tok.strip()
        if tok.isdigit():
            rows.append(dict(sezione=int(tok),
                             lat=r["geo_point_2d"]["lat"],
                             lon=r["geo_point_2d"]["lon"]))
seggi = pd.DataFrame(rows).drop_duplicates("sezione").reset_index(drop=True)
print(f"{len(plessi)} plessi -> {len(seggi)} sezioni")

# ── POIs from the thesis layer ──────────────────────────────────────────────
pois = gpd.read_file(os.path.join(ROOT, "data_processed",
                                  "bologna_res9_15min_v1_pois.gpkg"))
pois = pois[pois["category"].isin(TARGET)].copy()
pois = pois.to_crs(32632)
pois["geometry"] = pois.geometry.centroid
pois = pois.to_crs(4326)
pois["lat"] = pois.geometry.y
pois["lon"] = pois.geometry.x
print(f"{len(pois)} POIs in the 10 essential categories")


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
    raise RuntimeError(f"matrix failed: {r.status_code} {r.text[:300]}")


src = list(zip(seggi["lat"], seggi["lon"]))
res = pd.DataFrame({"sezione": seggi["sezione"]})
for cat_name in TARGET:
    sub = pois[pois["category"] == cat_name]
    cand_idx = set()
    for la, lo in src:
        d = haversine_km(la, lo, sub["lat"].values, sub["lon"].values)
        cand_idx.update(sub.index[np.argsort(d)[:K_NEAREST]])
    cand = sub.loc[sorted(cand_idx)]
    dst = list(zip(cand["lat"], cand["lon"]))
    best = np.full(len(src), np.nan)
    for i in range(0, len(src), 20):
        chunk = src[i:i + 20]
        mins = np.full(len(chunk), np.inf)
        for j in range(0, len(dst), 400):
            dur = ors_matrix(chunk, dst[j:j + 400])
            mins = np.fmin(mins, np.nanmin(dur, axis=1))
        best[i:i + 20] = np.where(np.isfinite(mins), mins, np.nan)
    res[f"t_{cat_name}"] = best
    print(f"{cat_name:16s} candidates={len(cand):4d} "
          f"median={np.nanmedian(best):5.1f} min")

tcols = [f"t_{c}" for c in TARGET]
res["tmin_walk_seggio"] = res[tcols].max(axis=1)
res["c15"] = res["tmin_walk_seggio"] <= 15
res.to_csv(os.path.join(RAW, "bologna_sezioni_tmin_seggio.csv"), index=False)
print(res["tmin_walk_seggio"].describe().round(2).to_string())
print("share c15:", res["c15"].mean().round(3))

# sanity: correlation with the H3-based sezione tmin used so far
old = pd.read_csv(os.path.join(RAW, "sezioni_panel.csv"))
old = old[old["election"] == "EU2024"][["sezione", "tmin"]].drop_duplicates()
m = res.merge(old, on="sezione")
print(f"corr with H3-based tmin: {m['tmin_walk_seggio'].corr(m['tmin']):.3f} "
      f"(n={len(m)})")
print("saved bologna_sezioni_tmin_seggio.csv")
