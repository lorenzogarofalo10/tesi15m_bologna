import math
import pandas as pd
import numpy as np
import geopandas as gpd
import h3

IN_CELL_CAT = "data_processed/bologna_cell_categories.parquet"
IN_POIS_GPKG = "data_processed/bologna_pois.gpkg"
OUT = "data_processed/bologna_kfreqproxyNPOIS_qk.parquet"

TARGET_CATEGORIES = [
    "Civic & religion","Culture","Dining","Education","Fitness",
    "Groceries","Healthcare","Services","Transport"
]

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

# --- load cell categories
cell_cat = pd.read_parquet(IN_CELL_CAT)
cell_cat = cell_cat[cell_cat["n_categories"] > 0].copy()

# --- compute n_pois per h3 from gpkg
pois = gpd.read_file(IN_POIS_GPKG)
if "h3" not in pois.columns:
    raise RuntimeError("bologna_pois.gpkg must contain an 'h3' column")

n_pois = pois.groupby("h3").size().rename("n_pois").reset_index()

cell_cat = cell_cat.merge(n_pois, on="h3", how="left")
cell_cat["n_pois"] = cell_cat["n_pois"].fillna(0).astype(int)

# lat/lon
cell_cat["lat"] = cell_cat["h3"].apply(lambda c: h3_to_latlon(c)[0])
cell_cat["lon"] = cell_cat["h3"].apply(lambda c: h3_to_latlon(c)[1])

# freq proxy (più stabile di usare il conteggio nudo: log)
cell_cat["freq_proxy"] = np.log1p(cell_cat["n_pois"].astype(float))

# target set effettivo
available = set()
for lst in cell_cat["category"].tolist():
    available.update(lst)
target = [c for c in TARGET_CATEGORIES if c in available]
target_set = set(target)

cells = cell_cat["h3"].to_numpy()
lats  = cell_cat["lat"].to_numpy()
lons  = cell_cat["lon"].to_numpy()
cats  = cell_cat["category"].to_list()
freq  = cell_cat["freq_proxy"].to_numpy()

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

results = []

for i, home in enumerate(cells):
    home_lat, home_lon = lats[i], lons[i]
    dists = np.array([haversine_km(home_lat, home_lon, lats[j], lons[j]) for j in range(len(cells))])

    # Kdist: distanza asc, escludi self
    order_dist = np.argsort(dists)
    order_dist = [j for j in order_dist if j != i]
    kdist_set = greedy_cover(order_dist)

    # Kfreq proxy: freq desc, tie-break distanza asc, escludi self
    order_freq = np.lexsort((dists, -freq))
    order_freq = [j for j in order_freq if j != i]
    kfreq_set = greedy_cover(order_freq)

    if (kdist_set is None) or (kfreq_set is None):
        qk = np.nan
        kdist_n = np.nan
        kfreq_n = np.nan
        kfreq_maxdist = np.nan
    else:
        inter = len(kdist_set & kfreq_set)
        union = len(kdist_set | kfreq_set)
        qk = inter / union if union > 0 else np.nan
        kdist_n = len(kdist_set)
        kfreq_n = len(kfreq_set)
        # distanza massima tra i selezionati da Kfreq
        kfreq_maxdist = float(np.max([dists[j] for j in kfreq_set])) if len(kfreq_set) else 0.0

    results.append((home, kdist_n, kfreq_n, qk, kfreq_maxdist, int(cell_cat.loc[cell_cat["h3"]==home, "n_pois"].iloc[0])))

    if (i+1) % 200 == 0:
        print(f"Processed {i+1}/{len(cells)}")

out = pd.DataFrame(results, columns=[
    "h3","kdist_cells","kfreq_proxy_cells","qk_jaccard","kfreq_maxdist_km","n_pois_homecell"
])
out.to_parquet(OUT, index=False)
print(f"Saved -> {OUT}")
print(out[["kdist_cells","kfreq_proxy_cells","qk_jaccard","kfreq_maxdist_km"]].describe())
