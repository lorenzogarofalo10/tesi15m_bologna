"""
40_modena_tmin_h3.py
--------------------
Upgrade Modena's accessibility measure to the Bologna standard: tmin
averaged over the RESIDENTIAL geography of each section, instead of the
seggio point (script 35).

Steps
  1. OSM address points (addr:street + addr:housenumber) from modena.osm.pbf.
  2. Address -> sezione via the official indirizzario (street name match,
     parity + civic-range check; ties broken by nearest seggio among the
     candidate sections; unmatched streets dropped and reported).
  3. Addresses snapped to H3 res 9 cells; tmin per cell computed exactly as
     in script 35 (max over the 10 essential categories of ORS walking time
     to the nearest provider, ORS Modena on :8081).
  4. tmin_h3 per sezione = address-weighted mean of its cells' tmin.

Output: data_raw/emilia/modena/modena_sezioni_tmin_h3.csv
"""
import os
import re
import time
import unicodedata
from collections import Counter

import numpy as np
import pandas as pd
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import sys
sys.path.insert(0, os.path.join(ROOT, "src"))
from taxonomy_bologna import CATEGORIES, TARGET_ESSENTIAL_10  # noqa: E402

RAW = os.path.join(ROOT, "data_raw", "emilia", "modena")
PBF = os.path.join(ROOT, "docker", "ors-docker", "files", "modena.osm.pbf")
ORS = "http://localhost:8081"
K_NEAREST = 10

assert requests.get(f"{ORS}/ors/v2/health", timeout=10).json()["status"] == \
    "ready", "ORS Modena not ready on :8081"


def norm_via(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore")
    s = s.decode().upper()
    s = re.sub(r"[^A-Z0-9 ]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    # common toponym abbreviations / variants
    s = re.sub(r"^V LE\b|^VIALE\b", "VIALE", s)
    return s


# ── 1. OSM addresses ────────────────────────────────────────────────────────
from pyrosm import OSM  # noqa: E402

osm = OSM(PBF)
addr = osm.get_data_by_custom_criteria(
    custom_filter={"addr:housenumber": True}, filter_type="keep",
    keep_nodes=True, keep_ways=True, keep_relations=False,
    tags_as_columns=["addr:street", "addr:housenumber"])
addr = addr.dropna(subset=["addr:street"]).copy()
addr = addr.set_geometry(addr.geometry.centroid).to_crs(4326)
addr["lat"], addr["lon"] = addr.geometry.y, addr.geometry.x
addr["via"] = addr["addr:street"].map(norm_via)
addr["civico"] = (addr["addr:housenumber"].astype(str)
                  .str.extract(r"^(\d+)")[0].astype(float))
addr = addr.dropna(subset=["civico"])
addr["civico"] = addr["civico"].astype(int)
print(f"{len(addr)} OSM address points with street+number")

# ── 2. indirizzario -> assignment ───────────────────────────────────────────
ind = pd.read_csv(os.path.join(RAW, "modena_indirizzario_sezioni.csv"))
ind["via"] = ind["DESCRIZIONE_VIA"].map(norm_via)


def parse_bound(x, default):
    x = str(x).strip()
    return int(x) if x.isdigit() and int(x) > 0 else default


rows = []
for _, r in ind.iterrows():
    rows.append(dict(
        sezione=int(r["SEZIONE_ELETTORALE"]), via=r["via"],
        pi=parse_bound(r["CIVICO_PARI_INIZIALE"], 0),
        pf=parse_bound(r["CIVICO_PARI_FINALE"], 10 ** 6),
        di=parse_bound(r["CIVICO_DISPARI_INIZIALE"], 0),
        df=parse_bound(r["CIVICO_DISPARI_FINALE"], 10 ** 6)))
ind = pd.DataFrame(rows)
by_via = {v: g for v, g in ind.groupby("via")}

seggi = pd.read_csv(os.path.join(RAW, "modena_sezioni_geo.csv"))
seg_lat = seggi.set_index("sezione")["lat"]
seg_lon = seggi.set_index("sezione")["lon"]


def haversine_km(lat1, lon1, lat2, lon2):
    lat1, lon1 = np.radians(lat1), np.radians(lon1)
    lat2, lon2 = np.radians(lat2), np.radians(lon2)
    a = (np.sin((lat2 - lat1) / 2) ** 2
         + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2)
    return 6371.0 * 2 * np.arcsin(np.sqrt(a))


def assign(via, n, lat, lon):
    g = by_via.get(via)
    if g is None:
        return None
    if n % 2 == 0:
        hit = g[(g["pi"] <= n) & (n <= g["pf"])]
    else:
        hit = g[(g["di"] <= n) & (n <= g["df"])]
    cand = hit["sezione"].unique() if len(hit) else g["sezione"].unique()
    if len(cand) == 1:
        return int(cand[0])
    cand = [c for c in cand if c in seg_lat.index]
    if not cand:
        return None
    d = [haversine_km(lat, lon, seg_lat[c], seg_lon[c]) for c in cand]
    return int(cand[int(np.argmin(d))])


addr["sezione"] = [assign(v, n, la, lo) for v, n, la, lo in
                   zip(addr["via"], addr["civico"], addr["lat"], addr["lon"])]
matched = addr["sezione"].notna().mean()
addr = addr.dropna(subset=["sezione"]).copy()
addr["sezione"] = addr["sezione"].astype(int)
print(f"street-matched: {matched:.1%}  -> {len(addr)} addresses, "
      f"{addr['sezione'].nunique()} sezioni")

# ── 3. H3 cells + tmin per cell (same as script 35) ────────────────────────
import h3  # noqa: E402

to_h3 = (lambda la, lo: h3.geo_to_h3(la, lo, 9)) if hasattr(h3, "geo_to_h3") \
    else (lambda la, lo: h3.latlng_to_cell(la, lo, 9))
cell_center = (lambda c: h3.h3_to_geo(c)) if hasattr(h3, "h3_to_geo") \
    else (lambda c: h3.cell_to_latlng(c))

addr["h3"] = [to_h3(la, lo) for la, lo in zip(addr["lat"], addr["lon"])]
cells = sorted(addr["h3"].unique())
centers = [cell_center(c) for c in cells]
print(f"{len(cells)} H3 res9 cells with addresses")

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


src = centers
res = pd.DataFrame({"h3": cells})
for cat_name in TARGET_ESSENTIAL_10:
    sub = pois[pois["category"] == cat_name]
    slat, slon = sub["lat"].values, sub["lon"].values
    cand_idx = set()
    for la, lo in src:
        d = haversine_km(la, lo, slat, slon)
        cand_idx.update(sub.index[np.argsort(d)[:K_NEAREST]])
    cand = sub.loc[sorted(cand_idx)]
    dst = list(zip(cand["lat"], cand["lon"]))
    best = np.full(len(src), np.nan)
    for i in range(0, len(src), 40):
        chunk = src[i:i + 40]
        mins = np.full(len(chunk), np.inf)
        for j in range(0, len(dst), 400):
            dur = ors_matrix(chunk, dst[j:j + 400])
            mins = np.fmin(mins, np.nanmin(dur, axis=1))
        best[i:i + 40] = np.where(np.isfinite(mins), mins, np.nan)
    res[f"t_{cat_name}"] = best
    print(f"{cat_name:16s} candidates={len(cand):4d} "
          f"median={np.nanmedian(best):5.1f} min", flush=True)

tcols = [f"t_{c}" for c in TARGET_ESSENTIAL_10]
res["tmin_cell"] = res[tcols].max(axis=1)

# ── 4. sezione = address-weighted mean ─────────────────────────────────────
w = addr.groupby(["sezione", "h3"]).size().rename("n_addr").reset_index()
w = w.merge(res[["h3", "tmin_cell"]], on="h3")
sez = (w.assign(wt=lambda d: d["n_addr"] * d["tmin_cell"])
       .groupby("sezione")
       .apply(lambda g: np.average(g["tmin_cell"], weights=g["n_addr"]))
       .rename("tmin_walk_h3").reset_index())
sez["n_addr"] = w.groupby("sezione")["n_addr"].sum().values
sez.to_csv(os.path.join(RAW, "modena_sezioni_tmin_h3.csv"), index=False)
print(sez["tmin_walk_h3"].describe().round(2).to_string())

old = pd.read_csv(os.path.join(RAW, "modena_sezioni_tmin.csv"))
m = sez.merge(old[["sezione", "tmin_walk"]], on="sezione")
print(f"corr with seggio-point tmin: "
      f"{m['tmin_walk_h3'].corr(m['tmin_walk']):.3f} (n={len(m)})")
print("saved modena_sezioni_tmin_h3.csv")
