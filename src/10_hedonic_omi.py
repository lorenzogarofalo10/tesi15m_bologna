"""
10_hedonic_omi.py
-----------------
Modello edonico: relazione tra prezzo degli immobili e accessibilità (kdist).

Framework teorico: Rosen (1974), Rosen-Roback (1982).
  Se l'accessibilità ha valore, deve essere capitalizzata nei prezzi:
    log(p_i) = α + β₁·tmin_walk_i + β₂·dist_centro_i + γ·zona_OMI_i + δ·log(reddito_i) + ε_i

  β₁ < 0  →  accessibilità migliore (tmin basso) → prezzi più alti.
  Il prezzo implicito dell'accessibilità è: Δp ≈ β₁_lev × p̄  (€/m² per minuto).

  Variabile principale: tmin_walk (routing ORS foot-walking, minuti).
  Robustezza: kdist_maxdist_km (haversine, km) — in Step G.

Nota metodologica:
  I prezzi OMI sono disponibili a livello di zona (34 zone per Bologna).
  Il kdist varia a livello H3 (821 celle).

  L'analisi si svolge a DUE livelli:
    (A) Zona OMI (N=34): media di kdist per zona → regressione zona-livello.
        Identificazione: tra zone diverse, migliore accessibilità → prezzi più alti?
    (B) H3 (N≈809): se si dispone di prezzi da listing (scraping), si può
        stimare la variazione DENTRO la zona. [TODO: se dati listing disponibili]

Dati richiesti:
  - data_processed/omi_prices_bologna.csv  ← prezzi OMI per zona (da compilare/scaricare)
  - outputs_step9/step9_kdist_by_group.csv ← kdist baseline + pub/prv + controlli
  - data_processed/bologna_res9_v1_home_incl_equity_joined.parquet ← omi_zone_code per H3

Come ottenere i prezzi OMI:
  Opzione 1 (SPID, consigliata):
    Agenzia Entrate → Area Riservata → Forniture dati OMI → download quotazioni 2025-2
    Filtra: comune=BOLOGNA, destinazione=Residenziale, stato=Normale.
    Salva come data_processed/omi_prices_bologna_raw.csv.
    Poi esegui: python src/10_hedonic_omi.py --mode prepare_prices

  Opzione 2 (manuale, 34 zone):
    Vai su: https://www1.agenziaentrate.gov.it/servizi/Consultazione/ricerca.htm
    Seleziona provincia=BOLOGNA, comune=BOLOGNA, destinazione=Residenziale.
    Annota prezzo min/max vendita per ciascuna delle 34 zone.
    Compila data_processed/omi_prices_bologna.csv con il template generato.

Output (outputs_step10/):
  step10_zone_level_stats.csv    statistiche per zona OMI
  step10_hedonic_ols.csv         risultati OLS (3 specificazioni)
  step10_hedonic_sem.csv         risultati SEM se autocorrelazione presente
  step10_diagnostics.csv         Moran's I, LM tests
  step10_implicit_prices.csv     prezzi impliciti dell'accessibilità
  step10_summary.md              interpretazione testuale

Uso:
  cd /path/to/tesi15m_bologna
  python src/10_hedonic_omi.py                    # modello completo
  python src/10_hedonic_omi.py --demo             # usa prezzi sintetici per test

"""

import os
import sys
import argparse
import warnings
import numpy as np
import pandas as pd
import geopandas as gpd
import statsmodels.formula.api as smf
import statsmodels.api as sm

warnings.filterwarnings("ignore")

# ── PySAL per econometria spaziale ───────────────────────────────────────────
from libpysal.weights import Queen
from esda.moran import Moran
import spreg

# ─── CONFIG ──────────────────────────────────────────────────────────────────
BASE    = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA    = os.path.join(BASE, "data_processed")
STEP9   = os.path.join(BASE, "outputs_step9")
OUT     = os.path.join(BASE, "outputs_step10")
os.makedirs(OUT, exist_ok=True)

# File di input
P_TMIN    = os.path.join(STEP9, "step9_tmin_by_group.csv")   # da 09_decompose (tmin_walk)
P_JOINED  = os.path.join(DATA,  "bologna_res9_v1_home_incl_equity_joined.parquet")
P_OMI_GEO = os.path.join(DATA,  "omi_zones_bologna.gpkg")
P_PRICES  = os.path.join(DATA,  "omi_prices_bologna.csv")

# ─── ARGOMENTI ───────────────────────────────────────────────────────────────
parser = argparse.ArgumentParser()
parser.add_argument("--demo", action="store_true",
    help="Usa prezzi sintetici per testare la pipeline senza dati OMI reali")
parser.add_argument("--mode", default="run",
    choices=["run", "prepare_prices", "template"],
    help="run=modello completo | template=genera CSV template prezzi")
args = parser.parse_args()

# ─── PREZZI SINTETICI (solo --demo, valori indicativi 2025-2) ────────────────
# Prezzi medi vendita €/m² (stato Normale, Residenziale) per tipo zona OMI.
# ATTENZIONE: questi sono valori indicativi, non ufficiali.
# Sostituire con dati OMI reali prima di usare i risultati in tesi.
SYNTH_PRICES_BY_TYPE = {
    "Centro":       {"prezzo_min": 3200, "prezzo_max": 5200},
    "Commerciale":  {"prezzo_min": 2400, "prezzo_max": 3800},
    "Semicentrale": {"prezzo_min": 1900, "prezzo_max": 3100},
    "Residenziale": {"prezzo_min": 2200, "prezzo_max": 3800},  # include Colli (premium)
    "Extraurbana":  {"prezzo_min":  900, "prezzo_max": 1700},
    "Periferica":   {"prezzo_min": 1200, "prezzo_max": 2000},
}

# ─── HELPER: salva CSV ───────────────────────────────────────────────────────
def save(df, fname, note=""):
    path = os.path.join(OUT, fname)
    df.to_csv(path, index=False)
    print(f"  → {fname}  ({len(df)} righe){' — ' + note if note else ''}")

# ─── TEMPLATE PREZZI ─────────────────────────────────────────────────────────
def generate_price_template():
    """Genera un CSV template con le 34 zone OMI di Bologna da compilare."""
    gdf_omi = gpd.read_file(P_OMI_GEO)
    tmpl = gdf_omi[["omi_zone_code", "omi_zone_type"]].copy()
    tmpl["prezzo_min_vendita"]  = ""   # €/m², stato Normale, Residenziale, da OMI
    tmpl["prezzo_max_vendita"]  = ""
    tmpl["prezzo_min_locazione"] = ""  # €/m²/anno, opzionale
    tmpl["prezzo_max_locazione"] = ""
    tmpl["semestre"] = "2025-2"
    tmpl["note"] = ""
    out_path = P_PRICES
    tmpl.to_csv(out_path, index=False)
    print(f"Template generato: {out_path}")
    print("Compila le colonne prezzo_min/max_vendita con i valori da:")
    print("  https://www1.agenziaentrate.gov.it/servizi/Consultazione/ricerca.htm")
    print("  Provincia: BOLOGNA | Comune: BOLOGNA | Tipo: Residenziale | Stato: Normale")

# ─── CARICA PREZZI ───────────────────────────────────────────────────────────
def load_prices(demo=False):
    """
    Carica prezzi OMI per zona.
    Returns: DataFrame con colonne [omi_zone_code, prezzo_medio_vendita].
    """
    if demo:
        print("  [DEMO] Uso prezzi sintetici indicativi — non usare in tesi definitiva.")
        gdf_omi = gpd.read_file(P_OMI_GEO)
        rows = []
        for _, r in gdf_omi.iterrows():
            p = SYNTH_PRICES_BY_TYPE.get(r["omi_zone_type"],
                                          {"prezzo_min": 1500, "prezzo_max": 2500})
            # Aggiunge rumore proporzionale al codice zona per variazione intra-tipo
            seed = sum(ord(c) for c in r["omi_zone_code"])
            rng = np.random.default_rng(seed)
            noise = rng.uniform(0.92, 1.08)
            midpoint = (p["prezzo_min"] + p["prezzo_max"]) / 2 * noise
            rows.append({"omi_zone_code": r["omi_zone_code"],
                         "omi_zone_type": r["omi_zone_type"],
                         "prezzo_medio_vendita": round(midpoint, 0)})
        return pd.DataFrame(rows)

    if not os.path.exists(P_PRICES):
        print(f"\nERRORE: file prezzi non trovato: {P_PRICES}")
        print("Genera il template con: python src/10_hedonic_omi.py --mode template")
        print("Oppure usa --demo per testare con prezzi sintetici.")
        sys.exit(1)

    df_p = pd.read_csv(P_PRICES)

    # Verifica colonne minime
    required = ["omi_zone_code", "prezzo_min_vendita", "prezzo_max_vendita"]
    missing = [c for c in required if c not in df_p.columns]
    if missing:
        raise ValueError(f"Colonne mancanti in {P_PRICES}: {missing}")

    df_p["prezzo_medio_vendita"] = (
        df_p["prezzo_min_vendita"].astype(float) +
        df_p["prezzo_max_vendita"].astype(float)
    ) / 2
    return df_p[["omi_zone_code", "prezzo_medio_vendita"]]

# ─── MAIN ────────────────────────────────────────────────────────────────────
if args.mode == "template":
    generate_price_template()
    sys.exit(0)

print("=" * 65)
print("Step 10 — Modello edonico: prezzi immobili × accessibilità")
print("=" * 65)

# ── A. CARICA DATI ────────────────────────────────────────────────────────────
print("\n[A] Caricamento dati...")

df_kdist = pd.read_csv(P_TMIN)
print(f"  tmin by group: {len(df_kdist)} celle")

df_joined = pd.read_parquet(P_JOINED)[["h3", "omi_zone_code"]].dropna(subset=["omi_zone_code"])
print(f"  equity_joined (OMI zone): {len(df_joined)} celle con zona OMI")

df_prices = load_prices(demo=args.demo)
print(f"  prezzi OMI: {len(df_prices)} zone | range: "
      f"{df_prices['prezzo_medio_vendita'].min():.0f}–"
      f"{df_prices['prezzo_medio_vendita'].max():.0f} €/m²")

# ── B. MERGE ──────────────────────────────────────────────────────────────────
print("\n[B] Merge dataset...")

df = (df_kdist
      .merge(df_joined[["h3", "omi_zone_code"]], on="h3", how="left")
      .merge(df_prices[["omi_zone_code", "prezzo_medio_vendita"]],
             on="omi_zone_code", how="left"))

# Rimuovi celle senza prezzo o senza reddito
df = df.dropna(subset=["prezzo_medio_vendita", "reddito_mediano_k",
                        "tmin_walk", "dist_center_km"]).copy()

print(f"  Campione finale H3: {len(df)} celle su {len(df_kdist)}")
print(f"  Zone OMI rappresentate: {df['omi_zone_code'].nunique()}")

# ── C. VARIABILI ──────────────────────────────────────────────────────────────
print("\n[C] Preparazione variabili...")

df["log_prezzo"]       = np.log(df["prezzo_medio_vendita"])
df["log_reddito"]      = np.log(df["reddito_mediano_k"] * 1000)  # ritorna a €
df["log_dist_centro"]  = np.log1p(df["dist_center_km"])
df["reddito_mediano_k_std"] = (df["reddito_mediano_k"] - df["reddito_mediano_k"].mean()) / df["reddito_mediano_k"].std()

# ── D. AGGREGAZIONE A LIVELLO ZONA OMI (N=34) ─────────────────────────────────
print("\n[D] Aggregazione a livello zona OMI (N=34)...")

# Colonne tmin disponibili (dipende da quali target sono stati calcolati)
_tmin_agg = {"tmin_walk_medio": ("tmin_walk", "mean"),
             "tmin_walk_median": ("tmin_walk", "median")}
if "tmin_walk_pub" in df.columns:
    _tmin_agg["tmin_walk_pub_medio"] = ("tmin_walk_pub", "mean")
if "tmin_walk_prv" in df.columns:
    _tmin_agg["tmin_walk_prv_medio"] = ("tmin_walk_prv", "mean")
if "kdist_maxdist_km" in df.columns:
    _tmin_agg["kdist_medio"] = ("kdist_maxdist_km", "mean")  # robustezza

zone_agg = df.groupby(["omi_zone_code", "omi_zone_type"]).agg(
    prezzo_medio_vendita = ("prezzo_medio_vendita", "first"),
    reddito_medio_k      = ("reddito_mediano_k",    "mean"),
    dist_centro_medio    = ("dist_center_km",        "mean"),
    n_celle              = ("h3",                    "count"),
    **_tmin_agg,
).reset_index()

zone_agg["log_prezzo"]      = np.log(zone_agg["prezzo_medio_vendita"])
zone_agg["log_reddito"]     = np.log(zone_agg["reddito_medio_k"] * 1000)
zone_agg["log_dist_centro"] = np.log1p(zone_agg["dist_centro_medio"])

print(f"  Zone con dati completi: {len(zone_agg)}")
print(f"  Correlazione (tmin_walk_medio, log_prezzo): "
      f"{zone_agg[['tmin_walk_medio','log_prezzo']].corr().iloc[0,1]:.3f}")

save(zone_agg, "step10_zone_level_stats.csv",
     note="statistiche descrittive per zona OMI")

# ── E. OLS EDONICO — LIVELLO ZONA (N=34) ─────────────────────────────────────
print("\n[E] OLS edonico livello zona (N=34)...")

results_ols = []

def run_ols_zone(formula, label, df_z=zone_agg):
    try:
        res = smf.ols(formula, data=df_z).fit(cov_type="HC3")
        return res, label
    except Exception as e:
        print(f"  WARN [{label}]: {e}")
        return None, label

# Specificazione 1: baseline — tmin_walk totale (principale)
f1 = "log_prezzo ~ tmin_walk_medio + log_dist_centro + log_reddito + C(omi_zone_type)"
# Specificazione 2: decomposizione pub/prv
f2 = ("log_prezzo ~ tmin_walk_pub_medio + tmin_walk_prv_medio "
      "+ log_dist_centro + log_reddito + C(omi_zone_type)")
# Specificazione 3: bivariata (per confronto)
f3 = "log_prezzo ~ tmin_walk_medio"

# Specificazione 4: robustezza con kdist haversine (se disponibile)
specs = [
    (f1, "Zona OLS — baseline (tmin_walk)"),
    (f2, "Zona OLS — pub/prv"),
    (f3, "Zona OLS — bivariata"),
]
if "kdist_medio" in zone_agg.columns and zone_agg["kdist_medio"].notna().sum() > 5:
    f4 = "log_prezzo ~ kdist_medio + log_dist_centro + log_reddito + C(omi_zone_type)"
    specs.append((f4, "Zona OLS — robustezza (kdist haversine)"))

ols_rows = []
for formula, label in specs:
    res, lbl = run_ols_zone(formula, label)
    if res is None:
        continue
    print(f"\n  [{lbl}]  N={int(res.nobs)}, R²={res.rsquared:.3f}")
    for var in res.params.index:
        ols_rows.append({
            "spec": lbl, "variable": var,
            "coef": round(res.params[var], 4),
            "se":   round(res.bse[var], 4),
            "pval": round(res.pvalues[var], 4),
            "stars": "***" if res.pvalues[var] < 0.01 else
                     "**"  if res.pvalues[var] < 0.05 else
                     "*"   if res.pvalues[var] < 0.10 else "",
        })
    # Stampa coefficienti chiave
    key_vars = ["tmin_walk_medio", "tmin_walk_pub_medio", "tmin_walk_prv_medio",
                "kdist_medio", "log_reddito", "log_dist_centro"]
    for v in key_vars:
        if v in res.params:
            print(f"    {v:<32} β={res.params[v]:+.4f}  "
                  f"SE={res.bse[v]:.4f}  p={res.pvalues[v]:.3f}"
                  f"{'***' if res.pvalues[v]<0.01 else '**' if res.pvalues[v]<0.05 else '*' if res.pvalues[v]<0.1 else ''}")
    results_ols.append((res, lbl))

save(pd.DataFrame(ols_rows), "step10_hedonic_ols.csv")

# ── F. PREZZO IMPLICITO DELL'ACCESSIBILITÀ ────────────────────────────────────
print("\n[F] Prezzi impliciti dell'accessibilità...")

implicit_rows = []
p_bar = zone_agg["prezzo_medio_vendita"].mean()

for res, lbl in results_ols:
    for v in ["tmin_walk_medio", "tmin_walk_pub_medio", "tmin_walk_prv_medio",
              "kdist_medio"]:
        if v not in res.params:
            continue
        beta = res.params[v]
        se   = res.bse[v]
        pval = res.pvalues[v]
        # Spec log-livello: Δlog(p) / Δtmin ≈ β
        # Prezzo implicito (livelli): β × p̄
        impl_price = beta * p_bar
        unit = "min" if "tmin" in v else "km"
        implicit_rows.append({
            "spec":             lbl,
            "variabile":        v,
            "beta_log":         round(beta, 5),
            "se":               round(se, 5),
            "pval":             round(pval, 4),
            "prezzo_implicito_euro_m2": round(impl_price, 1),
            "unita":            f"€/m² per +1 {unit} (peggioramento accessibilità)",
        })
        print(f"  {v:<32}: β={beta:+.4f}  → "
              f"prezzo implicito = {impl_price:+.0f} €/m² per +1 {unit} "
              f"(p={pval:.3f})")

save(pd.DataFrame(implicit_rows), "step10_implicit_prices.csv")

# ── F2. PARTIAL R² DI tmin_walk_medio (contributo netto dell'accessibilità) ──
print("\n[F2] Partial R² di tmin_walk_medio nel modello edonico...")

# Restricted: formula baseline senza tmin_walk_medio
_f1_restr = "log_prezzo ~ log_dist_centro + log_reddito + C(omi_zone_type)"
_partial_r2_10_rows = []

for _res_ols, _lbl in results_ols:
    if "tmin_walk_medio" not in _res_ols.params:
        continue
    # Partial R² richiede che il restricted model contenga gli stessi controlli.
    # Salta la spec bivariata (che non ha log_dist_centro).
    if "log_dist_centro" not in _res_ols.params:
        continue
    try:
        _res_restr_10 = smf.ols(_f1_restr, data=zone_agg).fit()
        _pr2 = _res_ols.rsquared - _res_restr_10.rsquared
        print(f"  [{_lbl}]")
        print(f"    R²(full)={_res_ols.rsquared:.3f}  "
              f"R²(restricted)={_res_restr_10.rsquared:.3f}  "
              f"Partial R²(tmin_walk_medio)={_pr2:.4f}")
        print(f"    → tmin_walk_medio spiega il {_pr2*100:.1f}% della varianza "
              f"del log-prezzo al netto di reddito, distanza e zona OMI")
        _partial_r2_10_rows.append({
            "model":         _lbl,
            "variable":      "tmin_walk_medio",
            "partial_r2":    round(_pr2, 4),
            "r2_full":       round(_res_ols.rsquared, 4),
            "r2_restricted": round(_res_restr_10.rsquared, 4),
        })
    except Exception as _e10:
        print(f"  WARN [{_lbl}]: {_e10}")

if _partial_r2_10_rows:
    save(pd.DataFrame(_partial_r2_10_rows), "step10_partial_r2.csv")

# ── G. OLS A LIVELLO H3 (N≈800, prezzo costante dentro zona) ─────────────────
# NOTA: con prezzi OMI a livello zona, la variazione del prezzo è solo ENTRE zone,
# non dentro. L'aggiunta dei fixed effects per zona farebbe collinearità perfetta.
# Questa spec è valida solo se si dispone di prezzi H3-level (es. da listing scraping).
# La includiamo senza FE zona per mostrare la relazione aggregata.
print("\n[G] OLS livello H3 (N≈800, senza FE zona — variazione tra zone)...")

# Spec G1: tmin_walk (principale)
f_h3_tmin = ("log_prezzo ~ tmin_walk + log_dist_centro + log_reddito "
             "+ C(omi_zone_type)")
# Spec G2: robustezza kdist haversine
f_h3_kdist = ("log_prezzo ~ kdist_maxdist_km + log_dist_centro + log_reddito "
              "+ C(omi_zone_type)")

try:
    df["log_prezzo"]      = np.log(df["prezzo_medio_vendita"])
    df["log_reddito"]     = np.log(df["reddito_mediano_k"] * 1000)
    df["log_dist_centro"] = np.log1p(df["dist_center_km"])

    res_h3 = smf.ols(f_h3_tmin, data=df).fit(cov_type="HC3")
    print(f"  [H3 — tmin_walk]  N={int(res_h3.nobs)}, R²={res_h3.rsquared:.3f}")
    for v in ["tmin_walk", "log_reddito", "log_dist_centro"]:
        if v in res_h3.params:
            print(f"    {v:<32} β={res_h3.params[v]:+.4f}  "
                  f"SE={res_h3.bse[v]:.4f}  p={res_h3.pvalues[v]:.3f}"
                  f"{'***' if res_h3.pvalues[v]<0.01 else '**' if res_h3.pvalues[v]<0.05 else '*' if res_h3.pvalues[v]<0.1 else ''}")

    # Robustezza con kdist
    if "kdist_maxdist_km" in df.columns and df["kdist_maxdist_km"].notna().sum() > 10:
        res_h3_k = smf.ols(f_h3_kdist, data=df).fit(cov_type="HC3")
        print(f"  [H3 — kdist haversine robustezza]  N={int(res_h3_k.nobs)}, R²={res_h3_k.rsquared:.3f}")
        if "kdist_maxdist_km" in res_h3_k.params:
            v = "kdist_maxdist_km"
            print(f"    {v:<32} β={res_h3_k.params[v]:+.4f}  "
                  f"SE={res_h3_k.bse[v]:.4f}  p={res_h3_k.pvalues[v]:.3f}")

    print("  NOTA: R² gonfiato dalla variazione TRA zone (non DENTRO). "
          "Per identificazione intra-zona servono prezzi da listing scraping.")
except Exception as e:
    print(f"  WARN: {e}")

# ── H. DIAGNOSTICA SPAZIALE (livello zona) ────────────────────────────────────
print("\n[H] Diagnostica spaziale sui residui OLS zona-livello...")

# Costruisce matrice di pesi spaziali per le 34 zone OMI
gdf_omi = gpd.read_file(P_OMI_GEO)
gdf_omi = gdf_omi[gdf_omi["omi_zone_code"].isin(zone_agg["omi_zone_code"])].copy()
gdf_omi = gdf_omi.merge(zone_agg[["omi_zone_code"]], on="omi_zone_code").reset_index(drop=True)

try:
    W_zone = Queen.from_dataframe(gdf_omi)
    W_zone.transform = "r"

    diag_rows = []
    for res_ols, lbl in results_ols[:2]:  # solo le prime due spec
        # allinea residui con l'ordine di gdf_omi
        resid_df = pd.DataFrame({"omi_zone_code": zone_agg["omi_zone_code"],
                                  "resid": res_ols.resid.values})
        resid_df = gdf_omi.merge(resid_df, on="omi_zone_code")
        residuals = resid_df["resid"].values

        mi = Moran(residuals, W_zone)
        print(f"  [{lbl}]  Moran's I = {mi.I:.4f}  p = {mi.p_sim:.4f}")
        diag_rows.append({
            "spec": lbl,
            "moran_I": round(mi.I, 4),
            "moran_p": round(mi.p_sim, 4),
            "autocorr_present": mi.p_sim < 0.05
        })

    save(pd.DataFrame(diag_rows), "step10_diagnostics.csv")

    # ── I. SEM SE AUTOCORRELAZIONE PRESENTE ──────────────────────────────────
    any_autocorr = any(r["autocorr_present"] for r in diag_rows)
    if any_autocorr:
        print("\n[I] Autocorrelazione rilevata → stimo SEM livello zona...")
        from scipy.stats import norm as _norm
        # Per N=34 usare ML_Error di spreg
        X_cols = ["tmin_walk_medio", "log_dist_centro", "log_reddito"]
        # aggiungi dummies zona (escludi una per baseline)
        zone_dummies = pd.get_dummies(zone_agg["omi_zone_type"], drop_first=True).astype(float)
        X_mat = pd.concat([zone_agg[X_cols].reset_index(drop=True),
                           zone_dummies.reset_index(drop=True)], axis=1).values
        y_vec = zone_agg["log_prezzo"].values.reshape(-1, 1)

        # allinea W con zone_agg
        zone_order = zone_agg["omi_zone_code"].tolist()
        gdf_sorted = gdf_omi.set_index("omi_zone_code").loc[zone_order].reset_index()
        W_sorted = Queen.from_dataframe(gdf_sorted)
        W_sorted.transform = "r"

        sem_z = spreg.ML_Error(y_vec, X_mat, w=W_sorted,
                               name_y="log_prezzo",
                               name_x=X_cols + zone_dummies.columns.tolist())
        print(f"  SEM λ = {sem_z.lam:.4f}")
        print(f"  β_tmin_walk_medio = {sem_z.betas[1][0]:.4f}")

        sem_rows = []
        for nm, b, s in zip(
            ["intercept"] + X_cols + zone_dummies.columns.tolist(),
            sem_z.betas.flatten(),
            sem_z.std_err
        ):
            pval = 2 * (1 - _norm.cdf(abs(b / s))) if s > 0 else np.nan
            sem_rows.append({"variable": nm, "coef": round(b, 4),
                             "se": round(s, 4), "pval": round(pval, 4)})
        sem_rows.append({"variable": "lambda", "coef": round(sem_z.lam, 4),
                         "se": round(sem_z.lam_std_err, 4), "pval": np.nan})
        save(pd.DataFrame(sem_rows), "step10_hedonic_sem.csv")
    else:
        print("\n[I] Nessuna autocorrelazione significativa — SEM non necessario.")

except Exception as e:
    print(f"\n  WARN diagnostica spaziale: {e}")

# ── J. SUMMARY TESTUALE ───────────────────────────────────────────────────────
print("\n[J] Scrittura summary...")

# Recupera β_tmin dalla spec baseline
beta_t, pval_t, r2_z, nobs_z = np.nan, np.nan, np.nan, 0
for res, lbl in results_ols:
    if "baseline" in lbl and "tmin_walk_medio" in res.params:
        beta_t = res.params["tmin_walk_medio"]
        pval_t = res.pvalues["tmin_walk_medio"]
        r2_z   = res.rsquared
        nobs_z = int(res.nobs)
        break

impl_row       = next((r for r in implicit_rows
                       if "baseline" in r["spec"] and r["variabile"] == "tmin_walk_medio"), {})
impl_price_val = impl_row.get("prezzo_implicito_euro_m2")
impl_price_str = f"{impl_price_val:.0f}" if isinstance(impl_price_val, float) else "—"
stars_t = "***" if pval_t < 0.01 else "**" if pval_t < 0.05 else "*" if pval_t < 0.1 else ""

demo_note = "\n> ATTENZIONE: risultati basati su prezzi SINTETICI (--demo). Sostituire con dati OMI reali.\n" if args.demo else ""

summary = f"""# Step 10 — Modello edonico prezzi immobili × accessibilità (tmin_walk)
{demo_note}
## Framework teorico
Rosen (1974) / Rosen-Roback (1982): se l'accessibilità ai servizi ha valore, deve essere capitalizzata
nei prezzi degli immobili.

Specificazione:
  log(prezzo_i) = α + β₁·tmin_walk_i + β₂·log(dist_centro_i) + β₃·log(reddito_i) + γ·zona_OMI + ε

Variabile principale: tmin_walk (minuti ORS foot-walking per coprire le 10 categorie).
Un β₁ < 0 indica: accessibilità migliore (tmin basso) → prezzi più alti (capitalizzazione).

## Dati
- Prezzi OMI residenziali 2025-2 (€/m², stato Normale) per {len(zone_agg)} zone OMI di Bologna.
  {'[DEMO: prezzi sintetici indicativi — non usare in tesi definitiva]' if args.demo else '[Dati ufficiali Agenzia Entrate]'}
- tmin_walk aggregato a livello zona OMI (media delle {len(df)} celle H3 con routing ORS).

## Nota metodologica
L'analisi a livello zona (N={len(zone_agg)}) è l'unica onesta con prezzi OMI:
il prezzo è costante dentro la zona. La misura tmin_walk varia a livello H3 → si usa la media di zona.
Per un'analisi H3-level servono prezzi da listing (Immobiliare.it / Idealista).

## Risultati OLS zona-livello (N={nobs_z})
| Spec | β_tmin_walk | p | R² |
|------|-------------|---|-----|
| Baseline (tmin_walk totale) | {beta_t:.4f} | {pval_t:.3f}{stars_t} | {r2_z:.3f} |

## Prezzo implicito dell'accessibilità
β_tmin × p̄ = {beta_t:.4f} × {p_bar:.0f} = **{impl_price_str} €/m² per minuto**.
Interpretazione: un aumento di 1 minuto nel tempo di copertura (peggioramento) è associato
a una variazione di {impl_price_str} €/m² nel prezzo di vendita residenziale.

## Connessione con risultato principale (SEM/OLS)
- OLS equity (Step 8b): il reddito è positivamente correlato a tmin_walk → aree povere hanno
  accessibilità peggiore. Nel SEM il coefficiente si riduce (struttura spaziale domina).
- Modello edonico (Step 10): se β_tmin < 0 e significativo → il mercato capitalizza
  l'accessibilità misurata in minuti reali → coerente con Rosen-Roback.
  Se β_tmin n.s. → l'accessibilità non è prezzata → spazio per inefficienza di mercato.

## Robustezza metodologica
La specificazione D6 in Step 8 confronta tmin_walk (routing ORS) con kdist_haversine:
se i coefficienti di reddito sono simili tra le due misure, il risultato non dipende dalla
scelta della metrica di accessibilità.

## Prossimi passi
1. Sostituire prezzi sintetici con dati OMI reali (SPID → Forniture dati OMI).
2. Se si ottengono prezzi da listing (Immobiliare.it), stimare a livello H3 (N≈800).
3. Aggiungere interazione tmin_walk × reddito per testare WTP eterogenea.
4. Confrontare β_tmin_pub vs β_tmin_prv (capitalizzazione servizi pubblici vs privati).
5. Aggiungere tmin_bike e tmin_transit come regressori alternativi (sensitivity).
"""

with open(os.path.join(OUT, "step10_summary.md"), "w") as f:
    f.write(summary)

print(summary)
print("=" * 65)
print(f"Output salvati in: {OUT}")
print("Done.")
