"""
02_tmin_bologna.py
------------------
Calcola tmin — tempo minimo in minuti per coprire tutte le categorie essenziali
target — usando OpenRouteService (self-hosted) per routing reale su rete stradale.

Sostituisce 02_kdist_bologna.py come script principale. Il kdist (haversine) resta
disponibile come robustezza nell'appendice.

Modalità supportate (--mode):
  foot-walking      → tmin_walk, score15_walk, c15_walk
  cycling-regular   → tmin_bike, score15_bike, c15_bike
  public-transport  → tmin_transit, score15_transit, c15_transit

Target di categorie (--target):
  full              → 10 categorie essenziali (default)
  public            → Healthcare, Education, Civic services, Transport, Parks & green
  private           → Groceries, Daily services, Sport & fitness, Dining, Culture
  public_strict     → Healthcare, Education, Civic services, Parks & green
  private_transport → Groceries + Daily services + Sport + Dining + Culture + Transport

Prerequisiti:
  ORS self-hosted in esecuzione su localhost:8080
  Vedi docker/docker-compose-ors.yml e docker/setup_ors.sh

Uso:
  cd /path/to/tesi15m_bologna

  # Calcolo principale (walk, tutte le 10 categorie)
  python src/02_tmin_bologna.py --mode foot-walking

  # Decomposizione pub/prv (necessario per step 09)
  python src/02_tmin_bologna.py --mode foot-walking --target public
  python src/02_tmin_bologna.py --mode foot-walking --target private
  python src/02_tmin_bologna.py --mode foot-walking --target public_strict
  python src/02_tmin_bologna.py --mode foot-walking --target private_transport

  # Sensitivity analysis: bici e transit
  python src/02_tmin_bologna.py --mode cycling-regular
  python src/02_tmin_bologna.py --mode public-transport --departure 08:30

  # ORS su porta non standard
  python src/02_tmin_bologna.py --mode foot-walking --ors-url http://localhost:9090

Decisioni metodologiche:
  - Pre-filtro haversine: walking 3 km, cycling 6 km, transit 10 km.
    Conservativo: 3 km walking ≈ 36 min (doppio del threshold), assicura che
    nessuna cella rilevante venga esclusa. Non cambia i risultati, riduce i tempi
    di calcolo. Fonte: Pereira et al. (2021) Transportation Research Record.
  - Transit departure: 8:30 AM martedì feriale. Standard nella letteratura
    di accessibilità urban (El-Geneidy et al. 2016; Boisjoly & El-Geneidy 2017).
    Martedì è il giorno feriale più stabile per i servizi TPER (no manutenzioni
    tipiche del lunedì).
  - Cycling elevation: profilo cycling-regular di ORS applica penalità pendenza
    automaticamente (Tobler's hiking function, adattata). Cruciale per i Colli
    Bolognesi: una salita del 10% raddoppia il tempo rispetto alla distanza piana.
  - Batching: 100 home cells × subset supply cells per ORS call. Bilanciamento
    tra overhead HTTP e carico memoria ORS.

Output (data_processed/):
  {RUN_TAG}_tmin_{MODE_SHORT}_{TARGET}.parquet
  Colonne:
    h3              — H3 cell ID
    tmin            — minuti per coprire tutte le categorie target (NaN = impossibile)
    score15         — n. categorie (0-N_target) raggiungibili in ≤15 min
    c15             — bool: tmin ≤ 15 min
    bottleneck_cat  — ultima categoria coperta (la più difficile)
    n_candidates    — supply cells considerate dopo pre-filtro
"""

import os, sys, math, time, argparse, warnings
import numpy as np
import pandas as pd
import requests
import h3

from config_bologna import H3_RES, RUN_TAG, OUT_DIR, out
from taxonomy_bologna import TARGET_ESSENTIAL_10, TARGET_ALL_16

warnings.filterwarnings("ignore")

# ─── Categorie pub/prv (specchio di 09_decompose_public_private.py) ────────────
CATEGORY_SETS = {
    "full":              TARGET_ESSENTIAL_10,
    "public":            ["Healthcare", "Education", "Civic services",
                          "Transport", "Parks & green"],
    "private":           ["Groceries", "Daily services", "Sport & fitness",
                          "Dining", "Culture"],
    "public_strict":     ["Healthcare", "Education", "Civic services",
                          "Parks & green"],
    "private_transport": ["Groceries", "Daily services", "Sport & fitness",
                          "Dining", "Culture", "Transport"],
    "all_v16":           TARGET_ALL_16,   # sensitivity: tutte 16 cat. v1
}

# Shortcode per nome file
MODE_SHORT = {
    "foot-walking":     "walk",
    "cycling-regular":  "bike",
    "public-transport": "transit",
}

# Pre-filtro haversine (km): conservativo, mai esclude POI rilevanti
# walking max ~1.25 km/15min → 3 km buffer ampio
# cycling  max ~4.0 km/15min → 6 km buffer
# transit  max ~7-10 km/15min → 10 km buffer
HAVERSINE_FILTER_KM = {
    "foot-walking":     3.0,
    "cycling-regular":  6.0,
    "public-transport": 10.0,
}

THRESHOLD_MINUTES = 15.0

# ─── ORS helpers ─────────────────────────────────────────────────────────────

def ors_health_check(base_url: str) -> bool:
    """Verifica che ORS sia operativo."""
    try:
        r = requests.get(f"{base_url}/ors/v2/health", timeout=10)
        data = r.json()
        return data.get("status") == "ready"
    except Exception:
        return False


def ors_matrix_batch(
    home_latlons: list[tuple],
    supply_latlons: list[tuple],
    profile: str,
    base_url: str,
    departure_time: str | None = None,
    timeout: int = 120,
) -> np.ndarray:
    """
    Chiama ORS Matrix API.

    Parametri
    ---------
    home_latlons   : lista (lat, lon) home cells — diventano i "sources"
    supply_latlons : lista (lat, lon) supply cells — diventano le "destinations"
    profile        : ORS profile string (es. 'foot-walking')
    base_url       : base URL ORS (es. 'http://localhost:8080')
    departure_time : HH:MM — solo per public-transport

    Ritorna
    -------
    np.ndarray shape (n_homes, n_supply) con tempi in MINUTI.
    np.nan dove non raggiungibile.
    """
    # ORS usa [lon, lat] (GeoJSON convention)
    locations = [[lon, lat] for lat, lon in home_latlons] + \
                [[lon, lat] for lat, lon in supply_latlons]

    n_home   = len(home_latlons)
    n_supply = len(supply_latlons)

    sources_idx      = list(range(n_home))
    destinations_idx = list(range(n_home, n_home + n_supply))

    payload: dict = {
        "locations":     locations,
        "sources":       sources_idx,
        "destinations":  destinations_idx,
        "metrics":       ["duration"],
        "resolve_locations": False,
    }

    if profile == "public-transport" and departure_time:
        # Formato ORS PT: ISO 8601 datetime.
        # Usiamo un martedì feriale fisso come riferimento (Pietrabissa-style).
        # 2025-05-13 = martedì
        payload["options"] = {
            "schedule": {
                "departure": f"2025-05-13T{departure_time}:00",
            }
        }

    url = f"{base_url}/ors/v2/matrix/{profile}"
    try:
        r = requests.post(url, json=payload, timeout=timeout)
        r.raise_for_status()
    except requests.exceptions.Timeout:
        raise RuntimeError(
            f"ORS timeout ({timeout}s) per matrice "
            f"{n_home}×{n_supply} con profilo {profile}. "
            "Riduci BATCH_HOME o aumenta il timeout."
        )
    except requests.exceptions.HTTPError as e:
        raise RuntimeError(
            f"ORS HTTP error {r.status_code}: {r.text[:300]}"
        ) from e

    data = r.json()
    raw = data.get("durations")
    if raw is None:
        raise ValueError(f"ORS risposta inattesa: {str(data)[:200]}")

    # Converti secondi → minuti, None → NaN
    mat = np.array(
        [[v / 60.0 if v is not None else np.nan for v in row] for row in raw],
        dtype=float,
    )
    return mat  # shape (n_home, n_supply)


# ─── H3 helpers ───────────────────────────────────────────────────────────────

def h3_to_latlon(cell: str) -> tuple[float, float]:
    try:
        lat, lon = h3.cell_to_latlng(cell)
    except AttributeError:
        lat, lon = h3.h3_to_geo(cell)
    return float(lat), float(lon)


# ─── Haversine (pre-filtro) ───────────────────────────────────────────────────

R_EARTH = 6371.0088

def haversine_vec_km(
    home_lat: float, home_lon: float,
    sup_lat_rad: np.ndarray, sup_lon_rad: np.ndarray,
) -> np.ndarray:
    """Distanza haversine (km) da un home a tutti i supply. Vettorizzata."""
    lat1 = math.radians(home_lat)
    lon1 = math.radians(home_lon)
    dlat = sup_lat_rad - lat1
    dlon = sup_lon_rad - lon1
    a = np.sin(dlat / 2) ** 2 + np.cos(lat1) * np.cos(sup_lat_rad) * np.sin(dlon / 2) ** 2
    return 2.0 * R_EARTH * np.arcsin(np.sqrt(a))


# ─── Greedy cover (su tempi ORS) ──────────────────────────────────────────────

def greedy_cover_tmin(
    times_min: np.ndarray,
    supply_cats: list[list[str]],
    target_set: set[str],
    threshold: float = THRESHOLD_MINUTES,
) -> tuple[float, int, bool, str | None]:
    """
    Greedy cover su array di tempi (minuti).

    Parametri
    ---------
    times_min   : (N,) tempi in minuti dalla home ai supply candidati
    supply_cats : lista di N liste di categorie per ciascun supply
    target_set  : insieme di categorie da coprire
    threshold   : soglia per score15 e c15 (default 15 min)

    Ritorna
    -------
    tmin        : minuti per coprire tutte le categorie (NaN se impossibile)
    score15     : n. categorie target raggiungibili entro threshold minuti
    c15         : tmin <= threshold
    bottleneck  : ultima categoria coperta (la più difficile da raggiungere)
    """
    order = np.argsort(times_min)

    covered      = set()
    tmin         = np.nan
    bottleneck   = None

    for j in order:
        t = times_min[j]
        if np.isnan(t):
            continue  # non raggiungibile (ORS ha restituito NaN)

        prev = covered.copy()
        covered.update(supply_cats[j])

        if target_set.issubset(covered):
            newly = target_set - prev
            hit   = [c for c in newly if c in supply_cats[j]]
            tmin        = float(t)
            bottleneck  = hit[0] if hit else None
            break

    # score15: quante categorie target sono raggiungibili entro threshold
    covered_15 = set()
    for j in np.argsort(times_min):
        t = times_min[j]
        if np.isnan(t) or t > threshold:
            break
        covered_15.update(supply_cats[j])
    score15 = len(target_set & covered_15)

    c15 = (not np.isnan(tmin)) and (tmin <= threshold)

    return tmin, score15, c15, bottleneck


# ─── Main pipeline ─────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Calcola tmin (routing ORS) per le 10 categorie essenziali."
    )
    parser.add_argument(
        "--mode", default="foot-walking",
        choices=list(MODE_SHORT.keys()),
        help="Profilo ORS: foot-walking | cycling-regular | public-transport"
    )
    parser.add_argument(
        "--target", default="full",
        choices=list(CATEGORY_SETS.keys()),
        help="Subset di categorie target (default: full = 10 categorie)"
    )
    parser.add_argument(
        "--departure", default="08:30",
        help="Orario partenza transit HH:MM (solo public-transport, default 08:30)"
    )
    parser.add_argument(
        "--ors-url", default="http://localhost:8080",
        help="URL base ORS self-hosted (default: http://localhost:8080)"
    )
    parser.add_argument(
        "--batch-home", type=int, default=100,
        help="Home cells per batch ORS (default 100). Riduci se ORS va in timeout."
    )
    parser.add_argument(
        "--threshold", type=float, default=15.0,
        help="Soglia minuti per score15 e c15 (default 15)"
    )
    parser.add_argument(
        "--run-tag", default=None,
        help="Override RUN_TAG (default: da config_bologna.py)"
    )
    parser.add_argument(
        "--haversine-filter", type=float, default=None,
        help="Raggio pre-filtro haversine in km (default: 3.0 walk / 6.0 bike / 10.0 transit). "
             "Riduci a 2.0-2.5 per --target all_v16 se ORS va in timeout per troppi supply candidates."
    )
    args = parser.parse_args()

    run_tag      = args.run_tag or RUN_TAG
    profile      = args.mode
    target_name  = args.target
    mode_short   = MODE_SHORT[profile]
    base_url     = args.ors_url.rstrip("/")
    BATCH_HOME   = args.batch_home
    haversine_km = args.haversine_filter if args.haversine_filter is not None else HAVERSINE_FILTER_KM[profile]
    threshold    = args.threshold

    # ── Output path ────────────────────────────────────────────────────────────
    out_fname = os.path.join(OUT_DIR, f"{run_tag}_tmin_{mode_short}_{target_name}.parquet")
    os.makedirs(OUT_DIR, exist_ok=True)

    print(f"\n{'='*64}")
    print(f"  02_tmin_bologna.py")
    print(f"  Mode:     {profile}  →  tmin_{mode_short}")
    print(f"  Target:   {target_name}")
    print(f"  ORS URL:  {base_url}")
    print(f"  Output:   {out_fname}")
    print(f"{'='*64}\n")

    # ── Verifica ORS ───────────────────────────────────────────────────────────
    print("Verifico connessione ORS...", end=" ", flush=True)
    if not ors_health_check(base_url):
        print("ERRORE")
        print(
            f"\nORS non risponde su {base_url}/ors/v2/health\n"
            "Avvia ORS con:\n"
            "  cd docker/ && docker compose -f docker-compose-ors.yml up -d\n"
            "Attendi 'ORS is ready' nei log, poi riprova."
        )
        sys.exit(1)
    print("OK")

    # ── Carica categorie target ────────────────────────────────────────────────
    target_cats = CATEGORY_SETS[target_name]
    target_set  = set(target_cats)
    print(f"Categorie target ({len(target_cats)}): {target_cats}")

    # ── Carica home cells (da 01b) ────────────────────────────────────────────
    home_path = os.path.join(OUT_DIR, f"{run_tag}_home_cells.parquet")
    if not os.path.exists(home_path):
        raise FileNotFoundError(
            f"Home cells non trovate: {home_path}\n"
            "Esegui prima: python src/01_poi_to_h3_bologna.py"
        )
    home_df   = pd.read_parquet(home_path)
    home_df["h3"] = home_df["h3"].astype(str)
    home_df   = home_df.drop_duplicates(subset=["h3"]).reset_index(drop=True)
    home_cells = home_df["h3"].to_numpy(dtype=object)
    print(f"Home cells: {len(home_cells)}")

    # ── Carica supply cells (da 01) ───────────────────────────────────────────
    supply_path = os.path.join(OUT_DIR, f"{run_tag}_cell_categories.parquet")
    if not os.path.exists(supply_path):
        raise FileNotFoundError(
            f"Supply cells non trovate: {supply_path}\n"
            "Esegui prima: python src/01_poi_to_h3_bologna.py"
        )
    cell_cat   = pd.read_parquet(supply_path)
    cell_cat   = cell_cat[cell_cat["n_categories"] > 0].copy()
    cell_cat["h3"] = cell_cat["h3"].astype(str)

    # Filtra supply alle sole categorie target (riduce candidates, migliora perf)
    def has_target(cats: list) -> bool:
        return bool(set(cats) & target_set)

    cell_cat = cell_cat[cell_cat["category"].apply(has_target)].copy()

    supply_cells = cell_cat["h3"].to_numpy(dtype=object)
    supply_cats  = cell_cat["category"].to_list()

    # Verifica categorie disponibili
    available = set()
    for lst in supply_cats:
        available.update(lst)
    missing = target_set - available
    if missing:
        print(f"WARNING: categorie mancanti nel supply: {missing}")
    target_effective = target_set & available
    print(f"Supply cells (filtrate al target): {len(supply_cells)}")
    print(f"Categorie effettive ({len(target_effective)}): {sorted(target_effective)}")

    # ── Lat/lon arrays ─────────────────────────────────────────────────────────
    home_lat = np.array([h3_to_latlon(c)[0] for c in home_cells])
    home_lon = np.array([h3_to_latlon(c)[1] for c in home_cells])

    sup_lat  = np.array([h3_to_latlon(c)[0] for c in supply_cells])
    sup_lon  = np.array([h3_to_latlon(c)[1] for c in supply_cells])
    sup_lat_rad = np.radians(sup_lat)
    sup_lon_rad = np.radians(sup_lon)

    # ── Loop principale: batch su home cells ──────────────────────────────────
    results = []
    n_homes  = len(home_cells)
    n_batches = math.ceil(n_homes / BATCH_HOME)

    print(f"\nCalcolo tmin_{mode_short} — {n_batches} batch da ~{BATCH_HOME} home cells ciascuno")
    print(f"Haversine pre-filtro: {haversine_km} km | Threshold: {threshold} min")
    if profile == "public-transport":
        print(f"Departure transit: {args.departure} (martedì feriale 2025-05-13)")
    print()

    t_start = time.time()

    for batch_idx in range(n_batches):
        i_start = batch_idx * BATCH_HOME
        i_end   = min(i_start + BATCH_HOME, n_homes)
        batch_h_cells = home_cells[i_start:i_end]
        batch_h_lat   = home_lat[i_start:i_end]
        batch_h_lon   = home_lon[i_start:i_end]
        n_batch = len(batch_h_cells)

        # ── Pre-filtro: unione candidati per tutte le home del batch ──────────
        # Per ogni home nel batch, prendi supply entro haversine_km.
        # Unione → unico set di candidati per la chiamata ORS.
        candidate_mask = np.zeros(len(supply_cells), dtype=bool)
        for k in range(n_batch):
            dists = haversine_vec_km(
                batch_h_lat[k], batch_h_lon[k], sup_lat_rad, sup_lon_rad
            )
            candidate_mask |= (dists <= haversine_km)

        cand_idx   = np.where(candidate_mask)[0]  # indici globali nel supply array
        n_cand     = len(cand_idx)

        if n_cand == 0:
            # Nessun supply in range: tmin = NaN per tutto il batch
            for k in range(n_batch):
                results.append({
                    "h3": batch_h_cells[k],
                    "tmin": np.nan, "score15": 0, "c15": False,
                    "bottleneck_cat": None, "n_candidates": 0,
                })
            continue

        cand_latlons  = [(sup_lat[j], sup_lon[j]) for j in cand_idx]
        cand_cats     = [supply_cats[j] for j in cand_idx]
        home_latlons  = [(batch_h_lat[k], batch_h_lon[k]) for k in range(n_batch)]

        # ── Chiamata ORS: una matrice per categoria ───────────────────────────
        # Con 16 categorie il pool candidati è troppo grande per una singola
        # matrice ORS (errore 6020 "visited nodes exceeded"). Mandare una
        # richiesta per categoria riduce ogni matrice a ~50 home × 20-100 POI.
        SPEED_FACTOR = {"foot-walking": 12.0, "cycling-regular": 4.0,
                        "public-transport": 3.0}
        factor = SPEED_FACTOR.get(profile, 12.0)
        mat = np.full((n_batch, n_cand), np.nan)
        n_ors_ok = 0
        n_ors_fail = 0

        # cand_cats è lista di liste (ogni supply può coprire più categorie)
        # Per ogni categoria inviamo una matrice ORS separata; se fallisce per
        # troppi home nel batch, si dimezza il sub-batch fino a ORS_MIN_HOMES.
        ORS_MIN_HOMES = 5
        unique_cats_batch = sorted({cat for cat_list in cand_cats for cat in cat_list})
        for cat in unique_cats_batch:
            cat_local = [i for i, cat_list in enumerate(cand_cats) if cat in cat_list]
            cat_latlons = [cand_latlons[i] for i in cat_local]

            # Prova con batch completo, poi dimezza se ORS errore 6020.
            # Si ferma a ORS_MIN_HOMES (testato funzionante); se anche quello
            # fallisce si cade nel fallback haversine.
            sub_size = n_batch
            success = False
            while not success:
                try:
                    col_buf = np.full((n_batch, len(cat_local)), np.nan)
                    for s in range(0, n_batch, sub_size):
                        e = min(s + sub_size, n_batch)
                        chunk_mat = ors_matrix_batch(
                            home_latlons[s:e], cat_latlons,
                            profile, base_url,
                            departure_time=args.departure if profile == "public-transport" else None,
                        )
                        col_buf[s:e] = chunk_mat
                    for pos, local_i in enumerate(cat_local):
                        mat[:, local_i] = col_buf[:, pos]
                    n_ors_ok += 1
                    success = True
                except Exception:
                    next_size = sub_size // 2
                    if next_size < ORS_MIN_HOMES:
                        break  # fallback haversine
                    sub_size = next_size

            if not success:
                n_ors_fail += 1
                # Fallback haversine (solo se anche sub_size=ORS_MIN_HOMES fallisce)
                j_arr = [cand_idx[li] for li in cat_local]
                cat_sup_lat_rad = np.radians([sup_lat[j] for j in j_arr])
                cat_sup_lon_rad = np.radians([sup_lon[j] for j in j_arr])
                for k in range(n_batch):
                    dists = haversine_vec_km(
                        batch_h_lat[k], batch_h_lon[k],
                        cat_sup_lat_rad, cat_sup_lon_rad,
                    )
                    for pos, local_i in enumerate(cat_local):
                        mat[k, local_i] = dists[pos] * factor

        if n_ors_fail > 0:
            print(f"\n  WARNING batch {batch_idx}: haversine fallback "
                  f"per {n_ors_fail}/{len(unique_cats_batch)} categorie")
        # mat shape: (n_batch, n_cand) — tempi in minuti

        # ── Greedy cover per ogni home nel batch ──────────────────────────────
        for k in range(n_batch):
            times_min  = mat[k]  # (n_cand,)
            tmin, score15, c15, bottleneck = greedy_cover_tmin(
                times_min, cand_cats, target_effective, threshold
            )
            results.append({
                "h3":            batch_h_cells[k],
                "tmin":          tmin,
                "score15":       score15,
                "c15":           c15,
                "bottleneck_cat": bottleneck,
                "n_candidates":  n_cand,
            })

        elapsed = time.time() - t_start
        done    = i_end
        rate    = done / elapsed if elapsed > 0 else 0
        eta     = (n_homes - done) / rate if rate > 0 else 0
        print(
            f"  Batch {batch_idx+1:>3}/{n_batches}  "
            f"[{i_start+1}-{i_end}/{n_homes}]  "
            f"supply candidati: {n_cand:>4}  "
            f"elapsed: {elapsed:.0f}s  ETA: {eta:.0f}s",
            flush=True,
        )

    # ── Salva output ───────────────────────────────────────────────────────────
    out_df = pd.DataFrame(results)
    out_df["c15"] = out_df["c15"].astype(bool)

    # Attach metadata home
    meta_cols = [c for c in ["home_mode", "n_res_buildings"] if c in home_df.columns]
    if meta_cols:
        out_df = out_df.merge(home_df[["h3"] + meta_cols], on="h3", how="left")

    out_df.to_parquet(out_fname, index=False)

    # ── Statistiche finali ────────────────────────────────────────────────────
    total_elapsed = time.time() - t_start
    valid = out_df["tmin"].notna()
    share_c15 = out_df["c15"].mean() * 100

    print(f"\n{'─'*64}")
    print(f"  Completato in {total_elapsed:.0f}s ({total_elapsed/60:.1f} min)")
    print(f"  Celle con tmin valido: {valid.sum()}/{len(out_df)} ({valid.mean()*100:.1f}%)")
    print(f"  tmin mediano:   {out_df['tmin'].median():.1f} min")
    print(f"  tmin medio:     {out_df['tmin'].mean():.1f} min")
    print(f"  tmin p90:       {out_df['tmin'].quantile(0.9):.1f} min")
    print(f"  ≤ {threshold:.0f} min (c15): {share_c15:.1f}% delle celle")
    print(f"  score15 medio:  {out_df['score15'].mean():.1f}/{len(target_effective)}")
    print(f"  Bottleneck cat: {out_df['bottleneck_cat'].value_counts().head(3).to_dict()}")
    print(f"  → Salvato: {out_fname}")
    print(f"{'─'*64}\n")

    print("\n  Prossimi passi:")
    if target_name == "full":
        print(f"  Per la decomposizione pub/prv, esegui anche:")
        print(f"    python src/02_tmin_bologna.py --mode {profile} --target public")
        print(f"    python src/02_tmin_bologna.py --mode {profile} --target private")
        print(f"    python src/02_tmin_bologna.py --mode {profile} --target public_strict")
        print(f"    python src/02_tmin_bologna.py --mode {profile} --target private_transport")
        print(f"  Poi per le sensitivity:")
        print(f"    python src/02_tmin_bologna.py --mode cycling-regular")
        print(f"    python src/02_tmin_bologna.py --mode public-transport --departure 08:30")
        print(f"  Poi merge:")
        print(f"    python src/02d_merge_tmin.py")


if __name__ == "__main__":
    main()
