"""
02e_popolazione_h3.py
---------------------
Calcola la popolazione residente per hexagon H3 (res=9) su Bologna.

Fonte primaria : WorldPop Italia 2020, 100 m (unconstrained, EPSG:4326)
                 Lloyd et al. (2019), Scientific Data 6, 267
                 https://www.worldpop.org/geodata/summary?id=24777

Algoritmo     : pixel-based aggregation
  1. Scarica WorldPop Italia (una tantum, ~180 MB)
  2. Legge la finestra raster ritagliata su Bologna bbox
  3. Per ogni pixel (>0, non-NaN): assegna all'H3 hex di appartenenza
  4. Somma i pixel per hex → popolazione stimata
  Più efficiente di rasterio.mask per ~1000+ hexagons.

Alternativa ISTAT:
  python src/02e_popolazione_h3.py --istat path/to/sezioni.gpkg
  Il file deve avere geometry (poligoni sezioni di censimento) + colonna P1
  (popolazione totale per sezione di censimento, Censimento Permanente 2021).

Output:
  data_processed/{RUN_TAG}_popolazione_h3.parquet
  colonne: h3 (str), popolazione (float)

Uso:
  cd /path/to/tesi15m_bologna
  python src/02e_popolazione_h3.py
  python src/02e_popolazione_h3.py --force        # ricalcola se già presente
  python src/02e_popolazione_h3.py --istat ...    # usa ISTAT invece di WorldPop
"""

import os
import sys
import argparse
import logging
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
log = logging.getLogger(__name__)

# ─── paths ────────────────────────────────────────────────────────────────────
ROOT     = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

DATA_RAW  = ROOT / "data_raw"
DATA_PROC = ROOT / "data_processed"
DATA_RAW.mkdir(exist_ok=True)

try:
    from config_bologna import RUN_TAG, H3_RES
except ImportError:
    RUN_TAG = "bologna_res9_v1_home_incl"
    H3_RES  = 9

# ─── costanti ─────────────────────────────────────────────────────────────────
WORLDPOP_URL  = (
    "https://data.worldpop.org/GIS/Population/"
    "Global_2000_2020/2020/ITA/ita_ppp_2020.tif"
)
WORLDPOP_FILE = DATA_RAW / "worldpop_ita_2020.tif"

# Bologna bbox con buffer (lon_min, lat_min, lon_max, lat_max)
BBOX = (11.10, 44.25, 11.60, 44.63)

OUT_FILE = DATA_PROC / f"{RUN_TAG}_popolazione_h3.parquet"


# ─── download ────────────────────────────────────────────────────────────────
def download_worldpop():
    if WORLDPOP_FILE.exists():
        log.info(f"WorldPop già presente: {WORLDPOP_FILE} — skip download")
        return

    log.info(f"Scarico WorldPop Italia 2020 (~180 MB) da:\n  {WORLDPOP_URL}")
    log.info("  (questo step avviene una sola volta)")

    def _progress(block_num, block_size, total_size):
        downloaded = block_num * block_size
        if total_size > 0:
            pct = min(100.0, downloaded * 100.0 / total_size)
            print(f"\r  {pct:5.1f}%  ({downloaded/1e6:6.1f} / {total_size/1e6:.0f} MB)",
                  end="", flush=True)

    urllib.request.urlretrieve(WORLDPOP_URL, WORLDPOP_FILE, reporthook=_progress)
    print()
    log.info(f"  ✓ Salvato: {WORLDPOP_FILE}")


# ─── carica H3 hexagons ───────────────────────────────────────────────────────
def load_h3_set():
    """Legge gli H3 hex già nel pipeline (da tmin_panel o equity_asc)."""
    candidates = [
        DATA_PROC / f"{RUN_TAG}_tmin_panel.parquet",
        *sorted(DATA_PROC.glob(f"{RUN_TAG}_equity_asc.parquet")),
        *sorted(DATA_PROC.glob("*_tmin_panel.parquet")),
        *sorted(DATA_PROC.glob("*_equity_asc.parquet")),
    ]
    for path in candidates:
        if path.exists():
            df = pd.read_parquet(path, columns=["h3"])
            h3s = set(df["h3"].astype(str).unique())
            log.info(f"H3 hex caricati da {path.name}: {len(h3s)} celle")
            return h3s

    raise FileNotFoundError(
        "Nessun file parquet con colonna 'h3' trovato in data_processed/.\n"
        "Esegui prima:\n"
        "  python src/02_tmin_bologna.py --mode foot-walking\n"
        "  python src/02d_merge_tmin.py"
    )


# ─── aggregazione WorldPop → H3 ──────────────────────────────────────────────
def aggregate_worldpop(h3_set):
    """
    Aggrega il raster WorldPop agli hexagon H3.

    Strategia pixel-based (efficiente):
      - Legge la finestra raster Bologna
      - Per ogni pixel > 0: h3.geo_to_h3(lat, lon, res) → assegna all'hex
      - Somma popolazione per hex
    """
    import rasterio
    from rasterio.windows import from_bounds
    import rasterio.transform

    # h3 API: v3 → geo_to_h3, v4 → latlng_to_cell
    import h3
    if hasattr(h3, "latlng_to_cell"):
        def pixel_to_h3(lat, lon): return h3.latlng_to_cell(lat, lon, H3_RES)
    else:
        def pixel_to_h3(lat, lon): return h3.geo_to_h3(lat, lon, H3_RES)

    lon_min, lat_min, lon_max, lat_max = BBOX

    with rasterio.open(WORLDPOP_FILE) as src:
        window   = from_bounds(lon_min, lat_min, lon_max, lat_max, src.transform)
        data     = src.read(1, window=window).astype(np.float32)
        win_xform = src.window_transform(window)
        nodata   = src.nodata

    # Maschera NoData e valori negativi
    if nodata is not None:
        data[data == nodata] = np.nan
    data[data <= 0] = np.nan

    # Pixel validi (ha popolazione)
    rows, cols = np.where(~np.isnan(data))
    if len(rows) == 0:
        log.warning("Nessun pixel valido nella bbox Bologna — controlla il raster")
        return pd.DataFrame({"h3": list(h3_set), "popolazione": 0.0})

    log.info(f"Pixel validi nella bbox: {len(rows):,}")

    # Centro di ogni pixel → lon, lat
    lons, lats = rasterio.transform.xy(win_xform, rows, cols)
    pop_vals   = data[rows, cols]

    # Assegna ogni pixel al suo H3 hex
    log.info("Assegno pixel agli H3 hexagons (potrebbe richiedere 10-30 sec)...")
    h3_labels = [pixel_to_h3(float(lat), float(lon))
                 for lat, lon in zip(lats, lons)]

    # Aggrega (solo hex del nostro studio)
    pixel_df = pd.DataFrame({"h3": h3_labels, "pop": pop_vals.astype(float)})
    result = (
        pixel_df[pixel_df["h3"].isin(h3_set)]
        .groupby("h3", sort=False)["pop"]
        .sum()
        .reset_index()
        .rename(columns={"pop": "popolazione"})
    )

    # Aggiungi hex con popolazione=0 (presenti nel pipeline ma con 0 residenti)
    missing = h3_set - set(result["h3"])
    if missing:
        zero_rows = pd.DataFrame({"h3": list(missing), "popolazione": 0.0})
        result = pd.concat([result, zero_rows], ignore_index=True)

    log.info(f"Hex con pop > 0: {(result['popolazione'] > 0).sum()} / {len(result)}")
    log.info(f"Popolazione totale stimata: {result['popolazione'].sum():,.0f}")
    return result


# ─── alternativa ISTAT sezioni di censimento ─────────────────────────────────
def aggregate_istat(istat_path, h3_set):
    """
    Aggregazione da sezioni di censimento ISTAT 2021.
    Richiede: geopandas

    Il file deve avere colonna P1 (popolazione totale) e geometry (WGS84 o UTM).
    Censimento Permanente 2021 — Basi Territoriali e Variabili Censuarie:
      https://www.istat.it/storage/cartografia/variabili-censuarie/
    """
    import geopandas as gpd
    from shapely.geometry import Polygon
    import h3

    if hasattr(h3, "cells_to_h3shape"):
        def h3_poly(idx): return Polygon(h3.cell_to_boundary(idx))
    elif hasattr(h3, "h3_to_geo_boundary"):
        def h3_poly(idx): return Polygon(h3.h3_to_geo_boundary(idx, geo_json=True))
    else:
        raise ImportError("h3 version not supported")

    log.info(f"Carico sezioni ISTAT da {istat_path}...")
    sezioni = gpd.read_file(istat_path)
    if sezioni.crs and sezioni.crs.to_epsg() != 4326:
        sezioni = sezioni.to_crs(4326)

    # Trova colonna popolazione
    pop_col = next((c for c in ["P1","TOT_P","pop","popolazione","POP"]
                    if c in sezioni.columns), None)
    if pop_col is None:
        raise ValueError(f"Colonna popolazione non trovata. Colonne: {list(sezioni.columns)}")
    log.info(f"  Colonna popolazione: '{pop_col}' — {len(sezioni)} sezioni")

    # H3 hexagons → GeoDataFrame
    hex_gdf = gpd.GeoDataFrame(
        {"h3": list(h3_set)},
        geometry=[h3_poly(idx) for idx in h3_set],
        crs=4326
    )

    # Intersezione + areal interpolation
    log.info("  Intersezione sezioni × hexagons (areal interpolation)...")
    inter = gpd.overlay(hex_gdf, sezioni[["geometry", pop_col]].copy(), how="intersection")
    inter_utm = inter.to_crs("EPSG:32632")
    sezioni_utm = sezioni.to_crs("EPSG:32632")
    inter_utm["area_ix"] = inter_utm.geometry.area

    sezioni_utm["area_sez"] = sezioni_utm.geometry.area
    # Calcola area della sezione per ogni riga (tramite dissolve o area della poly originale)
    # Usiamo l'area nell'intersezione aggregata per sezione come proxy
    inter_utm["area_sez_tot"] = inter_utm.groupby(
        inter_utm.index // 1)["area_ix"].transform("sum")  # approssimazione locale
    inter_utm["pop_quota"] = (
        inter_utm[pop_col].astype(float)
        * inter_utm["area_ix"]
        / inter_utm["area_sez_tot"].clip(lower=1)
    )

    result = (
        inter_utm.groupby("h3")["pop_quota"]
        .sum().reset_index()
        .rename(columns={"pop_quota": "popolazione"})
    )
    missing = h3_set - set(result["h3"])
    if missing:
        result = pd.concat(
            [result, pd.DataFrame({"h3": list(missing), "popolazione": 0.0})],
            ignore_index=True
        )
    log.info(f"Popolazione totale (ISTAT): {result['popolazione'].sum():,.0f}")
    return result


# ─── main ─────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="Popolazione per H3 hex (WorldPop o ISTAT)")
    parser.add_argument("--istat", type=str, default=None,
                        help="Path al file sezioni di censimento ISTAT 2021 "
                             "(shapefile o GPKG) con colonna P1")
    parser.add_argument("--force", action="store_true",
                        help="Ricalcola anche se output già presente")
    args = parser.parse_args()

    if OUT_FILE.exists() and not args.force:
        log.info(f"Output già presente: {OUT_FILE}")
        log.info("Usa --force per ricalcolare.")
        return

    log.info("=" * 62)
    log.info(f"  02e_popolazione_h3  —  RUN_TAG={RUN_TAG}")
    log.info("=" * 62)

    # 1) Lista H3 hexagons
    h3_set = load_h3_set()

    # 2) Calcola popolazione
    log.info("-" * 62)
    if args.istat:
        log.info("Fonte: ISTAT sezioni di censimento 2021")
        df_pop = aggregate_istat(args.istat, h3_set)
    else:
        log.info("Fonte: WorldPop Italia 2020 (100 m)")
        log.info("Citazione: Lloyd et al. (2019), Scientific Data 6, 267")
        download_worldpop()
        df_pop = aggregate_worldpop(h3_set)

    # 3) Salva
    df_pop["h3"] = df_pop["h3"].astype(str)
    df_pop.to_parquet(OUT_FILE, index=False)
    log.info("-" * 62)
    log.info(f"✓ Salvato: {OUT_FILE}")
    log.info(f"  {len(df_pop)} hexagons  |  "
             f"pop totale: {df_pop['popolazione'].sum():,.0f}  |  "
             f"media: {df_pop['popolazione'].mean():.1f}  |  "
             f"mediana: {df_pop['popolazione'].median():.1f}")
    log.info("")
    log.info("Prossimo step:")
    log.info("  python src/02d_merge_tmin.py   (ri-esegui per aggiungere colonna 'popolazione')")


if __name__ == "__main__":
    main()
