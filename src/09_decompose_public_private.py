"""
09_decompose_public_private.py
-------------------------------
Decompone l'analisi equity separando i servizi per tipo di localizzazione:

  PUBLIC_CATS  — servizi a localizzazione REGOLATA (SSN, scuole pubbliche,
                 trasporto pubblico, uffici civici, parchi comunali).
                 La loro posizione dipende da norme amministrative,
                 non dalla domanda di mercato.

  PRIVATE_CATS — servizi a localizzazione di MERCATO (grocery, ristorazione,
                 servizi quotidiani privati, sport/fitness commerciale, cultura).
                 La loro posizione risponde al potere d'acquisto locale.

Ipotesi (Allcott et al. 2019, QJE):
  β_reddito(privato) > β_reddito(pubblico)

Se β_pub ≈ 0: il sistema pubblico è neutro rispetto al reddito.
Se β_pub > 0: trovato un risultato di policy molto più forte (il pubblico stesso
              discrimina — accessibilità peggiore nelle aree più povere).

Output: outputs_step9/
  step9_kdist_by_group.csv      — kdist_pub e kdist_prv per cella
  step9_ols_comparison.csv      — confronto coeff reddito OLS
  step9_sem_comparison.csv      — confronto coeff reddito SEM
  step9_summary.md              — tabella finale leggibile

Uso:
  cd /path/to/tesi15m_bologna
  python src/09_decompose_public_private.py
"""

import os, math, warnings
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
import libpysal
from esda.moran import Moran
import spreg
import h3 as h3lib

warnings.filterwarnings("ignore")

# ---------------------------------------------------------------
# CONFIG
# ---------------------------------------------------------------
DATA_DIR   = os.environ.get("DATA_DIR", "data_processed")
RUN_TAG    = os.environ.get("RUN_TAG",  "bologna_res9_v1_home_incl")
SUPPLY_TAG = os.environ.get("SUPPLY_TAG", "bologna_res9_15min_v1")
OUT_DIR    = "outputs_step9"
os.makedirs(OUT_DIR, exist_ok=True)

INCOME_COL = "reddito_mediano_k"
COLLI_AREA = "San Luca"

PUBLIC_CATS  = ["Healthcare", "Education", "Civic services", "Transport", "Parks & green"]
PRIVATE_CATS = ["Groceries", "Daily services", "Sport & fitness", "Dining", "Culture"]

# Robustezza: Transport ha criterio di localizzazione più debole (segue domanda/densità).
# PUBLIC_STRICT esclude Transport; PRIVATE_WITHTRANSP lo include nel gruppo privato.
PUBLIC_STRICT_CATS    = ["Healthcare", "Education", "Civic services", "Parks & green"]
PRIVATE_WITHTRANSP_CATS = PRIVATE_CATS + ["Transport"]

# ---------------------------------------------------------------
# HELPERS
# ---------------------------------------------------------------
R_EARTH = 6371.0088

def _sep(t): print(f"\n{'='*62}\n  {t}\n{'='*62}")
def _stars(p):
    if p < 0.01: return "***"
    if p < 0.05: return "**"
    if p < 0.1:  return "*"
    return ""

def _h3_latlng(cell):
    try:
        lat, lon = h3lib.cell_to_latlng(cell)
    except AttributeError:
        lat, lon = h3lib.h3_to_geo(cell)
    return float(lat), float(lon)

def haversine_vec(hlat, hlon, slat_rad, slon_rad):
    lat1 = math.radians(hlat)
    lon1 = math.radians(hlon)
    dlat = slat_rad - lat1
    dlon = slon_rad - lon1
    a = np.sin(dlat/2)**2 + np.cos(lat1) * np.cos(slat_rad) * np.sin(dlon/2)**2
    return 2.0 * R_EARTH * np.arcsin(np.sqrt(a))


def compute_kdist_subset(home_cells, supply_cells, supply_cats, target_cats):
    """
    Greedy cover: per ogni home cell, raggio minimo per coprire target_cats.
    Restituisce array (n_home,) di kdist_km (NaN se non coperto).
    """
    target_set = set(target_cats)
    sup_lat = np.array([_h3_latlng(c)[0] for c in supply_cells], float)
    sup_lon = np.array([_h3_latlng(c)[1] for c in supply_cells], float)
    sup_lat_rad = np.radians(sup_lat)
    sup_lon_rad = np.radians(sup_lon)

    # Filtra supply ai soli POI con almeno una categoria del target
    mask = np.array([bool(set(cats) & target_set) for cats in supply_cats])
    if mask.sum() == 0:
        raise ValueError(f"Nessuna cella supply con categorie in {target_cats}")
    s_cells = supply_cells[mask]
    s_cats  = [supply_cats[i] for i in np.where(mask)[0]]
    s_lat_r = sup_lat_rad[mask]
    s_lon_r = sup_lon_rad[mask]

    results = []
    for hcell in home_cells:
        hlat, hlon = _h3_latlng(hcell)
        dists = haversine_vec(hlat, hlon, s_lat_r, s_lon_r)
        order = np.argsort(dists)
        covered = set()
        max_dist = np.nan
        for j in order:
            covered.update(c for c in s_cats[j] if c in target_set)
            max_dist = float(dists[j])
            if target_set.issubset(covered):
                break
        if not target_set.issubset(covered):
            max_dist = np.nan
        results.append(max_dist)
    return np.array(results, float)


def build_w(df):
    """Pesi Queen da k-ring H3 (6 vicini esagonali), row-standardizzati."""
    cells = df["h3"].tolist()
    idx   = {c: i for i, c in enumerate(cells)}
    adjs  = []
    for c in cells:
        try:
            nbrs = set(h3lib.grid_disk(c, 1)) - {c}
        except AttributeError:
            nbrs = set(h3lib.k_ring(c, 1)) - {c}
        adjs.append(sorted(idx[n] for n in nbrs if n in idx))
    w = libpysal.weights.W({i: adjs[i] for i in range(len(cells))},
                           silence_warnings=True)
    w.transform = "r"
    return w


def run_ols_sem(df, dep_var, label, w):
    """OLS + SEM per dep_var ~ reddito + controls. Restituisce dict di risultati."""
    covars = [INCOME_COL, "dist_center_km", "omi_zone_type",
              "log_n_contribuenti", "colli_dummy"]
    sub = df[df[dep_var].notna() & df[covars].notna().all(axis=1)].copy()

    formula = (
        f"{dep_var} ~ {INCOME_COL} + dist_center_km "
        f"+ C(omi_zone_type, Treatment('Semicentrale')) "
        f"+ log_n_contribuenti + colli_dummy"
    )

    ols = smf.ols(formula, data=sub).fit(cov_type="HC3")

    # Moran's I — W costruita sul sample effettivo OLS
    w_sub = build_w(sub)
    mi = Moran(ols.resid.values, w_sub)

    # SEM
    Xcols = [c for c in ols.model.exog_names if c != "Intercept"]
    Xmat  = sub[sub.columns.intersection(ols.model.exog_names)].copy()
    # Usa la matrix di design di statsmodels (già dummy-encoded)
    Xd    = ols.model.exog
    y_arr = sub[dep_var].values

    sem = spreg.ML_Error(y_arr.reshape(-1,1), Xd,
                         w=w_sub, name_y=dep_var,
                         name_x=ols.model.exog_names,
                         name_w="H3-queen")

    # Estrai coeff reddito dal SEM
    income_idx = ols.model.exog_names.index(INCOME_COL)
    b_sem  = float(sem.betas[income_idx])
    lam_z, lam_p = sem.z_stat[-1]
    lam_se = abs(sem.lam / lam_z) if lam_z != 0 else np.nan
    zs     = sem.z_stat[:-1]
    _, (z_inc, p_inc) = list(enumerate(zs))[income_idx]

    return {
        "label":       label,
        "dep_var":     dep_var,
        "N_ols":       int(ols.nobs),
        "R2_ols":      ols.rsquared,
        "b_ols":       ols.params[INCOME_COL],
        "se_ols":      ols.bse[INCOME_COL],
        "p_ols":       ols.pvalues[INCOME_COL],
        "stars_ols":   _stars(ols.pvalues[INCOME_COL]),
        "moran_I":     mi.I,
        "moran_p":     mi.p_norm,
        "lambda_sem":  sem.lam,
        "b_sem":       b_sem,
        "p_sem":       float(p_inc),
        "stars_sem":   _stars(float(p_inc)),
        "aic_ols":     ols.aic,
        "aic_sem":     sem.aic,
    }


# ---------------------------------------------------------------
# 1) CARICA SUPPLY
# ---------------------------------------------------------------
_sep("1. CARICA SUPPLY (cell_categories)")
supply_path = os.path.join(DATA_DIR, f"{SUPPLY_TAG}_cell_categories.parquet")
cc = pd.read_parquet(supply_path)
cc = cc[cc["n_categories"] > 0].copy()
supply_cells = cc["h3"].astype(str).to_numpy()
supply_cats  = [list(c) for c in cc["category"].tolist()]
print(f"Supply celle: {len(supply_cells)}")

# ---------------------------------------------------------------
# 2) CARICA HOME + EQUITY
# ---------------------------------------------------------------
_sep("2. CARICA HOME + EQUITY")
p_asc = os.path.join(DATA_DIR, f"{RUN_TAG}_equity_asc.parquet")
p_omi = os.path.join(DATA_DIR, f"{RUN_TAG}_equity_joined.parquet")
df_asc = pd.read_parquet(p_asc)
df_omi = pd.read_parquet(p_omi)[["h3", "omi_zone_type"]]
df = df_asc.merge(df_omi, on="h3", how="left")
df = df[df["kdist_maxdist_km"].notna()].copy()
df = df[df["omi_zone_type"].notna()].copy()
df["omi_zone_type"]       = df["omi_zone_type"].str.strip()
df["reddito_mediano_k"]   = df["reddito_mediano_2023"] / 1000
df["reddito_medio_k"]     = df["reddito_medio_2023"]   / 1000
df["log_n_contribuenti"]  = np.log1p(df["n_contribuenti_2023"])
df["colli_dummy"]         = (df["asc_name"] == COLLI_AREA).astype(int)
home_cells = df["h3"].to_numpy(dtype=object)
print(f"Home celle: {len(home_cells)}")

# ---------------------------------------------------------------
# 3) CALCOLA kdist PER SUBSET
# ---------------------------------------------------------------
_sep("3. GREEDY COVER — PUBLIC vs. PRIVATE")

print(f"\nPUBLIC  ({len(PUBLIC_CATS)} categorie): {PUBLIC_CATS}")
kdist_pub = compute_kdist_subset(home_cells, supply_cells, supply_cats, PUBLIC_CATS)
n_pub = np.sum(~np.isnan(kdist_pub))
print(f"  Celle coperte: {n_pub}/{len(home_cells)}  "
      f"mediana={np.nanmedian(kdist_pub):.3f} km  "
      f"media={np.nanmean(kdist_pub):.3f} km")

print(f"\nPRIVATE ({len(PRIVATE_CATS)} categorie): {PRIVATE_CATS}")
kdist_prv = compute_kdist_subset(home_cells, supply_cells, supply_cats, PRIVATE_CATS)
n_prv = np.sum(~np.isnan(kdist_prv))
print(f"  Celle coperte: {n_prv}/{len(home_cells)}  "
      f"mediana={np.nanmedian(kdist_prv):.3f} km  "
      f"media={np.nanmean(kdist_prv):.3f} km")

df["kdist_pub"] = kdist_pub
df["kdist_prv"] = kdist_prv

# Robustezza: PUBLIC senza Transport
print(f"\nPUBLIC_STRICT ({len(PUBLIC_STRICT_CATS)} categorie, senza Transport): {PUBLIC_STRICT_CATS}")
kdist_pub_strict = compute_kdist_subset(home_cells, supply_cells, supply_cats, PUBLIC_STRICT_CATS)
n_pub_s = np.sum(~np.isnan(kdist_pub_strict))
print(f"  Celle coperte: {n_pub_s}/{len(home_cells)}  "
      f"mediana={np.nanmedian(kdist_pub_strict):.3f} km  "
      f"media={np.nanmean(kdist_pub_strict):.3f} km")

print(f"\nPRIVATE+Transport ({len(PRIVATE_WITHTRANSP_CATS)} categorie): {PRIVATE_WITHTRANSP_CATS}")
kdist_prv_t = compute_kdist_subset(home_cells, supply_cells, supply_cats, PRIVATE_WITHTRANSP_CATS)
n_prv_t = np.sum(~np.isnan(kdist_prv_t))
print(f"  Celle coperte: {n_prv_t}/{len(home_cells)}  "
      f"mediana={np.nanmedian(kdist_prv_t):.3f} km  "
      f"media={np.nanmean(kdist_prv_t):.3f} km")

df["kdist_pub_strict"] = kdist_pub_strict
df["kdist_prv_t"]      = kdist_prv_t

# Salva raw
out_raw = os.path.join(OUT_DIR, "step9_kdist_by_group.csv")
df[["h3","kdist_maxdist_km","kdist_pub","kdist_prv","kdist_pub_strict","kdist_prv_t",
    INCOME_COL,"dist_center_km","omi_zone_type","asc_name"]].to_csv(out_raw, index=False)
print(f"\n  Salvato: {out_raw}")

# ---------------------------------------------------------------
# 4) SPATIAL WEIGHTS (su sample completo)
# ---------------------------------------------------------------
_sep("4. PESI SPAZIALI")
W_full = build_w(df)
print(f"  W costruita su {len(df)} celle")

# ---------------------------------------------------------------
# 5) OLS + SEM per ciascun gruppo
# ---------------------------------------------------------------
_sep("5. OLS + SEM: PUBLIC vs. PRIVATE vs. BASELINE")

results = []

# Baseline (kdist_maxdist_km su tutte e 10 le categorie — da 08)
res_base = run_ols_sem(df, "kdist_maxdist_km", "Baseline (10 cat.)", W_full)
results.append(res_base)

# Public
res_pub = run_ols_sem(df, "kdist_pub", "Public (5 cat.)", W_full)
results.append(res_pub)

# Private
res_prv = run_ols_sem(df, "kdist_prv", "Private (5 cat.)", W_full)
results.append(res_prv)

# Robustezza: Public senza Transport (4 cat. con criterio legale più forte)
res_pub_s = run_ols_sem(df, "kdist_pub_strict", "Public strict (4 cat.)", W_full)
results.append(res_pub_s)

# Robustezza: Private + Transport (Transport riclassificato come mercato)
res_prv_t = run_ols_sem(df, "kdist_prv_t", "Private+Transp (6 cat.)", W_full)
results.append(res_prv_t)

# ---------------------------------------------------------------
# 6) STAMPA E SALVA
# ---------------------------------------------------------------
_sep("6. CONFRONTO COEFFICIENTI β_reddito_mediano")

header = f"{'Spec':<22} {'N':>5} {'β OLS':>8} {'p OLS':>8} {'':>4} | {'β SEM':>8} {'p SEM':>8} {'':>4} | {'Moran I':>8} | {'ΔOLS→SEM':>9}"
print(header)
print("-" * len(header))
for r in results:
    delta_pct = (r["b_sem"] - r["b_ols"]) / abs(r["b_ols"]) * 100 if r["b_ols"] != 0 else np.nan
    print(f"{r['label']:<22} {r['N_ols']:>5} "
          f"{r['b_ols']:>8.4f} {r['p_ols']:>8.4f} {r['stars_ols']:>4} | "
          f"{r['b_sem']:>8.4f} {r['p_sem']:>8.4f} {r['stars_sem']:>4} | "
          f"{r['moran_I']:>8.3f} | "
          f"{delta_pct:>+9.1f}%")

res_df = pd.DataFrame(results)
res_df.to_csv(os.path.join(OUT_DIR, "step9_comparison.csv"), index=False)

# ---------------------------------------------------------------
# 7) MARKDOWN SUMMARY
# ---------------------------------------------------------------
md = []
md.append("# Step 9 — Decomposizione Public vs. Private\n")
md.append("## Classificazione delle categorie\n")
md.append(f"**PUBLIC** (localizzazione regolata): {', '.join(PUBLIC_CATS)}\n")
md.append(f"**PRIVATE** (localizzazione di mercato): {', '.join(PRIVATE_CATS)}\n")
md.append("\n## Coefficiente β del reddito mediano (km per 1.000€)\n")
md.append("| Spec | N | β OLS | p | | β SEM | p | | ΔP% |\n")
md.append("|---|---|---|---|---|---|---|---|---|\n")
for r in results:
    d = (r["b_sem"]-r["b_ols"])/abs(r["b_ols"])*100 if r["b_ols"] else np.nan
    md.append(f"| {r['label']} | {r['N_ols']} | {r['b_ols']:.4f} | {r['p_ols']:.3f} | "
              f"{r['stars_ols']} | {r['b_sem']:.4f} | {r['p_sem']:.3f} | "
              f"{r['stars_sem']} | {d:+.1f}% |\n")
md.append("\n## Interpretazione\n")
md.append("- **β_pub** misura se il sistema di provision pubblica discrimina per reddito.\n")
md.append("- **β_prv** misura il sorting di mercato.\n")
md.append("- La differenza **β_prv − β_pub** isola il canale di mercato.\n")
b_diff = res_prv["b_ols"] - res_pub["b_ols"]
md.append(f"- OLS: β_prv − β_pub = {b_diff:.4f} km per 1.000€ "
          f"({'mercato più diseguale' if b_diff > 0 else 'pubblico più diseguale'})\n")
b_diff_sem = res_prv["b_sem"] - res_pub["b_sem"]
md.append(f"- SEM: β_prv − β_pub = {b_diff_sem:.4f} km per 1.000€\n")

md.append("\n## Robustezza: classificazione di Transport\n")
md.append("Transport ha criterio di localizzazione più debole per legge (segue domanda/densità,\n")
md.append("non un criterio puramente demografico come SSN e scuole).\n")
md.append("Varianti testate:\n")
md.append(f"- **Public strict** (4 cat., senza Transport): β_OLS={res_pub_s['b_ols']:.4f} "
          f"(p={res_pub_s['p_ols']:.3f}{res_pub_s['stars_ols']}), "
          f"β_SEM={res_pub_s['b_sem']:.4f} (p={res_pub_s['p_sem']:.3f}{res_pub_s['stars_sem']})\n")
md.append(f"- **Private+Transport** (6 cat.): β_OLS={res_prv_t['b_ols']:.4f} "
          f"(p={res_prv_t['p_ols']:.3f}{res_prv_t['stars_ols']}), "
          f"β_SEM={res_prv_t['b_sem']:.4f} (p={res_prv_t['p_sem']:.3f}{res_prv_t['stars_sem']})\n")
md.append("Conclusione robustezza: se β_pub_strict rimane non significativo nel SEM, "
          "il risultato è robusto alla classificazione di Transport.\n")

md_path = os.path.join(OUT_DIR, "step9_summary.md")
with open(md_path, "w") as f:
    f.writelines(md)
print(f"\n  Salvato: {md_path}")
print("\nDone.")
