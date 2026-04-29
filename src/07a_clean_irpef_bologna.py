"""
07a_clean_irpef_bologna.py
--------------------------
Filtra il CSV MEF-IRPEF sub-comunale ai soli CAP di Bologna (cod. A944)
e costruisce le variabili di reddito a livello CAP che useremo per Step 7.

Output (data_processed/):
  irpef_bologna_clean.parquet   — tabella principale
  irpef_bologna_clean.csv       — copia leggibile

Uso:
  cd /path/to/tesi15m_bologna
  python src/07a_clean_irpef_bologna.py

Env override:
  IRPEF_CSV   — percorso del CSV MEF (default: cartella radice)
  OUT_DIR     — dove salvare gli output (default: data_processed)
  COD_COMUNE  — codice catastale del comune (default: A944)
"""

import os
import re
import pandas as pd
import numpy as np

# ---------------------------------------------------------------
# CONFIG
# ---------------------------------------------------------------
IRPEF_CSV  = os.environ.get(
    "IRPEF_CSV",
    "Redditi_e_principali_variabili_IRPEF_su_base_subcomunale_CSV_2023.csv",
)
OUT_DIR    = os.environ.get("OUT_DIR", "data_processed")
COD_COMUNE = os.environ.get("COD_COMUNE", "A944")

os.makedirs(OUT_DIR, exist_ok=True)

OUT_PARQUET = os.path.join(OUT_DIR, "irpef_bologna_clean.parquet")
OUT_CSV     = os.path.join(OUT_DIR, "irpef_bologna_clean.csv")

def _require_file(p):
    if not os.path.exists(p):
        raise FileNotFoundError(f"File non trovato: {p}")

# ---------------------------------------------------------------
# COLONNE DI INTERESSE (nomi originali MEF, separatore ';')
# ---------------------------------------------------------------
# La nomenclatura MEF è prolissa: usiamo rename_map per abbreviare.
RENAME_MAP = {
    "CAP":                                                         "cap",
    "Denominazione Comune":                                        "comune",
    "Anno di imposta":                                             "anno",
    "Numero contribuenti":                                         "n_contrib",
    "Reddito complessivo - Frequenza":                             "n_reddito_compl",
    "Reddito complessivo - Ammontare in euro":                     "reddito_compl_tot",
    "Reddito imponibile - Frequenza":                              "n_imponibile",
    "Reddito imponibile - Ammontare in euro":                      "imponibile_tot",
    "Imposta netta - Frequenza":                                   "n_imposta_netta",
    "Imposta netta - Ammontare in euro":                           "imposta_netta_tot",
    "Reddito da lavoro dipendente e assimilati - Ammontare in euro": "reddito_lavdip_tot",
    "Reddito da pensione - Ammontare in euro":                     "reddito_pensione_tot",
    "Reddito da lavoro autonomo (comprensivo dei valori nulli) - Ammontare in euro": "reddito_lavauto_tot",
    # fasce di reddito complessivo — solo Frequenza (conta contribuenti per fascia)
    "Reddito complessivo minore o uguale a zero euro - Frequenza": "n_fascia_zero",
    "Reddito complessivo da 0 a 10000 euro - Frequenza":           "n_fascia_0_10k",
    "Reddito complessivo da 10000 a 15000 euro - Frequenza":       "n_fascia_10_15k",
    "Reddito complessivo da 15000 a 26000 euro - Frequenza":       "n_fascia_15_26k",
    "Reddito complessivo da 26000 a 55000 euro - Frequenza":       "n_fascia_26_55k",
    "Reddito complessivo da 55000 a 75000 euro - Frequenza":       "n_fascia_55_75k",
    "Reddito complessivo da 75000 a 120000 euro - Frequenza":      "n_fascia_75_120k",
    "Reddito complessivo oltre 120000 euro - Frequenza":           "n_fascia_over120k",
}

# ---------------------------------------------------------------
# LOAD
# ---------------------------------------------------------------
print(f"Caricamento: {IRPEF_CSV}")
_require_file(IRPEF_CSV)

raw = pd.read_csv(IRPEF_CSV, sep=";", dtype=str, encoding="utf-8")
print(f"  Righe totali: {len(raw):,}  |  Colonne: {len(raw.columns)}")

# Filtra al comune target
mask = raw["Codice catastale"].str.strip() == COD_COMUNE
df = raw[mask].copy()
print(f"  Righe {COD_COMUNE}: {len(df)}  (CAP unici: {df['CAP'].nunique()})")

if len(df) == 0:
    raise RuntimeError(f"Nessuna riga trovata per Codice catastale='{COD_COMUNE}'")

# Seleziona solo le colonne disponibili tra quelle di interesse
available = {k: v for k, v in RENAME_MAP.items() if k in df.columns}
missing   = [k for k in RENAME_MAP if k not in df.columns]
if missing:
    print(f"  Colonne non presenti nel CSV (skip): {missing}")

df = df[list(available.keys())].rename(columns=available)

# ---------------------------------------------------------------
# TIPO + PULIZIA
# ---------------------------------------------------------------
# Converti tutte le colonne numeriche (tollerante su NaN)
def to_num(s):
    s = s.astype(str).str.strip()
    s = s.str.replace(".", "", regex=False)   # rimuove separatore migliaia
    s = s.str.replace(",", ".", regex=False)  # converte decimale italiano
    s = s.replace({"": np.nan, "nan": np.nan})
    return pd.to_numeric(s, errors="coerce")

for col in df.columns:
    if col not in ("cap", "comune", "anno"):
        df[col] = to_num(df[col])

df["cap"]    = df["cap"].str.strip().str.zfill(5)
df["comune"] = df["comune"].str.strip()

# ---------------------------------------------------------------
# VARIABILI DERIVATE
# ---------------------------------------------------------------
# Reddito medio per contribuente con reddito (≠ pro-capite su popolazione)
df["avg_reddito_compl"] = np.where(
    df["n_reddito_compl"] > 0,
    df["reddito_compl_tot"] / df["n_reddito_compl"],
    np.nan,
)

# Quota contribuenti alto reddito (>55k) su totale con reddito — proxy disuguaglianza
high_income_cols = [c for c in ["n_fascia_55_75k", "n_fascia_75_120k", "n_fascia_over120k"] if c in df.columns]
if high_income_cols and "n_reddito_compl" in df.columns:
    df["share_high_income"] = df[high_income_cols].sum(axis=1) / df["n_reddito_compl"]

# Quota a basso reddito (<15k) — proxy vulnerabilità
low_income_cols = [c for c in ["n_fascia_zero", "n_fascia_0_10k", "n_fascia_10_15k"] if c in df.columns]
if low_income_cols and "n_reddito_compl" in df.columns:
    df["share_low_income"] = df[low_income_cols].sum(axis=1) / df["n_reddito_compl"]

# ---------------------------------------------------------------
# CONTROLLI QUALITÀ
# ---------------------------------------------------------------

# 1) Anno: stampa quelli presenti, filtra al più recente se multipli
anni = sorted(df["anno"].dropna().unique()) if "anno" in df.columns else []
print(f"\n  Anni presenti nel subset Bologna: {anni}")
if len(anni) > 1:
    anno_target = max(anni)
    print(f"  WARN: più anni trovati — filtro al più recente: {anno_target}")
    df = df[df["anno"] == anno_target].copy()

# 2) Duplicati CAP (deve essere 0 — una riga per CAP)
dup_caps = df["cap"].duplicated().sum()
if dup_caps > 0:
    print(f"  WARN: {dup_caps} CAP duplicati! Controllare il CSV di input.")
else:
    print(f"  OK: nessun CAP duplicato ({len(df)} righe uniche)")

# 3) Controllo somma fasce vs n_reddito_compl
#    Il MEF censura celle con < 3 contribuenti (segretazione statistica).
#    La somma delle fasce è quindi spesso < n_reddito_compl. Non è un bug
#    ma un limite del dato: le share calcolate sottostimano leggermente.
fascia_cols_present = [c for c in df.columns if c.startswith("n_fascia_")]
if fascia_cols_present and "n_reddito_compl" in df.columns:
    df["_sum_fasce"] = df[fascia_cols_present].sum(axis=1)
    df["_diff_fasce"] = df["_sum_fasce"] - df["n_reddito_compl"]
    max_diff = df["_diff_fasce"].abs().max()
    print(f"\n  Check fasce vs n_reddito_compl:")
    print(f"    max |diff| = {max_diff:.0f}  (negativo = censura MEF, atteso)")
    for _, row in df[["cap", "n_reddito_compl", "_sum_fasce", "_diff_fasce"]].iterrows():
        flag = " ← censura MEF" if row["_diff_fasce"] < -5 else ""
        print(f"    {row['cap']}  n_reddito={int(row['n_reddito_compl']):>6}  "
              f"sum_fasce={int(row['_sum_fasce']):>6}  diff={int(row['_diff_fasce']):>4}{flag}")
    df = df.drop(columns=["_sum_fasce", "_diff_fasce"])

# ---------------------------------------------------------------
# ORDINAMENTO E SALVATAGGIO
# ---------------------------------------------------------------
df = df.sort_values("cap").reset_index(drop=True)

df.to_parquet(OUT_PARQUET, index=False)
df.to_csv(OUT_CSV, index=False, float_format="%.2f")

# ---------------------------------------------------------------
# RIEPILOGO
# ---------------------------------------------------------------
print(f"\n{'='*55}")
print(f"  Output: {OUT_PARQUET}")
print(f"  CAP    : {len(df)}")
print(f"\n  Reddito medio pro-capite per CAP (€):")
for _, row in df[["cap", "avg_reddito_compl", "n_contrib"]].iterrows():
    n    = int(row["n_contrib"]) if pd.notna(row["n_contrib"]) else -1
    avg  = round(row["avg_reddito_compl"], 0) if pd.notna(row["avg_reddito_compl"]) else float("nan")
    print(f"    {row['cap']}  n_contrib={n:>6,}  avg_reddito={avg:>10,.0f} €")

if "share_high_income" in df.columns:
    print(f"\n  Share alto reddito (>55k) per CAP:")
    for _, row in df[["cap", "share_high_income"]].iterrows():
        bar = "█" * int((row["share_high_income"] or 0) * 40)
        print(f"    {row['cap']}  {row['share_high_income']:.3f}  {bar}")

print(f"\nSalvato: {OUT_PARQUET}")
print(f"Salvato: {OUT_CSV}")
print("Done.")
