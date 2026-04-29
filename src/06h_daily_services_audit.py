import os
import pandas as pd
import geopandas as gpd
import osmnx as ox
from pyrosm import OSM

from taxonomy_bologna import CATEGORIES

CITY = os.environ.get("CITY", "Bologna, Italy")
PBF_PATH = os.environ.get("PBF_PATH", "data_raw/nord-est-latest.osm.pbf")
OUT_DIR = os.environ.get("OUT_DIR", "outputs_step6")
os.makedirs(OUT_DIR, exist_ok=True)

RUN_TAG = os.environ.get("RUN_TAG", "bologna_res9_v1_home_incl")

# ---- helpers
def collect_values(cat_name: str, key: str) -> set:
    rules = CATEGORIES.get(cat_name, {})
    vals = set(rules.get(key, set()) or set())
    vals.discard("*")
    return vals

def vc(series: pd.Series, topn: int = 50) -> pd.DataFrame:
    if series is None or series.dropna().empty:
        return pd.DataFrame(columns=["value", "n"])
    s = series.dropna().astype(str)
    out = s.value_counts().head(topn).rename_axis("value").reset_index(name="n")
    return out

print("RUN_TAG:", RUN_TAG)
print("CITY:", CITY)
print("PBF_PATH:", PBF_PATH)

print("Loading Bologna boundary...")
city_gdf = ox.geocode_to_gdf(CITY).to_crs(4326)
city_poly = city_gdf.geometry.iloc[0]

print("Reading OSM PBF (local) and extracting POIs (unfiltered)...")
osm = OSM(PBF_PATH, bounding_box=city_poly)
pois = osm.get_pois()  # unfiltered: Bologna isn't huge, should be manageable
if pois is None or len(pois) == 0:
    raise RuntimeError("No POIs returned by pyrosm.get_pois()")

pois = pois.to_crs(4326)
pois = pois[pois.geometry.notnull() & ~pois.geometry.is_empty].copy()
pois = pois[pois.intersects(city_poly)].copy()

print("POIs rows (clipped):", len(pois))
print("Columns available:", [c for c in ["amenity","shop","office","craft","service","healthcare","tourism","leisure"] if c in pois.columns])

# --- Current Daily services mapping (from taxonomy)
DS_AMENITY = collect_values("Daily services", "amenity")
DS_SHOP    = collect_values("Daily services", "shop")
DS_OFFICE  = collect_values("Daily services", "office")
DS_CRAFT   = collect_values("Daily services", "craft")

def is_daily_services(row) -> bool:
    a = str(row.get("amenity")) if row.get("amenity") is not None else None
    s = str(row.get("shop")) if row.get("shop") is not None else None
    o = str(row.get("office")) if row.get("office") is not None else None
    c = str(row.get("craft")) if row.get("craft") is not None else None

    if a and a in DS_AMENITY: return True
    if s and s in DS_SHOP: return True
    if o and o in DS_OFFICE: return True
    if c and c in DS_CRAFT: return True
    return False

print("Computing which POIs match Daily services (current taxonomy)...")
mask_ds = pois.apply(is_daily_services, axis=1)
pois_ds = pois[mask_ds].copy()
pois_non_ds = pois[~mask_ds].copy()

print("Daily services POIs (matched):", len(pois_ds))
print("Other POIs:", len(pois_non_ds))

# --- Outputs 1: what currently feeds Daily services
out1 = os.path.join(OUT_DIR, f"{RUN_TAG}__daily_services__what_feeds.csv")
rows = []

for key in ["amenity","shop","office","craft"]:
    if key in pois_ds.columns:
        t = vc(pois_ds[key], topn=100)
        t["key"] = key
        rows.append(t)

if rows:
    feed = pd.concat(rows, ignore_index=True)[["key","value","n"]]
else:
    feed = pd.DataFrame(columns=["key","value","n"])

feed.to_csv(out1, index=False)
print("Saved:", out1)

# --- Outputs 2: frequent values not captured by Daily services
# (useful to spot missing candidates, especially on amenity/shop/office/craft)
out2 = os.path.join(OUT_DIR, f"{RUN_TAG}__daily_services__unmapped_top_values.csv")
rows2 = []

# for each key, list top values among NON-DS POIs, and mark if that value is used elsewhere in taxonomy
# build global mapped sets for these keys (across ALL categories) to separate "unmapped overall" vs "mapped but to another category"
GLOBAL = {k: set() for k in ["amenity","shop","office","craft"]}
for cat, rules in CATEGORIES.items():
    for k in GLOBAL.keys():
        if k in rules:
            GLOBAL[k] |= set(rules[k])
    # special-case: Civic services has place_of_worship key; ignore here

for key in ["amenity","shop","office","craft"]:
    if key not in pois_non_ds.columns:
        continue
    t = vc(pois_non_ds[key], topn=150)
    if len(t) == 0:
        continue
    t["key"] = key
    t["is_mapped_somewhere_in_taxonomy"] = t["value"].isin(GLOBAL[key])
    # and whether it would be Daily services if added
    t["would_be_daily_services_if_added"] = False
    rows2.append(t[["key","value","n","is_mapped_somewhere_in_taxonomy","would_be_daily_services_if_added"]])

unmapped = pd.concat(rows2, ignore_index=True) if rows2 else pd.DataFrame(
    columns=["key","value","n","is_mapped_somewhere_in_taxonomy","would_be_daily_services_if_added"]
)
unmapped.to_csv(out2, index=False)
print("Saved:", out2)

# --- Quick markdown note
md = os.path.join(OUT_DIR, f"{RUN_TAG}__daily_services__audit_note.md")
with open(md, "w", encoding="utf-8") as f:
    f.write(f"# Daily services audit — {RUN_TAG}\n\n")
    f.write(f"- POIs (clipped): {len(pois)}\n")
    f.write(f"- Daily services matched by current taxonomy: {len(pois_ds)}\n\n")
    f.write("Outputs:\n")
    f.write(f"- what_feeds: {out1}\n")
    f.write(f"- unmapped_top_values: {out2}\n")
print("Saved:", md)
print("Done.")