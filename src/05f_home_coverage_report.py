import os
import pandas as pd
import geopandas as gpd

from config_bologna import H3_RES, RUN_TAG, out
from taxonomy_bologna import CATEGORIES

HOME_PATH = out("home_cells.parquet")
POIS_PATH = out("pois.gpkg")

OUT_SUMMARY = out("home_coverage_summary.csv")
OUT_STATS   = out("home_coverage_stats.csv")
OUT_HOME_GPKG = out("home_coverage.gpkg")   # layer con home cells + metriche

print(f"RUN_TAG: {RUN_TAG} | H3_RES: {H3_RES}")

# --- load home cells
if not os.path.exists(HOME_PATH):
    raise FileNotFoundError(f"Missing HOME file: {HOME_PATH}")

home = pd.read_parquet(HOME_PATH)
if "h3" not in home.columns:
    raise RuntimeError("home_cells.parquet must contain column 'h3'")

home_h3 = home["h3"].astype(str).unique().tolist()
n_home = len(home_h3)
print("Home cells:", n_home)

# --- load pois
if not os.path.exists(POIS_PATH):
    raise FileNotFoundError(f"Missing POIs file: {POIS_PATH}")

pois = gpd.read_file(POIS_PATH)
if "h3" not in pois.columns or "category" not in pois.columns:
    raise RuntimeError("pois.gpkg must contain columns 'h3' and 'category'")

pois["h3"] = pois["h3"].astype(str)

# keep only POIs that fall in home cells (evaluation population)
pois_h = pois[pois["h3"].isin(home_h3)].copy()
print("POIs in home cells:", len(pois_h))

# categories universe = taxonomy keys
all_cats = list(CATEGORIES.keys())

# --- coverage per category (on home cells)
rows = []
for cat in all_cats:
    pc = pois_h[pois_h["category"] == cat]
    n_pois = len(pc)
    n_cells = pc["h3"].nunique()
    share = (100.0 * n_cells / n_home) if n_home else 0.0
    rows.append({
        "category": cat,
        "n_pois_in_home": int(n_pois),
        "n_home_cells_with_cat": int(n_cells),
        "share_home_cells_with_cat_pct": round(share, 2),
    })

summary = pd.DataFrame(rows).sort_values("share_home_cells_with_cat_pct", ascending=False)
summary.to_csv(OUT_SUMMARY, index=False)
print("\nSaved:", OUT_SUMMARY)

# --- build per-home metrics
# poi_count per home cell (only point-like services; keep green separate too)
poi_count = pois_h.groupby("h3").size().rename("poi_count").reset_index()

# n_categories per home cell
cats_per_cell = (
    pois_h.groupby("h3")["category"]
    .apply(lambda s: sorted(set(s.tolist())))
    .rename("categories")
    .reset_index()
)
cats_per_cell["n_categories"] = cats_per_cell["categories"].apply(len)

home_df = pd.DataFrame({"h3": home_h3})
home_df = home_df.merge(poi_count, on="h3", how="left")
home_df = home_df.merge(cats_per_cell[["h3","n_categories"]], on="h3", how="left")
home_df["poi_count"] = home_df["poi_count"].fillna(0).astype(int)
home_df["n_categories"] = home_df["n_categories"].fillna(0).astype(int)

# stats summary
stats = {
    "run": RUN_TAG,
    "h3_res": H3_RES,
    "n_home_cells": n_home,
    "pois_in_home_total": int(len(pois_h)),
    "poi_count_mean": float(home_df["poi_count"].mean()),
    "poi_count_median": float(home_df["poi_count"].median()),
    "poi_count_p75": float(home_df["poi_count"].quantile(0.75)),
    "n_categories_mean": float(home_df["n_categories"].mean()),
    "n_categories_median": float(home_df["n_categories"].median()),
    "n_categories_p75": float(home_df["n_categories"].quantile(0.75)),
}
stats_df = pd.DataFrame([stats])
stats_df.to_csv(OUT_STATS, index=False)
print("Saved:", OUT_STATS)

# optional: write gpkg with home cell geometries if you have them
# If your home_cells.parquet already includes geometry as WKT, you can extend.
# For now we only save table as a gpkg-less artifact.
print("\nTop categories by home coverage:\n")
print(summary.head(12).to_string(index=False))

print("\nDone.")