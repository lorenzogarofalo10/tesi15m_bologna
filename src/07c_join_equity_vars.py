"""
07c_join_equity_vars.py
-----------------------
Aggancia le variabili di equity alle celle H3 home cells (Step 7).

Join 1 — OMI zones (geometry disponibile):
  Spatial join centroide H3 → zona OMI
  Aggiunge: omi_zone_code, omi_zone_type

Join 2 — IRPEF per CAP (geometry richiesta):
  Per fare questo join serve il confine dei CAP come shapefile/GeoJSON.
  Se il file non è presente, questo blocco viene saltato con warning,
  e viene stampato come scaricarlo (ISTAT Open Data).
  Aggiunge: cap, avg_reddito_compl, share_high_income, share_low_income

Variabili aggiuntive calcolate qui:
  dist_center_km  — distanza in km da Piazza Maggiore (EPSG:32632)
  dist_quintile   — quintile di dist_center_km (1=centro, 5=periferia)

Output (data_processed/):
  {RUN_TAG}_equity_joined.parquet   — celle home con variabili equity
  {RUN_TAG}_equity_joined.gpkg      — stessa cosa con geometria

Uso:
  cd /path/to/tesi15m_bologna
  python src/07c_join_equity_vars.py

  RUN_TAG=bologna_res9_v1_home_cons python src/07c_join_equity_vars.py

Env override:
  RUN_TAG    — tag del run principale (default: bologna_res9_v1_home_incl)
  DATA_DIR   — dove cercare i file intermedi (default: data_processed)
  OUT_DIR    — dove salvare gli output (default: data_processed)
  CAP_SHP    — percorso shapefile CAP ISTAT (opzionale; se assente Join 2 viene skippato)
"""

import os
import warnings
import numpy as np
import pandas as pd
import geopandas as gpd
import pyproj
import re

warnings.filterwarnings("ignore", message="Geometry is in a geographic CRS")

# ---------------------------------------------------------------
# CONFIG
# ---------------------------------------------------------------
RUN_TAG  = os.environ.get("RUN_TAG",  "bologna_res9_v1_home_incl")
DATA_DIR = os.environ.get("DATA_DIR", "data_processed")
OUT_DIR  = os.environ.get("OUT_DIR",  "data_processed")
CAP_SHP  = os.environ.get("CAP_SHP",  "")   # opzionale

# Coordinate Piazza Maggiore (WGS84)
PIAZZA_MAGGIORE_LON = 11.3426
PIAZZA_MAGGIORE_LAT = 44.4938

os.makedirs(OUT_DIR, exist_ok=True)

# Percorsi input
RES_GPKG  = os.path.join(DATA_DIR, f"{RUN_TAG}_results_h3_clean.gpkg")
OMI_GPKG  = os.path.join(DATA_DIR, "omi_zones_bologna.gpkg")
IRPEF_PQ  = os.path.join(DATA_DIR, "irpef_bologna_clean.parquet")

# Percorsi output
OUT_PARQUET = os.path.join(OUT_DIR, f"{RUN_TAG}_equity_joined.parquet")
OUT_GPKG    = os.path.join(OUT_DIR, f"{RUN_TAG}_equity_joined.gpkg")

def _require_file(p):
    if not os.path.exists(p):
        raise FileNotFoundError(f"File non trovato: {p}")

print(f"RUN_TAG : {RUN_TAG}")
print(f"DATA_DIR: {DATA_DIR}")

# ---------------------------------------------------------------
# LOAD RISULTATI H3
# ---------------------------------------------------------------
_require_file(RES_GPKG)
gdf = gpd.read_file(RES_GPKG, layer="results")
print(f"\nCelle totali nel GeoPackage : {len(gdf)}")

# Filtra solo home cells (kdist calcolato)
home = gdf[gdf["kdist_maxdist_km"].notna()].copy()
print(f"Home cells (kdist non-null) : {len(home)}")

# ---------------------------------------------------------------
# CENTROIDI IN EPSG:32632 (UTM 32N)
# ---------------------------------------------------------------
home_proj = home.to_crs("EPSG:32632")
home["cx_32632"] = home_proj.geometry.centroid.x
home["cy_32632"] = home_proj.geometry.centroid.y

# Distanza da Piazza Maggiore
transformer = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:32632", always_xy=True)
cx_pm, cy_pm = transformer.transform(PIAZZA_MAGGIORE_LON, PIAZZA_MAGGIORE_LAT)

home["dist_center_km"] = np.sqrt(
    (home["cx_32632"] - cx_pm) ** 2 +
    (home["cy_32632"] - cy_pm) ** 2
) / 1000.0

# Quintile (1=più vicino al centro, 5=più periferico)
home["dist_quintile"] = pd.qcut(
    home["dist_center_km"],
    q=5,
    labels=[1, 2, 3, 4, 5],
    duplicates="drop"
)

print(f"\ndist_center_km: min={home['dist_center_km'].min():.2f}  "
      f"med={home['dist_center_km'].median():.2f}  "
      f"max={home['dist_center_km'].max():.2f} km")

# ---------------------------------------------------------------
# JOIN 1 — OMI ZONES (centroide-in-poligono)
# ---------------------------------------------------------------
if os.path.exists(OMI_GPKG):
    print(f"\n[Join 1] OMI zones da: {OMI_GPKG}")
    omi = gpd.read_file(OMI_GPKG, layer="omi_zones")
    print(f"  Zone OMI caricate: {len(omi)}")

    # Usa centroide H3 per il join (più robusto di polygon-in-polygon)
    home_cents = home[["h3", "geometry"]].copy()
    home_cents["geometry"] = home_proj.geometry.centroid.to_crs("EPSG:4326")

    joined_omi = gpd.sjoin(
        home_cents.set_geometry("geometry"),
        omi[["omi_zone_code", "omi_zone_type", "geometry"]],
        how="left",
        predicate="within",
    )

    # Risolvi duplicati (centroide su confine di due zone): prendi il primo match
    joined_omi = joined_omi[~joined_omi.index.duplicated(keep="first")]
    joined_omi = joined_omi[["h3", "omi_zone_code", "omi_zone_type"]].copy()

    home = home.merge(joined_omi, on="h3", how="left")

    n_matched = home["omi_zone_code"].notna().sum()
    n_total   = len(home)
    print(f"  Celle matchate a zona OMI: {n_matched}/{n_total} ({100*n_matched/n_total:.1f}%)")

    unmatched = home[home["omi_zone_code"].isna()][["h3", "dist_center_km"]]
    if len(unmatched):
        print(f"  Celle senza zona OMI (probabilmente fuori confine KML):")
        print(unmatched.to_string(index=False))
else:
    print(f"\n[Join 1] SKIP — {OMI_GPKG} non trovato. Esegui prima 07b_parse_omi_bologna.py")
    home["omi_zone_code"] = np.nan
    home["omi_zone_type"] = np.nan

# ---------------------------------------------------------------
# JOIN 2 — IRPEF PER CAP
# ---------------------------------------------------------------
# Per collegare i dati IRPEF (a livello CAP) alle celle H3 serve
# il confine geografico dei CAP come shapefile/GeoJSON.
#
# Come scaricarlo:
#   ISTAT Open Data — Confini CAP:
#   https://www.istat.it/storage/cartografia/confini_amministrativi/non_generalizzati/
#   oppure direttamente da OSM con:
#   python -c "import osmnx as ox; ox.geocode_to_gdf('40121', by_osmid=False)"  # per CAP specifico
#
#   Alternativa rapida: Geofabrik / geojson.io traccia manuale.
#
# Una volta scaricato, imposta:
#   CAP_SHP=/path/to/cap_bologna.shp python src/07c_join_equity_vars.py
# ---------------------------------------------------------------
if CAP_SHP and os.path.exists(CAP_SHP):
    print(f"\n[Join 2] CAP boundaries da: {CAP_SHP}")
    _require_file(IRPEF_PQ)
    irpef = pd.read_parquet(IRPEF_PQ)

    cap_gdf = gpd.read_file(CAP_SHP).to_crs("EPSG:4326")
    cap_col = next(
        (c for c in cap_gdf.columns if re.search(r"cap|zip|postal", c, re.I)),
        cap_gdf.columns[0],
    )
    cap_gdf["cap"] = cap_gdf[cap_col].astype(str).str.zfill(5)

    # Spatial join centroide H3 → CAP
    home_cents2 = home.to_crs("EPSG:32632")[["h3", "geometry"]].copy()
    home_cents2["geometry"] = home_cents2.geometry.centroid
    home_cents2 = home_cents2.to_crs("EPSG:4326")

    joined_cap = gpd.sjoin(
        home_cents2,
        cap_gdf[["cap", "geometry"]],
        how="left",
        predicate="within",
    )
    joined_cap = joined_cap[~joined_cap.index.duplicated(keep="first")][["h3", "cap"]]

    # Merge IRPEF
    irpef_cols = ["cap", "avg_reddito_compl", "share_high_income", "share_low_income", "n_contrib"]
    irpef_sub  = irpef[[c for c in irpef_cols if c in irpef.columns]].copy()
    joined_cap = joined_cap.merge(irpef_sub, on="cap", how="left")

    home = home.merge(joined_cap, on="h3", how="left")
    n_income = home["avg_reddito_compl"].notna().sum() if "avg_reddito_compl" in home.columns else 0
    print(f"  Celle con reddito medio: {n_income}/{len(home)}")

else:
    print(f"\n[Join 2] SKIP — shapefile CAP non fornito.")
    print("  Per abilitare il join IRPEF scarica i confini CAP da ISTAT:")
    print("  https://www.istat.it/storage/cartografia/confini_amministrativi/non_generalizzati/")
    print("  Poi lancia: CAP_SHP=/path/to/file.shp python src/07c_join_equity_vars.py")

# ---------------------------------------------------------------
# PULIZIA COLONNE AUSILIARIE
# ---------------------------------------------------------------
home = home.drop(columns=["cx_32632", "cy_32632"], errors="ignore")

# ---------------------------------------------------------------
# SALVATAGGIO
# ---------------------------------------------------------------
# Parquet (senza geometry, per analisi tabellare rapida)
cols_no_geom = [c for c in home.columns if c != "geometry"]
home[cols_no_geom].to_parquet(OUT_PARQUET, index=False)

# GeoPackage (con geometry, per mappe)
home.to_file(OUT_GPKG, layer="equity", driver="GPKG")

# ---------------------------------------------------------------
# RIEPILOGO
# ---------------------------------------------------------------
print(f"\n{'='*55}")
print(f"  Home cells processate  : {len(home)}")
print(f"  Colonne output         : {len(home.columns)}")

if "omi_zone_type" in home.columns:
    print(f"\n  Distribuzione zone OMI tra home cells:")
    vc = home["omi_zone_type"].value_counts(dropna=False)
    for t, n in vc.items():
        kdist_med = home.loc[home["omi_zone_type"] == t, "kdist_maxdist_km"].median()
        print(f"    {str(t):<16} n={n:>4}  kdist_median={kdist_med:.2f} km")

print(f"\n  kdist per quintile distanza:")
for q in sorted(home["dist_quintile"].dropna().unique()):
    sub = home[home["dist_quintile"] == q]
    print(f"    Q{int(q)}  n={len(sub):>4}  kdist_median={sub['kdist_maxdist_km'].median():.2f} km"
          f"  dist_med={sub['dist_center_km'].median():.2f} km")

print(f"\nSalvato: {OUT_PARQUET}")
print(f"Salvato: {OUT_GPKG}  (layer: equity)")
print("Done.")
