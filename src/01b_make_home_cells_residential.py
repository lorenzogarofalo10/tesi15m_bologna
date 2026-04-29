import os
import pandas as pd
import geopandas as gpd
import osmnx as ox
from pyrosm import OSM
import h3
from shapely.ops import unary_union

from config_bologna import CITY, H3_RES, RUN_TAG, out

PBF_PATH = "data_raw/nord-est-latest.osm.pbf"

# -----------------------
# Params (env)
# -----------------------
HOME_MODE = os.environ.get("HOME_MODE", "buildings_only")  # buildings_only | landuse_only | buildings_or_landuse
HOME_ADD_COUNTS = os.environ.get("HOME_ADD_COUNTS", "0") == "1"  # opzionale: conteggio edifici residenziali per cella (può essere più lento)

# residential tags
RES_BUILDING = {
    "residential", "apartments", "house", "detached", "terrace", "semidetached_house", "bungalow"
}
RES_LANDUSE = {"residential"}

# -----------------------
# H3 helpers (compat)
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

def cell_to_polygon_lonlat(h):
    """Return shapely Polygon in lon/lat (EPSG:4326)."""
    from shapely.geometry import Polygon
    if hasattr(h3, "h3_to_geo_boundary"):  # h3 v3
        # geo_json=True -> (lon, lat)
        b = h3.h3_to_geo_boundary(h, geo_json=True)
        return Polygon([(lon, lat) for (lon, lat) in b])
    else:  # h3 v4
        # cell_to_boundary -> (lat, lon)
        b = h3.cell_to_boundary(h)
        return Polygon([(lon, lat) for (lat, lon) in b])

def _only_polys(gdf):
    if gdf is None or len(gdf) == 0:
        return gdf
    gdf = gdf[gdf.geometry.notnull() & ~gdf.geometry.is_empty].copy()
    gdf = gdf[gdf.geometry.geom_type.isin(["Polygon", "MultiPolygon"])].copy()
    return gdf

def _union(geoseries):
    # geopandas/shapely nuove: GeoSeries.union_all(); fallback: unary_union
    if hasattr(geoseries, "union_all"):
        return geoseries.union_all()
    return unary_union(geoseries)

print(f"RUN_TAG: {RUN_TAG} | H3_RES: {H3_RES} | HOME_MODE={HOME_MODE} | HOME_ADD_COUNTS={HOME_ADD_COUNTS}")

if HOME_MODE not in {"buildings_only", "landuse_only", "buildings_or_landuse"}:
    raise ValueError("HOME_MODE must be one of: buildings_only | landuse_only | buildings_or_landuse")

# -----------------------
# 1) City boundary
# -----------------------
print("Loading Bologna boundary...")
city = ox.geocode_to_gdf(CITY).to_crs(4326)
city_poly = city.geometry.iloc[0]

# -----------------------
# 2) Read OSM PBF (local)
# -----------------------
print("Reading OSM PBF (local)...")
osm = OSM(PBF_PATH, bounding_box=city_poly)

# -----------------------
# 3) Extract residential sources
# -----------------------
print("Extracting residential buildings / landuse...")
bld = osm.get_buildings()
lu  = osm.get_landuse(custom_filter={"landuse": list(RES_LANDUSE)})

bld_res = None
lu_res = None

if bld is not None and len(bld):
    bld = bld.to_crs(4326)
    bld = _only_polys(bld)
    if bld is not None and len(bld) and "building" in bld.columns:
        bld_res = bld[bld["building"].isin(RES_BUILDING)].copy()
        # clip robusto
        bld_res = bld_res[bld_res.intersects(city_poly)].copy()

if lu is not None and len(lu):
    lu = lu.to_crs(4326)
    lu = _only_polys(lu)
    if lu is not None and len(lu):
        if "landuse" in lu.columns:
            lu = lu[lu["landuse"].isin(list(RES_LANDUSE))].copy()
        lu_res = lu[lu.intersects(city_poly)].copy()

has_bld = (bld_res is not None and len(bld_res) > 0)
has_lu  = (lu_res is not None and len(lu_res) > 0)

print(f"Residential buildings polygons: {len(bld_res) if has_bld else 0}")
print(f"Residential landuse polygons:   {len(lu_res) if has_lu else 0}")

if HOME_MODE == "buildings_only" and not has_bld:
    raise RuntimeError("No residential buildings found, but HOME_MODE=buildings_only.")
if HOME_MODE == "landuse_only" and not has_lu:
    raise RuntimeError("No residential landuse found, but HOME_MODE=landuse_only.")
if HOME_MODE == "buildings_or_landuse" and (not has_bld and not has_lu):
    raise RuntimeError("No residential geometries found (neither buildings nor landuse).")

# choose union geometry according to mode
parts = []
if HOME_MODE in {"buildings_only", "buildings_or_landuse"} and has_bld:
    parts.append(bld_res.geometry)
if HOME_MODE in {"landuse_only", "buildings_or_landuse"} and has_lu:
    parts.append(lu_res.geometry)

res_union = _union(pd.concat(parts, ignore_index=True))
if res_union is None:
    raise RuntimeError("res_union is empty after filtering.")

# -----------------------
# 4) Build FULL H3 grid
# -----------------------
print("Building full grid cells...")
cells = sorted(list(polygon_to_cells(city_poly, H3_RES)))
grid = gpd.GeoDataFrame(
    {"h3": [str(h) for h in cells]},
    geometry=[cell_to_polygon_lonlat(h) for h in cells],
    crs="EPSG:4326"
)

# -----------------------
# 5) Intersect grid ∩ residential union
# -----------------------
print("Spatial filter: grid ∩ residential union...")
mask_home = grid.geometry.intersects(res_union)
home = grid.loc[mask_home, ["h3"]].copy()

# flags (useful for thesis tables)
home["home_mode"] = HOME_MODE

# optional: classify *why* a cell is home (building vs landuse)
# (cheap: just intersect with unions)
bld_union = _union(bld_res.geometry) if has_bld else None
lu_union  = _union(lu_res.geometry) if has_lu else None

home["has_res_building"] = False
home["has_res_landuse"] = False

if bld_union is not None:
    home.loc[:, "has_res_building"] = grid.loc[mask_home, "geometry"].intersects(bld_union).to_numpy()
if lu_union is not None:
    home.loc[:, "has_res_landuse"]  = grid.loc[mask_home, "geometry"].intersects(lu_union).to_numpy()

# optional: count residential buildings per home cell (can be slower)
if HOME_ADD_COUNTS and has_bld:
    print("Counting residential buildings per home cell (HOME_ADD_COUNTS=1)...")
    # join centroids of res buildings to home grid to count
    bld_pts = bld_res.to_crs(32632).copy()
    bld_pts["geometry"] = bld_pts.geometry.centroid
    bld_pts = bld_pts.to_crs(4326)

    home_grid = grid.loc[mask_home, ["h3", "geometry"]].copy()
    j = gpd.sjoin(bld_pts[["geometry"]], home_grid, predicate="within", how="left")
    counts = j.groupby("h3").size()
    home["n_res_buildings"] = home["h3"].map(counts).fillna(0).astype(int)
else:
    home["n_res_buildings"] = pd.NA

# -----------------------
# 6) Save
# -----------------------
out_path = out("home_cells.parquet")
home.to_parquet(out_path, index=False)

print(f"Saved -> {out_path}")
print("home cells:", len(home), "| total grid:", len(grid))
print(home.head(10).to_string(index=False))