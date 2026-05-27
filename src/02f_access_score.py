"""
02f_access_score.py
-------------------
Calcola l'access score in stile Abbiasov et al. (2024) per ogni hexagon H3:
  access_score = media pesata dei percentili di distanza per categoria
  (alto = buona accessibilità)

Formula (Abbiasov Fig. 4 / Methods p. 452):
  score_raw = Σ_c [ pct_rank(dist_c) × w_c ] / Σ_c w_c
  access_score = 100 − score_raw  →  alto = buona accessibilità

dove:
  dist_c    = distanza al supply più vicino di categoria c (ORS min, o haversine km)
  pct_rank  = rango percentile 0–100 (alto = lontano = peggio)
  w_c       = peso della categoria (Abbiasov Supp. Table 1, adattato Bologna)

Sorgente dati (in ordine di preferenza):
  1. File ORS per-categoria: {RUN_TAG}_tmin_walk_{cat_slug}.parquet
     (prodotti da: python src/02_tmin_bologna.py --mode foot-walking --target <cat>)
  2. Fallback: distanze haversine calcolate da cell_categories.parquet
     (stesso approccio di 02_kdist_bologna.py ma per singola categoria)

Pesi (Abbiasov Supplementary Table 1 + adattamento Bologna):
  Groceries 17%, Healthcare 12%, Education 14%, Dining 22%, Culture 5%,
  Daily services 13%, Sport & fitness 5%, Transport 5%, Parks & green 4%,
  Civic services 3%  → totale 100%.

Output:
  data_processed/{RUN_TAG}_access_score.parquet
  Colonne:
    h3                      — H3 cell ID
    access_score            — 0–100, alto = buona accessibilità (invertito)
    access_score_raw        — prima dell'inversione (alto = cattiva accessibilità)
    access_score_unweighted — pesi uguali (confronto)
    fonte_metrica           — "ors" | "haversine" | "haversine_partial"
    score_{cat}             — score invertito per singola categoria (debug/plot)
    dist_{cat}              — distanza grezza per singola categoria

Uso:
  cd /path/to/tesi15m_bologna
  python src/02f_access_score.py

  # Con RUN_TAG custom
  RUN_TAG=bologna_res9_v1_home_cons python src/02f_access_score.py

  # Poi aggiorna il panel:
  python src/02d_merge_tmin.py
"""

import os
import math
import numpy as np
import pandas as pd
import h3

from config_bologna import RUN_TAG, OUT_DIR

# ── Pesi per categoria (Abbiasov Supp. Table 1 + adattamento Bologna) ────────
# Somma = 100. Normalizzazione automatica sui valori validi per ogni home cell.
CATEGORY_WEIGHTS = {
    "Groceries":       17.0,
    "Healthcare":      12.0,
    "Education":       14.0,
    "Dining":          22.0,
    "Culture":          5.0,
    "Daily services":  13.0,
    "Sport & fitness":  5.0,
    "Transport":        5.0,
    "Parks & green":    4.0,
    "Civic services":   3.0,
}
assert abs(sum(CATEGORY_WEIGHTS.values()) - 100.0) < 0.1, \
    "I pesi delle categorie devono sommare a 100"

CATEGORIES = list(CATEGORY_WEIGHTS.keys())

# ── CONFIG ────────────────────────────────────────────────────────────────────
run_tag  = os.environ.get("RUN_TAG", RUN_TAG)
data_dir = os.environ.get("DATA_DIR", OUT_DIR)

OUT_PATH    = os.path.join(data_dir, f"{run_tag}_access_score.parquet")
HOME_PATH   = os.path.join(data_dir, f"{run_tag}_home_cells.parquet")
SUPPLY_PATH = os.path.join(data_dir, f"{run_tag}_cell_categories.parquet")

print(f"\n{'='*62}")
print(f"  02f_access_score.py  —  RUN_TAG={run_tag}")
print(f"  Output: {OUT_PATH}")
print(f"{'='*62}\n")

# ── Helpers ───────────────────────────────────────────────────────────────────
R_EARTH = 6371.0088


def h3_to_latlon(cell: str) -> tuple:
    try:
        lat, lon = h3.cell_to_latlng(cell)
    except AttributeError:
        lat, lon = h3.h3_to_geo(cell)
    return float(lat), float(lon)


def haversine_vec_km(
    home_lat: float, home_lon: float,
    sup_lat_rad: np.ndarray, sup_lon_rad: np.ndarray,
) -> np.ndarray:
    lat1 = math.radians(home_lat)
    lon1 = math.radians(home_lon)
    dlat = sup_lat_rad - lat1
    dlon = sup_lon_rad - lon1
    a = (np.sin(dlat / 2) ** 2
         + np.cos(lat1) * np.cos(sup_lat_rad) * np.sin(dlon / 2) ** 2)
    return 2.0 * R_EARTH * np.arcsin(np.sqrt(a))


def _cat_slug(cat: str) -> str:
    return cat.lower().replace(" ", "_").replace("&", "and")


# ── 1) Carica home cells ──────────────────────────────────────────────────────
if not os.path.exists(HOME_PATH):
    raise FileNotFoundError(
        f"Home cells non trovate: {HOME_PATH}\n"
        "Esegui prima: python src/01b_make_home_cells_residential.py"
    )
home_df = pd.read_parquet(HOME_PATH)
home_df["h3"] = home_df["h3"].astype(str)
home_df = home_df.drop_duplicates(subset=["h3"]).reset_index(drop=True)
home_cells = home_df["h3"].to_numpy(dtype=object)
print(f"Home cells: {len(home_cells)}")

# ── 2) Carica supply cells con categorie ─────────────────────────────────────
if not os.path.exists(SUPPLY_PATH):
    raise FileNotFoundError(
        f"Supply cells non trovate: {SUPPLY_PATH}\n"
        "Esegui prima: python src/01_poi_to_h3_bologna.py"
    )
cell_cat = pd.read_parquet(SUPPLY_PATH)
cell_cat = cell_cat[cell_cat["n_categories"] > 0].copy()
cell_cat["h3"] = cell_cat["h3"].astype(str)
supply_cells = cell_cat["h3"].to_numpy(dtype=object)
supply_cats  = cell_cat["category"].tolist()
print(f"Supply cells: {len(supply_cells)}")

# Indici supply per categoria (per calcolo haversine vettorizzato)
cat_supply_idx: dict[str, np.ndarray] = {
    cat: np.array([i for i, cats in enumerate(supply_cats) if cat in cats])
    for cat in CATEGORIES
}
for cat, idx in cat_supply_idx.items():
    n_missing = 0 if len(idx) > 0 else 1
    print(f"  {cat:<22}: {len(idx):>4} supply cells"
          + (" ← ATTENZIONE: 0 supply!" if n_missing else ""))

# ── 3) Verifica file ORS per-categoria ───────────────────────────────────────
ors_cat_paths: dict[str, str] = {}
for cat in CATEGORIES:
    slug = _cat_slug(cat)
    candidate = os.path.join(data_dir, f"{run_tag}_tmin_walk_{slug}.parquet")
    if os.path.exists(candidate):
        ors_cat_paths[cat] = candidate

n_ors = len(ors_cat_paths)
if n_ors == len(CATEGORIES):
    fonte_metrica = "ors"
    print(f"\nTrovati file ORS per tutte le {len(CATEGORIES)} categorie → uso ORS tmin")
elif n_ors > 0:
    fonte_metrica = "haversine_partial"
    missing_cats = [c for c in CATEGORIES if c not in ors_cat_paths]
    print(f"\nFile ORS trovati per {n_ors}/{len(CATEGORIES)} categorie "
          f"→ haversine per: {missing_cats}")
else:
    fonte_metrica = "haversine"
    print(f"\nNessun file ORS per-categoria trovato → uso distanza haversine (km)")
    print(f"  Per ORS: python src/02_tmin_bologna.py --mode foot-walking --target <cat>")
    print(f"  Nota: haversine preserva il ranking relativo tra hex → "
          f"access_score percentile-based rimane valido.")

# ── 4) Calcola distanza/tmin per categoria per ogni home cell ─────────────────
# dist_matrix[home_idx, cat_idx] = distanza al supply più vicino (km o min)

sup_lat = np.array([h3_to_latlon(c)[0] for c in supply_cells], dtype=float)
sup_lon = np.array([h3_to_latlon(c)[1] for c in supply_cells], dtype=float)
sup_lat_rad = np.radians(sup_lat)
sup_lon_rad = np.radians(sup_lon)

home_lat = np.array([h3_to_latlon(c)[0] for c in home_cells], dtype=float)
home_lon = np.array([h3_to_latlon(c)[1] for c in home_cells], dtype=float)

n_home = len(home_cells)
n_cats = len(CATEGORIES)
dist_matrix = np.full((n_home, n_cats), np.nan)

print(f"\nCalcolo distanze ({n_home} home × {n_cats} categorie)...")

if fonte_metrica == "ors":
    for ci, cat in enumerate(CATEGORIES):
        df_ors = pd.read_parquet(ors_cat_paths[cat])
        df_ors["h3"] = df_ors["h3"].astype(str)
        tmin_col = "tmin" if "tmin" in df_ors.columns else "tmin_walk"
        ors_map = df_ors.set_index("h3")[tmin_col].to_dict()
        for hi, h in enumerate(home_cells):
            dist_matrix[hi, ci] = ors_map.get(h, np.nan)
        n_v = np.sum(~np.isnan(dist_matrix[:, ci]))
        print(f"  {cat:<22}: mediana={np.nanmedian(dist_matrix[:, ci]):.1f} min  "
              f"n_valid={n_v}")
else:
    # Haversine: calcolo vettorizzato per ogni home
    for hi in range(n_home):
        all_dists = haversine_vec_km(
            home_lat[hi], home_lon[hi], sup_lat_rad, sup_lon_rad
        )
        for ci, cat in enumerate(CATEGORIES):
            if cat in ors_cat_paths:
                continue  # verrà riempito dopo per haversine_partial
            idx = cat_supply_idx[cat]
            if len(idx) == 0:
                continue
            dist_matrix[hi, ci] = float(np.nanmin(all_dists[idx]))
        if (hi + 1) % 200 == 0:
            print(f"  {hi+1}/{n_home} home processate...")

    # Riempi categorie ORS (se haversine_partial)
    for cat, path in ors_cat_paths.items():
        ci = CATEGORIES.index(cat)
        df_ors = pd.read_parquet(path)
        df_ors["h3"] = df_ors["h3"].astype(str)
        tmin_col = "tmin" if "tmin" in df_ors.columns else "tmin_walk"
        ors_map = df_ors.set_index("h3")[tmin_col].to_dict()
        for hi, h in enumerate(home_cells):
            dist_matrix[hi, ci] = ors_map.get(h, np.nan)

    print(f"\n  Distanze haversine (km) per categoria:")
    for ci, cat in enumerate(CATEGORIES):
        col = dist_matrix[:, ci]
        n_v = np.sum(~np.isnan(col))
        print(f"  {cat:<22}: mediana={np.nanmedian(col):.3f} km  "
              f"max={np.nanmax(col):.3f} km  n_valid={n_v}")

# ── 5) Percentile rank per categoria ─────────────────────────────────────────
# rank_pct = 0–100 (alto = lontano = peggio)
# score_inverted = 100 − rank_pct (alto = vicino = buono)

print(f"\nPercentile rank per categoria...")
pct_matrix = np.full((n_home, n_cats), np.nan)

for ci, cat in enumerate(CATEGORIES):
    col = dist_matrix[:, ci]
    s = pd.Series(col)
    ranks = s.rank(pct=True, na_option="keep") * 100
    pct_matrix[:, ci] = ranks.values
    valid_pct = pct_matrix[~np.isnan(pct_matrix[:, ci]), ci]
    if len(valid_pct) > 0:
        print(f"  {cat:<22}: media rank={valid_pct.mean():.1f}  "
              f"n_valid={len(valid_pct)}")

score_inverted = 100.0 - pct_matrix  # alto = buona accessibilità

# ── 6) Access score: media pesata dei percentili invertiti ────────────────────
weights_arr = np.array([CATEGORY_WEIGHTS[cat] for cat in CATEGORIES], dtype=float)


def _weighted_mean(scores_row: np.ndarray, weights: np.ndarray) -> float:
    valid = ~np.isnan(scores_row)
    if valid.sum() == 0:
        return np.nan
    w_v = weights[valid]
    return float(np.dot(w_v, scores_row[valid]) / w_v.sum())


print(f"\nCalcolo access_score...")
access_score_raw = np.array([
    _weighted_mean(score_inverted[i], weights_arr) for i in range(n_home)
])
access_score_unw = np.array([
    _weighted_mean(score_inverted[i], np.ones(n_cats)) for i in range(n_home)
])
access_score = access_score_raw

n_valid_as = np.sum(~np.isnan(access_score))
print(f"  access_score: media={np.nanmean(access_score):.1f}  "
      f"sd={np.nanstd(access_score):.1f}  "
      f"range=[{np.nanmin(access_score):.1f}, {np.nanmax(access_score):.1f}]  "
      f"n_valid={n_valid_as}/{n_home}")
print(f"  unweighted:   media={np.nanmean(access_score_unw):.1f}  "
      f"sd={np.nanstd(access_score_unw):.1f}")

# ── 7) Salva ──────────────────────────────────────────────────────────────────
out_df = pd.DataFrame({
    "h3":                      home_cells,
    "access_score":            access_score,
    "access_score_raw":        access_score_raw,
    "access_score_unweighted": access_score_unw,
    "fonte_metrica":           fonte_metrica,
})
for ci, cat in enumerate(CATEGORIES):
    slug = _cat_slug(cat)
    out_df[f"score_{slug}"] = score_inverted[:, ci]
    out_df[f"dist_{slug}"]  = dist_matrix[:, ci]

out_df.to_parquet(OUT_PATH, index=False)
print(f"\n  → Salvato: {OUT_PATH}")
print(f"  Colonne ({len(out_df.columns)}): {list(out_df.columns[:8])} ...")
print(f"\n  Prossimi passi:")
print(f"    python src/02d_merge_tmin.py   # aggiunge access_score al tmin_panel")
print(f"    python src/08_ols_equity.py    # usa access_score nelle regressioni")
