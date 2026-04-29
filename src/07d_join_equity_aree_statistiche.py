"""
07d_join_equity_aree_statistiche.py
------------------------------------
Aggancia le variabili di equity (reddito e disagio) alle home cells H3
usando le 92 aree statistiche del Comune di Bologna come unità geografica.

Fonti:
  - Redditi per area statistica (Comune di Bologna Open Data, 2023)
      reddito_medio_contribuente, reddito_imponibile_ai_fini_irpef, n_contribuenti
  - Reddito mediano per area statistica (stessa fonte, 2023)
      reddito_imponibile_mediano, numero_contribuenti_residenti
  - IDISE 2021 per area statistica (ISTAT/Comune di Bologna Excel)
      DIS1-9, IDISE, POP_TOT, FAM
  - Geometrie aree statistiche (Comune di Bologna Open Data, dataset popolazione)

Vantaggi rispetto al join CAP (07c):
  - 92 zone vs 19 CAP → ~5x più granulare
  - Anno 2023 → allineato agli altri dati
  - Geometrie ufficiali → niente approssimazioni Voronoi
  - Reddito mediano disponibile → più robusto agli outlier

Join:
  Centroide H3 cade dentro il poligono area statistica (within)
  → stesso approccio di 07c per OMI zones

Output (data_processed/):
  {RUN_TAG}_equity_asc.parquet   — celle home con variabili equity (senza geometry)
  {RUN_TAG}_equity_asc.gpkg      — stessa cosa con geometria

Variabili equity aggiunte:
  asc_code              — codice area statistica (int)
  asc_name              — nome area statistica
  reddito_medio_2023    — reddito medio per contribuente
  reddito_mediano_2023  — reddito imponibile mediano dei contribuenti residenti
  n_contribuenti_2023   — numero contribuenti
  idise_2021            — Indice di Disagio Socio-Economico (ISTAT, 2021)
  idise_dis1..dis9      — componenti IDISE (% disagio per dimensione)
  dist_center_km        — distanza da Piazza Maggiore (km)
  dist_quintile         — quintile di dist_center_km (1=centro, 5=periferia)

Uso:
  cd /path/to/tesi15m_bologna
  python src/07d_join_equity_aree_statistiche.py

  RUN_TAG=bologna_res9_v1_home_cons python src/07d_join_equity_aree_statistiche.py

Env override:
  RUN_TAG        — run principale (default: bologna_res9_v1_home_incl)
  DATA_DIR       — input (default: data_processed)
  OUT_DIR        — output (default: data_processed)
  IDISE_EXCEL    — percorso Excel IDISE ASC (default: Bologna_IDISE_2021-2/Bologna_IDISE_2021_ASC.xlsx)
  INCOME_YEAR    — anno dati reddito API (default: 2023)
"""

import os
import warnings
import unicodedata
import urllib.parse
import json
import time

import requests

import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.geometry import shape
import pyproj

warnings.filterwarnings("ignore", message="Geometry is in a geographic CRS")

# ---------------------------------------------------------------
# CONFIG
# ---------------------------------------------------------------
RUN_TAG     = os.environ.get("RUN_TAG",     "bologna_res9_v1_home_incl")
DATA_DIR    = os.environ.get("DATA_DIR",    "data_processed")
OUT_DIR     = os.environ.get("OUT_DIR",     "data_processed")
IDISE_EXCEL = os.environ.get("IDISE_EXCEL", "Bologna_IDISE_2021-2/Bologna_IDISE_2021_ASC.xlsx")
INCOME_YEAR = os.environ.get("INCOME_YEAR", "2023")

PIAZZA_MAGGIORE_LON = 11.3426
PIAZZA_MAGGIORE_LAT = 44.4938

# Aree statistiche non geografiche da escludere
NON_GEO_AREAS = {"non residenti nell'anno di imposta", "senza fissa dimora", "sezione fittizia - 370068888888"}

API_BASE = "https://opendata.comune.bologna.it/api/explore/v2.1/catalog/datasets"

os.makedirs(OUT_DIR, exist_ok=True)

RES_GPKG    = os.path.join(DATA_DIR, f"{RUN_TAG}_results_h3_clean.gpkg")
OUT_PARQUET = os.path.join(OUT_DIR,  f"{RUN_TAG}_equity_asc.parquet")
OUT_GPKG    = os.path.join(OUT_DIR,  f"{RUN_TAG}_equity_asc.gpkg")

print(f"RUN_TAG : {RUN_TAG}")
print(f"DATA_DIR: {DATA_DIR}")
print(f"INCOME_YEAR: {INCOME_YEAR}")


# ---------------------------------------------------------------
# HELPERS
# ---------------------------------------------------------------
def _require_file(p):
    if not os.path.exists(p):
        raise FileNotFoundError(f"File non trovato: {p}")


def _normalize_name(s: str) -> str:
    """Lowercase, strip accents, collapse spaces — per match robusto tra dataset."""
    s = str(s).strip().lower()
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = " ".join(s.split())
    return s


_HEADERS = {"User-Agent": "Mozilla/5.0 (research script)", "Accept": "application/json"}


MAX_OFFSET = 9900  # OpenDataSoft limita l'offset a 10000


def _fetch_all(dataset_id: str, select: str = None, max_records: int = 5000) -> list[dict]:
    """Pagina l'API OpenDataSoft fino a esaurimento record (max offset 10k)."""
    results = []
    offset = 0
    limit  = 100
    while True:
        params = {"limit": limit, "offset": offset}
        if select:
            params["select"] = select
        url = f"{API_BASE}/{dataset_id}/records"
        for attempt in range(3):
            try:
                resp = requests.get(url, params=params, headers=_HEADERS, timeout=30)
                resp.raise_for_status()
                data = resp.json()
                break
            except Exception as e:
                if attempt == 2:
                    raise
                time.sleep(2 ** attempt)
        batch = data.get("results", [])
        results.extend(batch)
        if len(batch) < limit or len(results) >= max_records or offset >= MAX_OFFSET:
            break
        offset += limit
    return results


def _fetch_geo_areas(dataset_id: str, n_expected: int) -> list[dict]:
    """Scarica record paginando finché non ha trovato tutti gli n_expected poligoni distinti."""
    seen: dict[int, dict] = {}
    offset = 0
    limit  = 100
    while len(seen) < n_expected and offset <= MAX_OFFSET:
        params = {"limit": limit, "offset": offset}
        url = f"{API_BASE}/{dataset_id}/records"
        for attempt in range(3):
            try:
                resp = requests.get(url, params=params, headers=_HEADERS, timeout=30)
                resp.raise_for_status()
                data = resp.json()
                break
            except Exception as e:
                if attempt == 2:
                    raise
                time.sleep(2 ** attempt)
        batch = data.get("results", [])
        if not batch:
            break
        for r in batch:
            cod  = r.get("codice_area_statistica")
            gs   = r.get("geo_shape")
            nome = r.get("area_statistica", "")
            if cod is None or gs is None:
                continue
            if _normalize_name(nome) in NON_GEO_AREAS:
                continue
            if cod not in seen:
                seen[cod] = r
        if len(batch) < limit:
            break
        offset += limit
        if len(seen) == n_expected:
            break
    return list(seen.values())


# ---------------------------------------------------------------
# 0) Carica home cells dai risultati H3
# ---------------------------------------------------------------
_require_file(RES_GPKG)
gdf = gpd.read_file(RES_GPKG, layer="results")
print(f"\nCelle totali nel GeoPackage : {len(gdf)}")

home = gdf[gdf["kdist_maxdist_km"].notna()].copy()
print(f"Home cells (kdist non-null) : {len(home)}")

# ---------------------------------------------------------------
# 1) Distanza dal centro e quintile (identico a 07c)
# ---------------------------------------------------------------
home_proj = home.to_crs("EPSG:32632")
home["cx_32632"] = home_proj.geometry.centroid.x
home["cy_32632"] = home_proj.geometry.centroid.y

transformer = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:32632", always_xy=True)
cx_pm, cy_pm = transformer.transform(PIAZZA_MAGGIORE_LON, PIAZZA_MAGGIORE_LAT)

home["dist_center_km"] = np.sqrt(
    (home["cx_32632"] - cx_pm) ** 2 +
    (home["cy_32632"] - cy_pm) ** 2
) / 1000.0

home["dist_quintile"] = pd.qcut(
    home["dist_center_km"],
    q=5,
    labels=[1, 2, 3, 4, 5],
    duplicates="drop",
)

print(f"dist_center_km: min={home['dist_center_km'].min():.2f}  "
      f"med={home['dist_center_km'].median():.2f}  "
      f"max={home['dist_center_km'].max():.2f} km")


# ---------------------------------------------------------------
# 2) Scarica geometrie aree statistiche (dataset popolazione)
# ---------------------------------------------------------------
print("\n[Geometrie] Scaricando geometrie aree statistiche da API Bologna...")

GEO_DATASET = "popolazione-residente-per-stato-civile-per-quartiere-zona-area-statistica-serie-"

geo_records = _fetch_geo_areas(GEO_DATASET, n_expected=92)
print(f"  Aree distinte trovate: {len(geo_records)}")

geo_rows = [
    {"asc_code": int(r["codice_area_statistica"]),
     "asc_name": r["area_statistica"],
     "asc_name_norm": _normalize_name(r["area_statistica"]),
     "geo_shape": r["geo_shape"]}
    for r in geo_records
]
print(f"  Aree statistiche con geometria: {len(geo_rows)}")

# Costruisci GeoDataFrame delle aree
asc_gdf = gpd.GeoDataFrame(
    pd.DataFrame([{k: v for k, v in r.items() if k != "geo_shape"} for r in geo_rows]),
    geometry=[shape(r["geo_shape"]["geometry"]) for r in geo_rows],
    crs="EPSG:4326",
)
print(f"  GeoDataFrame aree statistiche: {len(asc_gdf)} righe")


# ---------------------------------------------------------------
# 3) Scarica redditi medi (anno INCOME_YEAR)
# ---------------------------------------------------------------
print(f"\n[Redditi medi] Scaricando da API Bologna (anno {INCOME_YEAR})...")

redditi_raw = _fetch_all("redditi-per-area-statistica")
redditi = pd.DataFrame(redditi_raw)
redditi = redditi[redditi["anno_reddito"] == INCOME_YEAR].copy()

# Escludiamo righe non geografiche
redditi["nome_norm"] = redditi["area_statistica"].apply(_normalize_name)
redditi = redditi[~redditi["nome_norm"].isin(NON_GEO_AREAS)].copy()

redditi = redditi.rename(columns={
    "reddito_medio_contribuente":               "reddito_medio_2023",
    "reddito_imponibile_ai_fini_irpef":         "reddito_imponibile_irpef_2023",
    "n_contribuenti":                           "n_contribuenti_2023",
})
redditi = redditi[["nome_norm", "reddito_medio_2023", "reddito_imponibile_irpef_2023", "n_contribuenti_2023"]]
print(f"  Aree con reddito medio {INCOME_YEAR}: {len(redditi)}")


# ---------------------------------------------------------------
# 4) Scarica redditi mediani (anno INCOME_YEAR)
# ---------------------------------------------------------------
print(f"\n[Redditi mediani] Scaricando da API Bologna (anno {INCOME_YEAR})...")

mediani_raw = _fetch_all("reddito-mediano-per-area-statistica")
mediani = pd.DataFrame(mediani_raw)
mediani = mediani[mediani["anno"] == INCOME_YEAR].copy()

mediani["nome_norm"] = mediani["area_statistica"].apply(_normalize_name)
mediani = mediani[~mediani["nome_norm"].isin(NON_GEO_AREAS)].copy()

mediani = mediani.rename(columns={
    "reddito_imponibile_mediano_dei_contribuenti_residenti": "reddito_mediano_2023",
    "numero_contribuenti_residenti":                         "n_contrib_residenti_2023",
})
mediani = mediani[["nome_norm", "reddito_mediano_2023", "n_contrib_residenti_2023"]]
print(f"  Aree con reddito mediano {INCOME_YEAR}: {len(mediani)}")


# ---------------------------------------------------------------
# 5) Carica IDISE 2021 per area statistica (Excel locale)
# ---------------------------------------------------------------
print(f"\n[IDISE 2021] Caricando da {IDISE_EXCEL}...")
_require_file(IDISE_EXCEL)

idise_raw = pd.read_excel(IDISE_EXCEL)
idise = idise_raw[idise_raw["COD_ASC"].notna()].copy()  # rimuove riga sommario comune
idise["nome_norm"] = idise["ASC"].apply(_normalize_name)
idise = idise[~idise["nome_norm"].isin(NON_GEO_AREAS)].copy()

# Rinomina le colonne IDISE
dis_cols  = {f"DIS{i}": f"idise_dis{i}" for i in range(1, 10)}
con_cols  = {f"CON{i}": f"idise_con{i}" for i in range(1, 15)}
idise = idise.rename(columns={**dis_cols, **con_cols, "IDISE": "idise_2021", "POP_TOT": "idise_pop_tot", "FAM": "idise_n_fam"})

idise_keep = ["nome_norm", "idise_2021", "idise_pop_tot", "idise_n_fam"] + \
             [f"idise_dis{i}" for i in range(1, 10)]
idise = idise[idise_keep].copy()

n_valid = idise["idise_2021"].notna().sum()
n_null  = idise["idise_2021"].isna().sum()
print(f"  Aree con IDISE valido: {n_valid}  |  NaN (pop. troppo bassa): {n_null}")


# ---------------------------------------------------------------
# 6) Assembla tabella income per area statistica
# ---------------------------------------------------------------
# Base: aree statistiche con geometria
income = asc_gdf[["asc_code", "asc_name", "asc_name_norm"]].copy()

# Merge reddito medio
income = income.merge(redditi, left_on="asc_name_norm", right_on="nome_norm", how="left").drop(columns="nome_norm", errors="ignore")

# Merge reddito mediano
income = income.merge(mediani, left_on="asc_name_norm", right_on="nome_norm", how="left").drop(columns="nome_norm", errors="ignore")

# Merge IDISE
income = income.merge(idise, left_on="asc_name_norm", right_on="nome_norm", how="left").drop(columns="nome_norm", errors="ignore")

n_medio   = income["reddito_medio_2023"].notna().sum()
n_mediano = income["reddito_mediano_2023"].notna().sum()
n_idise   = income["idise_2021"].notna().sum()
print(f"\n  Aree matchate — reddito medio: {n_medio}/{len(income)}  "
      f"mediano: {n_mediano}/{len(income)}  IDISE: {n_idise}/{len(income)}")

# Avvisa su aree senza match
unmatched_red = income[income["reddito_medio_2023"].isna()][["asc_name"]]
if len(unmatched_red):
    print("  ATTENZIONE: aree senza reddito medio →", unmatched_red["asc_name"].tolist())


# ---------------------------------------------------------------
# 7) Spatial join: centroide H3 → area statistica (within)
# ---------------------------------------------------------------
print("\n[Spatial join] Centroide H3 → area statistica...")

# Aggiungi geometry alla tabella income per il join
income_geo = asc_gdf[["asc_code", "geometry"]].merge(
    income.drop(columns=["asc_name_norm"], errors="ignore"),
    on="asc_code",
    how="left",
)
income_geo = gpd.GeoDataFrame(income_geo, geometry="geometry", crs="EPSG:4326")

# Centroidi delle home cells in WGS84
home_cents = home[["h3", "geometry"]].copy()
home_cents["geometry"] = home.to_crs("EPSG:32632").geometry.centroid.to_crs("EPSG:4326")
home_cents = gpd.GeoDataFrame(home_cents, geometry="geometry", crs="EPSG:4326")

joined = gpd.sjoin(
    home_cents,
    income_geo[["asc_code", "asc_name",
                "reddito_medio_2023", "reddito_mediano_2023",
                "reddito_imponibile_irpef_2023", "n_contribuenti_2023",
                "n_contrib_residenti_2023",
                "idise_2021", "idise_pop_tot", "idise_n_fam"] +
               [f"idise_dis{i}" for i in range(1, 10)] +
               ["geometry"]],
    how="left",
    predicate="within",
)

# Risolvi duplicati (centroide su confine): tieni il primo match
joined = joined[~joined.index.duplicated(keep="first")].copy()
joined = joined.drop(columns=["index_right"], errors="ignore")

n_matched = joined["asc_name"].notna().sum()
n_total   = len(joined)
print(f"  Home cells matchate ad area statistica: {n_matched}/{n_total} ({100*n_matched/n_total:.1f}%)")

if n_total - n_matched > 0:
    unmatched_h3 = joined[joined["asc_name"].isna()][["h3"]]
    print(f"  Celle senza match ({len(unmatched_h3)}): probabilmente su confine comunale")
    print(f"  → fallback: assegna area più vicina per centroide")

    # Fallback nearest per le celle senza match
    unmatched_idx = joined[joined["asc_name"].isna()].index
    if len(unmatched_idx) > 0:
        unmatched_pts = home_cents.loc[home_cents["h3"].isin(joined.loc[unmatched_idx, "h3"])]
        nearest = gpd.sjoin_nearest(
            unmatched_pts,
            income_geo[["asc_code", "asc_name", "geometry"]],
            how="left",
        )
        nearest = nearest[~nearest.index.duplicated(keep="first")]
        for col in ["asc_code", "asc_name"]:
            joined.loc[unmatched_idx, col] = nearest[col].values

    n_matched2 = joined["asc_name"].notna().sum()
    print(f"  Dopo fallback nearest: {n_matched2}/{n_total}")


# ---------------------------------------------------------------
# 8) Merge variabili dist_center + equity su home GDF originale
# ---------------------------------------------------------------
equity_cols = ["h3", "asc_code", "asc_name",
               "reddito_medio_2023", "reddito_mediano_2023",
               "reddito_imponibile_irpef_2023", "n_contribuenti_2023",
               "n_contrib_residenti_2023",
               "idise_2021"] + [f"idise_dis{i}" for i in range(1, 10)]

home = home.merge(joined[equity_cols], on="h3", how="left")

# Pulizia colonne ausiliarie
home = home.drop(columns=["cx_32632", "cy_32632"], errors="ignore")


# ---------------------------------------------------------------
# 9) Riepilogo descrittivo
# ---------------------------------------------------------------
print(f"\n{'='*60}")
print(f"  Home cells processate  : {len(home)}")
print(f"  Colonne output         : {len(home.columns)}")

print(f"\n  Reddito medio 2023 per quintile distanza:")
for q in sorted(home["dist_quintile"].dropna().unique()):
    sub = home[home["dist_quintile"] == q]
    med_r = sub["reddito_medio_2023"].median()
    med_d = sub["dist_center_km"].median()
    print(f"    Q{int(q)}  n={len(sub):>4}  reddito_medio_med={med_r:>8.0f} €"
          f"  dist_med={med_d:.2f} km")

print(f"\n  Reddito mediano 2023 per quintile distanza:")
for q in sorted(home["dist_quintile"].dropna().unique()):
    sub = home[home["dist_quintile"] == q]
    med_r = sub["reddito_mediano_2023"].median()
    print(f"    Q{int(q)}  n={len(sub):>4}  reddito_mediano_med={med_r:>8.0f} €")

print(f"\n  IDISE 2021 per quintile distanza:")
for q in sorted(home["dist_quintile"].dropna().unique()):
    sub = home[home["dist_quintile"] == q]
    med_i = sub["idise_2021"].median()
    print(f"    Q{int(q)}  n={len(sub):>4}  idise_median={med_i:>7.2f}  (>100 = più disagio)")

print(f"\n  Correlazioni chiave con kdist_maxdist_km:")
for var in ["reddito_medio_2023", "reddito_mediano_2023", "idise_2021", "dist_center_km"]:
    if var in home.columns:
        r = home[["kdist_maxdist_km", var]].dropna().corr().iloc[0, 1]
        print(f"    kdist ~ {var:<30} r = {r:+.3f}")


# ---------------------------------------------------------------
# 10) Salvataggio
# ---------------------------------------------------------------
cols_no_geom = [c for c in home.columns if c != "geometry"]
home[cols_no_geom].to_parquet(OUT_PARQUET, index=False)
home.to_file(OUT_GPKG, layer="equity_asc", driver="GPKG")

print(f"\nSalvato: {OUT_PARQUET}")
print(f"Salvato: {OUT_GPKG}  (layer: equity_asc)")
print("Done.")
