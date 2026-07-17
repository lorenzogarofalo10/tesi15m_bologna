"""
35_modena_tmin.py
-----------------
Walking tmin for Modena's ~190 electoral sections (seggio points), using
the same taxonomy and ORS routing as the Bologna pipeline.

MVP differences vs Bologna (flagged, acceptable at section level):
  - origins are seggio POINTS, not H3 residential cells;
  - Parks & green enters as POI/polygon centroids, not as area per cell.

tmin = minutes to cover all 10 essential categories from the seggio
     = max over categories of the walking time to the nearest provider
       (equivalent to the greedy cover from a single origin).

Requires: ORS Modena on localhost:8081 (docker-compose-ors-modena.yml),
          docker/ors-docker/files/modena.osm.pbf (pyrosm POI source).

Output: data_raw/emilia/modena/modena_sezioni_tmin.csv
        (sezione, tmin_walk, score15, c15, bottleneck_cat, t_<categoria>)
"""
import os
import sys
import time

import numpy as np
import pandas as pd
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
from taxonomy_bologna import CATEGORIES, TARGET_ESSENTIAL_10  # noqa: E402

RAW = os.path.join(ROOT, "data_raw", "emilia", "modena")
PBF = os.path.join(ROOT, "docker", "ors-docker", "files", "modena.osm.pbf")
ORS = "http://localhost:8081"
K_NEAREST = 10          # haversine pre-filter: candidates per seggio/category
MAX_DEST = 900          # cap destinations per matrix call

assert requests.get(f"{ORS}/ors/v2/health", timeout=10).json()["status"] == \
    "ready", "ORS Modena not ready on :8081"

# ── seggi ───────────────────────────────────────────────────────────────────
seggi = pd.read_csv(os.path.join(RAW, "modena_sezioni_geo.csv"))
seggi = seggi.dropna(subset=["lat", "lon"]).reset_index(drop=True)
print(f"{len(seggi)} seggi")

# ── POIs from pbf, classified with the Bologna taxonomy ─────────────────────
from pyrosm import OSM  # noqa: E402

TAG_KEYS = sorted({k for cat in CATEGORIES.values() for k in cat})
custom = {k: sorted({v for cat in CATEGORIES.values() for v in cat.get(k, ())})
          for k in TAG_KEYS}
custom = {k: v for k, v in custom.items() if v}

osm = OSM(PBF)
pois = osm.get_pois(custom_filter=custom)
print(f"{len(pois)} raw POIs from pbf")


def classify(row):
    for cat_name in CATEGORIES:               # dict order = priority
        cat = CATEGORIES[cat_name]
        for key, vals in cat.items():
            v = row.get(key)
            if isinstance(v, str) and v in vals:
                return cat_name
    return None


pois = pois.to_crs(4326)
cols = [c for c in TAG_KEYS if c in pois.columns]
pois["category"] = pois[cols].apply(classify, axis=1)
pois = pois[pois["category"].notna()].copy()
pois = pois.to_crs(32632)
pois["geometry"] = pois.geometry.centroid
pois = pois.to_crs(4326)
pois["lat"] = pois.geometry.y
pois["lon"] = pois.geometry.x
print(pois["category"].value_counts().to_string())
missing = [c for c in TARGET_ESSENTIAL_10
           if c not in set(pois["category"])]
assert not missing, f"no POIs for {missing}"


def haversine_km(lat1, lon1, lat2, lon2):
    lat1, lon1 = np.radians(lat1), np.radians(lon1)
    lat2, lon2 = np.radians(lat2), np.radians(lon2)
    a = (np.sin((lat2 - lat1) / 2) ** 2
         + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2)
    return 6371.0 * 2 * np.arcsin(np.sqrt(a))


def ors_matrix(src_latlon, dst_latlon):
    """duration matrix (minutes), sources x destinations."""
    locations = ([[lo, la] for la, lo in src_latlon]
                 + [[lo, la] for la, lo in dst_latlon])
    ns = len(src_latlon)
    body = {"locations": locations,
            "sources": list(range(ns)),
            "destinations": list(range(ns, len(locations))),
            "metrics": ["duration"]}
    for attempt in range(3):
        r = requests.post(f"{ORS}/ors/v2/matrix/foot-walking", json=body,
                          timeout=300)
        if r.ok:
            dur = np.array(r.json()["durations"], dtype=float)
            return dur / 60.0
        time.sleep(5)
    raise RuntimeError(f"matrix failed: {r.status_code} {r.text[:300]}")


src = list(zip(seggi["lat"], seggi["lon"]))
res = pd.DataFrame({"sezione": seggi["sezione"]})
for cat_name in TARGET_ESSENTIAL_10:
    sub = pois[pois["category"] == cat_name]
    # union of K nearest candidates per seggio (keeps matrices small)
    cand_idx = set()
    for la, lo in src:
        d = haversine_km(la, lo, sub["lat"].values, sub["lon"].values)
        cand_idx.update(sub.index[np.argsort(d)[:K_NEAREST]])
    cand = sub.loc[sorted(cand_idx)]
    if len(cand) > MAX_DEST:            # extremely dense category: thin it
        cand = cand.sample(MAX_DEST, random_state=0)
    dst = list(zip(cand["lat"], cand["lon"]))
    best = np.full(len(src), np.nan)
    for i in range(0, len(src), 20):            # ORS-friendly batches
        chunk = src[i:i + 20]
        mins = np.full(len(chunk), np.inf)
        for j in range(0, len(dst), 400):
            dur = ors_matrix(chunk, dst[j:j + 400])
            mins = np.fmin(mins, np.nanmin(dur, axis=1))
        best[i:i + 20] = np.where(np.isfinite(mins), mins, np.nan)
    res[f"t_{cat_name}"] = best
    print(f"{cat_name:16s} candidates={len(cand):4d} "
          f"median={np.nanmedian(res[f't_{cat_name}']):5.1f} min")

tcols = [f"t_{c}" for c in TARGET_ESSENTIAL_10]
res["tmin_walk"] = res[tcols].max(axis=1)
res["score15"] = (res[tcols] <= 15).sum(axis=1)
res["c15"] = res["tmin_walk"] <= 15
res["bottleneck_cat"] = res[tcols].idxmax(axis=1).str[2:]
res.to_csv(os.path.join(RAW, "modena_sezioni_tmin.csv"), index=False)
print(res[["tmin_walk", "score15"]].describe().to_string())
print("share c15:", res["c15"].mean().round(3))
print("saved modena_sezioni_tmin.csv")
