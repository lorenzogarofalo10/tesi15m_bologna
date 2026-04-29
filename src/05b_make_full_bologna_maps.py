import os
import geopandas as gpd
import osmnx as ox
import h3
from shapely.geometry import Polygon
import matplotlib.pyplot as plt

CITY = "Bologna, Italy"
H3_RES = 9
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
        boundary = h3.h3_to_geo_boundary(h, geo_json=True)
        # nella tua env questa torna (lat, lon) anche se geo_json=True: swap safe
        return Polygon([(pt[1], pt[0]) for pt in boundary])
    else:
        boundary = h3.cell_to_boundary(h)  # [(lat, lon), ...]
        return Polygon([(lon, lat) for (lat, lon) in boundary])

def plot_full(city_gdf, grid_gdf, col, title, out_png):
    fig, ax = plt.subplots(figsize=(8, 8))
    city_gdf.plot(ax=ax, color="#f2f2f2", edgecolor="black", linewidth=1.0, zorder=1)

    data = grid_gdf.copy()
    has = data[~data[col].isna()]
    nod = data[data[col].isna()]

    if len(nod):
        nod.plot(ax=ax, color="#f2f2f2", edgecolor="none", zorder=2)

    if len(has):
        has.plot(ax=ax, column=col, cmap="viridis", vmin=0, vmax=1, legend=True, linewidth=0, zorder=3)

    ax.set_title(title)
    ax.set_axis_off()
    plt.tight_layout()
    plt.savefig(out_png, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print("Saved ->", out_png)

# boundary
city = ox.geocode_to_gdf(CITY).to_crs(4326)
city_poly = city.geometry.iloc[0]

# full grid
cells = polygon_to_cells(city_poly, H3_RES)
grid = gpd.GeoDataFrame(
    {"h3": list(cells)},
    geometry=[cell_to_polygon(h) for h in cells],
    crs="EPSG:4326",
)

# results
res = gpd.read_file("data_processed/bologna_results_h3_clean.gpkg", layer="results")
res = res[["h3", "qk_r1km"]].copy()

full = grid.merge(res, on="h3", how="left")

plot_full(
    city, full, "qk_r1km",
    f"Bologna – qK within 1 km (H3 res={H3_RES})",
    os.path.join(OUT_DIR, "map_qk_r1km_FULL_Bologna.png")
)
