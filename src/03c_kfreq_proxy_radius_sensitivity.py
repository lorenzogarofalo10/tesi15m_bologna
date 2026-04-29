import os
import math
import numpy as np
import pandas as pd
import geopandas as gpd
import h3

from config_bologna import H3_RES, RUN_TAG, out
from taxonomy_bologna import TARGET_ESSENTIAL_10  # single source of truth

from config_bologna import OUT_DIR  # <--- serve per costruire path con tag diverso

SUPPLY_RUN_TAG = os.environ.get("SUPPLY_RUN_TAG", RUN_TAG)

def out_for(tag: str, fname: str) -> str:
    return os.path.join(OUT_DIR, f"{tag}_{fname}")

# ----------------
# IO / Params
# ----------------
HOME_PATH   = out_for(RUN_TAG, "home_cells.parquet")
IN_CELL_CAT = out_for(SUPPLY_RUN_TAG, "cell_categories.parquet")
IN_POIS     = out_for(SUPPLY_RUN_TAG, "pois.gpkg")
OUT_PATH    = out("kfreqproxy_radius_sensitivity.parquet")

RADII_KM = [1, 3, 5]
TARGET_CATEGORIES = TARGET_ESSENTIAL_10

# step 1.3: soglia minima "residenzialità"
HOME_MIN_BUILDINGS = int(os.environ.get("HOME_MIN_BUILDINGS", "0"))

# freq proxy behavior
EXCLUDE_GREEN_AREA_CELL_FROM_FREQ = True  # esclude source=green_area_cell
EXCLUDE_GREEN_CATEGORY_FROM_FREQ  = True  # esclude anche category="Parks & green" dai POI puntuali (extra-safe)
GREEN_CATEGORY_NAME = "Parks & green"

# ----------------
# H3 helpers (compat)
# ----------------
def h3_to_latlon(cell):
    if hasattr(h3, "h3_to_geo"):
        lat, lon = h3.h3_to_geo(cell)
        return float(lat), float(lon)
    else:
        lat, lon = h3.cell_to_latlng(cell)
        return float(lat), float(lon)

# ----------------
# Fast haversine (vectorized)
# ----------------
R_EARTH = 6371.0088

def haversine_vec_km(home_lat, home_lon, sup_lat_rad, sup_lon_rad):
    lat1 = math.radians(home_lat)
    lon1 = math.radians(home_lon)
    dlat = sup_lat_rad - lat1
    dlon = sup_lon_rad - lon1
    a = np.sin(dlat / 2.0) ** 2 + np.cos(lat1) * np.cos(sup_lat_rad) * np.sin(dlon / 2.0) ** 2
    return 2.0 * R_EARTH * np.arcsin(np.sqrt(a))

def greedy_cover(order_idx, supply_cats, target_set):
    covered = set()
    selected = []
    for j in order_idx:
        selected.append(j)
        covered.update(supply_cats[j])
        if target_set.issubset(covered):
            break
    if not target_set.issubset(covered):
        return None
    return set(selected)

def _require_file(path):
    if not os.path.exists(path):
        raise FileNotFoundError(f"Missing required file: {path}")

print(f"RUN_TAG: {RUN_TAG} | H3_RES: {H3_RES} | HOME_MIN_BUILDINGS={HOME_MIN_BUILDINGS}")

_require_file(HOME_PATH)
_require_file(IN_CELL_CAT)
_require_file(IN_POIS)

# ----------------
# 0) Homes
# ----------------
home = pd.read_parquet(HOME_PATH).copy()
home["h3"] = home["h3"].astype(str)
home = home.drop_duplicates(subset=["h3"]).reset_index(drop=True)

if HOME_MIN_BUILDINGS > 0:
    if "n_res_buildings" not in home.columns:
        print("WARNING: HOME_MIN_BUILDINGS set but 'n_res_buildings' missing -> ignoring filter.")
    else:
        before = len(home)
        home = home[home["n_res_buildings"].fillna(0).astype(int) >= HOME_MIN_BUILDINGS].copy()
        home = home.reset_index(drop=True)
        print(f"Home cells after HOME_MIN_BUILDINGS filter: {before} -> {len(home)}")

home_cells = home["h3"].to_numpy(dtype=object)
home_lat = np.array([h3_to_latlon(c)[0] for c in home_cells], dtype=float)
home_lon = np.array([h3_to_latlon(c)[1] for c in home_cells], dtype=float)

print(f"Home cells (used): {len(home_cells)}")

# ----------------
# 1) Supply
# ----------------
cell_cat = pd.read_parquet(IN_CELL_CAT)
cell_cat = cell_cat[cell_cat["n_categories"] > 0].copy()

supply_cells = cell_cat["h3"].astype(str).to_numpy()
supply_cats  = cell_cat["category"].to_list()

available = set()
for lst in supply_cats:
    available.update(lst)
target = [c for c in TARGET_CATEGORIES if c in available]
target_set = set(target)

if len(target_set) == 0:
    raise RuntimeError("No target categories found. Check input categories / taxonomy.")

print(f"Supply cells (>=1 category): {len(supply_cells)}")
print(f"Target categories used ({len(target)}): {target}")

# supply lat/lon
sup_lat = np.array([h3_to_latlon(c)[0] for c in supply_cells], dtype=float)
sup_lon = np.array([h3_to_latlon(c)[1] for c in supply_cells], dtype=float)
sup_lat_rad = np.radians(sup_lat)
sup_lon_rad = np.radians(sup_lon)

# ----------------
# 1b) Freq proxy (log1p n_pois per supply cell)
# ----------------
pois = gpd.read_file(IN_POIS)

pois_freq = pois.copy()
if EXCLUDE_GREEN_AREA_CELL_FROM_FREQ and "source" in pois_freq.columns:
    pois_freq = pois_freq[pois_freq["source"] != "green_area_cell"].copy()

if EXCLUDE_GREEN_CATEGORY_FROM_FREQ and "category" in pois_freq.columns:
    pois_freq = pois_freq[pois_freq["category"] != GREEN_CATEGORY_NAME].copy()

n_pois = pois_freq.groupby("h3").size()
freq_proxy = np.log1p(np.array([float(n_pois.get(c, 0)) for c in supply_cells], dtype=float))

# ----------------
# 2) Baseline kdist-set (distance-based) + cache distances
# ----------------
results = {"h3": home_cells}

kdist_sizes = np.full(len(home_cells), np.nan, dtype=float)
kdist_sets  = [None] * len(home_cells)

# cache distances per home to avoid recompute across radii
dist_cache = [None] * len(home_cells)

for i in range(len(home_cells)):
    dists = haversine_vec_km(home_lat[i], home_lon[i], sup_lat_rad, sup_lon_rad)
    dist_cache[i] = dists
    order = np.argsort(dists)
    s = greedy_cover(order, supply_cats, target_set)
    kdist_sets[i] = s
    kdist_sizes[i] = (len(s) if s is not None else np.nan)

    if (i + 1) % 200 == 0:
        print(f"Cached distances + baseline kdist-set for {i+1}/{len(home_cells)} homes")

results["kdist_cells"] = kdist_sizes

# ----------------
# 3) For each radius: kfreq + qK
# ----------------
for R in RADII_KM:
    kfreq_sizes = np.full(len(home_cells), np.nan, dtype=float)
    qks = np.full(len(home_cells), np.nan, dtype=float)
    kfreq_maxdist = np.full(len(home_cells), np.nan, dtype=float)

    for i in range(len(home_cells)):
        dists = dist_cache[i]
        if dists is None or kdist_sets[i] is None:
            continue

        cand = np.where(dists <= R)[0]
        if cand.size == 0:
            continue

        # order by freq desc, tie-break dist asc
        cand = sorted(cand.tolist(), key=lambda j: (-freq_proxy[j], float(dists[j])))

        kfreq_set = greedy_cover(cand, supply_cats, target_set)
        if kfreq_set is None:
            continue

        inter = len(kfreq_set & kdist_sets[i])
        union = len(kfreq_set | kdist_sets[i])
        qk = inter / union if union else np.nan

        kfreq_sizes[i] = len(kfreq_set)
        qks[i] = qk
        kfreq_maxdist[i] = float(max(dists[j] for j in kfreq_set)) if len(kfreq_set) else 0.0

    results[f"kfreq_cells_r{R}km"] = kfreq_sizes
    results[f"qk_r{R}km"] = qks
    results[f"kfreq_maxdist_r{R}km"] = kfreq_maxdist

out_df = pd.DataFrame(results)

# attach home metadata
meta_cols = [c for c in ["home_mode", "has_res_building", "has_res_landuse", "n_res_buildings"] if c in home.columns]
if meta_cols:
    out_df = out_df.merge(home[["h3"] + meta_cols], on="h3", how="left")

out_df.to_parquet(OUT_PATH, index=False)
print(f"Saved -> {OUT_PATH}")

cols = ["kdist_cells"] + [f"kfreq_cells_r{R}km" for R in RADII_KM] + [f"qk_r{R}km" for R in RADII_KM]
print(out_df[cols].describe())