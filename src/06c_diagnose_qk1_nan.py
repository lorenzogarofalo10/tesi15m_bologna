import os
import numpy as np
import pandas as pd
import geopandas as gpd

from config_bologna import out
from taxonomy_bologna import TARGET_ESSENTIAL_10

QK_COL = os.environ.get("QK_COL", "qk_r1km")

# -----------------------------
# ENV
# -----------------------------
RUN_TAG = os.environ.get("RUN_TAG", "bologna_res9_v1_home_incl")
SUPPLY_RUN_TAG = os.environ.get("SUPPLY_RUN_TAG", None)
RADIUS_KM = float(os.environ.get("RADIUS_KM", "1.0"))  # default 1km
OUT_DIR = "outputs_step6"
os.makedirs(OUT_DIR, exist_ok=True)

if SUPPLY_RUN_TAG is None:
    raise ValueError("Set SUPPLY_RUN_TAG (e.g. SUPPLY_RUN_TAG=bologna_res9_15min_v1)")

RES_GPKG = out("results_h3_clean.gpkg")               # uses RUN_TAG
SUPPLY_CELL_CAT = f"data_processed/{SUPPLY_RUN_TAG}_cell_categories.parquet"

def require(p):
    if not os.path.exists(p):
        raise FileNotFoundError(p)

require(RES_GPKG)
require(SUPPLY_CELL_CAT)

print("RUN_TAG:", RUN_TAG)
print("SUPPLY_RUN_TAG:", SUPPLY_RUN_TAG)
print("RES_GPKG:", RES_GPKG)
print("SUPPLY_CELL_CAT:", SUPPLY_CELL_CAT)
print("RADIUS_KM:", RADIUS_KM)

# -----------------------------
# Load home results
# -----------------------------
gdf = gpd.read_file(RES_GPKG, layer="results")

need_cols = ["h3", QK_COL, "kdist_maxdist_km", "geometry"]
for c in need_cols:
    if c not in gdf.columns:
        gdf[c] = np.nan
gdf["h3"] = gdf["h3"].astype(str)

home = gdf[gdf["kdist_maxdist_km"].notna()].copy()
home_nan = home[home[QK_COL].isna()].copy()
print(f"{QK_COL} NaN rows:", len(home_nan))

if len(home_nan) == 0:
    out_path = os.path.join(OUT_DIR, f"{RUN_TAG}__qk1_nan_diagnosis.csv")
    pd.DataFrame(columns=["h3","reason","n_supply_within_radius","missing_targets_within_radius"]).to_csv(out_path, index=False)
    print("No NaNs. Saved empty:", out_path)
    raise SystemExit(0)

# -----------------------------
# Load supply (cell categories)
# -----------------------------
cell_cat = pd.read_parquet(SUPPLY_CELL_CAT)
cell_cat["h3"] = cell_cat["h3"].astype(str)
cell_cat = cell_cat[cell_cat["n_categories"] > 0].copy()

supply_cells = cell_cat["h3"].to_numpy()
supply_cats = cell_cat["category"].to_list()

# actual target = intersection with available categories (same logic as your 02/03)
available = set()
for lst in supply_cats:
    available.update(lst)
target = [c for c in TARGET_ESSENTIAL_10 if c in available]
target_set = set(target)

print("Supply cells:", len(supply_cells))
print("Target used:", target)

if len(target_set) == 0:
    raise RuntimeError("Target set empty after intersecting with supply categories.")

# -----------------------------
# Make supply points in meters (UTM 32N)
# We use cell polygons centroids from results grid if available.
# Instead: create points as centroids of H3 cells from results grid geometries is tricky.
# Easiest: take centroids of supply cells by reconstructing their polygons is expensive.
# We'll approximate using supply cells' presence in results grid: merge their geometries.
# -----------------------------
# We can take geometry from full grid gdf (it has all cells in boundary).
# Create a lookup from h3->geometry using gdf itself (it includes full grid).
geom_map = gdf.set_index("h3")["geometry"]

# supply geometries (subset of grid)
supply_geom = geom_map.reindex(supply_cells)
ok = supply_geom.notna()
supply_cells_ok = supply_cells[ok.to_numpy()]
supply_geom_ok = gpd.GeoSeries(supply_geom[ok], crs=gdf.crs)

# align cats to filtered supply
supply_cats_ok = [supply_cats[i] for i, v in enumerate(ok.to_numpy()) if v]

if len(supply_cells_ok) == 0:
    raise RuntimeError("Could not find geometries for supply cells inside results grid.")

# centroids in meters
supply_m = supply_geom_ok.to_crs(32632).centroid
sup_xy = np.vstack([supply_m.x.to_numpy(), supply_m.y.to_numpy()]).T  # (n_supply, 2)

# home_nan points in meters
home_nan_geom = gpd.GeoSeries(home_nan["geometry"], crs=gdf.crs)
home_nan_m = home_nan_geom.to_crs(32632).centroid
home_xy = np.vstack([home_nan_m.x.to_numpy(), home_nan_m.y.to_numpy()]).T

R = RADIUS_KM * 1000.0

# -----------------------------
# Diagnose each NaN home cell
# -----------------------------
rows = []
for idx in range(len(home_nan)):
    h3_id = home_nan.iloc[idx]["h3"]
    hx, hy = home_xy[idx]

    # distances to all supply points
    dx = sup_xy[:, 0] - hx
    dy = sup_xy[:, 1] - hy
    d = np.sqrt(dx*dx + dy*dy)

    cand = np.where(d <= R)[0]
    n_cand = int(cand.size)

    if n_cand == 0:
        rows.append({
            "h3": h3_id,
            "reason": "no_supply_within_radius",
            "n_supply_within_radius": 0,
            "missing_targets_within_radius": ",".join(sorted(target_set)),
        })
        continue

    # can we cover all targets using ONLY candidates?
    covered = set()
    for j in cand:
        covered.update(supply_cats_ok[j])

    missing = sorted(list(target_set - covered))
    if len(missing) > 0:
        rows.append({
            "h3": h3_id,
            "reason": "supply_within_radius_but_cannot_cover_targets",
            "n_supply_within_radius": n_cand,
            "missing_targets_within_radius": ",".join(missing),
        })
        continue

    # If we get here, target is coverable within radius -> NaN is suspicious
    rows.append({
        "h3": h3_id,
        "reason": "unexpected_nan_target_coverable_within_radius",
        "n_supply_within_radius": n_cand,
        "missing_targets_within_radius": "",
    })

out_df = pd.DataFrame(rows)

out_path = os.path.join(OUT_DIR, f"{RUN_TAG}__{QK_COL}_nan_diagnosis_r{int(RADIUS_KM)}km.csv")
out_df.to_csv(out_path, index=False)

# summary
summary = out_df.groupby("reason").size().rename("n").reset_index()
sum_path = os.path.join(OUT_DIR, f"{RUN_TAG}__{QK_COL}_nan_diagnosis_r{int(RADIUS_KM)}km_summary.csv")
summary.to_csv(sum_path, index=False)

print("\nSaved:")
print(" -", out_path)
print(" -", sum_path)
print("\nSummary:")
print(summary.to_string(index=False))