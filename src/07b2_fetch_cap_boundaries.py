"""
07b2_fetch_cap_boundaries.py
-----------------------------
Costruisce i confini geografici dei CAP del Comune di Bologna.

Strategia a due livelli:
  1. Overpass API diretta (no osmnx) — cerca boundary=postal_code relations
  2. Fallback Voronoi — geocodifica i centroidi CAP con Nominatim e
     costruisce poligoni di Voronoi clippati al confine comunale

Il metodo Voronoi è un'approssimazione accettabile per un'analisi a
livello di tesi: aree adiacenti con redditi simili producono errori
minimi nell'assegnazione H3→CAP.

Output (data_processed/):
  cap_boundaries_bologna.gpkg    — layer: cap_boundaries, CRS EPSG:4326
  cap_boundaries_bologna.csv     — attributi senza geometria

Uso:
  cd /path/to/tesi15m_bologna
  python src/07b2_fetch_cap_boundaries.py

  CAP_SHP=data_processed/cap_boundaries_bologna.gpkg python src/07c_join_equity_vars.py

Env override:
  OUT_DIR    — dove salvare (default: data_processed)
  IRPEF_PQ   — parquet IRPEF per lista CAP (default: data_processed/irpef_bologna_clean.parquet)
"""

import os
import time
import json
import warnings
import requests
import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.geometry import Polygon, MultiPolygon, Point, mapping
from shapely.ops import unary_union, voronoi_diagram
import pyproj

warnings.filterwarnings("ignore")

# ---------------------------------------------------------------
# CONFIG
# ---------------------------------------------------------------
OUT_DIR  = os.environ.get("OUT_DIR",  "data_processed")
IRPEF_PQ = os.environ.get("IRPEF_PQ", os.path.join("data_processed", "irpef_bologna_clean.parquet"))

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
HEADERS = {"User-Agent": "tesi15m_bologna/1.0 (research thesis)"}

# Bounding box del Comune di Bologna (con margine)
BOLOGNA_BBOX = (44.42, 11.22, 44.57, 11.47)  # (south, west, north, east)

os.makedirs(OUT_DIR, exist_ok=True)
OUT_GPKG = os.path.join(OUT_DIR, "cap_boundaries_bologna.gpkg")
OUT_CSV  = os.path.join(OUT_DIR, "cap_boundaries_bologna.csv")

# ---------------------------------------------------------------
# LISTA CAP
# ---------------------------------------------------------------
BOLOGNA_CAPS_FALLBACK = [
    "40121","40122","40123","40124","40125","40126","40127","40128","40129",
    "40131","40132","40133","40134","40135","40136","40137","40138","40139","40141",
]

if os.path.exists(IRPEF_PQ):
    irpef = pd.read_parquet(IRPEF_PQ)
    caps = sorted(irpef["cap"].dropna().astype(str).str.zfill(5).unique().tolist())
else:
    caps = BOLOGNA_CAPS_FALLBACK

print(f"CAP da processare ({len(caps)}): {caps}")

# ---------------------------------------------------------------
# METODO 1 — OVERPASS API DIRETTA (out geom)
# Scarica relazioni boundary=postal_code con geometria inclusa
# ---------------------------------------------------------------
def fetch_overpass_boundaries(caps, bbox):
    """
    Query Overpass con 'out geom' — restituisce la geometria embedded
    nel JSON senza dover fare un secondo passaggio su nodi/ways.
    """
    s, w, n, e = bbox
    cap_regex = "|".join(caps)
    query = f"""
[out:json][timeout:120];
(
  relation["boundary"="postal_code"]["postal_code"~"^({cap_regex})$"]({s},{w},{n},{e});
  way["boundary"="postal_code"]["postal_code"~"^({cap_regex})$"]({s},{w},{n},{e});
);
out geom;
"""
    print(f"\n[Metodo 1] Overpass boundary query...")
    try:
        resp = requests.post(OVERPASS_URL, data={"data": query},
                             headers=HEADERS, timeout=150)
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        print(f"  Overpass error: {e}")
        return {}

    results = {}
    for el in data.get("elements", []):
        cap = el.get("tags", {}).get("postal_code", "")
        if not cap or cap not in caps:
            continue

        geom = None
        if el["type"] == "relation":
            outer_rings = []
            for member in el.get("members", []):
                if member.get("role") in ("outer", "") and "geometry" in member:
                    coords = [(pt["lon"], pt["lat"]) for pt in member["geometry"]]
                    if len(coords) >= 3:
                        outer_rings.append(Polygon(coords))
            if outer_rings:
                geom = unary_union([p for p in outer_rings if p.is_valid])

        elif el["type"] == "way" and "geometry" in el:
            coords = [(pt["lon"], pt["lat"]) for pt in el["geometry"]]
            if len(coords) >= 3:
                poly = Polygon(coords)
                geom = poly if poly.is_valid else poly.buffer(0)

        if geom is not None and not geom.is_empty:
            results[cap] = geom
            print(f"  {cap}  OK  ({el['type']})")

    print(f"  Trovati: {len(results)}/{len(caps)} CAP via Overpass")
    return results

# ---------------------------------------------------------------
# METODO 2 — VORONOI SU CENTROIDI GEOCODIFICATI
# Per ogni CAP geocodifica un punto rappresentativo con Nominatim,
# poi costruisce tessellation di Voronoi clippata al confine comunale.
# ---------------------------------------------------------------
def geocode_cap_centroid(cap, city="Bologna", country="Italy"):
    """Restituisce (lon, lat) per il CAP dato via Nominatim."""
    params = {
        "q": f"{cap}, {city}, {country}",
        "format": "json",
        "limit": 1,
        "addressdetails": 0,
    }
    try:
        r = requests.get(NOMINATIM_URL, params=params,
                         headers=HEADERS, timeout=15)
        r.raise_for_status()
        results = r.json()
        if results:
            return float(results[0]["lon"]), float(results[0]["lat"])
    except Exception:
        pass
    return None

def get_bologna_boundary():
    """Scarica il confine del Comune di Bologna via Nominatim."""
    params = {
        "q": "Bologna, Italy",
        "format": "json",
        "polygon_geojson": 1,
        "limit": 1,
    }
    try:
        r = requests.get(NOMINATIM_URL, params=params,
                         headers=HEADERS, timeout=20)
        r.raise_for_status()
        data = r.json()
        if data and "geojson" in data[0]:
            gj = data[0]["geojson"]
            from shapely.geometry import shape
            return shape(gj)
    except Exception as e:
        print(f"  Fallback boundary: {e}")
    # Se fallisce, usa bounding box
    s, w, n, e = BOLOGNA_BBOX
    return Polygon([(w,s),(e,s),(e,n),(w,n),(w,s)])

def build_voronoi_boundaries(caps, city_boundary):
    """
    Geocodifica i centroidi CAP e costruisce Voronoi tessellation
    clippata al confine comunale.
    """
    print(f"\n[Metodo 2] Voronoi fallback — geocoding {len(caps)} CAP centroids...")

    centroids = {}
    for cap in caps:
        pt = geocode_cap_centroid(cap)
        time.sleep(1.1)  # rispetta Nominatim rate limit
        if pt:
            centroids[cap] = pt
            print(f"  {cap}  centroide: lon={pt[0]:.4f} lat={pt[1]:.4f}")
        else:
            print(f"  {cap}  geocoding FAIL")

    if len(centroids) < 2:
        print("  Troppo pochi centroidi — impossibile costruire Voronoi")
        return {}

    # Costruisci Voronoi con shapely
    from shapely.geometry import MultiPoint
    from shapely.ops import voronoi_diagram

    pts = MultiPoint([Point(lon, lat) for lon, lat in centroids.values()])
    # Estendi leggermente il boundary per evitare celle aperte ai bordi
    envelope = city_boundary.buffer(0.05)
    regions = voronoi_diagram(pts, envelope=envelope)

    # Assegna ogni regione Voronoi al CAP del centroide più vicino
    cap_list  = list(centroids.keys())
    cent_pts  = [Point(centroids[c]) for c in cap_list]

    results = {}
    for region in regions.geoms:
        # Trova il CAP più vicino al centro di questa regione
        rc = region.centroid
        dists = [rc.distance(p) for p in cent_pts]
        nearest_cap = cap_list[int(np.argmin(dists))]
        # Clippa al confine comunale
        clipped = region.intersection(city_boundary)
        if not clipped.is_empty:
            if nearest_cap in results:
                # Unisci se già presente (caso raro con Voronoi multipli)
                results[nearest_cap] = unary_union([results[nearest_cap], clipped])
            else:
                results[nearest_cap] = clipped

    print(f"  Voronoi completato: {len(results)}/{len(caps)} regioni")
    return results

# ---------------------------------------------------------------
# ESEGUI
# ---------------------------------------------------------------

# Prova prima Overpass
results = fetch_overpass_boundaries(caps, BOLOGNA_BBOX)

# Se Overpass ha trovato meno della metà, usa Voronoi per i restanti
missing = [c for c in caps if c not in results]
if missing:
    print(f"\n  CAP mancanti dopo Overpass ({len(missing)}): {missing}")
    print("  Recupero con Voronoi fallback...")
    city_boundary = get_bologna_boundary()
    time.sleep(1.0)
    voronoi_results = build_voronoi_boundaries(missing, city_boundary)
    results.update(voronoi_results)
    print(f"  Dopo Voronoi: {len(results)}/{len(caps)} CAP coperti")

# ---------------------------------------------------------------
# COSTRUISCI GEODATAFRAME
# ---------------------------------------------------------------
if not results:
    raise RuntimeError("Nessun confine CAP costruito. Controlla connessione internet.")

records = [{"cap": cap, "geometry": geom} for cap, geom in results.items()]
gdf = gpd.GeoDataFrame(records, crs="EPSG:4326").sort_values("cap").reset_index(drop=True)

# Fix geometrie invalide
invalid = ~gdf.geometry.is_valid
if invalid.any():
    gdf.loc[invalid, "geometry"] = gdf.loc[invalid, "geometry"].buffer(0)
    print(f"Geometrie riparate: {invalid.sum()}")

# Calcola area
gdf_proj = gdf.to_crs("EPSG:32632")
gdf["area_km2"] = (gdf_proj.geometry.area / 1e6).round(2)

# ---------------------------------------------------------------
# RIEPILOGO
# ---------------------------------------------------------------
print(f"\n{'='*55}")
print(f"  CAP con confine: {len(gdf)}/{len(caps)}")
print(f"\n  Estensione geografica per CAP:")
for _, r in gdf[["cap","area_km2"]].iterrows():
    flag = " ← anomalo?" if r["area_km2"] < 0.2 or r["area_km2"] > 40 else ""
    print(f"    {r['cap']}  {r['area_km2']:>6.2f} km²{flag}")

missing_final = [c for c in caps if c not in gdf["cap"].values]
if missing_final:
    print(f"\n  CAP ancora mancanti: {missing_final}")
    print("  → questi CAP produrranno NaN nel join IRPEF (accettabile)")

# ---------------------------------------------------------------
# SALVATAGGIO
# ---------------------------------------------------------------
gdf.to_file(OUT_GPKG, layer="cap_boundaries", driver="GPKG")
gdf.drop(columns=["geometry"]).to_csv(OUT_CSV, index=False)

print(f"\nSalvato: {OUT_GPKG}  (layer: cap_boundaries)")
print(f"Salvato: {OUT_CSV}")
print()
print("Prossimo step:")
print(f"  CAP_SHP={OUT_GPKG} python src/07c_join_equity_vars.py")
print("Done.")
