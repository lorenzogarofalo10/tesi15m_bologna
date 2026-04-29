import os
import pandas as pd
import numpy as np
import geopandas as gpd
import matplotlib.pyplot as plt
import osmnx as ox
import h3
from shapely.geometry import Polygon

from config_bologna import CITY, H3_RES, RUN_TAG, out

OUT_FIG = "figures"
os.makedirs(OUT_FIG, exist_ok=True)

# -----------------------
# H3 helpers (compat old/new)
# -----------------------
def polygon_to_cells(poly, res):
    exterior = list(poly.exterior.coords)  # (lon, lat)
    if hasattr(h3, "polyfill"):  # h3 v3
        geojson = {"type": "Polygon", "coordinates": [[(x, y) for (x, y) in exterior]]}
        return set(h3.polyfill(geojson, res, geo_json_conformant=True))
    else:  # h3 v4
        latlng = [(y, x) for (x, y) in exterior]  # (lat, lon)
        lp = h3.LatLngPoly(latlng)
        return set(h3.polygon_to_cells(lp, res))

def cell_to_polygon(h):
    # H3 returns (lat, lon) -> shapely wants (lon, lat)
    if hasattr(h3, "h3_to_geo_boundary"):
        b = h3.h3_to_geo_boundary(h, geo_json=True)  # [(lat, lon), ...]
        return Polygon([(pt[1], pt[0]) for pt in b])
    else:
        b = h3.cell_to_boundary(h)  # [(lat, lon), ...]
        return Polygon([(lon, lat) for (lat, lon) in b])

def plot_full(city_gdf, grid_gdf, col, title, out_png, vmin=None, vmax=None, cmap="viridis",
              nodata_color="#dddddd"):
    fig, ax = plt.subplots(figsize=(8, 8))

    # Sagoma
    city_gdf.plot(ax=ax, color="#f2f2f2", edgecolor="black", linewidth=1.0, zorder=1)

    data = grid_gdf.copy()
    has = data[~data[col].isna()]
    nod = data[data[col].isna()]

    # no-data (dentro Bologna) grigio più scuro, così si vede
    if len(nod):
        nod.plot(ax=ax, color=nodata_color, edgecolor="none", zorder=2)

    if len(has):
        has.plot(
            ax=ax,
            column=col,
            cmap=cmap,
            vmin=vmin,
            vmax=vmax,
            legend=True,
            linewidth=0,
            zorder=3,
        )

    ax.set_title(title)
    ax.set_axis_off()
    plt.tight_layout()
    plt.savefig(out_png, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print("Saved ->", out_png)

def plot_hist(series, title, out_png, bins=30):
    fig, ax = plt.subplots(figsize=(7, 4))
    s = series.dropna().astype(float)
    ax.hist(s, bins=bins)
    ax.set_title(title)
    ax.set_xlabel(series.name)
    ax.set_ylabel("count")
    plt.tight_layout()
    plt.savefig(out_png, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print("Saved ->", out_png)

# -----------------------
# Load inputs (RUN_TAG)
# -----------------------
print(f"RUN_TAG: {RUN_TAG} | H3_RES: {H3_RES}")

pois_path = out("pois.gpkg")
cellcat_path = out("cell_categories.parquet")

if not os.path.exists(pois_path):
    raise FileNotFoundError(f"Missing POIs file: {pois_path}")
if not os.path.exists(cellcat_path):
    raise FileNotFoundError(f"Missing cell categories file: {cellcat_path}")

pois = gpd.read_file(pois_path)
cell_cat = pd.read_parquet(cellcat_path)

# -----------------------
# Basic sanity
# -----------------------
if "h3" not in pois.columns:
    raise RuntimeError("POIs file missing 'h3' column")
if "category" not in pois.columns:
    raise RuntimeError("POIs file missing 'category' column")
if "h3" not in cell_cat.columns or "n_categories" not in cell_cat.columns:
    raise RuntimeError("cell_categories missing required columns")

# -----------------------
# Per-cell POI counts
# -----------------------
poi_count = pois.groupby("h3").size().rename("poi_count").reset_index()
cell = cell_cat[["h3", "n_categories"]].copy()
cell = cell.merge(poi_count, on="h3", how="left")
cell["poi_count"] = cell["poi_count"].fillna(0).astype(int)

# -----------------------
# Coverage per category
# -----------------------
# POIs per category
cat_pois = (
    pois.groupby("category")
        .size()
        .rename("n_pois")
        .reset_index()
        .sort_values("n_pois", ascending=False)
)

# Cells per category (quante celle contengono almeno 1 POI di quella categoria)
cells_per_cat = (
    pois.dropna(subset=["category"])
        .groupby("category")["h3"]
        .nunique()
        .rename("n_cells_with_cat")
        .reset_index()
)

coverage = cat_pois.merge(cells_per_cat, on="category", how="outer").fillna(0)
coverage["n_pois"] = coverage["n_pois"].astype(int)
coverage["n_cells_with_cat"] = coverage["n_cells_with_cat"].astype(int)

n_cells_total = len(cell)
coverage["share_cells_with_cat_pct"] = (coverage["n_cells_with_cat"] / n_cells_total * 100).round(1)
coverage = coverage.sort_values(["n_cells_with_cat", "n_pois"], ascending=False)

# -----------------------
# Summary stats
# -----------------------
stats = {
    "run": RUN_TAG,
    "h3_res": H3_RES,
    "n_cells_total": n_cells_total,
    "n_cells_with_any_category": int((cell["n_categories"] > 0).sum()),
    "share_cells_with_any_category_pct": round((cell["n_categories"] > 0).mean() * 100, 1),
    "n_pois_total": int(len(pois)),
    "poi_count_mean": float(cell["poi_count"].mean()),
    "poi_count_median": float(cell["poi_count"].median()),
    "poi_count_p75": float(cell["poi_count"].quantile(0.75)),
    "n_categories_mean": float(cell["n_categories"].mean()),
    "n_categories_median": float(cell["n_categories"].median()),
    "n_categories_p75": float(cell["n_categories"].quantile(0.75)),
}

print("\n--- Coverage summary (top categories by cells covered) ---")
print(coverage.head(20).to_string(index=False))

print("\n--- Overall stats ---")
for k, v in stats.items():
    print(f"{k}: {v}")

# Save summary CSV (coverage table + one-row stats)
out_cov_csv = out("coverage_summary.csv")
out_stats_csv = out("coverage_stats.csv")

coverage.to_csv(out_cov_csv, index=False)
pd.DataFrame([stats]).to_csv(out_stats_csv, index=False)

print("\nSaved:")
print(" -", out_cov_csv)
print(" -", out_stats_csv)

# -----------------------
# FULL maps: poi_count & n_categories
# -----------------------
print("\nBuilding FULL grid inside Bologna boundary (for maps)...")
city = ox.geocode_to_gdf(CITY).to_crs(4326)
city_poly = city.geometry.iloc[0]

cells_full = polygon_to_cells(city_poly, H3_RES)
grid = gpd.GeoDataFrame(
    {"h3": list(cells_full)},
    geometry=[cell_to_polygon(h) for h in cells_full],
    crs="EPSG:4326",
)

full = grid.merge(cell, on="h3", how="left")

# Output filenames
def fig(name):
    return os.path.join(OUT_FIG, f"{RUN_TAG}_{name}.png")

# maps
plot_full(
    city, full, "poi_count",
    f"{RUN_TAG} – POI count per H3 cell (H3 res={H3_RES})",
    fig("FULL_poi_count"),
    vmin=None, vmax=None
)

plot_full(
    city, full, "n_categories",
    f"{RUN_TAG} – #categories per H3 cell (H3 res={H3_RES})",
    fig("FULL_n_categories"),
    vmin=None, vmax=None
)

# histograms (only for cells in results table; this is what you computed on)
plot_hist(cell["poi_count"].rename("poi_count"),
          f"{RUN_TAG} – Histogram: POI count per cell (cells in results table)",
          fig("hist_poi_count"),
          bins=30)

plot_hist(cell["n_categories"].rename("n_categories"),
          f"{RUN_TAG} – Histogram: #categories per cell (cells in results table)",
          fig("hist_n_categories"),
          bins=30)

print("\nDone.")
