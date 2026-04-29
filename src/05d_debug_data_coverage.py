import os
import geopandas as gpd
import pandas as pd
import osmnx as ox
import h3
from shapely.geometry import Polygon
import matplotlib.pyplot as plt

CITY="Bologna, Italy"
H3_RES=9
OUT_DIR="figures"
os.makedirs(OUT_DIR, exist_ok=True)

def polygon_to_cells(poly, res):
    exterior=list(poly.exterior.coords)
    if hasattr(h3,"polyfill"):
        geojson={"type":"Polygon","coordinates":[[(x,y) for (x,y) in exterior]]}
        return set(h3.polyfill(geojson, res, geo_json_conformant=True))
    else:
        latlng=[(y,x) for (x,y) in exterior]
        lp=h3.LatLngPoly(latlng)
        return set(h3.polygon_to_cells(lp, res))

def cell_to_polygon(h):
    if hasattr(h3,"h3_to_geo_boundary"):
        b=h3.h3_to_geo_boundary(h, geo_json=True)
        return Polygon([(pt[1], pt[0]) for pt in b])  # swap safe
    else:
        b=h3.cell_to_boundary(h)
        return Polygon([(lon,lat) for (lat,lon) in b])

def plot_full(city, gdf, col, title, out):
    fig, ax = plt.subplots(figsize=(8,8))
    city.plot(ax=ax, color="#f2f2f2", edgecolor="black", linewidth=1)
    gdf.plot(ax=ax, column=col, cmap="viridis", legend=True, linewidth=0)
    ax.set_title(title); ax.set_axis_off()
    plt.tight_layout()
    plt.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print("Saved ->", out)

# boundary + grid
city = ox.geocode_to_gdf(CITY).to_crs(4326)
poly = city.geometry.iloc[0]
cells = polygon_to_cells(poly, H3_RES)
grid = gpd.GeoDataFrame({"h3": list(cells)}, geometry=[cell_to_polygon(h) for h in cells], crs="EPSG:4326")

# load categories and poi count
cat = pd.read_parquet("data_processed/bologna_cell_categories.parquet")[["h3","n_categories"]]
pois = gpd.read_file("data_processed/bologna_pois.gpkg")
poi_count = pois.groupby("h3").size().reset_index(name="poi_count")

full = grid.merge(cat, on="h3", how="left").merge(poi_count, on="h3", how="left")
full["n_categories"] = full["n_categories"].fillna(0).astype(int)
full["poi_count"] = full["poi_count"].fillna(0).astype(int)

plot_full(city, full, "n_categories", f"Bologna – n_categories per cell (H3 res={H3_RES})",
          os.path.join(OUT_DIR, "FULL_n_categories.png"))
plot_full(city, full, "poi_count", f"Bologna – POI count per cell (H3 res={H3_RES})",
          os.path.join(OUT_DIR, "FULL_poi_count.png"))

print(full[["n_categories","poi_count"]].describe())
