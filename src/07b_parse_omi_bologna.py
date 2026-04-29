"""
07b_parse_omi_bologna.py
------------------------
Legge il file KML OMI del Comune di Bologna (Agenzia delle Entrate)
ed estrae le zone OMI come GeoDataFrame, arricchite con:
  - codice zona (es. "D8", "R1", "B2")
  - tipo zona (B=Centro, D=Semicentrale, R=Residenziale, P=Periferica, S=Suburbana)
  - semestre di riferimento

Output (data_processed/):
  omi_zones_bologna.gpkg      — GeoPackage (layer: omi_zones), CRS EPSG:4326
  omi_zones_bologna.csv       — tabella attributi senza geometria

Uso:
  cd /path/to/tesi15m_bologna
  python src/07b_parse_omi_bologna.py

Env override:
  OMI_KML   — percorso del KML (default: percorso standard Provincia)
  OUT_DIR   — dove salvare (default: data_processed)
"""

import os
import re
import xml.etree.ElementTree as ET

import pandas as pd
import geopandas as gpd
from shapely.geometry import Polygon, MultiPolygon

# ---------------------------------------------------------------
# CONFIG
# ---------------------------------------------------------------
OMI_KML = os.environ.get(
    "OMI_KML",
    os.path.join("Provincia di BOLOGNA 20252", "A944 - Comune di BOLOGNA 2025-2.kml"),
)
OUT_DIR = os.environ.get("OUT_DIR", "data_processed")

os.makedirs(OUT_DIR, exist_ok=True)

OUT_GPKG = os.path.join(OUT_DIR, "omi_zones_bologna.gpkg")
OUT_CSV  = os.path.join(OUT_DIR, "omi_zones_bologna.csv")

def _require_file(p):
    if not os.path.exists(p):
        raise FileNotFoundError(f"File non trovato: {p}")

# ---------------------------------------------------------------
# CODICE ZONA → TIPO
# Classificazione standard OMI Agenzia delle Entrate
# ---------------------------------------------------------------
ZONE_TYPE_MAP = {
    "B": "Centro",          # Centro storico / posizione centrale
    "D": "Semicentrale",    # Zona semicentrale
    "R": "Residenziale",    # Zona residenziale
    "P": "Periferica",      # Zona periferica
    "S": "Suburbana",       # Zona suburbana / extraurbana vicina
    "E": "Extraurbana",     # Zona extraurbana
    "C": "Commerciale",     # Zona a prevalenza commerciale
}

def zone_type(code: str) -> str:
    if not code:
        return "Sconosciuto"
    prefix = re.match(r"^[A-Za-z]+", code)
    if prefix:
        return ZONE_TYPE_MAP.get(prefix.group(0).upper(), "Altro")
    return "Altro"

# ---------------------------------------------------------------
# NAMESPACE KML
# ---------------------------------------------------------------
NS = {"kml": "http://www.opengis.net/kml/2.2"}

def strip_ns(tag: str) -> str:
    """Rimuove il namespace da un tag XML."""
    return re.sub(r"\{[^}]*\}", "", tag)

# ---------------------------------------------------------------
# PARSE KML
# ---------------------------------------------------------------
print(f"Lettura KML: {OMI_KML}")
_require_file(OMI_KML)

tree = ET.parse(OMI_KML)
root = tree.getroot()

# estrai nome documento (header di meta-info)
doc_name_el = root.find(".//kml:Document/kml:name", NS)
doc_name = doc_name_el.text.strip() if doc_name_el is not None else ""
print(f"  Documento: {doc_name}")

# Estrai semestre dal nome del file (es. "A944 - Comune di BOLOGNA 2025-2.kml" → "2025-2")
# oppure dal nome del documento interno ("...Anno/Semestre 2025/2...")
m_sem = re.search(r"(\d{4})[/_\-](\d)\b", os.path.basename(OMI_KML))
if not m_sem:
    m_sem = re.search(r"(\d{4})\s*/\s*(\d)", doc_name)
omi_semester = f"{m_sem.group(1)}-{m_sem.group(2)}" if m_sem else None
print(f"  Semestre OMI: {omi_semester}")

# ---------------------------------------------------------------
# ITERA SU TUTTI I PLACEMARK
# ---------------------------------------------------------------
records = []

def coords_text_to_polygon(coords_text: str):
    """Converte il testo <coordinates> KML in un Polygon shapely.
    Formato KML: lon,lat,alt lon,lat,alt ...  (separatori: spazio/newline/tab)
    """
    pts = []
    for token in coords_text.strip().split():
        parts = token.split(",")
        if len(parts) >= 2:
            try:
                lon, lat = float(parts[0]), float(parts[1])
                pts.append((lon, lat))
            except ValueError:
                continue
    if len(pts) < 3:
        return None
    return Polygon(pts)

def extract_zone_code(name_text: str) -> str:
    """
    Estrae il codice zona dal nome del Placemark.
    Es. "BOLOGNA - Zona OMI D8" -> "D8"
    """
    m = re.search(r"Zona\s+OMI\s+([A-Z0-9]+)", name_text, re.IGNORECASE)
    return m.group(1).upper() if m else ""

# Namespace-agnostic search (il KML usa namespace kml:)
for pm in root.iter():
    if strip_ns(pm.tag) != "Placemark":
        continue

    # nome
    name_el = pm.find("kml:name", NS)
    name = name_el.text.strip() if name_el is not None else ""

    # se non sembra una zona OMI, salta
    if "Zona OMI" not in name:
        continue

    zone_code = extract_zone_code(name)

    # geometria: può essere Polygon o MultiGeometry
    polys = []
    for coords_el in pm.iter():
        if strip_ns(coords_el.tag) == "coordinates":
            p = coords_text_to_polygon(coords_el.text or "")
            if p is not None and p.is_valid:
                polys.append(p)

    if not polys:
        print(f"  WARN: nessuna geometria valida per '{name}' — skip")
        continue

    geom = polys[0] if len(polys) == 1 else MultiPolygon(polys)

    records.append({
        "omi_zone_code": zone_code,
        "omi_zone_type": zone_type(zone_code),
        "omi_semester":  omi_semester,
        "name":          name,
        "geometry":      geom,
    })

print(f"  Placemark OMI trovati: {len(records)}")

if not records:
    raise RuntimeError("Nessuna zona OMI estratta. Verifica il formato del KML.")

# ---------------------------------------------------------------
# GEODATAFRAME + PULIZIA
# ---------------------------------------------------------------
gdf = gpd.GeoDataFrame(records, crs="EPSG:4326")

# rimuovi geometrie nulle o vuote
before = len(gdf)
gdf = gdf[gdf.geometry.notnull() & ~gdf.geometry.is_empty].copy()
print(f"  Zone valide dopo filtraggio geometrie: {len(gdf)} (rimosse: {before - len(gdf)})")

# Fix geometrie non-valid (buffer(0))
invalid = ~gdf.geometry.is_valid
if invalid.any():
    gdf.loc[invalid, "geometry"] = gdf.loc[invalid, "geometry"].buffer(0)
    print(f"  Geometrie riparate con buffer(0): {invalid.sum()}")

gdf = gdf.sort_values("omi_zone_code").reset_index(drop=True)

# ---------------------------------------------------------------
# SALVATAGGIO
# ---------------------------------------------------------------
gdf.to_file(OUT_GPKG, layer="omi_zones", driver="GPKG")
gdf.drop(columns="geometry").to_csv(OUT_CSV, index=False)

# ---------------------------------------------------------------
# RIEPILOGO
# ---------------------------------------------------------------
print(f"\n{'='*55}")
print(f"  Zone OMI estratte  : {len(gdf)}")
print(f"\n  Distribuzione per tipo:")
type_counts = gdf["omi_zone_type"].value_counts()
for t, n in type_counts.items():
    codes = sorted(gdf.loc[gdf["omi_zone_type"] == t, "omi_zone_code"].tolist())
    print(f"    {t:<16} n={n:>3}  codici: {', '.join(codes)}")

print(f"\nSalvato: {OUT_GPKG}  (layer: omi_zones)")
print(f"Salvato: {OUT_CSV}")
print("Done.")
