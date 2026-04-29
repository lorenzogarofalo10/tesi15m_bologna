import os
import pandas as pd
import geopandas as gpd
from shapely.geometry import Polygon

import osmnx as ox
import h3


CITY = "Bologna, Italy"
H3_RES = 9
OUT_DIR = "data_processed"
os.makedirs(OUT_DIR, exist_ok=True)

print("Geocoding city boundary...")
city_gdf = ox.geocode_to_gdf(CITY)
city_poly = city_gdf.geometry.iloc[0]

# Tag ristretti SOLO a ciò che ci serve (molto più leggero per Overpass)
tags = {
    "amenity": [
        # dining
        "restaurant", "cafe", "bar", "pub", "fast_food", "food_court",
        # education
        "school", "kindergarten", "university", "college",
        # healthcare
        "hospital", "clinic", "doctors", "dentist", "pharmacy", "veterinary",
        # transport-ish
        "bus_station", "ferry_terminal", "taxi",
        # civic & religion
        "townhall", "courthouse", "police", "fire_station", "post_office",
        "embassy", "community_centre", "place_of_worship",
        # culture
        "theatre", "cinema", "library", "arts_centre",
        # groceries marker
        "marketplace",
        # services
        "bank", "atm", "bureau_de_change",
        # fitness
        "gym",
    ],
    "shop": [
        # groceries
        "supermarket", "convenience", "greengrocer", "bakery", "butcher", "deli",
        # services-ish
        "hairdresser", "beauty", "laundry", "dry_cleaning", "chemist", "copyshop",
    ],
    "leisure": ["fitness_centre", "sports_centre", "pitch", "swimming_pool", "stadium"],
    "tourism": ["museum", "gallery", "attraction"],
    "public_transport": ["platform", "stop_position", "station"],
    "railway": ["station", "halt", "tram_stop", "subway_entrance"],
}

# Impostazioni per rendere Overpass più stabile
ox.settings.use_cache = True
ox.settings.timeout = 300  # più tempo
ox.settings.max_query_area_size = 50_000_000  # forza split in sotto-poligoni (~50 km^2)

print("Downloading OSM features (this can take a bit)...")


# Retry con backoff (Overpass spesso chiude connessioni su query grandi)
import time
overpass_urls = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.openstreetmap.ru/api/interpreter",
    "https://overpass.nchc.org.tw/api/interpreter",
]

last_err = None
pois = None

for url in overpass_urls:
    ox.settings.overpass_url = url
    print(f"Trying Overpass endpoint: {url}")
    for attempt in range(1, 4):  # 3 tentativi per endpoint
        try:
            pois = ox.features_from_polygon(city_poly, tags)
            last_err = None
            break
        except Exception as e:
            last_err = e
            wait = 5 * attempt
            print(f"  Overpass error (attempt {attempt}/3): {type(e).__name__}. Retrying in {wait}s...")
            time.sleep(wait)
    if pois is not None:
        break

if pois is None:
    raise last_err


pois = pois.reset_index()
pois = gpd.GeoDataFrame(pois, geometry="geometry", crs=city_gdf.crs)
pois = pois[~pois.geometry.is_empty & pois.geometry.notnull()].copy()

pois["geom_point"] = pois.geometry.centroid
pois = pois.set_geometry("geom_point")


def map_category(row):
    amenity = row.get("amenity", None)
    shop = row.get("shop", None)
    leisure = row.get("leisure", None)
    tourism = row.get("tourism", None)
    public_transport = row.get("public_transport", None)
    railway = row.get("railway", None)
    office = row.get("office", None)
    healthcare = row.get("healthcare", None)
    religion = row.get("religion", None)

    if public_transport in {"platform", "stop_position", "station"}:
        return "Transport"
    if railway in {"station", "halt", "tram_stop", "subway_entrance"}:
        return "Transport"
    if amenity in {"bus_station", "ferry_terminal", "taxi"}:
        return "Transport"

    if shop in {"supermarket", "convenience", "greengrocer", "bakery", "butcher", "deli"}:
        return "Groceries"
    if amenity in {"marketplace"}:
        return "Groceries"

    if amenity in {"hospital", "clinic", "doctors", "dentist", "pharmacy", "veterinary"}:
        return "Healthcare"
    if healthcare is not None:
        return "Healthcare"

    if amenity in {"school", "kindergarten", "university", "college"}:
        return "Education"

    if amenity in {"restaurant", "cafe", "bar", "pub", "fast_food", "food_court"}:
        return "Dining"

    if leisure in {"fitness_centre", "sports_centre", "pitch", "swimming_pool", "stadium"}:
        return "Fitness"
    if amenity in {"gym"}:
        return "Fitness"

    if tourism in {"museum", "gallery", "attraction"}:
        return "Culture"
    if amenity in {"theatre", "cinema", "library", "arts_centre"}:
        return "Culture"

    if amenity in {"townhall", "courthouse", "police", "fire_station", "post_office", "embassy", "community_centre"}:
        return "Civic & religion"
    if amenity in {"place_of_worship"} or religion is not None:
        return "Civic & religion"

    if amenity in {"bank", "atm", "bureau_de_change"}:
        return "Services"
    if shop in {"hairdresser", "beauty", "laundry", "dry_cleaning", "chemist", "copyshop"}:
        return "Services"
    if office is not None:
        return "Services"

    if shop is not None:
        return "Retail"

    return None


print("Mapping POIs to categories...")
pois["category"] = pois.apply(map_category, axis=1)
pois = pois[pois["category"].notnull()].copy()

keep_cols = ["osmid", "name", "category", "geometry"]
for c in keep_cols:
    if c not in pois.columns:
        pois[c] = None
pois = pois[keep_cols].copy()

print(f"Assigning POIs to H3 res={H3_RES} ...")
pois = pois.to_crs(epsg=4326)

def point_to_h3(geom):
    return h3.geo_to_h3(geom.y, geom.x, H3_RES)

pois["h3"] = pois.geometry.apply(point_to_h3)

cell_cat = (
    pois.groupby("h3")["category"]
    .apply(lambda s: sorted(set(s.tolist())))
    .reset_index()
)
cell_cat["n_categories"] = cell_cat["category"].apply(len)

print("Building H3 cell geometries...")
def h3_to_shapely(h):
    coords = h3.h3_to_geo_boundary(h, geo_json=True)
    return Polygon(coords)

cells_gdf = gpd.GeoDataFrame(
    cell_cat,
    geometry=cell_cat["h3"].apply(h3_to_shapely),
    crs="EPSG:4326"
)

pois_out = os.path.join(OUT_DIR, "bologna_pois.gpkg")
cells_out = os.path.join(OUT_DIR, "bologna_h3_cells.gpkg")
table_out = os.path.join(OUT_DIR, "bologna_cell_categories.parquet")

print(f"Saving POIs -> {pois_out}")
pois.to_file(pois_out, driver="GPKG")

print(f"Saving H3 cells -> {cells_out}")
cells_gdf.to_file(cells_out, driver="GPKG")

print(f"Saving table -> {table_out}")
cell_cat.to_parquet(table_out, index=False)

print("Done.")
print("Preview:")
print(cell_cat.sort_values("n_categories", ascending=False).head(10))
