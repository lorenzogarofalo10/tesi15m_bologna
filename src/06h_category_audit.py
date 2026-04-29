import os
import pandas as pd
import geopandas as gpd
import osmnx as ox
from pyrosm import OSM

from taxonomy_bologna import CATEGORIES

# -----------------------
# ENV / Params
# -----------------------
RUN_TAG  = os.environ.get("RUN_TAG", "bologna_res9_v1_home_incl")
CAT_NAME = os.environ.get("CAT_NAME", "Healthcare")  # <- set this
CITY     = os.environ.get("CITY", "Bologna, Italy")
PBF_PATH = os.environ.get("PBF_PATH", "data_raw/nord-est-latest.osm.pbf")
OUT_DIR  = os.environ.get("OUT_DIR", "outputs_step6")
TOPN     = int(os.environ.get("TOPN", "150"))

os.makedirs(OUT_DIR, exist_ok=True)

# -----------------------
# Helpers
# -----------------------
KEYS = ["amenity","shop","office","craft","service","healthcare","tourism","leisure","public_transport","railway","highway","landuse","natural"]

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

# Build global mapped sets for a "mapped somewhere else?" flag
GLOBAL = {k: set() for k in KEYS}
for _cat, rules in CATEGORIES.items():
    for k in KEYS:
        if k in rules:
            GLOBAL[k] |= set(rules[k])
    # ignore special civic place_of_worship marker here

def is_in_category(row) -> bool:
    rules = CATEGORIES.get(CAT_NAME, {})
    if not rules:
        return False
    for k, allowed in rules.items():
        if k not in row:
            continue
        v = row.get(k)
        if v is None:
            continue
        # special: wildcard (rare in your setup)
        if "*" in allowed:
            return True
        if str(v) in allowed:
            return True
    return False

# -----------------------
# Run
# -----------------------
print("RUN_TAG:", RUN_TAG)
print("CAT_NAME:", CAT_NAME)
print("CITY:", CITY)
print("PBF_PATH:", PBF_PATH)
print("OUT_DIR:", OUT_DIR)

if CAT_NAME not in CATEGORIES:
    raise ValueError(f"CAT_NAME='{CAT_NAME}' not found in taxonomy_bologna.CATEGORIES")

print("Loading city boundary...")
city_gdf = ox.geocode_to_gdf(CITY).to_crs(4326)
city_poly = city_gdf.geometry.iloc[0]

print("Reading OSM PBF (local) and extracting POIs (unfiltered)...")
osm = OSM(PBF_PATH, bounding_box=city_poly)

pois = osm.get_pois()  # unfiltered, then clip
if pois is None or len(pois) == 0:
    raise RuntimeError("No POIs returned by pyrosm.get_pois()")

pois = pois.to_crs(4326)
pois = pois[pois.geometry.notnull() & ~pois.geometry.is_empty].copy()
pois = pois[pois.intersects(city_poly)].copy()

print("POIs rows (clipped):", len(pois))
avail_cols = [c for c in KEYS if c in pois.columns]
print("Columns available:", avail_cols)

print(f"Computing which POIs match '{CAT_NAME}' (current taxonomy)...")
mask_cat = pois.apply(is_in_category, axis=1)
pois_cat = pois[mask_cat].copy()
pois_non = pois[~mask_cat].copy()

print(f"{CAT_NAME} POIs (matched):", len(pois_cat))
print("Other POIs:", len(pois_non))

# -----------------------
# Output 1: what currently feeds this category
# -----------------------
out1 = os.path.join(OUT_DIR, f"{RUN_TAG}__{CAT_NAME.lower().replace(' ', '_')}__what_feeds.csv")
rows = []
rules = CATEGORIES.get(CAT_NAME, {})

for key in KEYS:
    if key not in rules:
        continue
    if key in pois_cat.columns:
        t = vc(pois_cat[key], topn=TOPN)
        if len(t):
            t["key"] = key
            rows.append(t)

feed = pd.concat(rows, ignore_index=True)[["key","value","n"]] if rows else pd.DataFrame(columns=["key","value","n"])
feed.to_csv(out1, index=False)
print("Saved:", out1)

# -----------------------
# Output 2: frequent values NOT captured by this category
# For each key used by this category, show top values among NON-category POIs
# and whether each value is mapped somewhere else in taxonomy.
# -----------------------
out2 = os.path.join(OUT_DIR, f"{RUN_TAG}__{CAT_NAME.lower().replace(' ', '_')}__unmapped_top_values.csv")
rows2 = []

for key in rules.keys():
    if key not in pois_non.columns:
        continue
    t = vc(pois_non[key], topn=TOPN)
    if len(t) == 0:
        continue
    t["key"] = key
    t["is_mapped_somewhere_in_taxonomy"] = t["value"].isin(GLOBAL.get(key, set()))
    rows2.append(t[["key","value","n","is_mapped_somewhere_in_taxonomy"]])

unmapped = pd.concat(rows2, ignore_index=True) if rows2 else pd.DataFrame(
    columns=["key","value","n","is_mapped_somewhere_in_taxonomy"]
)
unmapped.to_csv(out2, index=False)
print("Saved:", out2)

# -----------------------
# Markdown note
# -----------------------
md = os.path.join(OUT_DIR, f"{RUN_TAG}__{CAT_NAME.lower().replace(' ', '_')}__audit_note.md")
with open(md, "w", encoding="utf-8") as f:
    f.write(f"# Category audit — {CAT_NAME} ({RUN_TAG})\n\n")
    f.write(f"- POIs (clipped): {len(pois)}\n")
    f.write(f"- {CAT_NAME} matched by current taxonomy: {len(pois_cat)}\n\n")
    f.write("## Keys used in taxonomy\n")
    for k in rules.keys():
        f.write(f"- {k}: {len(set(rules[k]))} values\n")
    f.write("\n## Outputs\n")
    f.write(f"- what_feeds: `{out1}`\n")
    f.write(f"- unmapped_top_values: `{out2}`\n")

print("Saved:", md)
print("Done.")