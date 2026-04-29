import os
import math
import numpy as np
import pandas as pd
import h3

from config_bologna import H3_RES, RUN_TAG, out
from taxonomy_bologna import TARGET_ESSENTIAL_10  # single source of truth

from config_bologna import OUT_DIR  # <--- aggiungi anche questo import

SUPPLY_RUN_TAG = os.environ.get("SUPPLY_RUN_TAG", RUN_TAG)

def out_for(tag: str, fname: str) -> str:
    return os.path.join(OUT_DIR, f"{tag}_{fname}")

# ----------------
# Config / IO
# ----------------
HOME_PATH   = out_for(RUN_TAG, "home_cells.parquet")            # home scenario (01b)
IN_CELL_CAT = out_for(SUPPLY_RUN_TAG, "cell_categories.parquet")# supply stabile (01)
OUT_TABLE   = out("kdist.parquet")                              # output scenario

TARGET_CATEGORIES = TARGET_ESSENTIAL_10

# step 1.3: soglia minima "residenzialità" (usa solo se 01b ha n_res_buildings)
HOME_MIN_BUILDINGS = int(os.environ.get("HOME_MIN_BUILDINGS", "0"))

# ----------------
# H3 helpers (compat h3 v3/v4)
# ----------------
def h3_to_latlon(cell):
    if hasattr(h3, "h3_to_geo"):
        lat, lon = h3.h3_to_geo(cell)
        return float(lat), float(lon)
    else:
        lat, lon = h3.cell_to_latlng(cell)
        return float(lat), float(lon)

# ----------------
# Fast haversine (vectorized: home -> all supply)
# ----------------
R_EARTH = 6371.0088

def haversine_vec_km(home_lat, home_lon, sup_lat_rad, sup_lon_rad):
    lat1 = math.radians(home_lat)
    lon1 = math.radians(home_lon)
    dlat = sup_lat_rad - lat1
    dlon = sup_lon_rad - lon1
    a = np.sin(dlat / 2.0) ** 2 + np.cos(lat1) * np.cos(sup_lat_rad) * np.sin(dlon / 2.0) ** 2
    return 2.0 * R_EARTH * np.arcsin(np.sqrt(a))

def _require_file(path):
    if not os.path.exists(path):
        raise FileNotFoundError(f"Missing required file: {path}")

print(f"RUN_TAG: {RUN_TAG} | H3_RES: {H3_RES} | HOME_MIN_BUILDINGS={HOME_MIN_BUILDINGS}")

_require_file(HOME_PATH)
_require_file(IN_CELL_CAT)

# ----------------
# 0) Homes (from 01b)
# ----------------
home = pd.read_parquet(HOME_PATH).copy()
if "h3" not in home.columns:
    raise RuntimeError("home_cells.parquet must contain column 'h3'.")

home["h3"] = home["h3"].astype(str)
home = home.drop_duplicates(subset=["h3"]).reset_index(drop=True)

home_mode_vals = sorted(set(home["home_mode"].astype(str))) if "home_mode" in home.columns else ["(missing)"]
print(f"Home cells (raw): {len(home)} | home_mode: {home_mode_vals}")

# optional filter by min buildings
if HOME_MIN_BUILDINGS > 0:
    if "n_res_buildings" not in home.columns:
        print("WARNING: HOME_MIN_BUILDINGS set but 'n_res_buildings' missing in home_cells.parquet -> ignoring filter.")
    else:
        before = len(home)
        home = home[home["n_res_buildings"].fillna(0).astype(int) >= HOME_MIN_BUILDINGS].copy()
        home = home.reset_index(drop=True)
        print(f"Home cells after HOME_MIN_BUILDINGS filter: {before} -> {len(home)}")

home_cells = home["h3"].to_numpy(dtype=object)

# ----------------
# 1) Supply: celle con categorie (da 01)
# ----------------
cell_cat = pd.read_parquet(IN_CELL_CAT)

# supply = solo celle con almeno 1 categoria
cell_cat = cell_cat[cell_cat["n_categories"] > 0].copy()

supply_cells = cell_cat["h3"].astype(str).to_numpy()
supply_cats  = cell_cat["category"].to_list()

# target effettivo = intersezione tra TARGET e categorie disponibili
available = set()
for lst in supply_cats:
    available.update(lst)

target = [c for c in TARGET_CATEGORIES if c in available]
target_set = set(target)

if len(target_set) == 0:
    raise RuntimeError("No target categories found in supply. Check taxonomy / mapping / input categories.")

print(f"Supply cells (>=1 category): {len(supply_cells)}")
print(f"Target categories used ({len(target)}): {target}")

# supply lat/lon + rad
sup_lat = np.array([h3_to_latlon(c)[0] for c in supply_cells], dtype=float)
sup_lon = np.array([h3_to_latlon(c)[1] for c in supply_cells], dtype=float)
sup_lat_rad = np.radians(sup_lat)
sup_lon_rad = np.radians(sup_lon)

# home lat/lon
home_lat = np.array([h3_to_latlon(c)[0] for c in home_cells], dtype=float)
home_lon = np.array([h3_to_latlon(c)[1] for c in home_cells], dtype=float)

print(f"Home cells (used): {len(home_cells)}")

# ----------------
# 2) Compute Kdist for each HOME over SUPPLY
# ----------------
results = []
for i in range(len(home_cells)):
    dists = haversine_vec_km(home_lat[i], home_lon[i], sup_lat_rad, sup_lon_rad)  # (n_supply,)
    order = np.argsort(dists)

    covered = set()
    k = 0
    max_dist = np.nan
    bottleneck_cat = None

    for j in order:
        prev = covered.copy()
        covered.update(supply_cats[j])
        k += 1
        max_dist = float(dists[j])

        if target_set.issubset(covered):
            newly = list(target_set - prev)
            hit = [c for c in newly if c in supply_cats[j]]
            bottleneck_cat = hit[0] if len(hit) else None
            break

    if not target_set.issubset(covered):
        k = np.nan
        max_dist = np.nan
        bottleneck_cat = None

    results.append((home_cells[i], k, max_dist, bottleneck_cat))

    if (i + 1) % 200 == 0:
        print(f"Processed {i+1}/{len(home_cells)}")

out_df = pd.DataFrame(results, columns=["h3", "kdist_cells", "kdist_maxdist_km", "kdist_bottleneck_cat"])

# attach home metadata (useful downstream)
meta_cols = [c for c in ["home_mode", "has_res_building", "has_res_landuse", "n_res_buildings"] if c in home.columns]
if meta_cols:
    out_df = out_df.merge(home[["h3"] + meta_cols], on="h3", how="left")

out_df.to_parquet(OUT_TABLE, index=False)
print(f"Saved -> {OUT_TABLE}")
print(out_df.describe(include="all"))