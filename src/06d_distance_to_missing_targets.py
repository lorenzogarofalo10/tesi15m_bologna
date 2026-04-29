import os
import numpy as np
import pandas as pd
import geopandas as gpd

from config_bologna import out
from taxonomy_bologna import TARGET_ESSENTIAL_10

# -----------------------
# ENV / Params
# -----------------------
RUN_TAG = os.environ.get("RUN_TAG", "bologna_res9_v1_home_incl")
SUPPLY_RUN_TAG = os.environ.get("SUPPLY_RUN_TAG", None)

OUT_DIR = os.environ.get("OUT_DIR", "outputs_step6")
os.makedirs(OUT_DIR, exist_ok=True)

# Input: puoi passare un file specifico...
INPUT_CSV = os.environ.get("INPUT_CSV", "").strip()

# ...oppure farlo in batch con più qk/radius (stile 06d summary)
# esempio: QK_SPECS="qk_r1km:1,qk_r3km:3,qk_r5km:5"
QK_SPECS = os.environ.get("QK_SPECS", "qk_r1km:1,qk_r3km:3,qk_r5km:5")

# se True calcola distanze per TUTTE le 10 categorie (non solo quelle mancanti)
DIST_ALL_TARGETS = os.environ.get("DIST_ALL_TARGETS", "0") == "1"

# -----------------------
# Helpers
# -----------------------
def require(p):
    if not os.path.exists(p):
        raise FileNotFoundError(p)

def _default_diag_path(run_tag: str, qk_col: str, radius_km: float) -> str:
    r = int(float(radius_km))
    return os.path.join(OUT_DIR, f"{run_tag}__{qk_col}_nan_diagnosis_r{r}km.csv")

def parse_missing_list(val):
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return []
    if isinstance(val, list):
        return [str(x).strip() for x in val if str(x).strip()]
    s = str(val).strip()
    if s == "" or s.lower() in {"nan", "none"}:
        return []
    # split robusto su separatori comuni
    for sep in ["|", ";", "/", ","]:
        if sep in s:
            parts = [p.strip() for p in s.split(sep)]
            return [p for p in parts if p]
    return [s]

def build_supply_centroids_and_cat_index(gdf_grid, supply_cell_cat_path):
    """
    Ritorna:
      - supply_cells_ok (np.array str)
      - sup_xy (n,2) in meters
      - cats_ok (list[list[str]])
      - per_cat_idx: dict[cat] -> np.array of indices in supply arrays
    """
    cell_cat = pd.read_parquet(supply_cell_cat_path)
    cell_cat["h3"] = cell_cat["h3"].astype(str)
    cell_cat = cell_cat[cell_cat["n_categories"] > 0].copy()

    supply_cells = cell_cat["h3"].to_numpy()
    supply_cats  = cell_cat["category"].to_list()

    # target effettivo = intersection (stessa logica 02/03)
    available = set()
    for lst in supply_cats:
        available.update(lst)
    target = [c for c in TARGET_ESSENTIAL_10 if c in available]
    target_set = set(target)
    if len(target_set) == 0:
        raise RuntimeError("Target set empty after intersecting with supply categories.")
    print("Target used:", target)

    # geom lookup dal full grid results
    gdf_grid["h3"] = gdf_grid["h3"].astype(str)
    geom_map = gdf_grid.set_index("h3")["geometry"]

    supply_geom = geom_map.reindex(supply_cells)
    ok = supply_geom.notna().to_numpy()

    supply_cells_ok = supply_cells[ok]
    supply_geom_ok  = gpd.GeoSeries(supply_geom[ok], crs=gdf_grid.crs)
    cats_ok = [supply_cats[i] for i, v in enumerate(ok) if v]

    if len(supply_cells_ok) == 0:
        raise RuntimeError("Could not find geometries for supply cells inside results grid.")

    # centroids in meters (UTM32N)
    sup_m = supply_geom_ok.to_crs(32632).centroid
    sup_xy = np.vstack([sup_m.x.to_numpy(), sup_m.y.to_numpy()]).T

    # per-category index
    per_cat_idx = {c: [] for c in target}
    for i, cat_list in enumerate(cats_ok):
        for c in cat_list:
            if c in per_cat_idx:
                per_cat_idx[c].append(i)

    # convert lists -> arrays
    for c in list(per_cat_idx.keys()):
        per_cat_idx[c] = np.array(per_cat_idx[c], dtype=int)

    return supply_cells_ok, sup_xy, cats_ok, per_cat_idx, target

def min_dist_km_to_cat(home_xy, sup_xy, idxs):
    """
    home_xy: (2,) meters
    sup_xy : (n,2) meters
    idxs   : indices of supply points for category
    ritorna (min_km, argmin_index_global) oppure (nan, None)
    """
    if idxs is None or len(idxs) == 0:
        return np.nan, None
    pts = sup_xy[idxs]
    dx = pts[:, 0] - home_xy[0]
    dy = pts[:, 1] - home_xy[1]
    d = np.sqrt(dx*dx + dy*dy)
    j_local = int(np.argmin(d))
    return float(d[j_local] / 1000.0), int(idxs[j_local])

# -----------------------
# Load grid/results
# -----------------------
if SUPPLY_RUN_TAG is None:
    raise ValueError("Set SUPPLY_RUN_TAG (e.g. SUPPLY_RUN_TAG=bologna_res9_15min_v1)")

RES_GPKG = out("results_h3_clean.gpkg")  # uses RUN_TAG via config_bologna
SUPPLY_CELL_CAT = f"data_processed/{SUPPLY_RUN_TAG}_cell_categories.parquet"

require(RES_GPKG)
require(SUPPLY_CELL_CAT)

print("RUN_TAG:", RUN_TAG)
print("SUPPLY_RUN_TAG:", SUPPLY_RUN_TAG)
print("RES_GPKG:", RES_GPKG)
print("SUPPLY_CELL_CAT:", SUPPLY_CELL_CAT)

gdf = gpd.read_file(RES_GPKG, layer="results")
gdf["h3"] = gdf["h3"].astype(str)

# Home cells are where kdist exists
if "kdist_maxdist_km" not in gdf.columns:
    raise RuntimeError("Missing kdist_maxdist_km in results. Run 02/04b first.")
home_grid = gdf[gdf["kdist_maxdist_km"].notna()].copy()
print("Home rows:", len(home_grid), "| Full grid:", len(gdf))

# Build supply centroid arrays + per-category indices
supply_cells_ok, sup_xy, cats_ok, per_cat_idx, target_used = build_supply_centroids_and_cat_index(
    gdf_grid=gdf,
    supply_cell_cat_path=SUPPLY_CELL_CAT
)

# -----------------------
# Choose input diagnosis files
# -----------------------
specs = []
if INPUT_CSV:
    specs = [("custom", None, INPUT_CSV)]
else:
    for token in QK_SPECS.split(","):
        token = token.strip()
        if not token:
            continue
        qk_col, r = token.split(":")
        qk_col = qk_col.strip()
        r = float(r.strip())
        specs.append((qk_col, r, _default_diag_path(RUN_TAG, qk_col, r)))

# -----------------------
# Process each diagnosis file
# -----------------------
all_out_paths = []

for qk_col, r, path in specs:
    if not os.path.exists(path):
        print(f"[WARN] missing input: {path} (skip)")
        continue

    df = pd.read_csv(path)
    if "h3" not in df.columns or "reason" not in df.columns:
        raise ValueError(f"Invalid diagnosis CSV (needs h3, reason): {path}")

    # keep only infeasible rows
    df = df[df["reason"].astype(str).str.contains("cannot_cover_targets", na=False)].copy()
    if len(df) == 0:
        print(f"[INFO] no cannot_cover_targets rows in {path} -> skip distance calc")
        continue

    df["h3"] = df["h3"].astype(str)
    df["missing_list"] = df.get("missing_targets_within_radius", pd.Series([""]*len(df))).apply(parse_missing_list)

    # attach home centroid (meters)
    sub = home_grid[["h3", "geometry"]].merge(df[["h3", "missing_list"]], on="h3", how="inner")
    if len(sub) == 0:
        print(f"[WARN] no overlap between diagnosis h3 and home_grid in {path}")
        continue

    sub_m = sub.to_crs(32632)
    cent_m = sub_m.geometry.centroid
    home_xy = np.vstack([cent_m.x.to_numpy(), cent_m.y.to_numpy()]).T  # (n,2)

    # distances per row
    dist_cols = []
    nearest_h3_cols = []

    # decide which categories to compute
    cats_to_compute = target_used if DIST_ALL_TARGETS else None

    min_missing_dist = []
    min_missing_cat = []
    min_missing_supply_h3 = []

    # prepare output columns (dynamic)
    if DIST_ALL_TARGETS:
        cats_to_compute = target_used
    else:
        # compute per-row only for missing; we will still create columns lazily
        cats_to_compute = None

    # loop rows
    out_rows = []
    for i in range(len(sub)):
        h3_id = sub.iloc[i]["h3"]
        missing = sub.iloc[i]["missing_list"] if isinstance(sub.iloc[i]["missing_list"], list) else []
        hx = home_xy[i]

        row = {"h3": h3_id, "missing_targets": ",".join(missing)}

        # decide per-row categories
        if DIST_ALL_TARGETS:
            cats_here = target_used
        else:
            cats_here = missing

        # compute per category distance
        dmins = []
        for c in cats_here:
            if c not in per_cat_idx:
                # category not in target_used/supply
                row[f"dist_km__{c}"] = np.nan
                row[f"nearest_supply_h3__{c}"] = ""
                continue
            dkm, j = min_dist_km_to_cat(hx, sup_xy, per_cat_idx[c])
            row[f"dist_km__{c}"] = dkm
            row[f"nearest_supply_h3__{c}"] = (supply_cells_ok[j] if j is not None else "")
            if c in missing and pd.notna(dkm):
                dmins.append((dkm, c, supply_cells_ok[j] if j is not None else ""))

        # min over missing
        if len(dmins) == 0:
            row["min_dist_km_over_missing"] = np.nan
            row["min_missing_category"] = ""
            row["min_missing_nearest_supply_h3"] = ""
        else:
            dmins.sort(key=lambda x: x[0])
            row["min_dist_km_over_missing"] = float(dmins[0][0])
            row["min_missing_category"] = dmins[0][1]
            row["min_missing_nearest_supply_h3"] = dmins[0][2]

        out_rows.append(row)

    out_df = pd.DataFrame(out_rows)

    # save
    r_int = int(r) if r is not None else "x"
    tag = qk_col if qk_col != "custom" else "custom"
    out_path = os.path.join(OUT_DIR, f"{RUN_TAG}__{tag}_missing_targets__nearest_supply_dist_r{r_int}km.csv")
    out_df.to_csv(out_path, index=False)
    all_out_paths.append(out_path)

    # quick summary
    sum_path = out_path.replace(".csv", "__summary.csv")
    if "min_missing_category" in out_df.columns and len(out_df):
        s = (
            out_df[out_df["min_missing_category"] != ""]
            .groupby("min_missing_category")["min_dist_km_over_missing"]
            .agg(["count", "mean", "median", "quantile"])
        )
        # quantile column doesn't exist like that; build p75 manually
        grp = out_df[out_df["min_missing_category"] != ""].groupby("min_missing_category")["min_dist_km_over_missing"]
        summary = pd.DataFrame({
            "n_cells": grp.size(),
            "min_dist_mean_km": grp.mean(),
            "min_dist_median_km": grp.median(),
            "min_dist_p75_km": grp.quantile(0.75),
        }).reset_index().rename(columns={"min_missing_category":"category"})
        summary.to_csv(sum_path, index=False)
        all_out_paths.append(sum_path)

    print(f"[OK] wrote: {out_path}")

if not all_out_paths:
    raise RuntimeError("No outputs produced. Check that diagnosis CSVs exist and contain cannot_cover_targets rows.")

print("\nSaved files:")
for p in all_out_paths:
    print(" -", p)