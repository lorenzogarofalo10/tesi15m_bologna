import os, math
import pandas as pd
import numpy as np

IN_CELL_CAT = "data_processed/bologna_cell_categories.parquet"
IN_KDIST = "data_processed/bologna_kdist.parquet"
OUT = "data_processed/bologna_kfreqproxy_qk.parquet"

TARGET_CATEGORIES = [
    "Civic & religion","Culture","Dining","Education","Fitness",
    "Groceries","Healthcare","Services","Transport"
]

import h3

def h3_to_latlon(cell):
    if hasattr(h3, "h3_to_geo"):
        lat, lon = h3.h3_to_geo(cell)
        return float(lat), float(lon)
    else:
        lat, lon = h3.cell_to_latlng(cell)
        return float(lat), float(lon)

def haversine_km(lat1, lon1, lat2, lon2):
    R = 6371.0088
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlmb/2)**2
    return 2*R*math.asin(math.sqrt(a))

# --- Load
cell_cat = pd.read_parquet(IN_CELL_CAT)
kdist = pd.read_parquet(IN_KDIST)

# add lat/lon
cell_cat = cell_cat[cell_cat["n_categories"] > 0].copy()
cell_cat["lat"] = cell_cat["h3"].apply(lambda c: h3_to_latlon(c)[0])
cell_cat["lon"] = cell_cat["h3"].apply(lambda c: h3_to_latlon(c)[1])

# Build a simple "footfall proxy" = number of categories present + 0.1 * n_categories
# (puoi sostituirlo poi con dati reali)
# Nota: qui non abbiamo conteggi POI per cella. Usiamo n_categories come proxy minimo.
# Se vuoi, possiamo creare n_pois per cella dal gpkg dei POI.
cell_cat["freq_proxy"] = cell_cat["n_categories"].astype(float)

# effective target set
available = set()
for lst in cell_cat["category"].tolist():
    available.update(lst)
target = [c for c in TARGET_CATEGORIES if c in available]
target_set = set(target)

cells = cell_cat["h3"].to_numpy()
lats = cell_cat["lat"].to_numpy()
lons = cell_cat["lon"].to_numpy()
cats = cell_cat["category"].to_list()
freq = cell_cat["freq_proxy"].to_numpy()

# --- Helper: greedy selection given an ordering
def greedy_cover(order_idx):
    covered = set()
    selected = []
    for j in order_idx:
        selected.append(j)
        covered.update(cats[j])
        if target_set.issubset(covered):
            break
    if not target_set.issubset(covered):
        return None
    return set(selected)

# --- For each home: build Kdist set + Kfreq proxy set and compute qK
# We'll reconstruct Kdist set the same way as in 02, but keeping the selected indices.
results = []

for i, home in enumerate(cells):
    home_lat, home_lon = lats[i], lons[i]
    dists = np.array([haversine_km(home_lat, home_lon, lats[j], lons[j]) for j in range(len(cells))])

    # Kdist order: distance asc, exclude self
    order_dist = np.argsort(dists)
    order_dist = [j for j in order_dist if j != i]
    kdist_set = greedy_cover(order_dist)

    # Kfreq-proxy order: freq desc, tie-break by distance asc, exclude self
    order_freq = np.lexsort((dists, -freq))  # primary: -freq, secondary: dist
    order_freq = [j for j in order_freq if j != i]
    kfreq_set = greedy_cover(order_freq)

    if (kdist_set is None) or (kfreq_set is None):
        qk = np.nan
        kfreq_n = np.nan
        kdist_n = np.nan
    else:
        inter = len(kdist_set & kfreq_set)
        union = len(kdist_set | kfreq_set)
        qk = inter / union if union > 0 else np.nan
        kfreq_n = len(kfreq_set)
        kdist_n = len(kdist_set)

    results.append((home, kdist_n, kfreq_n, qk))

    if (i+1) % 200 == 0:
        print(f"Processed {i+1}/{len(cells)}")

out = pd.DataFrame(results, columns=["h3","kdist_cells","kfreq_proxy_cells","qk_jaccard"])
out = out.merge(kdist[["h3","kdist_maxdist_km"]], on="h3", how="left")
out.to_parquet(OUT, index=False)

print(f"Saved -> {OUT}")
print(out[["kdist_cells","kfreq_proxy_cells","qk_jaccard","kdist_maxdist_km"]].describe())
