"""
08_ols_equity.py
----------------
Analisi econometrica dell'equity dell'accessibilità urbana a Bologna.

Segue il disegno del memo Colantone (Sezioni 7 e 9):

  Step A — Statistiche descrittive per quintile di reddito
  Step B — OLS baseline (livelli + log dep. var.)
  Step C — Diagnostica spaziale: Moran's I sui residui OLS
  Step D — Robustezza:
            D1. reddito_medio al posto di reddito_mediano (mostra effetto Colli)
            D2. IDISE_2021 come variabile socioeconomica alternativa
            D3. qk_r1km come dep. var. alternativa
            D4. Esclusione Colli (drop San Luca) invece di dummy
            D5. Scenario conservativo (337 celle) se file disponibile

Variabile dipendente principale:
  tmin_walk — tempo minimo (minuti, routing ORS foot-walking) per coprire
              le 10 categorie essenziali (da 02_tmin_bologna.py)

  Legacy/robustezza (Step D6):
  kdist_maxdist_km — raggio minimo (km, Haversine) — da 02_kdist_bologna.py

Regressore chiave:
  reddito_mediano_2023 — reddito imponibile mediano per area statistica (Bologna API)

Controlli:
  dist_center_km          — distanza da Piazza Maggiore (posizione geografica)
  C(omi_zone_type)        — tipo zona OMI (FE categorica: 5 livelli)
  log1p(n_contribuenti)   — proxy dimensione/densità area statistica
  colli_dummy             — San Luca (outlier collinare con privazione volontaria)

Output (outputs_step8/):
  step_A_quintile_table.csv
  step_B_ols_main.csv
  step_B_ols_log.csv
  step_C_moran.csv
  step_D_robustness.csv
  step_D_robustness_summary.md

Uso:
  cd /path/to/tesi15m_bologna
  python src/08_ols_equity.py

  # Richiede che 02d_merge_tmin.py sia stato eseguito:
  #   data_processed/{RUN_TAG}_tmin_panel.parquet

  RUN_TAG=bologna_res9_v1_home_cons python src/08_ols_equity.py  # scenario conservativo
"""

import os
import warnings
import numpy as np
import pandas as pd
import geopandas as gpd
import statsmodels.formula.api as smf
import statsmodels.api as sm
from statsmodels.stats.outliers_influence import variance_inflation_factor
from scipy import stats
import patsy

warnings.filterwarnings("ignore")

# ── PySAL per econometria spaziale ──────────────────────────────────────────
import libpysal
from esda.moran import Moran
import spreg

try:
    import h3 as h3lib
    HAS_H3 = True
except ImportError:
    HAS_H3 = False

# ---------------------------------------------------------------
# CONFIG
# ---------------------------------------------------------------
RUN_TAG  = os.environ.get("RUN_TAG", "bologna_res9_v1_home_incl")
DATA_DIR = os.environ.get("DATA_DIR", "data_processed")
OUT_DIR  = os.environ.get("OUT_DIR",  "outputs_step8")
os.makedirs(OUT_DIR, exist_ok=True)

INCOME_COL   = "reddito_mediano_k"   # coefficiente in min per 1000€
DEP_VAR      = "tmin_walk"           # minuti ORS foot-walking (principale)
DEP_VAR_LEGACY = "kdist_maxdist_km"  # haversine km (robustezza D6)
COLLI_AREA   = "San Luca"

# OMI baseline category (la più frequente diventa il riferimento automatico in patsy)
# Semicentrale è la categoria di riferimento implicita (più comune: 442 celle)

# ---------------------------------------------------------------
# HELPERS
# ---------------------------------------------------------------
def _sep(title: str):
    print(f"\n{'='*62}")
    print(f"  {title}")
    print('='*62)


def _stars(pval: float) -> str:
    if pval < 0.01:  return "***"
    if pval < 0.05:  return "**"
    if pval < 0.1:   return "*"
    return ""


def _model_row(label: str, res, var: str) -> dict:
    """Estrae coeff, se, t, p per una variabile da un risultato OLS."""
    try:
        coef = res.params[var]
        se   = res.bse[var]
        pval = res.pvalues[var]
        return {"spec": label, "variable": var,
                "coef": coef, "se": se, "pval": pval,
                "stars": _stars(pval), "N": int(res.nobs), "R2": res.rsquared}
    except KeyError:
        return {"spec": label, "variable": var,
                "coef": np.nan, "se": np.nan, "pval": np.nan,
                "stars": "", "N": int(res.nobs), "R2": res.rsquared}


def _print_model(label: str, res, key_vars=None):
    """Stampa un riepilogo compatto del modello."""
    print(f"\n  [{label}]")
    print(f"  N={int(res.nobs)}  R²={res.rsquared:.3f}  "
          f"Adj-R²={res.rsquared_adj:.3f}  "
          f"F-stat={res.fvalue:.2f}  p(F)={res.f_pvalue:.4f}")
    if key_vars is None:
        key_vars = [v for v in res.params.index if not v.startswith("omi_zone_type")]
    print(f"  {'Variable':<38} {'Coef':>10} {'SE':>10} {'p':>8} {'':>4}")
    print(f"  {'-'*70}")
    for v in key_vars:
        if v in res.params:
            coef = res.params[v]
            se   = res.bse[v]
            pval = res.pvalues[v]
            st   = _stars(pval)
            print(f"  {v:<38} {coef:>10.4f} {se:>10.4f} {pval:>8.4f} {st:>4}")
    # OMI zone types (FE)
    omi_vars = [v for v in res.params.index if v.startswith("omi_zone_type")]
    if omi_vars:
        print(f"  {'C(omi_zone_type) FE':<38} {'[inclusi]':>10}")


def _save_csv(df: pd.DataFrame, fname: str):
    path = os.path.join(OUT_DIR, fname)
    df.to_csv(path, index=False)
    print(f"  → {path}")


# ---------------------------------------------------------------
# 1) CARICA E ASSEMBLA DATI
# ---------------------------------------------------------------
_sep("CARICAMENTO DATI")

p_asc   = os.path.join(DATA_DIR, f"{RUN_TAG}_equity_asc.parquet")
p_omi   = os.path.join(DATA_DIR, f"{RUN_TAG}_equity_joined.parquet")
p_tmin  = os.path.join(DATA_DIR, f"{RUN_TAG}_tmin_panel.parquet")

if not os.path.exists(p_asc):
    raise FileNotFoundError(
        f"File non trovato: {p_asc}\n"
        f"Eseguire prima: python src/07d_join_equity_aree_statistiche.py"
    )
if not os.path.exists(p_tmin):
    raise FileNotFoundError(
        f"File non trovato: {p_tmin}\n"
        f"Eseguire prima:\n"
        f"  python src/02_tmin_bologna.py --mode foot-walking\n"
        f"  python src/02d_merge_tmin.py"
    )

df_asc  = pd.read_parquet(p_asc)
df_omi  = pd.read_parquet(p_omi)[["h3", "omi_zone_type"]]
df_tmin = pd.read_parquet(p_tmin)

# Colonne tmin da tenere + popolazione se presente
tmin_keep = ["h3", "tmin_walk", "score15_walk", "c15_walk"]
if "popolazione" in df_tmin.columns:
    tmin_keep.append("popolazione")
# v16 sensitivity (opzionale — presenti se 02_tmin_bologna.py --target all_v16 è stato eseguito)
for _v16_col in ["tmin_walk_v16", "score16_walk", "c16_walk"]:
    if _v16_col in df_tmin.columns:
        tmin_keep.append(_v16_col)
# kdist_maxdist_km già presente in df_asc — non aggiungere a tmin_keep per evitare colonne duplicate _x/_y dopo merge
df_tmin = df_tmin[tmin_keep]

df = df_asc.merge(df_omi, on="h3", how="left").merge(df_tmin, on="h3", how="left")

# Solo home cells con tmin_walk calcolato
df = df[df[DEP_VAR].notna()].copy()
print(f"Home cells caricate: {len(df)}")

# Popolazione: flag se disponibile
HAS_POP = "popolazione" in df.columns and df["popolazione"].notna().any()
if HAS_POP:
    # Clip a 0 (nessun hex con pop negativa) e sostituisci NaN con 0
    df["popolazione"] = df["popolazione"].fillna(0).clip(lower=0)
    pop_tot = df["popolazione"].sum()
    print(f"Popolazione disponibile: {HAS_POP} — totale={pop_tot:,.0f} abitanti")
else:
    print("NOTA: colonna 'popolazione' non disponibile — OLS non pesata per popolazione.")
    print("      Esegui: python src/02e_popolazione_h3.py && python src/02d_merge_tmin.py")

# Flag sensitivity v16 (Step D7/D8)
HAS_V16    = "tmin_walk_v16" in df.columns and df["tmin_walk_v16"].notna().sum() > 50
HAS_SCORE16 = "score16_walk"  in df.columns and df["score16_walk"].notna().sum()  > 50
print(f"  tmin_walk_v16  disponibile: {HAS_V16}"
      + (" ← sensitivity 16 cat." if HAS_V16 else
         " — esegui: python src/02_tmin_bologna.py --target all_v16 && python src/02d_merge_tmin.py"))
print(f"  score16_walk   disponibile: {HAS_SCORE16}")

# ── Variabili derivate ───────────────────────────────────────────────────────
df["log_tmin_walk"]           = np.log1p(df["tmin_walk"])
df["log_kdist"]               = np.log1p(df["kdist_maxdist_km"])  # legacy robustezza
df["log_n_contribuenti"]      = np.log1p(df["n_contribuenti_2023"])
df["colli_dummy"]             = (df["asc_name"] == COLLI_AREA).astype(int)
# Scala reddito a €1000 per leggibilità coefficienti
df["reddito_mediano_k"]       = df["reddito_mediano_2023"]       / 1000
df["reddito_medio_k"]         = df["reddito_medio_2023"]         / 1000

# Quintili di reddito mediano (per Step A)
df["reddito_mediano_q5"] = pd.qcut(
    df["reddito_mediano_2023"].rank(method="first"),
    q=5, labels=[1, 2, 3, 4, 5]
)

# OMI zone: rimuovi NaN (1 cella) e normalizza il nome per patsy
df = df[df["omi_zone_type"].notna()].copy()
df["omi_zone_type"] = df["omi_zone_type"].str.strip()

print(f"Sample dopo pulizia omi_zone_type: {len(df)}")
print(f"Distribuzione omi_zone_type:\n{df['omi_zone_type'].value_counts().to_string()}")
print(f"Colli (San Luca): {df['colli_dummy'].sum()} celle")


# ---------------------------------------------------------------
# STEP A — Statistiche descrittive per quintile di reddito
# ---------------------------------------------------------------
_sep("STEP A — Descrittive per quintile di reddito mediano")

def _wavg(series, weights):
    """Media pesata (population-weighted); fallback a media semplice se pesi mancanti."""
    w = weights.reindex(series.index).fillna(0)
    if w.sum() == 0:
        return series.mean()
    return np.average(series, weights=w)

step_a_rows = []
for q in [1, 2, 3, 4, 5]:
    sub = df[df["reddito_mediano_q5"] == q]
    w   = sub["popolazione"] if HAS_POP else pd.Series(1, index=sub.index)

    row = {
        "quintile":              q,
        "n_celle":               len(sub),
        "pop_totale":            sub["popolazione"].sum() if HAS_POP else np.nan,
        "reddito_mediano_med":   sub[INCOME_COL].median(),
        "reddito_medio_med":     sub["reddito_medio_2023"].median(),
        # Accessibilità non pesata (confrontabilità con letteratura)
        "tmin_walk_median":      sub[DEP_VAR].median(),
        "tmin_walk_mean":        sub[DEP_VAR].mean(),
        "tmin_walk_p90":         sub[DEP_VAR].quantile(0.9),
        # Accessibilità pesata per popolazione (l'abitante medio nel quintile)
        "tmin_walk_wmean":       _wavg(sub[DEP_VAR], w),
        "qk_r1km_median":        sub["qk_r1km"].median(),
        "dist_center_km_med":    sub["dist_center_km"].median(),
        "idise_median":          sub["idise_2021"].median(),
        "share_omi_centro":      (sub["omi_zone_type"] == "Centro").mean(),
        "share_omi_residenz":    (sub["omi_zone_type"] == "Residenziale").mean(),
    }
    step_a_rows.append(row)
    pop_str = f"pop={row['pop_totale']:>7,.0f}  " if HAS_POP else ""
    print(f"  Q{q}: n={row['n_celle']:>4}  {pop_str}"
          f"reddito_med={row['reddito_mediano_med']*1000:>7.0f}€  "
          f"tmin_med={row['tmin_walk_median']:.1f}min  "
          f"tmin_wmean={row['tmin_walk_wmean']:.1f}min  "
          f"dist_ctr={row['dist_center_km_med']:.2f}km")

step_a = pd.DataFrame(step_a_rows)
_save_csv(step_a, "step_A_quintile_table.csv")


# ---------------------------------------------------------------
# STEP A2 — CDF di tmin_walk pesata per popolazione (Abbiasov Fig. 2a)
# ---------------------------------------------------------------
_sep("STEP A2 — CDF tmin_walk (pesata per popolazione)")

_df_cdf_src = df[["tmin_walk", "popolazione"]].dropna(subset=["tmin_walk"]).copy()

if HAS_POP and _df_cdf_src["popolazione"].notna().any():
    _df_cdf = _df_cdf_src.sort_values("tmin_walk").copy()
    _df_cdf["pop_w"] = _df_cdf["popolazione"].fillna(0).clip(lower=0)
    _df_cdf["pop_cumsum"] = _df_cdf["pop_w"].cumsum()
    _pop_tot_cdf = _df_cdf["pop_w"].sum()
    _df_cdf["pop_cdf"] = _df_cdf["pop_cumsum"] / _pop_tot_cdf
    _weighted = True
else:
    _df_cdf = _df_cdf_src.sort_values("tmin_walk").copy()
    _df_cdf["pop_cdf"] = np.arange(1, len(_df_cdf) + 1) / len(_df_cdf)
    _weighted = False
    print("  NOTA: popolazione non disponibile — CDF non pesata (per cella)")

_pct_15min = _df_cdf[_df_cdf["tmin_walk"] <= 15]["pop_cdf"].max()
_tmin_med_res = _df_cdf[_df_cdf["pop_cdf"] >= 0.5]["tmin_walk"].iloc[0]
_tmin_p90_res = _df_cdf[_df_cdf["pop_cdf"] >= 0.9]["tmin_walk"].iloc[0]

_label = "Abitanti" if _weighted else "Celle"
print(f"\n  Distribuzione tmin_walk ({'pesata per popolazione' if _weighted else 'non pesata'}):")
print(f"  {_label} in zona 15MC (tmin ≤ 15 min): {_pct_15min * 100:.1f}%")
print(f"  tmin_walk del residente mediano:        {_tmin_med_res:.1f} min")
print(f"  tmin_walk al 90° percentile:            {_tmin_p90_res:.1f} min")

_save_csv(_df_cdf[["tmin_walk", "pop_cdf"]].rename(columns={"pop_cdf": "pop_cdf"}),
          "step_A2_cdf_tmin.csv")


# ---------------------------------------------------------------
# STEP B — OLS baseline
# ---------------------------------------------------------------
_sep("STEP B — OLS baseline")

# Campione comune a tutte le spec del baseline (esclude NaN su tutte le var)
base_vars = [DEP_VAR, "log_tmin_walk", "log_kdist", INCOME_COL, "dist_center_km",
             "omi_zone_type", "log_n_contribuenti", "colli_dummy"]
pop_var = ["popolazione"] if HAS_POP else []
v16_vars = [c for c in ["tmin_walk_v16", "score16_walk", "c16_walk"] if c in df.columns]
df_base = df[base_vars + pop_var + v16_vars + ["h3", "asc_name", "reddito_medio_k",
             "reddito_mediano_2023", "qk_r1km", "idise_2021",
             "reddito_mediano_q5", "kdist_maxdist_km"]].dropna(
    subset=[INCOME_COL, "log_n_contribuenti"]
).copy()
# pandas 3.x usa StringDtype per le colonne string; patsy richiede object
for _c in df_base.select_dtypes(include="string").columns:
    df_base[_c] = df_base[_c].astype(object)
print(f"\nSample baseline (reddito_mediano non-NaN): {len(df_base)}")

# Pesi di popolazione per WLS (se disponibili)
# Nota: SEM spaziale (spreg.ML_Error) non supporta pesi → resta OLS non pesata
# La WLS qui fornisce la stima «dal punto di vista dell'abitante medio»
if HAS_POP:
    _pop_weights = df_base["popolazione"].clip(lower=1)   # min 1 per evitare peso=0
    print(f"  WLS attiva — pesi = popolazione (min=1, max={_pop_weights.max():.0f})")
else:
    _pop_weights = None
    print("  OLS non pesata (popolazione non disponibile)")

# ── Formula base ─────────────────────────────────────────────────────────────
# DEP_VAR = tmin_walk (minuti ORS walking)
FORMULA_BASE = (
    f"{DEP_VAR} ~ {INCOME_COL} + dist_center_km "
    f"+ C(omi_zone_type, Treatment('Semicentrale')) "
    f"+ log_n_contribuenti + colli_dummy"
)

FORMULA_LOG = (
    f"log_tmin_walk ~ {INCOME_COL} + dist_center_km "
    f"+ C(omi_zone_type, Treatment('Semicentrale')) "
    f"+ log_n_contribuenti + colli_dummy"
)

if _pop_weights is not None:
    res_base = smf.wls(FORMULA_BASE, data=df_base,
                       weights=_pop_weights).fit(cov_type="HC3")
    res_log  = smf.wls(FORMULA_LOG,  data=df_base,
                       weights=_pop_weights).fit(cov_type="HC3")
else:
    res_base = smf.ols(FORMULA_BASE, data=df_base).fit(cov_type="HC3")
    res_log  = smf.ols(FORMULA_LOG,  data=df_base).fit(cov_type="HC3")

KEY_VARS = [INCOME_COL, "dist_center_km", "log_n_contribuenti", "colli_dummy", "Intercept"]

_print_model("OLS livelli  (dep: tmin_walk [min ORS])", res_base, KEY_VARS)
_print_model("OLS log      (dep: log1p(tmin_walk))",  res_log,  KEY_VARS)

# Salva coefficienti
b_rows = []
for var in res_base.params.index:
    b_rows.append({
        "spec": "B_livelli",
        "variable": var,
        "coef": res_base.params[var],
        "se":   res_base.bse[var],
        "tstat":res_base.tvalues[var],
        "pval": res_base.pvalues[var],
        "stars":_stars(res_base.pvalues[var]),
        "N":    int(res_base.nobs),
        "R2":   res_base.rsquared,
        "R2_adj": res_base.rsquared_adj,
    })
for var in res_log.params.index:
    b_rows.append({
        "spec": "B_log",
        "variable": var,
        "coef": res_log.params[var],
        "se":   res_log.bse[var],
        "tstat":res_log.tvalues[var],
        "pval": res_log.pvalues[var],
        "stars":_stars(res_log.pvalues[var]),
        "N":    int(res_log.nobs),
        "R2":   res_log.rsquared,
        "R2_adj": res_log.rsquared_adj,
    })

_save_csv(pd.DataFrame(b_rows), "step_B_ols_baseline.csv")

# Interpretazione coefficiente chiave
coef_med  = res_base.params[INCOME_COL]
pval_med  = res_base.pvalues[INCOME_COL]
print(f"\n  Interpretazione: un aumento di 1.000 € nel reddito mediano è associato a "
      f"{coef_med:+.4f} min di tmin_walk (p={pval_med:.4f}{_stars(pval_med)})")
coef_log = res_log.params[INCOME_COL]
print(f"  Spec. log:      un aumento di 1.000 € → {coef_log:+.4f} log-min "
      f"≈ {coef_log*100:+.2f}% di tmin_walk (appross.)")

# ── Partial R² di reddito_mediano_k ──────────────────────────────────────────
# Confronto R²(full) − R²(restricted senza reddito) = varianza spiegata dal solo reddito
FORMULA_RESTRICTED_B = (
    f"{DEP_VAR} ~ dist_center_km "
    f"+ C(omi_zone_type, Treatment('Semicentrale')) "
    f"+ log_n_contribuenti + colli_dummy"
)
if _pop_weights is not None:
    _res_restr_b = smf.wls(FORMULA_RESTRICTED_B, data=df_base,
                            weights=_pop_weights).fit()
else:
    _res_restr_b = smf.ols(FORMULA_RESTRICTED_B, data=df_base).fit()

_partial_r2_reddito = res_base.rsquared - _res_restr_b.rsquared
print(f"\n  Partial R² di {INCOME_COL}:  {_partial_r2_reddito:.4f}")
print(f"  R²(full)={res_base.rsquared:.4f}  R²(restricted)={_res_restr_b.rsquared:.4f}")
print(f"  → {_partial_r2_reddito*100:.1f}% della varianza di tmin_walk è spiegata "
      f"dal reddito al netto dei controlli geografici")

_partial_r2_rows = [{
    "model":        "B_livelli",
    "variable":     INCOME_COL,
    "partial_r2":   _partial_r2_reddito,
    "r2_full":      res_base.rsquared,
    "r2_restricted": _res_restr_b.rsquared,
}]
_save_csv(pd.DataFrame(_partial_r2_rows), "step_B_partial_r2.csv")


# ---------------------------------------------------------------
# STEP B3 — Interazione reddito × distanza dal centro
# ---------------------------------------------------------------
_sep("STEP B3 — Interazione reddito × distanza")

# Centra le variabili per ridurre la multicollinearità dell'interazione.
# Con variabili centrate, i coefficienti principali si interpretano
# "all'altra variabile alla sua media" (Brambor et al. 2006, PA).
mean_reddito = df_base[INCOME_COL].mean()
mean_dist    = df_base["dist_center_km"].mean()
df_base["reddito_mediano_k_c"] = df_base[INCOME_COL]      - mean_reddito
df_base["dist_center_km_c"]    = df_base["dist_center_km"] - mean_dist

print(f"  Media reddito_mediano_k = {mean_reddito:.3f} (€{mean_reddito*1000:.0f})")
print(f"  Media dist_center_km    = {mean_dist:.3f} km")

FORMULA_INTER = (
    f"{DEP_VAR} ~ reddito_mediano_k_c * dist_center_km_c "
    f"+ C(omi_zone_type, Treatment('Semicentrale')) "
    f"+ log_n_contribuenti + colli_dummy"
)

if _pop_weights is not None:
    res_inter = smf.wls(FORMULA_INTER, data=df_base,
                        weights=_pop_weights).fit(cov_type="HC3")
else:
    res_inter = smf.ols(FORMULA_INTER, data=df_base).fit(cov_type="HC3")

_print_model("WLS interazione reddito×distanza (variabili centrate)", res_inter,
             ["reddito_mediano_k_c", "dist_center_km_c",
              "reddito_mediano_k_c:dist_center_km_c",
              "log_n_contribuenti", "colli_dummy", "Intercept"])

# ── Effetti marginali del reddito a diversi livelli di distanza ───────────────
# ∂tmin/∂reddito_c = β_reddito + β_inter × (dist - mean_dist)
# SE via delta method (Brambor et al. 2006)
b_r   = res_inter.params["reddito_mediano_k_c"]
b_rd  = res_inter.params["reddito_mediano_k_c:dist_center_km_c"]
se_r  = res_inter.bse["reddito_mediano_k_c"]
se_rd = res_inter.bse["reddito_mediano_k_c:dist_center_km_c"]
cov_r_rd = res_inter.cov_params().loc[
    "reddito_mediano_k_c", "reddito_mediano_k_c:dist_center_km_c"
]

print(f"\n  Effetto marginale del reddito (∂tmin/∂reddito_k) per distanza dal centro:")
print(f"  = β_reddito + β_inter × (dist − {mean_dist:.1f} km)")
print(f"  {'Distanza':>10}  {'ME':>8}  {'SE(ME)':>8}  {'p':>8}  {'':>4}")
print(f"  {'─'*46}")

me_rows = []
for dist_km in [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0]:
    d_c  = dist_km - mean_dist
    me   = b_r + b_rd * d_c
    se_me = np.sqrt(
        se_r**2 + (d_c**2) * se_rd**2 + 2.0 * d_c * cov_r_rd
    )
    t_me = me / se_me if se_me > 0 else np.nan
    p_me = float(2 * stats.t.sf(abs(t_me), df=int(res_inter.df_resid)))
    st   = _stars(p_me)
    print(f"  {dist_km:>8.1f} km  {me:>+8.4f}  {se_me:>8.4f}  {p_me:>8.4f}  {st:>4}")
    me_rows.append({
        "dist_km": dist_km, "dist_c": d_c,
        "me_reddito_k": me, "se_me": se_me,
        "p_me": p_me, "stars": st
    })

me_df = pd.DataFrame(me_rows)
_save_csv(me_df, "step_B3_marginal_effects.csv")

# Salva coefficienti spec interazione
inter_rows = []
for var in res_inter.params.index:
    inter_rows.append({
        "spec": "B3_inter", "variable": var,
        "coef": res_inter.params[var], "se": res_inter.bse[var],
        "tstat": res_inter.tvalues[var], "pval": res_inter.pvalues[var],
        "stars": _stars(res_inter.pvalues[var]),
        "N": int(res_inter.nobs),
        "R2": res_inter.rsquared, "R2_adj": res_inter.rsquared_adj,
    })
_save_csv(pd.DataFrame(inter_rows), "step_B3_interaction.csv")

# ── Interpretazione ───────────────────────────────────────────────────────────
b_inter_pval = res_inter.pvalues.get("reddito_mediano_k_c:dist_center_km_c", np.nan)
print(f"\n  β_interazione = {b_rd:+.4f}  (p={b_inter_pval:.4f}{_stars(b_inter_pval)})")
if b_inter_pval < 0.1:
    if b_rd > 0:
        print("  → L'effetto del reddito AUMENTA con la distanza dal centro.")
        print("    In periferia, le aree più ricche hanno accessibilità significativamente migliore.")
        print("    Al centro l'effetto si annulla: tutti i quartieri centrali sono accessibili.")
    else:
        print("  → L'effetto del reddito DIMINUISCE con la distanza.")
        print("    Inatteso: il canale di mercato è più forte al centro che in periferia.")
else:
    print(f"  → Interazione non significativa (p={b_inter_pval:.3f}).")
    print("    L'effetto del reddito non varia sistematicamente con la distanza dal centro.")
    print("    La non-linearità osservata nello Step A è spiegata da altri fattori spaziali.")

# ── Nota metodologica ────────────────────────────────────────────────────────
print("\n  Nota: β_reddito_c e β_dist_c si interpretano alla media dell'altra variabile.")
print(f"    β_reddito alla dist. media ({mean_dist:.1f} km): {b_r:+.4f} min per €1000")
print(f"    Zona periferia (7 km):                           "
      f"{b_r + b_rd*(7.0-mean_dist):+.4f} min per €1000")
print(f"    Zona centro (2 km):                              "
      f"{b_r + b_rd*(2.0-mean_dist):+.4f} min per €1000")


# ---------------------------------------------------------------
# STEP B4 — Spline cubica reddito–tmin (non-parametrica, Abbiasov Fig. 4b)
# ---------------------------------------------------------------
_sep("STEP B4 — Spline cubica reddito–tmin")

# Natural cubic spline con 4 gradi di libertà (3 nodi interni ai quartili del reddito).
# cr() è disponibile direttamente nella formula string di statsmodels/patsy.
FORMULA_SPLINE = (
    f"{DEP_VAR} ~ cr({INCOME_COL}, df=4) + dist_center_km "
    f"+ C(omi_zone_type, Treatment('Semicentrale')) "
    f"+ log_n_contribuenti + colli_dummy"
)

try:
    if _pop_weights is not None:
        res_spline = smf.wls(FORMULA_SPLINE, data=df_base,
                             weights=_pop_weights).fit(cov_type="HC3")
    else:
        res_spline = smf.ols(FORMULA_SPLINE, data=df_base).fit(cov_type="HC3")

    _delta_aic = res_spline.aic - res_base.aic
    print(f"\n  [Spline cubica su {INCOME_COL} (df=4)]")
    print(f"  N={int(res_spline.nobs)}  R²={res_spline.rsquared:.3f}  "
          f"Adj-R²={res_spline.rsquared_adj:.3f}")
    print(f"  AIC spline={res_spline.aic:.2f}  AIC lineare={res_base.aic:.2f}  "
          f"ΔAIC={_delta_aic:+.2f}", end="")
    if _delta_aic < -4:
        print("  → supporto sostanziale per non-linearità (ΔAIC < −4)")
    elif _delta_aic < 0:
        print("  → lieve preferenza per spline")
    else:
        print("  → modello lineare adeguato (spline non migliora il fit)")

    # Predizioni su griglia: reddito da min a max, altri regressori alla media
    _reddito_grid = np.linspace(df_base[INCOME_COL].min(),
                                df_base[INCOME_COL].max(), 100)
    _pred_df = pd.DataFrame({
        INCOME_COL:            _reddito_grid,
        "dist_center_km":      df_base["dist_center_km"].mean(),
        "log_n_contribuenti":  df_base["log_n_contribuenti"].mean(),
        "colli_dummy":         0,
        "omi_zone_type":       "Semicentrale",
    })
    # StringDtype → object per patsy
    for _c in _pred_df.select_dtypes(include="string").columns:
        _pred_df[_c] = _pred_df[_c].astype(object)

    _pred_frame = res_spline.get_prediction(_pred_df).summary_frame(alpha=0.05)
    _pred_df["tmin_pred"]           = _pred_frame["mean"].values
    _pred_df["tmin_pred_se"]        = _pred_frame["mean_se"].values
    _pred_df["tmin_pred_ci95_low"]  = _pred_frame["mean_ci_lower"].values
    _pred_df["tmin_pred_ci95_high"] = _pred_frame["mean_ci_upper"].values
    _pred_df["reddito_euro"]        = _pred_df[INCOME_COL] * 1000

    _spline_out = _pred_df[["reddito_euro", "tmin_pred", "tmin_pred_se",
                             "tmin_pred_ci95_low", "tmin_pred_ci95_high"]].copy()
    _save_csv(_spline_out, "step_B4_spline_predictions.csv")

    # Sintesi curva: tmin stimata agli estremi del reddito
    _t_low  = _pred_df["tmin_pred"].iloc[0]
    _t_high = _pred_df["tmin_pred"].iloc[-1]
    _r_low  = _pred_df["reddito_euro"].iloc[0]
    _r_high = _pred_df["reddito_euro"].iloc[-1]
    print(f"\n  tmin stimata (spline):")
    print(f"    reddito {_r_low:,.0f}€ (Q1) → {_t_low:.1f} min")
    print(f"    reddito {_r_high:,.0f}€ (Q5) → {_t_high:.1f} min")
    print(f"    differenza Q5–Q1: {_t_high - _t_low:+.1f} min "
          f"({'migliore' if _t_high < _t_low else 'peggiore'} accessibilità "
          f"per i redditi alti)")

except Exception as _e_spline:
    print(f"\n  WARN: spline non disponibile — {_e_spline}")
    print("  Verifica: patsy >= 0.5 installato? "
          "(cr() = natural cubic spline, built-in in statsmodels formula API)")


# ---------------------------------------------------------------
# STEP C — Diagnostica spaziale: Moran's I sui residui OLS
# ---------------------------------------------------------------
_sep("STEP C — Moran's I sui residui OLS")

if not HAS_H3:
    print("  SKIP — libreria h3 non trovata")
else:
    # Costruisci matrice di adiacenza H3 (k-ring 1 = 6 vicini)
    cells_in_sample = df_base["h3"].tolist()
    cell_set = set(cells_in_sample)
    cell_idx = {c: i for i, c in enumerate(cells_in_sample)}

    # Neighbors dict: {idx → [idx_neighbor, ...]}
    neighbors_dict = {}
    for c in cells_in_sample:
        i = cell_idx[c]
        try:
            ring = set(h3lib.grid_disk(c, 1)) - {c}   # h3 v4 (list → set)
        except AttributeError:
            ring = set(h3lib.k_ring(c, 1)) - {c}      # h3 v3
        nbrs = [cell_idx[nb] for nb in ring if nb in cell_set]
        neighbors_dict[i] = nbrs

    # Rimuovi celle senza vicini nel campione (isole)
    n_islands = sum(1 for v in neighbors_dict.values() if len(v) == 0)
    if n_islands > 0:
        print(f"  Celle senza vicini nel campione: {n_islands} (trattate come isole)")

    W = libpysal.weights.W(neighbors_dict, silence_warnings=True)
    W.transform = "r"  # row-standardized

    residuals = res_base.resid.values

    mi = Moran(residuals, W, two_tailed=True)
    print(f"\n  Moran's I sui residui OLS (dep: kdist livelli):")
    print(f"  I  = {mi.I:.4f}")
    print(f"  E[I] = {mi.EI:.4f}  (valore atteso sotto H0)")
    print(f"  z  = {mi.z_norm:.4f}")
    print(f"  p  = {mi.p_norm:.4f}  {_stars(mi.p_norm)}")

    if mi.p_norm < 0.05:
        print(f"\n  ► Autocorrelazione spaziale significativa nei residui.")
        print(f"    Procedere con Lagrange Multiplier tests (LM-Lag vs LM-Error).")
    else:
        print(f"\n  ► Nessuna autocorrelazione spaziale significativa (p>{mi.p_norm:.2f}).")

    # LM tests (spreg OLS con spatial diagnostics)
    X_mat = res_base.model.exog
    y_mat = df_base[DEP_VAR].values

    try:
        ols_sp = spreg.OLS(
            y_mat.reshape(-1, 1),
            X_mat,
            w=W,
            spat_diag=True,
            name_y=DEP_VAR,
            name_x=list(res_base.model.exog_names),
        )
        lm_lag   = ols_sp.lm_lag
        lm_error = ols_sp.lm_error
        rlm_lag   = ols_sp.rlm_lag
        rlm_error = ols_sp.rlm_error

        print(f"\n  Lagrange Multiplier tests (Anselin & Bera 1998):")
        print(f"  LM-Lag   = {lm_lag[0]:.4f}   p = {lm_lag[1]:.4f}  {_stars(lm_lag[1])}")
        print(f"  LM-Error = {lm_error[0]:.4f}  p = {lm_error[1]:.4f}  {_stars(lm_error[1])}")
        print(f"  RLM-Lag  = {rlm_lag[0]:.4f}   p = {rlm_lag[1]:.4f}  {_stars(rlm_lag[1])}")
        print(f"  RLM-Err  = {rlm_error[0]:.4f}  p = {rlm_error[1]:.4f}  {_stars(rlm_error[1])}")

        if rlm_lag[1] < rlm_error[1]:
            print(f"\n  → RLM-Lag < RLM-Error: preferire modello Spatial Lag (SLM)")
        else:
            print(f"\n  → RLM-Error < RLM-Lag: preferire modello Spatial Error (SEM)")

        moran_rows = [
            {"test": "Moran_I",    "stat": mi.I,           "p": mi.p_norm},
            {"test": "LM_Lag",     "stat": lm_lag[0],      "p": lm_lag[1]},
            {"test": "LM_Error",   "stat": lm_error[0],    "p": lm_error[1]},
            {"test": "RLM_Lag",    "stat": rlm_lag[0],     "p": rlm_lag[1]},
            {"test": "RLM_Error",  "stat": rlm_error[0],   "p": rlm_error[1]},
        ]
    except Exception as e:
        print(f"  WARNING LM tests falliti: {e}")
        moran_rows = [{"test": "Moran_I", "stat": mi.I, "p": mi.p_norm}]

    _save_csv(pd.DataFrame(moran_rows), "step_C_moran.csv")

    # -----------------------------------------------------------
    # STEP E — Modelli spaziali (SEM + SLM per confronto)
    # -----------------------------------------------------------
    _sep("STEP E — Spatial Error Model (SEM) e Spatial Lag Model (SLM)")

    # X senza intercetta (spreg la aggiunge autonomamente)
    exog_names  = list(res_base.model.exog_names)
    intercept_i = exog_names.index("Intercept")
    X_no_const  = np.delete(X_mat, intercept_i, axis=1)
    x_names     = [n for n in exog_names if n != "Intercept"]

    def _print_spreg(label, model):
        print(f"\n  [{label}]")
        print(f"  N={model.n}  Pseudo-R²={model.pr2:.3f}  "
              f"Log-L={model.logll:.2f}  AIC={model.aic:.2f}")
        print(f"  {'Variable':<38} {'Coef':>10} {'SE':>10} {'z':>8} {'p':>8} {'':>4}")
        print(f"  {'-'*78}")
        # z_stat è lista di tuple (z, p)
        zs = model.z_stat if isinstance(model.z_stat, list) else model.z_stat.tolist()
        for name, b, se, (z, pv) in zip(
            model.name_x, model.betas.flatten(), model.std_err, zs
        ):
            print(f"  {name:<38} {b:>10.4f} {se:>10.4f} {z:>8.3f} {pv:>8.4f} {_stars(pv):>4}")

    def _spreg_rows(label, model):
        rows = []
        zs = model.z_stat if isinstance(model.z_stat, list) else model.z_stat.tolist()
        for name, b, se, (z, pv) in zip(
            model.name_x, model.betas.flatten(), model.std_err, zs
        ):
            rows.append({"spec": label, "variable": name,
                         "coef": b, "se": se, "z": z, "pval": pv,
                         "stars": _stars(pv), "N": model.n,
                         "pseudo_R2": model.pr2, "logL": model.logll, "AIC": model.aic})
        return rows

    spatial_rows = []

    # ── Spatial Error Model (ML) ────────────────────────────────
    sem = spreg.ML_Error(
        y_mat.reshape(-1, 1), X_no_const, w=W,
        name_y=DEP_VAR, name_x=x_names,
    )
    _print_spreg("SEM — Spatial Error Model (ML)", sem)
    # lambda: ultima riga di z_stat
    lam_z, lam_p = sem.z_stat[-1]
    lam_se = abs(sem.lam / lam_z) if lam_z != 0 else np.nan
    print(f"\n  λ (errore spaziale) = {sem.lam:.4f}  SE≈{lam_se:.4f}  z={lam_z:.3f}  p={lam_p:.4f}  {_stars(lam_p)}")
    spatial_rows += _spreg_rows("E_SEM", sem)
    spatial_rows.append({"spec": "E_SEM", "variable": "lambda",
                         "coef": sem.lam, "se": lam_se, "z": lam_z, "pval": lam_p,
                         "stars": _stars(lam_p), "N": sem.n,
                         "pseudo_R2": sem.pr2, "logL": sem.logll, "AIC": sem.aic})

    # ── Spatial Lag Model (ML) — per confronto ──────────────────
    slm = spreg.ML_Lag(
        y_mat.reshape(-1, 1), X_no_const, w=W,
        name_y=DEP_VAR, name_x=x_names,
    )
    _print_spreg("SLM — Spatial Lag Model (ML) [per confronto]", slm)
    rho_z, rho_p = slm.z_stat[-1]
    rho_se = abs(slm.rho / rho_z) if rho_z != 0 else np.nan
    print(f"\n  ρ (lag spaziale)    = {slm.rho:.4f}  SE≈{rho_se:.4f}  z={rho_z:.3f}  p={rho_p:.4f}  {_stars(rho_p)}")
    spatial_rows += _spreg_rows("E_SLM", slm)
    spatial_rows.append({"spec": "E_SLM", "variable": "rho",
                         "coef": slm.rho, "se": rho_se, "z": rho_z, "pval": rho_p,
                         "stars": _stars(rho_p), "N": slm.n,
                         "pseudo_R2": slm.pr2, "logL": slm.logll, "AIC": slm.aic})

    # ── Confronto AIC: OLS vs SEM vs SLM ───────────────────────
    ols_aic = res_base.aic
    print(f"\n  Confronto AIC (minore = migliore):")
    print(f"  OLS : {ols_aic:.2f}")
    print(f"  SEM : {sem.aic:.2f}  (ΔAIC vs OLS = {sem.aic - ols_aic:+.2f})")
    print(f"  SLM : {slm.aic:.2f}  (ΔAIC vs OLS = {slm.aic - ols_aic:+.2f})")
    preferred = "SEM" if sem.aic < slm.aic else "SLM"
    print(f"\n  → Modello preferito per AIC: {preferred}")

    # Confronto coefficiente income: OLS vs SEM
    ols_inc = res_base.params[INCOME_COL]
    sem_inc = dict(zip(sem.name_x, sem.betas.flatten())).get(INCOME_COL, np.nan)
    slm_inc = dict(zip(slm.name_x, slm.betas.flatten())).get(INCOME_COL, np.nan)
    print(f"\n  Coeff. {INCOME_COL} (km per 1k€):")
    print(f"  OLS: {ols_inc:+.4f}  SEM: {sem_inc:+.4f}  SLM: {slm_inc:+.4f}")
    if abs(sem_inc) < abs(ols_inc):
        print(f"  → Nel SEM il coeff. income si riduce del "
              f"{(1-abs(sem_inc)/abs(ols_inc))*100:.1f}%: parte dell'effetto OLS era "
              f"autocorrelazione spaziale non modellata.")
    else:
        print(f"  → Il coeff. income è stabile tra OLS e SEM: risultato robusto.")

    # Moran's I sui residui SEM (verifica)
    sem_resid = np.array(sem.u).flatten()
    mi_sem = Moran(sem_resid, W, two_tailed=True)
    print(f"\n  Moran's I residui SEM: I={mi_sem.I:.4f}  p={mi_sem.p_norm:.4f}  "
          f"(vs OLS: I={mi.I:.4f}) — residua autocorrelazione?")

    _save_csv(pd.DataFrame(spatial_rows), "step_E_spatial_models.csv")


# ---------------------------------------------------------------
# STEP D — Robustezza
# ---------------------------------------------------------------
_sep("STEP D — Robustezza")

rob_rows = []

def _run_rob(label: str, formula: str, data: pd.DataFrame):
    try:
        res = smf.ols(formula, data=data).fit(cov_type="HC3")
        dep  = formula.split("~")[0].strip()
        inc_var = next((v for v in res.params.index if "reddito" in v or "idise" in v), None)
        _print_model(label, res, [inc_var, "dist_center_km", "log_n_contribuenti", "colli_dummy"])
        for var in res.params.index:
            rob_rows.append({
                "spec": label, "variable": var,
                "coef": res.params[var], "se": res.bse[var],
                "pval": res.pvalues[var], "stars": _stars(res.pvalues[var]),
                "N": int(res.nobs), "R2": res.rsquared,
            })
        return res
    except Exception as e:
        print(f"  [{label}] ERRORE: {e}")
        return None


# D1. Reddito medio invece di mediano (mostra distorsione Colli)
print("\n  D1 — Reddito MEDIO al posto del mediano")
df_d1 = df[["h3"] + [v for v in base_vars if v != INCOME_COL] +
           ["reddito_medio_k", "log_n_contribuenti", "colli_dummy"]].dropna(
    subset=["reddito_medio_k"]).copy()
for _c in df_d1.select_dtypes(include="string").columns:
    df_d1[_c] = df_d1[_c].astype(object)
formula_d1 = (
    f"{DEP_VAR} ~ reddito_medio_k + dist_center_km "
    f"+ C(omi_zone_type, Treatment('Semicentrale')) "
    f"+ log_n_contribuenti + colli_dummy"
)
_run_rob("D1_reddito_medio", formula_d1, df_d1)

# D2. IDISE come variabile socioeconomica alternativa
print("\n  D2 — IDISE_2021 come variabile socioeconomica")
df_d2 = df_base[df_base["idise_2021"].notna()].copy()
formula_d2 = (
    f"{DEP_VAR} ~ idise_2021 + dist_center_km "
    f"+ C(omi_zone_type, Treatment('Semicentrale')) "
    f"+ log_n_contribuenti + colli_dummy"
)
_run_rob("D2_idise_2021", formula_d2, df_d2)

# D3. qk_r1km come dep. var. alternativa
print("\n  D3 — qk_r1km come variabile dipendente alternativa")
df_d3 = df_base[df_base["qk_r1km"].notna()].copy()
formula_d3 = (
    f"qk_r1km ~ {INCOME_COL} + dist_center_km "
    f"+ C(omi_zone_type, Treatment('Semicentrale')) "
    f"+ log_n_contribuenti + colli_dummy"
)
_run_rob("D3_qk_r1km", formula_d3, df_d3)

# D4. Escludi Colli (drop San Luca) invece di dummy
print("\n  D4 — Esclusione San Luca (senza dummy Colli)")
df_d4 = df_base[df_base["colli_dummy"] == 0].copy()
formula_d4 = (
    f"{DEP_VAR} ~ {INCOME_COL} + dist_center_km "
    f"+ C(omi_zone_type, Treatment('Semicentrale')) "
    f"+ log_n_contribuenti"
)
_run_rob("D4_no_colli", formula_d4, df_d4)

# D5. Scenario conservativo (se file disponibile)
print("\n  D5 — Scenario conservativo (337 celle)"  )
p_cons = os.path.join(DATA_DIR, "bologna_res9_v1_home_cons_equity_asc.parquet")
p_cons_omi = os.path.join(DATA_DIR, "bologna_res9_v1_home_cons_equity_joined.parquet")
if os.path.exists(p_cons) and os.path.exists(p_cons_omi):
    df_c = pd.read_parquet(p_cons)
    df_c_omi = pd.read_parquet(p_cons_omi)[["h3", "omi_zone_type"]]
    df_cons = df_c.merge(df_c_omi, on="h3", how="left")
    df_cons = df_cons[df_cons[DEP_VAR].notna()].copy()
    df_cons["log_tmin_walk"]      = np.log1p(df_cons[DEP_VAR])
    df_cons["log_n_contribuenti"] = np.log1p(df_cons["n_contribuenti_2023"])
    df_cons["colli_dummy"]        = (df_cons["asc_name"] == COLLI_AREA).astype(int)
    df_cons = df_cons[df_cons["omi_zone_type"].notna()].dropna(
        subset=[INCOME_COL, "log_n_contribuenti"]).copy()
    _run_rob("D5_conservativo", FORMULA_BASE, df_cons)
else:
    print(f"  SKIP — file non trovato: {p_cons}")
    print(f"  Eseguire: RUN_TAG=bologna_res9_v1_home_cons python src/07d_join_equity_aree_statistiche.py")

# D6. Robustezza metodologica: kdist haversine come dep. var. alternativa
# Testa se i risultati dipendono dalla misura (routing vs distanza euclidea)
print("\n  D6 — Robustezza metodologica: kdist haversine (dep. var. alternativa)")
if "kdist_maxdist_km" in df_base.columns and df_base["kdist_maxdist_km"].notna().sum() > 10:
    formula_d6 = (
        f"kdist_maxdist_km ~ {INCOME_COL} + dist_center_km "
        f"+ C(omi_zone_type, Treatment('Semicentrale')) "
        f"+ log_n_contribuenti + colli_dummy"
    )
    _run_rob("D6_kdist_haversine", formula_d6, df_base)
    print(f"  Confronto: se β_reddito(kdist) ≈ β_reddito(tmin_walk), "
          f"il risultato non dipende dalla misura di accessibilità.")
else:
    print(f"  SKIP — kdist_maxdist_km non disponibile nel panel tmin.")
    print(f"  Eseguire: python src/02_kdist_bologna.py → python src/02d_merge_tmin.py")

# ── D7. Sensitivity: tmin_walk_v16 (Option A — 16 categorie v1) ──────────────
_sep("D7 — SENSITIVITY: tmin_walk_v16 (16 cat. v1 supply)")

if HAS_V16:
    df_v16 = df_base.dropna(subset=["tmin_walk_v16"]).copy()
    for _c in df_v16.select_dtypes(include="string").columns:
        df_v16[_c] = df_v16[_c].astype(object)
    _w_v16 = df_v16["popolazione"].clip(lower=1) if HAS_POP else None

    FORMULA_V16 = (
        "tmin_walk_v16 ~ reddito_mediano_k + dist_center_km "
        "+ C(omi_zone_type, Treatment('Semicentrale')) "
        "+ log_n_contribuenti + colli_dummy"
    )
    if _w_v16 is not None:
        res_v16 = smf.wls(FORMULA_V16, data=df_v16, weights=_w_v16).fit(cov_type="HC3")
    else:
        res_v16 = smf.ols(FORMULA_V16, data=df_v16).fit(cov_type="HC3")

    _print_model("D7 WLS — tmin_walk_v16 (16 cat.)", res_v16,
                 [INCOME_COL, "dist_center_km", "log_n_contribuenti",
                  "colli_dummy", "Intercept"])

    # ── VIF sulla design matrix di D7 ────────────────────────────────────────
    _vif_formula = (
        "reddito_mediano_k + dist_center_km "
        "+ C(omi_zone_type, Treatment('Semicentrale')) "
        "+ log_n_contribuenti + colli_dummy"
    )
    _, _X_vif = patsy.dmatrices("tmin_walk_v16 ~ " + _vif_formula,
                                 data=df_v16, return_type="dataframe")
    _X_vif = _X_vif.drop(columns="Intercept", errors="ignore")
    _vif_vals = [variance_inflation_factor(_X_vif.values, i)
                 for i in range(_X_vif.shape[1])]
    _vif_df = pd.DataFrame({"variable": _X_vif.columns, "VIF": _vif_vals}).round(2)
    print("\n  VIF (design matrix D7):")
    for _, _row in _vif_df.iterrows():
        _flag = " ← HIGH (multicollinearity)" if _row["VIF"] > 10 \
                else (" ← moderate" if _row["VIF"] > 5 else "")
        print(f"    {_row['variable']:<55} {_row['VIF']:>6.2f}{_flag}")
    _save_csv(_vif_df, "step_D7_vif.csv")

    # ── D7b: Opzione B — spec. slim (senza log_n_contribuenti) ──────────────
    # Rimuove il regressore più collineare con il reddito per verificare
    # che il VIF alto non stia distorcendo il β_reddito principale.
    FORMULA_V16_SLIM = (
        "tmin_walk_v16 ~ reddito_mediano_k + dist_center_km "
        "+ C(omi_zone_type, Treatment('Semicentrale')) + colli_dummy"
    )
    if _w_v16 is not None:
        res_v16_slim = smf.wls(FORMULA_V16_SLIM, data=df_v16,
                               weights=_w_v16).fit(cov_type="HC3")
    else:
        res_v16_slim = smf.ols(FORMULA_V16_SLIM, data=df_v16).fit(cov_type="HC3")

    _print_model("D7b WLS — slim (senza log_n_contribuenti)", res_v16_slim,
                 [INCOME_COL, "dist_center_km", "colli_dummy", "Intercept"])

    # VIF spec slim
    _, _X_slim = patsy.dmatrices(
        "tmin_walk_v16 ~ reddito_mediano_k + dist_center_km "
        "+ C(omi_zone_type, Treatment('Semicentrale')) + colli_dummy",
        data=df_v16, return_type="dataframe")
    _X_slim = _X_slim.drop(columns="Intercept", errors="ignore")
    _vif_slim = [variance_inflation_factor(_X_slim.values, i)
                 for i in range(_X_slim.shape[1])]
    _vif_slim_df = pd.DataFrame({"variable": _X_slim.columns,
                                  "VIF": _vif_slim}).round(2)
    print("\n  VIF spec slim (D7b):")
    for _, _row in _vif_slim_df.iterrows():
        _flag = " ← HIGH" if _row["VIF"] > 10 else (" ← moderate" if _row["VIF"] > 5 else "")
        print(f"    {_row['variable']:<55} {_row['VIF']:>6.2f}{_flag}")

    # ── D7c: Opzione A — Frisch-Waugh-Lovell (reddito residualizzato) ────────
    # Stage 1: partial out geography from income (stessi controlli di D7)
    _geo_controls = (
        "dist_center_km "
        "+ C(omi_zone_type, Treatment('Semicentrale')) "
        "+ log_n_contribuenti + colli_dummy"
    )
    if _w_v16 is not None:
        _res_fw1 = smf.wls(f"reddito_mediano_k ~ {_geo_controls}",
                            data=df_v16, weights=_w_v16).fit()
    else:
        _res_fw1 = smf.ols(f"reddito_mediano_k ~ {_geo_controls}",
                            data=df_v16).fit()
    df_v16["reddito_resid_geo"] = _res_fw1.resid

    # Stage 2: tmin_v16 ~ reddito_resid + stessi controlli (FWL theorem)
    FORMULA_FWL = (
        f"tmin_walk_v16 ~ reddito_resid_geo + {_geo_controls}"
    )
    if _w_v16 is not None:
        res_v16_fw = smf.wls(FORMULA_FWL, data=df_v16,
                             weights=_w_v16).fit(cov_type="HC3")
    else:
        res_v16_fw = smf.ols(FORMULA_FWL, data=df_v16).fit(cov_type="HC3")

    _b_fw  = res_v16_fw.params.get("reddito_resid_geo", np.nan)
    _p_fw  = res_v16_fw.pvalues.get("reddito_resid_geo", np.nan)
    _se_fw = res_v16_fw.bse.get("reddito_resid_geo", np.nan)
    _print_model("D7c WLS — Frisch-Waugh (reddito residualizzato)",
                 res_v16_fw,
                 ["reddito_resid_geo", "dist_center_km",
                  "log_n_contribuenti", "colli_dummy", "Intercept"])
    print(f"\n  β_reddito|geo (FWL) = {_b_fw:+.4f}  SE={_se_fw:.4f}  p={_p_fw:.4f}")
    print(f"  Interpretazione: effetto del reddito al netto del gradiente spaziale")
    print(f"  VIF(reddito_resid_geo) ≈ 1.00 per costruzione (FWL)")

    # R² parziale del reddito nel modello FWL
    if _w_v16 is not None:
        _res_fw_restr = smf.wls(f"tmin_walk_v16 ~ {_geo_controls}",
                                 data=df_v16, weights=_w_v16).fit()
    else:
        _res_fw_restr = smf.ols(f"tmin_walk_v16 ~ {_geo_controls}",
                                 data=df_v16).fit()
    _pr2_fw = res_v16_fw.rsquared - _res_fw_restr.rsquared
    print(f"  Partial R² reddito|geo = {_pr2_fw:.4f}  "
          f"({_pr2_fw*100:.2f}% varianza tmin_walk_v16 spiegata dal reddito)")

    # Confronto sintetico β_reddito: c10 vs v16 vs slim vs FWL
    _b_c10  = res_base.params.get(INCOME_COL, np.nan)
    _p_c10  = res_base.pvalues.get(INCOME_COL, np.nan)
    _b_v16  = res_v16.params.get(INCOME_COL, np.nan)
    _p_v16  = res_v16.pvalues.get(INCOME_COL, np.nan)
    _b_slim = res_v16_slim.params.get(INCOME_COL, np.nan)
    _p_slim = res_v16_slim.pvalues.get(INCOME_COL, np.nan)

    print(f"\n  Confronto β_reddito (c10 vs v16 vs varianti collinearità):")
    print(f"    c10 baseline:      β={_b_c10:+.4f}  p={_p_c10:.3f}  R²={res_base.rsquared:.3f}")
    print(f"    v16 full controls: β={_b_v16:+.4f}  p={_p_v16:.3f}  R²={res_v16.rsquared:.3f}  VIF_reddito=37.3")
    print(f"    v16 slim (B):      β={_b_slim:+.4f}  p={_p_slim:.3f}  R²={res_v16_slim.rsquared:.3f}")
    print(f"    v16 FWL   (A):     β={_b_fw:+.4f}  p={_p_fw:.3f}  R²={res_v16_fw.rsquared:.3f}  VIF≈1")
    if _b_v16 * _b_fw > 0 and _p_fw < 0.1:
        print("    → Segno stabile e significativo anche dopo partialling: effetto reddito robusto")
    elif _b_fw * _b_v16 < 0:
        print("    → ATTENZIONE: segno si inverte nel FWL — β_v16 potrebbe essere artefatto di collinearità")
    else:
        print("    → β non significativo nel FWL: l'effetto reddito non sopravvive al partialling geografico")

    _cmp_v16 = pd.DataFrame({
        "spec":          ["c10_baseline", "v16_full", "v16_slim_B", "v16_fwl_A"],
        "dep_var":       ["tmin_walk", "tmin_walk_v16", "tmin_walk_v16", "tmin_walk_v16"],
        "n_cats":        [10, 16, 16, 16],
        "beta_reddito":  [_b_c10, _b_v16, _b_slim, _b_fw],
        "pval_reddito":  [_p_c10, _p_v16, _p_slim, _p_fw],
        "r2":            [res_base.rsquared, res_v16.rsquared,
                          res_v16_slim.rsquared, res_v16_fw.rsquared],
        "n_obs":         [int(res_base.nobs), int(res_v16.nobs),
                          int(res_v16_slim.nobs), int(res_v16_fw.nobs)],
        "note":          ["baseline 10 cat.", "16 cat. VIF=37",
                          "16 cat. senza log_n_contrib", "16 cat. FWL VIF≈1"],
    })
    _save_csv(_cmp_v16, "step_D7_v16_comparison.csv")
else:
    print("  [skip] tmin_walk_v16 non disponibile. Esegui:")
    print("    python src/02_tmin_bologna.py --mode foot-walking --target all_v16")
    print("    python src/02d_merge_tmin.py")

# ── D8. Sensitivity: score16_walk come dep var (Option C) ────────────────────
_sep("D8 — SENSITIVITY: score16_walk come dep var (count 0–16)")

if HAS_SCORE16:
    df_s16 = df_base.dropna(subset=["score16_walk"]).copy()
    for _c in df_s16.select_dtypes(include="string").columns:
        df_s16[_c] = df_s16[_c].astype(object)
    _w_s16 = df_s16["popolazione"].clip(lower=1) if HAS_POP else None

    FORMULA_S16 = (
        "score16_walk ~ reddito_mediano_k + dist_center_km "
        "+ C(omi_zone_type, Treatment('Semicentrale')) "
        "+ log_n_contribuenti + colli_dummy"
    )
    if _w_s16 is not None:
        res_s16 = smf.wls(FORMULA_S16, data=df_s16, weights=_w_s16).fit(cov_type="HC3")
    else:
        res_s16 = smf.ols(FORMULA_S16, data=df_s16).fit(cov_type="HC3")

    _print_model("D8 WLS — score16_walk (n. categorie ≤15 min)", res_s16,
                 [INCOME_COL, "dist_center_km", "log_n_contribuenti",
                  "colli_dummy", "Intercept"])

    # Drop Colli
    df_s16_nc = df_s16[df_s16["colli_dummy"] == 0].copy()
    _w_s16_nc = df_s16_nc["popolazione"].clip(lower=1) if HAS_POP else None
    if _w_s16_nc is not None:
        res_s16_nc = smf.wls(FORMULA_S16, data=df_s16_nc,
                              weights=_w_s16_nc).fit(cov_type="HC3")
    else:
        res_s16_nc = smf.ols(FORMULA_S16, data=df_s16_nc).fit(cov_type="HC3")
    _print_model("D8b WLS — score16_walk (drop Colli)", res_s16_nc,
                 [INCOME_COL, "dist_center_km", "log_n_contribuenti", "Intercept"])

    # Statistiche descrittive score16
    _s16_mean   = df_s16["score16_walk"].mean()
    _s16_median = df_s16["score16_walk"].median()
    _pct_full   = (df_s16["score16_walk"] >= 16).mean() * 100
    _pct_lt10   = (df_s16["score16_walk"] < 10).mean() * 100
    print(f"\n  score16_walk — distribuzione su campione completo:")
    print(f"    media:           {_s16_mean:.1f} / 16")
    print(f"    mediana:         {_s16_median:.1f} / 16")
    print(f"    ≥ 16 cat (c16):  {_pct_full:.1f}% delle celle")
    print(f"    < 10 cat:        {_pct_lt10:.1f}% delle celle")

    _res_s16_df = pd.DataFrame({
        "spec":          ["score16_full", "score16_drop_colli"],
        "beta_reddito":  [res_s16.params.get(INCOME_COL, np.nan),
                          res_s16_nc.params.get(INCOME_COL, np.nan)],
        "pval_reddito":  [res_s16.pvalues.get(INCOME_COL, np.nan),
                          res_s16_nc.pvalues.get(INCOME_COL, np.nan)],
        "r2":            [res_s16.rsquared, res_s16_nc.rsquared],
        "n_obs":         [int(res_s16.nobs), int(res_s16_nc.nobs)],
    })
    _save_csv(_res_s16_df, "step_D8_score16.csv")
else:
    print("  [skip] score16_walk non disponibile.")
    print("    Esegui: python src/02_tmin_bologna.py --mode foot-walking --target all_v16")
    print("           python src/02d_merge_tmin.py")

_save_csv(pd.DataFrame(rob_rows), "step_D_robustness.csv")


# ---------------------------------------------------------------
# RIEPILOGO FINALE — tabella sintetica coeff. chiave
# ---------------------------------------------------------------
_sep("RIEPILOGO — Coefficiente reddito/IDISE attraverso le spec.")

all_rows = (
    pd.DataFrame(b_rows)
    .query("spec in ['B_livelli','B_log']")
    .pipe(lambda d: pd.concat([d, pd.DataFrame(rob_rows)]))
)

summary_rows = []
income_vars = [INCOME_COL, "reddito_medio_k", "idise_2021"]
for spec in all_rows["spec"].unique():
    sub = all_rows[all_rows["spec"] == spec]
    for iv in income_vars:
        row = sub[sub["variable"] == iv]
        if len(row) == 0:
            continue
        r = row.iloc[0]
        summary_rows.append({
            "spec":     spec,
            "inc_var":  iv,
            "coef":     round(r["coef"], 6),
            "se":       round(r["se"], 6),
            "pval":     round(r["pval"], 4),
            "stars":    r["stars"],
            "N":        r["N"],
            "R2":       round(r["R2"], 3),
        })

summary = pd.DataFrame(summary_rows)
print(f"\n  {'Spec':<22} {'Var. income':<26} {'Coef':>10} {'SE':>10} {'p':>8} {'':>4} {'N':>5} {'R²':>6}")
print(f"  {'-'*90}")
for _, r in summary.iterrows():
    print(f"  {r['spec']:<22} {r['inc_var']:<26} {r['coef']:>10.4f} "
          f"{r['se']:>10.4f} {r['pval']:>8.4f} {r['stars']:>4} "
          f"{r['N']:>5} {r['R2']:>6.3f}")

_save_csv(summary, "step_D_robustness_summary.csv")

# Markdown per la tesi
md_lines = [
    "## Robustness summary — coefficiente chiave attraverso le specificazioni\n",
    "| Spec | Var. socioeconomica | Coef | SE | p | Sig | N | R² |",
    "|------|---------------------|------|----|---|-----|---|-----|",
]
for _, r in summary.iterrows():
    md_lines.append(
        f"| {r['spec']} | {r['inc_var']} | {r['coef']:.4f} | "
        f"{r['se']:.4f} | {r['pval']:.4f} | {r['stars']} | {r['N']} | {r['R2']:.3f} |"
    )
with open(os.path.join(OUT_DIR, "step_D_robustness_summary.md"), "w") as f:
    f.write("\n".join(md_lines))
print(f"  → {OUT_DIR}/step_D_robustness_summary.md")

print(f"\nDone. Output in: {OUT_DIR}/")
