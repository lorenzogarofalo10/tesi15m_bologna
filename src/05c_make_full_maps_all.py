import os
import geopandas as gpd
import osmnx as ox
import h3
from shapely.geometry import Polygon
import matplotlib.pyplot as plt

from config_bologna import CITY, H3_RES, RUN_TAG, out

OUT_DIR = "figures"
os.makedirs(OUT_DIR, exist_ok=True)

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
        b = h3.h3_to_geo_boundary(h, geo_json=True)
        # robust: treat as (lat, lon) and swap
        return Polygon([(pt[1], pt[0]) for pt in b])
    else:
        b = h3.cell_to_boundary(h)  # [(lat, lon), ...]
        return Polygon([(lon, lat) for (lat, lon) in b])

def plot_full(city_gdf, grid_gdf, col, title, out_png, vmin=None, vmax=None, cmap="viridis"):
    fig, ax = plt.subplots(figsize=(8, 8))

    # base sagoma comune
    city_gdf.plot(ax=ax, color="#f2f2f2", edgecolor="black", linewidth=1.0, zorder=1)

    data = grid_gdf.copy()
    has = data[~data[col].isna()]
    nod = data[data[col].isna()]

    # no-data grigio (sagoma piena, senza inventare valori)
    if len(nod):
        nod.plot(ax=ax, color="#f2f2f2", edgecolor="none", zorder=2)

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

print(f"RUN_TAG: {RUN_TAG} | H3_RES: {H3_RES}")

# --- 1) boundary
city = ox.geocode_to_gdf(CITY).to_crs(4326)
city_poly = city.geometry.iloc[0]

# --- 2) full grid
cells = polygon_to_cells(city_poly, H3_RES)
grid = gpd.GeoDataFrame(
    {"h3": list(cells)},
    geometry=[cell_to_polygon(h) for h in cells],
    crs="EPSG:4326",
)

# --- 3) risultati (RUN_TAG)
res_gpkg = out("results_h3_clean.gpkg")
res = gpd.read_file(res_gpkg, layer="results")

# prendo solo colonne utili
cols = ["h3", "kdist_maxdist_km", "qk_r1km", "qk_r3km", "qk_r5km"]
res = res[[c for c in cols if c in res.columns]].copy()

# garantisci che tutte le celle in res siano anche nel full-grid
cells = set(cells) | set(res["h3"].astype(str))

full = grid.merge(res, on="h3", how="left")

print("grid cells:", len(grid))
print("res cells :", len(res))
print("intersection:", len(set(grid["h3"]) & set(res["h3"])))
print("non-null kdist:", full["kdist_maxdist_km"].notna().sum() if "kdist_maxdist_km" in full.columns else "NA")
print("non-null qk1 :", full["qk_r1km"].notna().sum() if "qk_r1km" in full.columns else "NA")

# --- 4) output filenames (RUN_TAG)
def fig(name):
    return os.path.join(OUT_DIR, f"{RUN_TAG}_{name}.png")

plot_full(
    city, full, "kdist_maxdist_km",
    f"{RUN_TAG} – Kdist max distance (km) (H3 res={H3_RES})",
    fig("FULL_kdist_maxdist_km"),
    vmin=None, vmax=None
)

plot_full(
    city, full, "qk_r1km",
    f"{RUN_TAG} – qK within 1 km (H3 res={H3_RES})",
    fig("FULL_qk_r1km"),
    vmin=0, vmax=1
)

plot_full(
    city, full, "qk_r3km",
    f"{RUN_TAG} – qK within 3 km (H3 res={H3_RES})",
    fig("FULL_qk_r3km"),
    vmin=0, vmax=1
)

if "qk_r5km" in full.columns:
    plot_full(
        city, full, "qk_r5km",
        f"{RUN_TAG} – qK within 5 km (H3 res={H3_RES})",
        fig("FULL_qk_r5km"),
        vmin=0, vmax=1
    )

print("Done.")