import os
import pandas as pd
import geopandas as gpd
import osmnx as ox
from shapely.geometry import Polygon
import h3

from config_bologna import CITY, H3_RES, RUN_TAG, out

from config_bologna import OUT_DIR

SUPPLY_RUN_TAG = os.environ.get("SUPPLY_RUN_TAG", RUN_TAG)

def out_for(tag: str, fname: str) -> str:
    return os.path.join(OUT_DIR, f"{tag}_{fname}")

# ----------------
# IO
# ----------------
IN_CELL_CAT = out_for(SUPPLY_RUN_TAG, "cell_categories.parquet")
IN_KDIST    = out_for(RUN_TAG, "kdist.parquet")
IN_KFREQ    = out_for(RUN_TAG, "kfreqproxy_radius_sensitivity.parquet")
OUT_GPKG    = out("results_h3_clean.gpkg")

# ----------------
# H3 helpers (compat)
# ----------------
def polygon_to_cells(poly, res):
    exterior = list(poly.exterior.coords)  # (lon, lat)
    if hasattr(h3, "polyfill"):  # h3 v3
        geojson = {"type": "Polygon", "coordinates": [[(x, y) for (x, y) in exterior]]}
        return set(h3.polyfill(geojson, res, geo_json_conformant=True))
    else:  # h3 v4
        latlng = [(y, x) for (x, y) in exterior]
        lp = h3.LatLngPoly(latlng)
        return set(h3.polygon_to_cells(lp, res))

def cell_boundary_lonlat(h):
    if hasattr(h3, "h3_to_geo_boundary"):  # v3 -> (lon,lat) se geo_json=True
        b = h3.h3_to_geo_boundary(h, geo_json=True)
        return [(pt[0], pt[1]) for pt in b]
    else:  # v4 -> (lat,lon)
        b = h3.cell_to_boundary(h)
        return [(lon, lat) for (lat, lon) in b]

def _require_file(p):
    if not os.path.exists(p):
        raise FileNotFoundError(f"Missing required file: {p}")

print(f"RUN_TAG: {RUN_TAG} | H3_RES: {H3_RES}")

_require_file(IN_CELL_CAT)
_require_file(IN_KDIST)
_require_file(IN_KFREQ)

# ----------------
# 0) Full grid inside city boundary
# ----------------
city_gdf = ox.geocode_to_gdf(CITY).to_crs(4326)
city_poly = city_gdf.geometry.iloc[0]

full_cells = sorted(list(polygon_to_cells(city_poly, H3_RES)))
grid = gpd.GeoDataFrame(
    {"h3": [str(h) for h in full_cells]},
    geometry=[Polygon(cell_boundary_lonlat(h)) for h in full_cells],
    crs="EPSG:4326",
)

print(f"grid cells: {len(grid)}")

# ----------------
# 1) Load inputs
# ----------------
cell_cat = pd.read_parquet(IN_CELL_CAT).copy()
cell_cat["h3"] = cell_cat["h3"].astype(str)

kdist = pd.read_parquet(IN_KDIST).copy()
kdist["h3"] = kdist["h3"].astype(str)

sens = pd.read_parquet(IN_KFREQ).copy()
sens["h3"] = sens["h3"].astype(str)

# ----------------
# 2) Merge (grid -> cell_cat -> kdist -> sens)
# ----------------
res = grid.merge(cell_cat, on="h3", how="left")

# garantisci n_categories anche per celle senza supply
if "n_categories" in res.columns:
    res["n_categories"] = res["n_categories"].fillna(0).astype(int)
else:
    res["n_categories"] = 0

res = res.merge(kdist, on="h3", how="left", suffixes=("", "_kdist"))
res = res.merge(sens, on="h3", how="left", suffixes=("", "_sens"))

# optional: flag comodo
res["is_home"] = res["kdist_cells"].notna()

# ----------------
# 3) Clean column order (non distruttivo: se manca una colonna, la saltiamo)
# ----------------
preferred = [
    "h3", "category", "n_categories",
    "is_home",
    "home_mode", "has_res_building", "has_res_landuse", "n_res_buildings",
    "kdist_cells", "kdist_maxdist_km", "kdist_bottleneck_cat",
    "kfreq_cells_r1km", "qk_r1km", "kfreq_maxdist_r1km",
    "kfreq_cells_r3km", "qk_r3km", "kfreq_maxdist_r3km",
    "kfreq_cells_r5km", "qk_r5km", "kfreq_maxdist_r5km",
    "geometry",
]
cols = [c for c in preferred if c in res.columns] + [c for c in res.columns if c not in preferred]
res = res[cols]

# ----------------
# 4) Save
# ----------------
res.to_file(OUT_GPKG, layer="results", driver="GPKG")
print(f"Saved -> {OUT_GPKG} (layer: results)")
print(f"results rows: {len(res)}")
print(f"non-null kdist: {int(res['kdist_cells'].notna().sum())}")
print(f"non-null qk1 : {int(res['qk_r1km'].notna().sum())}")