import os
import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.geometry import Polygon
import h3

from pyrosm import OSM
import osmnx as ox

from config_bologna import CITY, H3_RES, RUN_TAG, out
from taxonomy_bologna import CATEGORIES


# -----------------------------
# H3 helpers (compat vecchio/nuovo)
# -----------------------------
def to_h3(lat, lon, res):
    if hasattr(h3, "geo_to_h3"):          # h3 v3
        return h3.geo_to_h3(lat, lon, res)
    else:                                # h3 v4+
        return h3.latlng_to_cell(lat, lon, res)

def cell_boundary_lonlat(h):
    """
    Ritorna sempre una lista di (lon, lat) pronta per shapely Polygon.
    """
    if hasattr(h3, "h3_to_geo_boundary"):  # h3 v3
        # con geo_json=True => (lon, lat)
        b = h3.h3_to_geo_boundary(h, geo_json=True)
        return [(pt[0], pt[1]) for pt in b]
    else:  # h3 v4
        # cell_to_boundary => (lat, lon)
        b = h3.cell_to_boundary(h)
        return [(lon, lat) for (lat, lon) in b]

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
    # shapely wants (lon, lat)
    if hasattr(h3, "h3_to_geo_boundary"):
        b = h3.h3_to_geo_boundary(h, geo_json=True)  # (lon, lat)
        return Polygon([(pt[0], pt[1]) for pt in b])
    else:
        b = h3.cell_to_boundary(h)  # [(lat, lon), ...]
        return Polygon([(lon, lat) for (lat, lon) in b])


# -----------------------------
# Taxonomy helpers
# -----------------------------
def collect_values(key: str) -> set:
    vals = set()
    for _cat, rules in CATEGORIES.items():
        if key in rules:
            vals |= set(rules[key])
    vals.discard("*")
    return vals

AMENITY = collect_values("amenity")
SHOP = collect_values("shop")
LEISURE_ALL = collect_values("leisure")
TOURISM = collect_values("tourism")
PUBLIC_TRANSPORT = collect_values("public_transport")
RAILWAY = collect_values("railway")
OFFICE = collect_values("office")
CRAFT = collect_values("craft")
HEALTHCARE = collect_values("healthcare")  # se nella tua taxonomy esiste

# extra utile (spesso bus stop è highway=bus_stop)
HIGHWAY = {"bus_stop"}


def map_category(row) -> str | None:
    """
    Matching generico: prima categoria che matcha vince.
    Ordine dict taxonomy = priorità.
    """
    amenity = row.get("amenity")
    shop = row.get("shop")
    leisure = row.get("leisure")
    tourism = row.get("tourism")
    public_transport = row.get("public_transport")
    railway = row.get("railway")
    office = row.get("office")
    craft = row.get("craft")
    healthcare = row.get("healthcare")
    highway = row.get("highway")
    religion = row.get("religion")

    # culto -> Civic services
    if amenity == "place_of_worship" or religion is not None:
        if "Civic services" in CATEGORIES:
            return "Civic services"

    # bus_stop come transport
    if highway in HIGHWAY:
        return "Transport"

    for cat, rules in CATEGORIES.items():
        ok = False

        if "amenity" in rules and amenity in rules["amenity"]:
            ok = True
        if "shop" in rules and shop in rules["shop"]:
            ok = True
        if "leisure" in rules and leisure in rules["leisure"]:
            ok = True
        if "tourism" in rules and tourism in rules["tourism"]:
            ok = True
        if "public_transport" in rules and public_transport in rules["public_transport"]:
            ok = True
        if "railway" in rules and railway in rules["railway"]:
            ok = True
        if "office" in rules and office in rules["office"]:
            ok = True
        if "craft" in rules and craft in rules["craft"]:
            ok = True
        if "healthcare" in rules and healthcare in rules["healthcare"]:
            ok = True

        if ok:
            return cat

    return None


# -----------------------------
# Run
# -----------------------------
print(f"RUN_TAG: {RUN_TAG} | H3_RES: {H3_RES}")

print("Loading Bologna boundary...")
city_gdf = ox.geocode_to_gdf(CITY).to_crs(epsg=4326)
city_poly = city_gdf.geometry.iloc[0]

PBF_PATH = "data_raw/nord-est-latest.osm.pbf"
print("Reading OSM PBF (local, no internet)...")
osm = OSM(PBF_PATH, bounding_box=city_poly)

# -----------------------------
# 0) Parks & green rules (from taxonomy)
# -----------------------------
GREEN_RULES = CATEGORIES.get("Parks & green", {})
GREEN_LEISURE = set(GREEN_RULES.get("leisure", []))
GREEN_LANDUSE = set(GREEN_RULES.get("landuse", []))
GREEN_NATURAL = set(GREEN_RULES.get("natural", []))

# IMPORTANT: se gestiamo il verde come area, NON vogliamo che leisure=park ecc entri come POI puntuale.
LEISURE_POI = set(LEISURE_ALL) - set(GREEN_LEISURE)

# soglie per definire "verde presente" in cella
GREEN_MIN_AREA_M2 = 5000     # 5k m²
GREEN_MIN_FRAC = 0.05        # oppure 5% area cella


# -----------------------------
# 1) POIs puntuali (amenity/shop/leisure/tourism/transport/office/craft/healthcare)
# -----------------------------
print("Extracting POIs (points/POI-like) from PBF...")
poi_filter = {}

if AMENITY:
    poi_filter["amenity"] = list(AMENITY | {"place_of_worship"})  # include culto
if SHOP:
    poi_filter["shop"] = list(SHOP)
if LEISURE_POI:
    poi_filter["leisure"] = list(LEISURE_POI)
if TOURISM:
    poi_filter["tourism"] = list(TOURISM)
if PUBLIC_TRANSPORT:
    poi_filter["public_transport"] = list(PUBLIC_TRANSPORT)
if RAILWAY:
    poi_filter["railway"] = list(RAILWAY)
if OFFICE:
    poi_filter["office"] = list(OFFICE)
if CRAFT:
    poi_filter["craft"] = list(CRAFT)
if HEALTHCARE:
    poi_filter["healthcare"] = list(HEALTHCARE)
poi_filter["highway"] = list(HIGHWAY)

pois = osm.get_pois(custom_filter=poi_filter)

if pois is None or len(pois) == 0:
    raise RuntimeError("No POIs extracted. Check boundary/PBF path or taxonomy filters.")

pois = pois.to_crs(epsg=4326)
pois = pois[pois.intersects(city_poly)].copy()

pois["category"] = pois.apply(map_category, axis=1)
pois = pois[pois["category"].notnull()].copy()

# Converti geometrie non-point a punti (centroidi) in CRS metrico
pois = pois.to_crs(epsg=32632)          # UTM 32N
pois["geometry"] = pois.geometry.centroid
pois = pois.to_crs(epsg=4326)
pois = pois[pois.intersects(city_poly)].copy()

if "name" not in pois.columns:
    pois["name"] = None

pois["source"] = "poi_point"

# sempre definire green_pois, anche se non troviamo verde
green_pois = gpd.GeoDataFrame(
    columns=["name","category","source","green_area_m2","green_frac","geometry","h3"],
    geometry="geometry",
    crs="EPSG:4326",
)


# -----------------------------
# 2) Parks & green as AREA per H3 cell (NOT as POI centroids)
#    - filtra bene i layer
#    - union per evitare overlap/double counting
#    - area per cella via intersection con union
#    - "fruibile": filtra access/foot/fee solo quando ESPLICITI
# -----------------------------
print("Extracting green polygons (for area-based Parks & green)...")

GREEN_MODE = os.environ.get("GREEN_MODE", "leisure_only")  # leisure_only | leisure_plus | full
GREEN_POLY_MIN_AREA_M2 = float(os.environ.get("GREEN_POLY_MIN_AREA_M2", "1500"))  # scarta micro-poligoni
GREEN_HUGE_FRAC = float(os.environ.get("GREEN_HUGE_FRAC", "0.05"))  # scarta poligoni > X% area città

# soglie "verde presente" per cella
GREEN_MIN_AREA_M2 = float(os.environ.get("GREEN_MIN_AREA_M2", "5000"))  # 0.5 ha baseline
GREEN_MIN_FRAC    = float(os.environ.get("GREEN_MIN_FRAC", "0.05"))     # frazione cella

# fruibilità: scarta SOLO se esplicito
BAD_ACCESS = {"private", "no"}
BAD_FOOT   = {"private", "no"}
BAD_FEE    = {"yes"}  # opzionale; se vuoi NON escludere, metti GREEN_FILTER_FEE=0
FILTER_FEE = os.environ.get("GREEN_FILTER_FEE", "1").strip() not in ("0", "false", "False")

parts_green = []

def _norm_osm_field(x):
    """
    Normalizza tag OSM (stringhe tipo 'private;permissive', 'no', ecc.)
    Restituisce set di token lower-case.
    """
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return set()
    if not isinstance(x, str):
        x = str(x)
    tokens = []
    for t in x.replace(",", ";").split(";"):
        t = t.strip().lower()
        if t:
            tokens.append(t)
    return set(tokens)

def _is_bad(row, col, bad_set):
    if col not in row or pd.isna(row[col]):
        return False
    tokens = _norm_osm_field(row[col])
    return any(t in bad_set for t in tokens)

def _clean_polys(gdf, src):
    if gdf is None or len(gdf) == 0:
        return None

    gdf = gdf.to_crs(4326)
    gdf = gdf[gdf.geometry.notnull() & ~gdf.geometry.is_empty].copy()
    gdf = gdf[gdf.geometry.geom_type.isin(["Polygon", "MultiPolygon"])].copy()
    if len(gdf) == 0:
        return None

    # fruibile: scarta solo se access/foot/fee esplicitano non-accessibilità
    # (se il campo non c'è o è None -> non filtro)
    if "access" in gdf.columns:
        mask_bad = gdf.apply(lambda r: _is_bad(r, "access", BAD_ACCESS), axis=1)
        gdf = gdf[~mask_bad].copy()
    if "foot" in gdf.columns:
        mask_bad = gdf.apply(lambda r: _is_bad(r, "foot", BAD_FOOT), axis=1)
        gdf = gdf[~mask_bad].copy()
    if FILTER_FEE and "fee" in gdf.columns:
        mask_bad = gdf.apply(lambda r: _is_bad(r, "fee", BAD_FEE), axis=1)
        gdf = gdf[~mask_bad].copy()

    gdf["src"] = src
    return gdf

# --- leisure green polygons (sempre, se presenti in taxonomy)
if GREEN_LEISURE:
    g_leis = osm.get_pois(custom_filter={"leisure": list(GREEN_LEISURE)})
    g_leis = _clean_polys(g_leis, "leisure")
    if g_leis is not None and len(g_leis):
        keep = ["geometry","src"] + [c for c in ["leisure","access","foot","fee"] if c in g_leis.columns]
        parts_green.append(g_leis[keep])

# --- opzionali: landuse/natural SOLO se richiesto dal mode
if GREEN_MODE in ("leisure_plus", "full"):
    if GREEN_LANDUSE:
        lu = osm.get_landuse(custom_filter={"landuse": list(GREEN_LANDUSE)})
        lu = _clean_polys(lu, "landuse")
        if lu is not None and len(lu):
            keep = ["geometry","src"] + [c for c in ["landuse","access","foot","fee"] if c in lu.columns]
            parts_green.append(lu[keep])

    if GREEN_NATURAL:
        nat = osm.get_natural(custom_filter={"natural": list(GREEN_NATURAL)})
        nat = _clean_polys(nat, "natural")
        if nat is not None and len(nat):
            keep = ["geometry","src"] + [c for c in ["natural","access","foot","fee"] if c in nat.columns]
            parts_green.append(nat[keep])

if len(parts_green):
    green_polys = gpd.GeoDataFrame(pd.concat(parts_green, ignore_index=True), geometry="geometry", crs="EPSG:4326")
    green_polys = green_polys[green_polys.intersects(city_poly)].copy()
else:
    green_polys = gpd.GeoDataFrame(columns=["geometry"], geometry="geometry", crs="EPSG:4326")

print(f"GREEN_MODE={GREEN_MODE} | Green polygons kept (raw, after access/foot/fee filters): {len(green_polys)}")

# init output green_pois (sempre definito)
green_pois = gpd.GeoDataFrame(
    columns=["name","category","source","green_area_m2","green_frac","geometry","h3"],
    geometry="geometry",
    crs="EPSG:4326"
)

# Se non ci sono poligoni verdi, stop qui (non serve costruire full grid)
if len(green_polys) == 0:
    print("No green polygons -> skipping green-area per cell.")
else:
    # --- build FULL grid (per area per cell) SOLO se serve
    print("Building FULL H3 grid for green-area computation...")
    full_cells = sorted(list(polygon_to_cells(city_poly, H3_RES)))
    grid = gpd.GeoDataFrame(
        {"h3": [str(h) for h in full_cells]},
        geometry=[cell_to_polygon_lonlat(h) for h in full_cells],
        crs="EPSG:4326",
    )

    grid_m = grid.to_crs(epsg=32632)
    grid_m["cell_area_m2"] = grid_m.geometry.area

    green_m = green_polys.to_crs(epsg=32632).copy()

    # fix geometrie (robusto)
    green_m["geometry"] = green_m.geometry.buffer(0)
    green_m = green_m[green_m.geometry.notnull() & ~green_m.geometry.is_empty].copy()

    # aree poligoni e filtri dimensione
    green_m["poly_area_m2"] = green_m.geometry.area
    green_m = green_m[green_m["poly_area_m2"] >= GREEN_POLY_MIN_AREA_M2].copy()

    city_area_m2 = city_gdf.to_crs(epsg=32632).geometry.iloc[0].area
    huge_thr = GREEN_HUGE_FRAC * city_area_m2
    before = len(green_m)
    green_m = green_m[green_m["poly_area_m2"] <= huge_thr].copy()
    print(f"Green polygons kept (after min-area + huge-filter): {before} -> {len(green_m)} | huge_thr={huge_thr:.0f} m2")

    if len(green_m) == 0:
        print("All green polygons removed by min/huge filters -> no green cells.")
    else:
        # debug top-8 by area
        dbg_cols = ["poly_area_m2"]
        for c in ["leisure","landuse","natural","access","foot","fee","src"]:
            if c in green_m.columns:
                dbg_cols.append(c)
        print("\nTop-8 green polygons by area (m2):")
        print(green_m.sort_values("poly_area_m2", ascending=False)[dbg_cols].head(8).to_string(index=False))

        # UNION (no double counting)
        if hasattr(green_m.geometry, "union_all"):
            union_geom = green_m.geometry.union_all()
        else:
            union_geom = green_m.unary_union

        # area per cell (intersection con union)
        grid_m["green_area_m2"] = 0.0
        mask = grid_m.geometry.intersects(union_geom)
        if mask.any():
            inter_geom = grid_m.loc[mask, "geometry"].intersection(union_geom)
            # (opzionale) ripulisci intersezioni straniere
            # inter_geom = inter_geom.buffer(0)
            grid_m.loc[mask, "green_area_m2"] = inter_geom.area

        grid_m["green_frac"] = grid_m["green_area_m2"] / grid_m["cell_area_m2"]
        # log quantili per sanity check
        qs = grid_m["green_frac"].quantile([0.5, 0.75, 0.9, 0.95, 0.99]).to_dict()
        qs = {float(k): float(v) for k, v in qs.items()}
        print(f"green_frac quantiles: {qs}")

        grid_m["has_green"] = (grid_m["green_area_m2"] >= GREEN_MIN_AREA_M2) | (grid_m["green_frac"] >= GREEN_MIN_FRAC)
        green_cells = grid_m[grid_m["has_green"]].copy()
        print(f"Green cells (area-based): {len(green_cells)} / {len(grid_m)} | baseline={GREEN_MIN_AREA_M2:.0f}m2 OR frac>={GREEN_MIN_FRAC}")

        # pseudo-POI per green cell (non influenza freq_proxy se in 03c escludi source=green_area_cell)
        if len(green_cells):
            pts = green_cells.copy()
            pts["geometry"] = pts.geometry.centroid
            pts = pts.to_crs(epsg=4326)

            pts["category"] = "Parks & green"
            pts["source"] = "green_area_cell"
            pts["name"] = None

            green_pois = pts[["name","category","source","green_area_m2","green_frac","geometry","h3"]].copy()
            green_pois = gpd.GeoDataFrame(green_pois, geometry="geometry", crs="EPSG:4326")

# -----------------------------
# 3) H3 assignment for POIs + append green pseudo-POIs
# -----------------------------
print(f"Assigning POIs to H3 res={H3_RES} ...")
pois["h3"] = pois.geometry.apply(lambda g: to_h3(g.y, g.x, H3_RES))

pois["green_area_m2"] = np.nan
pois["green_frac"] = np.nan

# append green (already has h3)
if len(green_pois):
    pois = pd.concat([pois, green_pois], ignore_index=True)
    pois = gpd.GeoDataFrame(pois, geometry="geometry", crs="EPSG:4326")

# -----------------------------
# 4) Aggregazione categorie per cella
# -----------------------------
cell_cat = (
    pois.groupby("h3")["category"]
    .apply(lambda s: sorted(set(s.tolist())))
    .reset_index()
)
cell_cat["n_categories"] = cell_cat["category"].apply(len)

print("Building H3 cell geometries (only cells with >=1 category)...")
cells_gdf = gpd.GeoDataFrame(
    cell_cat,
    geometry=cell_cat["h3"].apply(lambda hh: Polygon(cell_boundary_lonlat(hh))),
    crs="EPSG:4326"
)

# -----------------------------
# 5) Save (RUN_TAG aware)
# -----------------------------
pois_out  = out("pois.gpkg")
cells_out = out("h3_cells.gpkg")
table_out = out("cell_categories.parquet")

print(f"Saving POIs -> {pois_out}")
keep_cols = ["name", "category", "source", "green_area_m2", "green_frac", "geometry", "h3"]
for c in keep_cols:
    if c not in pois.columns:
        pois[c] = None
pois[keep_cols].to_file(pois_out, driver="GPKG")

print(f"Saving H3 cells -> {cells_out}")
cells_gdf.to_file(cells_out, driver="GPKG")

print(f"Saving table -> {table_out}")
cell_cat.to_parquet(table_out, index=False)

print("Done.")
print("Preview (top 10 by n_categories):")
print(cell_cat.sort_values("n_categories", ascending=False).head(10).to_string(index=False))