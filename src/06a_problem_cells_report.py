import os
import numpy as np
import pandas as pd
import geopandas as gpd

# ENV
RUN_TAG = os.environ.get("RUN_TAG", "bologna_res9_v1_home_incl")
DATA_DIR = "data_processed"
OUT_DIR = "outputs_step6"
os.makedirs(OUT_DIR, exist_ok=True)

# Paths (tagged)
RES_GPKG = os.path.join(DATA_DIR, f"{RUN_TAG}_results_h3_clean.gpkg")
POIS_GPKG = os.path.join(DATA_DIR, f"{RUN_TAG}_pois.gpkg")  # may not exist for home scenario
SUPPLY_RUN_TAG = os.environ.get("SUPPLY_RUN_TAG", None)

if not os.path.exists(POIS_GPKG) and SUPPLY_RUN_TAG:
    POIS_GPKG = os.path.join(DATA_DIR, f"{SUPPLY_RUN_TAG}_pois.gpkg")

def require(p):
    if not os.path.exists(p):
        raise FileNotFoundError(p)

require(RES_GPKG)

print("RUN_TAG:", RUN_TAG)
print("RES_GPKG:", RES_GPKG)
print("POIS_GPKG:", POIS_GPKG, "| exists:", os.path.exists(POIS_GPKG))

# Load results
gdf = gpd.read_file(RES_GPKG, layer="results")

# columns we want if present
BASE_COLS = [
    "h3",
    "kdist_cells", "kdist_maxdist_km", "kdist_bottleneck_cat",
    "qk_r1km", "qk_r3km", "qk_r5km",
    "kfreq_cells_r1km", "kfreq_cells_r3km", "kfreq_cells_r5km",
    "geometry",
]
for c in BASE_COLS:
    if c not in gdf.columns:
        gdf[c] = np.nan

df = gdf[BASE_COLS].copy()

# Home cells are where kdist exists (non-null)
home = df[df["kdist_maxdist_km"].notna()].copy()
home["h3"] = home["h3"].astype(str)
print("Home rows:", len(home), "| Full grid:", len(df))

# -------------------------------------------------------
# POI point counts (exclude green pseudo-pois if source)
# -------------------------------------------------------
poi_cnt = None
if os.path.exists(POIS_GPKG):
    pois = gpd.read_file(POIS_GPKG)
    if "h3" in pois.columns:
        pois["h3"] = pois["h3"].astype(str)
        if "source" in pois.columns:
            pois = pois[pois["source"] != "green_area_cell"].copy()
        tmp = pois.groupby("h3").size()
        poi_cnt = tmp.rename("poi_point_count").reset_index()

if poi_cnt is None:
    home["poi_point_count"] = 0
else:
    home = home.merge(poi_cnt, on="h3", how="left")
    home["poi_point_count"] = home["poi_point_count"].fillna(0).astype(int)

# -------------------------------------------------------
# Thresholds
# -------------------------------------------------------
TOP_PCT = float(os.environ.get("PROBLEM_TOP_KDIST_PCT", "0.10"))   # top 10%
BOT_PCT = float(os.environ.get("PROBLEM_BOT_QK_PCT", "0.10"))      # bottom 10%

KDIST_Q = home["kdist_maxdist_km"].quantile(1 - TOP_PCT)

qk_defined = home["qk_r1km"].dropna()
QK_Q = qk_defined.quantile(BOT_PCT) if len(qk_defined) else np.nan

print(f"kdist threshold (top {int(TOP_PCT*100)}%):", KDIST_Q)
print(f"qk_r1km threshold (bottom {int(BOT_PCT*100)}% of defined):", QK_Q)

home["is_high_kdist"] = home["kdist_maxdist_km"] >= KDIST_Q
home["is_low_qk1"] = (home["qk_r1km"].notna()) & (home["qk_r1km"] <= QK_Q)
home["is_qk1_nan"] = home["qk_r1km"].isna()

# extra: qk==0 among defined
home["qk1_is_zero"] = (home["qk_r1km"].notna()) & (home["qk_r1km"] == 0.0)

# -------------------------------------------------------
# Diagnose qk1 NaN (best-effort)
# If kfreq_cells_r1km exists and is NaN -> "no_cover_within_1km_or_no_candidates"
# Otherwise -> "unknown"
# -------------------------------------------------------
home["qk1_nan_reason"] = pd.NA
if "kfreq_cells_r1km" in home.columns:
    m = home["is_qk1_nan"]
    # if also kfreq_cells_r1km is NaN => failed within radius
    home.loc[m & home["kfreq_cells_r1km"].isna(), "qk1_nan_reason"] = "kfreq_failed_within_1km"
    # if kfreq_cells exists but qk is NaN (rare) => mismatch
    home.loc[m & home["kfreq_cells_r1km"].notna(), "qk1_nan_reason"] = "qk_nan_unexpected_check"
else:
    home.loc[home["is_qk1_nan"], "qk1_nan_reason"] = "unknown"

home["problem_flag"] = home["is_high_kdist"] | home["is_low_qk1"] | home["is_qk1_nan"]

# -------------------------------------------------------
# Centroids / points for inspection (NO CRS WARNING)
# Use REPRESENTATIVE_POINT=1 to force inside-geometry points
# -------------------------------------------------------
USE_REPR = os.environ.get("REPRESENTATIVE_POINT", "0") == "1"

home_ll = home.copy()
home_m = home_ll.to_crs(32632)  # UTM 32N

if USE_REPR:
    pts_m = home_m.geometry.representative_point()
else:
    pts_m = home_m.geometry.centroid

pts_ll = gpd.GeoSeries(pts_m, crs=32632).to_crs(4326)
home_ll["centroid_lon"] = pts_ll.x
home_ll["centroid_lat"] = pts_ll.y

# -------------------------------------------------------
# Exports
# -------------------------------------------------------
top_kdist = home_ll.sort_values("kdist_maxdist_km", ascending=False).head(50)
out_top = os.path.join(OUT_DIR, f"{RUN_TAG}__top50_kdist.csv")
top_kdist.drop(columns="geometry").to_csv(out_top, index=False)

low_qk = home_ll[home_ll["qk_r1km"].notna()].sort_values("qk_r1km", ascending=True).head(50)
out_low = os.path.join(OUT_DIR, f"{RUN_TAG}__low50_qk_r1km.csv")
low_qk.drop(columns="geometry").to_csv(out_low, index=False)

nan_qk = home_ll[home_ll["qk_r1km"].isna()].sort_values("kdist_maxdist_km", ascending=False).head(100)
out_nan = os.path.join(OUT_DIR, f"{RUN_TAG}__qk1_nan_top100_by_kdist.csv")
nan_qk.drop(columns="geometry").to_csv(out_nan, index=False)

# Summary (extended)
share_defined = float(home_ll["qk_r1km"].notna().mean() * 100)
share_zero_defined = float((home_ll["qk1_is_zero"]).mean() * 100)  # includes NaN as False, ok
share_zero_among_defined = float((home_ll.loc[home_ll["qk_r1km"].notna(), "qk_r1km"] == 0.0).mean() * 100) if home_ll["qk_r1km"].notna().any() else np.nan

summary = {
    "run": RUN_TAG,
    "n_home": int(len(home_ll)),
    "kdist_km_mean": float(home_ll["kdist_maxdist_km"].mean()),
    "kdist_km_median": float(home_ll["kdist_maxdist_km"].median()),
    "share_qk1_defined_pct": share_defined,
    "share_qk1_zero_of_all_home_pct": share_zero_defined,
    "share_qk1_zero_among_defined_pct": share_zero_among_defined,
    "share_high_kdist_pct": float(home_ll["is_high_kdist"].mean() * 100),
    "share_low_qk1_pct": float(home_ll["is_low_qk1"].mean() * 100),
    "share_qk1_nan_pct": float(home_ll["is_qk1_nan"].mean() * 100),
}

out_sum = os.path.join(OUT_DIR, f"{RUN_TAG}__problem_summary.csv")
pd.DataFrame([summary]).to_csv(out_sum, index=False)

# optional: breakdown NaN reasons
reason_path = os.path.join(OUT_DIR, f"{RUN_TAG}__qk1_nan_reasons.csv")
home_ll[home_ll["is_qk1_nan"]].groupby("qk1_nan_reason").size().rename("n").reset_index().to_csv(reason_path, index=False)

print("\nSaved:")
print(" -", out_top)
print(" -", out_low)
print(" -", out_nan)
print(" -", out_sum)
print(" -", reason_path)