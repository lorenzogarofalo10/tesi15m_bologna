"""
02d_merge_tmin.py
-----------------
Assembla il master panel tmin unendo:
  - tmin_walk (foot-walking, full/pub/prv/pub_strict/prv_transport)
  - tmin_bike (cycling-regular, full)
  - tmin_transit (public-transport, full)
  - kdist_maxdist_km (haversine legacy, per robustezza)

Output:
  data_processed/{RUN_TAG}_tmin_panel.parquet

Il panel viene usato a valle da:
  08_ols_equity.py         (dep var: tmin_walk)
  09_decompose_public_private.py (dep var: tmin_walk_pub, tmin_walk_prv)
  10_hedonic_omi.py        (regressor: tmin_walk)

Uso:
  cd /path/to/tesi15m_bologna
  python src/02d_merge_tmin.py

  # Senza transit (se ORS PT non ancora configurato)
  python src/02d_merge_tmin.py --no-transit

  # Con RUN_TAG custom
  RUN_TAG=bologna_res9_v2 python src/02d_merge_tmin.py
"""

import os
import sys
import argparse
import numpy as np
import pandas as pd

from config_bologna import RUN_TAG, OUT_DIR

# ─── File attesi ──────────────────────────────────────────────────────────────

def _p(run_tag: str, mode_short: str, target: str) -> str:
    return os.path.join(OUT_DIR, f"{run_tag}_tmin_{mode_short}_{target}.parquet")

def _kdist_path(run_tag: str) -> str:
    return os.path.join(OUT_DIR, f"{run_tag}_kdist.parquet")


def _load_if_exists(path: str, required: bool = True) -> pd.DataFrame | None:
    if os.path.exists(path):
        return pd.read_parquet(path)
    if required:
        raise FileNotFoundError(
            f"File richiesto non trovato: {path}\n"
            "Esegui prima 02_tmin_bologna.py con il modo/target corrispondente."
        )
    print(f"  [skip] Non trovato (opzionale): {path}")
    return None


def main():
    parser = argparse.ArgumentParser(description="Merge tmin files → master panel")
    parser.add_argument("--run-tag", default=None, help="Override RUN_TAG")
    parser.add_argument("--no-transit", action="store_true",
                        help="Salta tmin_transit (se GTFS non ancora configurato)")
    parser.add_argument("--no-bike", action="store_true",
                        help="Salta tmin_bike")
    args = parser.parse_args()

    run_tag = args.run_tag or RUN_TAG
    out_path = os.path.join(OUT_DIR, f"{run_tag}_tmin_panel.parquet")

    print(f"\n{'='*62}")
    print(f"  02d_merge_tmin.py  —  RUN_TAG={run_tag}")
    print(f"  Output: {out_path}")
    print(f"{'='*62}\n")

    # ── 1) tmin_walk full (richiesto — principale) ─────────────────────────────
    print("Carico tmin_walk (full)...")
    df = _load_if_exists(_p(run_tag, "walk", "full"), required=True)
    df["h3"] = df["h3"].astype(str)
    df = df.rename(columns={
        "tmin":           "tmin_walk",
        "score15":        "score15_walk",
        "c15":            "c15_walk",
        "bottleneck_cat": "bottleneck_walk",
        "n_candidates":   "n_cand_walk",
    })
    df = df[["h3", "tmin_walk", "score15_walk", "c15_walk",
             "bottleneck_walk", "n_cand_walk"]]
    print(f"  → {len(df)} celle, tmin_walk mediana={df['tmin_walk'].median():.1f} min")

    # ── 2) tmin_walk decomposizione pub/prv ───────────────────────────────────
    pub_prv_targets = [
        ("pub",          "public"),
        ("prv",          "private"),
        ("pub_strict",   "public_strict"),
        ("prv_transport","private_transport"),
    ]
    for col_suffix, target_name in pub_prv_targets:
        path = _p(run_tag, "walk", target_name)
        sub = _load_if_exists(path, required=False)
        if sub is not None:
            sub["h3"] = sub["h3"].astype(str)
            sub = sub.rename(columns={
                "tmin":    f"tmin_walk_{col_suffix}",
                "score15": f"score15_walk_{col_suffix}",
                "c15":     f"c15_walk_{col_suffix}",
            })[["h3", f"tmin_walk_{col_suffix}",
                f"score15_walk_{col_suffix}", f"c15_walk_{col_suffix}"]]
            df = df.merge(sub, on="h3", how="left")
            print(f"  → tmin_walk_{col_suffix}: mediana="
                  f"{df[f'tmin_walk_{col_suffix}'].median():.1f} min")
        else:
            df[f"tmin_walk_{col_suffix}"]  = np.nan
            df[f"score15_walk_{col_suffix}"] = np.nan
            df[f"c15_walk_{col_suffix}"]   = False

    # ── 3) tmin_bike (opzionale sensitivity) ──────────────────────────────────
    if not args.no_bike:
        path = _p(run_tag, "bike", "full")
        sub = _load_if_exists(path, required=False)
        if sub is not None:
            sub["h3"] = sub["h3"].astype(str)
            sub = sub.rename(columns={
                "tmin":    "tmin_bike",
                "score15": "score15_bike",
                "c15":     "c15_bike",
            })[["h3", "tmin_bike", "score15_bike", "c15_bike"]]
            df = df.merge(sub, on="h3", how="left")
            print(f"  → tmin_bike: mediana={df['tmin_bike'].median():.1f} min")
        else:
            df[["tmin_bike", "score15_bike"]] = np.nan
            df["c15_bike"] = False
    else:
        df[["tmin_bike", "score15_bike"]] = np.nan
        df["c15_bike"] = False

    # ── 4) tmin_transit (opzionale) ───────────────────────────────────────────
    if not args.no_transit:
        path = _p(run_tag, "transit", "full")
        sub = _load_if_exists(path, required=False)
        if sub is not None:
            sub["h3"] = sub["h3"].astype(str)
            sub = sub.rename(columns={
                "tmin":    "tmin_transit",
                "score15": "score15_transit",
                "c15":     "c15_transit",
            })[["h3", "tmin_transit", "score15_transit", "c15_transit"]]
            df = df.merge(sub, on="h3", how="left")
            print(f"  → tmin_transit: mediana={df['tmin_transit'].median():.1f} min")
        else:
            df[["tmin_transit", "score15_transit"]] = np.nan
            df["c15_transit"] = False
    else:
        df[["tmin_transit", "score15_transit"]] = np.nan
        df["c15_transit"] = False

    # ── 4b) tmin_walk all_v16 (sensitivity: 16 categorie v1) ─────────────────────
    path_v16 = _p(run_tag, "walk", "all_v16")
    sub_v16 = _load_if_exists(path_v16, required=False)
    if sub_v16 is not None:
        sub_v16["h3"] = sub_v16["h3"].astype(str)
        sub_v16 = sub_v16.rename(columns={
            "tmin":    "tmin_walk_v16",
            "score15": "score16_walk",    # score15 calcolato su 16 cat = score16
            "c15":     "c16_walk",
        })[["h3", "tmin_walk_v16", "score16_walk", "c16_walk"]]
        df = df.merge(sub_v16, on="h3", how="left")
        n_c16 = df["c16_walk"].sum()
        pct_c16 = df["c16_walk"].mean() * 100
        print(f"  → tmin_walk_v16:  mediana={df['tmin_walk_v16'].median():.1f} min")
        print(f"  → score16_walk:   mediana={df['score16_walk'].median():.1f}/16")
        print(f"  → c16_walk:       {n_c16} hex ({pct_c16:.1f}%)")
    else:
        df["tmin_walk_v16"] = np.nan
        df["score16_walk"]  = np.nan
        df["c16_walk"]      = False
        print("  [skip] tmin_walk_v16 non trovato — esegui:")
        print("         python src/02_tmin_bologna.py --mode foot-walking --target all_v16")

    # ── 5) kdist legacy (robustezza appendice) ────────────────────────────────
    kdist_path = _kdist_path(run_tag)
    sub = _load_if_exists(kdist_path, required=False)
    if sub is not None:
        sub["h3"] = sub["h3"].astype(str)
        keep = ["h3", "kdist_maxdist_km", "kdist_cells", "kdist_bottleneck_cat"]
        keep = [c for c in keep if c in sub.columns]
        df = df.merge(sub[keep], on="h3", how="left")
        print(f"  → kdist_maxdist_km (robustezza): "
              f"mediana={df['kdist_maxdist_km'].median():.3f} km")
    else:
        df["kdist_maxdist_km"] = np.nan
        print("  [skip] kdist non trovato — esegui 02_kdist_bologna.py per la robustezza")

    # ── 6) popolazione per hexagon (WorldPop / ISTAT) ─────────────────────────
    # Prodotto da: python src/02e_popolazione_h3.py
    pop_path = os.path.join(OUT_DIR, f"{run_tag}_popolazione_h3.parquet")
    sub = _load_if_exists(pop_path, required=False)
    if sub is not None:
        sub["h3"] = sub["h3"].astype(str)
        sub = sub[["h3", "popolazione"]]
        df = df.merge(sub, on="h3", how="left")
        n_pop = (df["popolazione"] > 0).sum()
        pop_tot = df["popolazione"].sum()
        print(f"  → popolazione: {n_pop} hex con pop>0 | "
              f"totale={pop_tot:,.0f} abitanti")
    else:
        df["popolazione"] = np.nan
        print("  [skip] popolazione non trovata — "
              "esegui 02e_popolazione_h3.py per WLS e statistiche pesate")

    # ── 7) access_score (02f_access_score.py) ────────────────────────────────
    # Percentile-weighted access score stile Abbiasov et al. (2024).
    # Prodotto da: python src/02f_access_score.py
    access_path = os.path.join(OUT_DIR, f"{run_tag}_access_score.parquet")
    sub = _load_if_exists(access_path, required=False)
    if sub is not None:
        sub["h3"] = sub["h3"].astype(str)
        keep_cols = ["h3", "access_score", "access_score_raw", "access_score_unweighted"]
        keep_cols = [c for c in keep_cols if c in sub.columns]
        df = df.merge(sub[keep_cols], on="h3", how="left")
        print(f"  → access_score: media={df['access_score'].mean():.1f}  "
              f"n_valid={(df['access_score'].notna()).sum()} (0-100, alto=buono)")
    else:
        df["access_score"] = np.nan
        print("  [skip] access_score non trovato — "
              "esegui 02f_access_score.py per access score pesato")

    # ── Salva ────────────────────────────────────────────────────────────────
    df.to_parquet(out_path, index=False)

    # ── Riepilogo ─────────────────────────────────────────────────────────────
    print(f"\n{'─'*62}")
    print(f"  Colonne nel panel ({len(df)} celle):")
    for col in df.columns:
        n_valid = df[col].notna().sum() if df[col].dtype != bool else df[col].sum()
        print(f"    {col:<35} n_non_null={n_valid}")
    print(f"\n  → Salvato: {out_path}")
    print(f"{'─'*62}\n")

    # ── Tabella 15MC share ────────────────────────────────────────────────────
    print("  Share celle nella 15-minute city (c15/c16 = True):")
    for mode_col in ["c15_walk", "c16_walk", "c15_bike", "c15_transit"]:
        if mode_col in df.columns and df[mode_col].any():
            pct = df[mode_col].mean() * 100
            print(f"    {mode_col:<20} {pct:.1f}%")

    print("\n  Prossimi passi:")
    if df["popolazione"].isna().all():
        print("    python src/02e_popolazione_h3.py   ← necessario per WLS")
        print("    python src/02d_merge_tmin.py       ← ri-esegui dopo 02e")
    if df["access_score"].isna().all():
        print("    python src/02f_access_score.py     ← access score Abbiasov")
        print("    python src/02d_merge_tmin.py       ← ri-esegui dopo 02f")
    print("    python src/08_ols_equity.py")
    print("    python src/09_decompose_public_private.py")
    print("    python src/10_hedonic_omi.py")


if __name__ == "__main__":
    main()
