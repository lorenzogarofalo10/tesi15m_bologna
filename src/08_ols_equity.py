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
  kdist_maxdist_km — raggio minimo (km) per coprire le 10 categorie essenziali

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

  RUN_TAG=bologna_res9_v1_home_cons python src/08_ols_equity.py  # scenario conservativo
"""

import os
import warnings
import numpy as np
import pandas as pd
import geopandas as gpd
import statsmodels.formula.api as smf
import statsmodels.api as sm
from scipy import stats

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

INCOME_COL   = "reddito_mediano_k"   # coefficiente in km per 1000€
DEP_VAR      = "kdist_maxdist_km"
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

p_asc = os.path.join(DATA_DIR, f"{RUN_TAG}_equity_asc.parquet")
p_omi = os.path.join(DATA_DIR, f"{RUN_TAG}_equity_joined.parquet")

if not os.path.exists(p_asc):
    raise FileNotFoundError(
        f"File non trovato: {p_asc}\n"
        f"Eseguire prima: python src/07d_join_equity_aree_statistiche.py"
    )

df_asc = pd.read_parquet(p_asc)
df_omi = pd.read_parquet(p_omi)[["h3", "omi_zone_type"]]
df = df_asc.merge(df_omi, on="h3", how="left")

# Solo home cells con kdist calcolato
df = df[df[DEP_VAR].notna()].copy()
print(f"Home cells caricate: {len(df)}")

# ── Variabili derivate ───────────────────────────────────────────────────────
df["log_kdist"]               = np.log1p(df[DEP_VAR])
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

step_a_rows = []
for q in [1, 2, 3, 4, 5]:
    sub = df[df["reddito_mediano_q5"] == q]
    row = {
        "quintile":              q,
        "n_celle":               len(sub),
        "reddito_mediano_med":   sub[INCOME_COL].median(),
        "reddito_medio_med":     sub["reddito_medio_2023"].median(),
        "kdist_median":          sub[DEP_VAR].median(),
        "kdist_mean":            sub[DEP_VAR].mean(),
        "kdist_p90":             sub[DEP_VAR].quantile(0.9),
        "qk_r1km_median":        sub["qk_r1km"].median(),
        "dist_center_km_med":    sub["dist_center_km"].median(),
        "idise_median":          sub["idise_2021"].median(),
        "share_omi_centro":      (sub["omi_zone_type"] == "Centro").mean(),
        "share_omi_residenz":    (sub["omi_zone_type"] == "Residenziale").mean(),
    }
    step_a_rows.append(row)
    print(f"  Q{q}: n={row['n_celle']:>4}  "
          f"reddito_med={row['reddito_mediano_med']*1000:>7.0f}€  "
          f"kdist_med={row['kdist_median']:.3f}km  "
          f"dist_ctr={row['dist_center_km_med']:.2f}km  "
          f"IDISE={row['idise_median']:.1f}")

step_a = pd.DataFrame(step_a_rows)
_save_csv(step_a, "step_A_quintile_table.csv")


# ---------------------------------------------------------------
# STEP B — OLS baseline
# ---------------------------------------------------------------
_sep("STEP B — OLS baseline")

# Campione comune a tutte le spec del baseline (esclude NaN su tutte le var)
base_vars = [DEP_VAR, "log_kdist", INCOME_COL, "dist_center_km",
             "omi_zone_type", "log_n_contribuenti", "colli_dummy"]
df_base = df[base_vars + ["h3", "asc_name", "reddito_medio_k", "reddito_mediano_2023",
                           "qk_r1km", "idise_2021", "reddito_mediano_q5"]].dropna(
    subset=[INCOME_COL, "log_n_contribuenti"]
).copy()
print(f"\nSample baseline (reddito_mediano non-NaN): {len(df_base)}")

# ── Formula base ─────────────────────────────────────────────────────────────
FORMULA_BASE = (
    f"{DEP_VAR} ~ {INCOME_COL} + dist_center_km "
    f"+ C(omi_zone_type, Treatment('Semicentrale')) "
    f"+ log_n_contribuenti + colli_dummy"
)

FORMULA_LOG = (
    f"log_kdist ~ {INCOME_COL} + dist_center_km "
    f"+ C(omi_zone_type, Treatment('Semicentrale')) "
    f"+ log_n_contribuenti + colli_dummy"
)

res_base = smf.ols(FORMULA_BASE, data=df_base).fit(cov_type="HC3")
res_log  = smf.ols(FORMULA_LOG,  data=df_base).fit(cov_type="HC3")

KEY_VARS = [INCOME_COL, "dist_center_km", "log_n_contribuenti", "colli_dummy", "Intercept"]

_print_model("OLS livelli  (dep: kdist_maxdist_km)", res_base, KEY_VARS)
_print_model("OLS log      (dep: log1p(kdist))",     res_log,  KEY_VARS)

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
      f"{coef_med:+.4f} km di kdist (p={pval_med:.4f}{_stars(pval_med)})")
coef_log = res_log.params[INCOME_COL]
print(f"  Spec. log:      un aumento di 1.000 € → {coef_log:+.4f} log-km "
      f"≈ {coef_log*100:+.2f}% di kdist (appross.)")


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
print("\n  D5 — Scenario conservativo (337 celle)")
p_cons = os.path.join(DATA_DIR, "bologna_res9_v1_home_cons_equity_asc.parquet")
p_cons_omi = os.path.join(DATA_DIR, "bologna_res9_v1_home_cons_equity_joined.parquet")
if os.path.exists(p_cons) and os.path.exists(p_cons_omi):
    df_c = pd.read_parquet(p_cons)
    df_c_omi = pd.read_parquet(p_cons_omi)[["h3", "omi_zone_type"]]
    df_cons = df_c.merge(df_c_omi, on="h3", how="left")
    df_cons = df_cons[df_cons[DEP_VAR].notna()].copy()
    df_cons["log_kdist"]          = np.log1p(df_cons[DEP_VAR])
    df_cons["log_n_contribuenti"] = np.log1p(df_cons["n_contribuenti_2023"])
    df_cons["colli_dummy"]        = (df_cons["asc_name"] == COLLI_AREA).astype(int)
    df_cons = df_cons[df_cons["omi_zone_type"].notna()].dropna(
        subset=[INCOME_COL, "log_n_contribuenti"]).copy()
    _run_rob("D5_conservativo", FORMULA_BASE, df_cons)
else:
    print(f"  SKIP — file non trovato: {p_cons}")
    print(f"  Eseguire: RUN_TAG=bologna_res9_v1_home_cons python src/07d_join_equity_aree_statistiche.py")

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
