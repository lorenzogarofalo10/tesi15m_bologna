#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
02_analysis.py
Analisi descrittiva ed econometrica del panel provinciale sicurezza stradale.

Output:
  tables/*.csv          tabelle descrittive e di regressione
  output/results.json   numeri chiave citati nel report (unica fonte di verita')
"""
import json
import os
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf

warnings.filterwarnings("ignore")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TAB = os.path.join(ROOT, "tables")
OUTD = os.path.join(ROOT, "output")
for d in (TAB, OUTD):
    os.makedirs(d, exist_ok=True)

panel = pd.read_csv(os.path.join(ROOT, "data_processed", "provincial_road_safety_panel.csv"))
res = {}

# ----------------------------------------------------------------------------
# 0. Dataset di lavoro
# ----------------------------------------------------------------------------
YEAR = 2023  # anno cross-section principale (tutte le fonti esatte e coerenti)
cs = panel[panel.anno == YEAR].copy().reset_index(drop=True)

# medie triennali 2021-2023 (morti e letalita' instabili nelle province piccole)
tri = (panel[panel.anno.between(2021, 2023)]
       .groupby("cod_prov")[["incidenti", "morti", "feriti"]].mean()
       .rename(columns=lambda c: c + "_tri"))
cs = cs.merge(tri, on="cod_prov")
cs["deaths_pc_tri"] = cs.morti_tri / cs.popolazione * 1e5
cs["fatality_rate_tri"] = cs.morti_tri / cs.incidenti_tri * 1000
cs["incidents_pc_tri"] = cs.incidenti_tri / cs.popolazione * 1000

# ----------------------------------------------------------------------------
# 1. Descrittive nazionali e classifiche
# ----------------------------------------------------------------------------
IND = ["incidents_pc", "incidents_per_car", "deaths_pc", "injured_pc",
       "fatality_rate", "deaths_pc_tri", "fatality_rate_tri"]
desc = cs[IND].describe(percentiles=[.1, .25, .5, .75, .9]).T.round(2)
desc.to_csv(os.path.join(TAB, "descrittive_nazionali.csv"))
res["nat"] = {k: {"mean": float(cs[k].mean()), "median": float(cs[k].median()),
                  "sd": float(cs[k].std()), "p90": float(cs[k].quantile(.9))} for k in IND}

def ranking(col, n=10, asc=False):
    cols = ["provincia", "sigla", "macroarea", col]
    top = cs.nlargest(n, col)[cols]
    bot = cs.nsmallest(n, col)[cols]
    return top, bot

rank_tables = {}
for col in ["incidents_pc", "incidents_per_car", "deaths_pc_tri", "fatality_rate_tri"]:
    top, bot = ranking(col)
    top.to_csv(os.path.join(TAB, f"top10_{col}.csv"), index=False)
    bot.to_csv(os.path.join(TAB, f"bottom10_{col}.csv"), index=False)
    rank_tables[col] = (top, bot)

# posizione di Latina (rank 1 = valore peggiore/piu' alto)
lat = {}
for col in IND + ["incidents_pc_tri"]:
    lat[col] = {"rank": int(cs[col].rank(ascending=False)[cs.provincia == "Latina"].iloc[0]),
                "value": float(cs.loc[cs.provincia == "Latina", col].iloc[0])}
res["latina"] = lat
res["latina"]["raw"] = cs.loc[cs.provincia == "Latina",
                              ["incidenti", "morti", "feriti", "popolazione",
                               "auto_per_100ab_2023", "autovetture"]].iloc[0].to_dict()

# variazioni di rank: incidenti pc vs incidenti per auto
cs["rank_pc"] = cs.incidents_pc.rank(ascending=False)
cs["rank_car"] = cs.incidents_per_car.rank(ascending=False)
cs["rank_shift"] = cs.rank_pc - cs.rank_car
shift = cs.reindex(cs.rank_shift.abs().sort_values(ascending=False).index)[
    ["provincia", "rank_pc", "rank_car", "rank_shift", "auto_per_100ab_2023"]].head(12)
shift.to_csv(os.path.join(TAB, "rank_shift_pc_vs_car.csv"), index=False)
res["rank_shift_examples"] = shift.head(6).to_dict("records")

# confronto Lazio + benchmark
sel = ["Latina", "Roma", "Frosinone", "Rieti", "Viterbo", "Livorno", "Ravenna", "Foggia"]
cmp_cols = ["provincia", "incidenti", "morti", "feriti", "incidents_pc",
            "incidents_per_car", "deaths_pc_tri", "fatality_rate_tri",
            "auto_per_100ab_2023", "presenze_turistiche_pc_2023"]
cmp = cs[cs.provincia.isin(sel)][cmp_cols].set_index("provincia").reindex(sel)
cmp.loc["Media Italia"] = cs[cmp_cols[1:]].mean()
cmp.loc["Mediana Italia"] = cs[cmp_cols[1:]].median()
cmp.round(2).to_csv(os.path.join(TAB, "confronto_lazio_benchmark.csv"))
res["lazio_table"] = cmp.round(2).reset_index().to_dict("records")

# gruppi territoriali
cs["gruppo"] = np.where(cs.citta_metropolitana == 1, "Citta' metropolitane",
                np.where(cs.presenze_turistiche_pc_2023 > cs.presenze_turistiche_pc_2023.quantile(.75),
                         "Alta intensita' turistica",
                np.where(cs.densita_ab_kmq < cs.densita_ab_kmq.quantile(.25),
                         "Bassa densita'/rurali", "Altre province")))
grp = cs.groupby("gruppo")[["incidents_pc", "incidents_per_car", "deaths_pc_tri",
                            "fatality_rate_tri"]].mean().round(2)
grp.to_csv(os.path.join(TAB, "confronto_gruppi.csv"))
res["gruppi"] = grp.reset_index().to_dict("records")

# ----------------------------------------------------------------------------
# 2. Modello 1: cross-section 2023 (OLS log e Poisson PML)
# ----------------------------------------------------------------------------
cs["l_inc"] = np.log(cs.incidenti)
cs["l_pop"] = np.log(cs.popolazione)
cs["l_auto"] = np.log(cs.autovetture)
cs["l_dens"] = np.log(cs.densita_ab_kmq)
cs["l_redd"] = np.log(cs.reddito_disponibile_pc_2023)
cs["l_tur"] = np.log(cs.presenze_turistiche_pc_2023.clip(lower=0.1))
cs["l_morti_tri"] = np.log(cs.morti_tri)

FML_X = "l_pop + l_auto + l_tur + l_dens + l_redd + C(macroarea)"

def fit_ols(dep, fml_x=FML_X, data=cs, w=None):
    m = smf.wls(f"{dep} ~ {fml_x}", data=data,
                weights=(data[w] if w else np.ones(len(data)))).fit(cov_type="HC1")
    return m

def fit_ppml(dep_count, fml_x=FML_X, data=cs, offset=None):
    fml = f"{dep_count} ~ {fml_x}"
    kw = {}
    if offset is not None:
        kw["offset"] = np.log(data[offset])
    m = smf.glm(fml, data=data, family=sm.families.Poisson(), **kw).fit(cov_type="HC1")
    return m

models_cs = {
    "OLS log incidenti": fit_ols("l_inc"),
    "PPML incidenti": fit_ppml("incidenti"),
    "PPML morti (media 21-23)": fit_ppml("morti_tri"),
    "PPML feriti": fit_ppml("feriti"),
    "PPML letalita' (morti | offset incidenti)": fit_ppml("morti_tri", offset="incidenti_tri"),
}

def coef_table(models, keep=("l_pop", "l_auto", "l_tur", "l_dens", "l_redd")):
    rows = []
    for name, m in models.items():
        for k in keep:
            if k in m.params.index:
                rows.append({"modello": name, "variabile": k,
                             "coef": round(float(m.params[k]), 3),
                             "se": round(float(m.bse[k]), 3),
                             "p": round(float(m.pvalues[k]), 4)})
        rows.append({"modello": name, "variabile": "N/pseudoR2",
                     "coef": int(m.nobs),
                     "se": round(float(getattr(m, "rsquared", np.nan)) if hasattr(m, "rsquared")
                                 else 1 - m.deviance / m.null_deviance, 3), "p": np.nan})
    return pd.DataFrame(rows)

ct = coef_table(models_cs)
ct.to_csv(os.path.join(TAB, "modelli_cross_section.csv"), index=False)
res["cs_models"] = {n: {k: [float(m.params[k]), float(m.bse[k]), float(m.pvalues[k])]
                        for k in m.params.index if k.startswith("l_")}
                    for n, m in models_cs.items()}
res["cs_models_fit"] = {n: {"n": int(m.nobs),
                            "fit": (float(m.rsquared) if hasattr(m, "rsquared")
                                    else float(1 - m.deviance / m.null_deviance))}
                        for n, m in models_cs.items()}

# nota di collinearita' pop/auto
res["corr_lpop_lauto"] = float(cs[["l_pop", "l_auto"]].corr().iloc[0, 1])

# ----------------------------------------------------------------------------
# 3. Modello 2: panel FE 2020-2024 (e lungo 2001-2024), cluster provincia
# ----------------------------------------------------------------------------
pn = panel[panel.anno.between(2020, 2024)].copy()
pn = pn[pn.incidenti > 0]
pn["l_inc"] = np.log(pn.incidenti)
pn["l_pop"] = np.log(pn.popolazione)
pn["l_feriti"] = np.log(pn.feriti.clip(lower=1))

fe_inc = smf.ols("l_inc ~ l_pop + C(cod_prov) + C(anno)", data=pn).fit(
    cov_type="cluster", cov_kwds={"groups": pn.cod_prov})
fe_fer = smf.ols("l_feriti ~ l_pop + C(cod_prov) + C(anno)", data=pn).fit(
    cov_type="cluster", cov_kwds={"groups": pn.cod_prov})
# morti: PPML con FE (conteggi piccoli, molti quasi-zero)
fe_mor = smf.glm("morti ~ l_pop + C(cod_prov) + C(anno)", data=pn,
                 family=sm.families.Poisson()).fit(cov_type="cluster",
                                                   cov_kwds={"groups": pn.cod_prov})
# letalita': PPML morti con offset incidenti + FE
fe_let = smf.glm("morti ~ C(cod_prov) + C(anno)", data=pn, offset=np.log(pn.incidenti),
                 family=sm.families.Poisson()).fit(cov_type="cluster",
                                                   cov_kwds={"groups": pn.cod_prov})

# quota della varianza spiegata dagli effetti fissi provinciali
r2_full = fe_inc.rsquared
r2_nofe = smf.ols("l_inc ~ l_pop + C(anno)", data=pn).fit().rsquared
res["panel"] = {
    "anni": "2020-2024",
    "beta_lpop_inc": [float(fe_inc.params["l_pop"]), float(fe_inc.bse["l_pop"]), float(fe_inc.pvalues["l_pop"])],
    "beta_lpop_fer": [float(fe_fer.params["l_pop"]), float(fe_fer.bse["l_pop"])],
    "beta_lpop_mor": [float(fe_mor.params["l_pop"]), float(fe_mor.bse["l_pop"])],
    "r2_full": float(r2_full), "r2_no_fe": float(r2_nofe), "n": int(fe_inc.nobs),
}
# effetti anno (2020 base): recupero via anni
year_eff = {int(k.split("[T.")[1][:-1]): float(v) for k, v in fe_inc.params.items()
            if "C(anno)" in k}
res["panel"]["year_effects"] = year_eff
# effetti fissi di letalita' (relativi): estraggo FE provinciali dal modello letalita'
fe_let_prov = {int(k.split("[T.")[1][:-1]): float(v) for k, v in fe_let.params.items()
               if "C(cod_prov)" in k}
prov_map = cs.set_index("cod_prov").provincia.to_dict()
fe_let_s = pd.Series(fe_let_prov).rename(index=prov_map).sort_values()
pd.DataFrame({"provincia": fe_let_s.index, "fe_letalita": fe_let_s.values}).to_csv(
    os.path.join(TAB, "fe_letalita_panel.csv"), index=False)
res["fe_letalita_latina"] = float(fe_let_s.get("Latina", np.nan))
res["fe_letalita_rank"] = int(pd.Series(fe_let_s).rank(ascending=False).get("Latina", np.nan))

# panel lungo (contesto): trend nazionale
long_tr = panel.groupby("anno")[["incidenti", "morti", "feriti"]].sum()
long_tr.to_csv(os.path.join(TAB, "trend_nazionale_2001_2024.csv"))
res["trend"] = {"inc_2001": int(long_tr.incidenti.loc[2001]), "inc_2024": int(long_tr.incidenti.loc[2024]),
                "mor_2001": int(long_tr.morti.loc[2001]), "mor_2024": int(long_tr.morti.loc[2024])}

# ----------------------------------------------------------------------------
# 4. Modello 3: rischio residuo (osservato vs predetto, PPML cross-section)
# ----------------------------------------------------------------------------
m_inc = models_cs["PPML incidenti"]
m_mor = models_cs["PPML morti (media 21-23)"]
cs["pred_inc"] = m_inc.predict(cs)
cs["pred_mor"] = m_mor.predict(cs)
cs["ratio_inc"] = cs.incidenti / cs.pred_inc
cs["ratio_mor"] = cs.morti_tri / cs.pred_mor
# residui standardizzati (Pearson)
cs["z_inc"] = (cs.incidenti - cs.pred_inc) / np.sqrt(cs.pred_inc)
cs["z_mor"] = (cs.morti_tri - cs.pred_mor) / np.sqrt(cs.pred_mor)

resid_tab = cs[["provincia", "sigla", "incidenti", "pred_inc", "ratio_inc", "z_inc",
                "morti_tri", "pred_mor", "ratio_mor", "z_mor"]].copy()
resid_tab = resid_tab.sort_values("ratio_inc", ascending=False)
resid_tab.round(3).to_csv(os.path.join(TAB, "rischio_residuo_tutte_province.csv"), index=False)

res["resid_latina"] = cs.loc[cs.provincia == "Latina",
                             ["ratio_inc", "z_inc", "ratio_mor", "z_mor",
                              "pred_inc", "pred_mor"]].iloc[0].to_dict()
res["resid_latina"]["rank_ratio_inc"] = int(cs.ratio_inc.rank(ascending=False)[cs.provincia == "Latina"].iloc[0])
res["resid_latina"]["rank_ratio_mor"] = int(cs.ratio_mor.rank(ascending=False)[cs.provincia == "Latina"].iloc[0])
res["resid_top_inc"] = cs.nlargest(10, "ratio_inc")[["provincia", "ratio_inc", "z_inc"]].round(3).to_dict("records")
res["resid_bot_inc"] = cs.nsmallest(10, "ratio_inc")[["provincia", "ratio_inc", "z_inc"]].round(3).to_dict("records")
res["resid_top_mor"] = cs.nlargest(10, "ratio_mor")[["provincia", "ratio_mor", "z_mor"]].round(3).to_dict("records")

# quadranti frequenza (incidenti pc) x gravita' (letalita' triennale)
med_f, med_g = cs.incidents_pc.median(), cs.fatality_rate_tri.median()
cs["quadrante"] = np.select(
    [(cs.incidents_pc >= med_f) & (cs.fatality_rate_tri >= med_g),
     (cs.incidents_pc >= med_f) & (cs.fatality_rate_tri < med_g),
     (cs.incidents_pc < med_f) & (cs.fatality_rate_tri >= med_g)],
    ["alta freq / alta gravita'", "alta freq / bassa gravita'",
     "bassa freq / alta gravita'"], "bassa freq / bassa gravita'")
res["latina_quadrante"] = cs.loc[cs.provincia == "Latina", "quadrante"].iloc[0]
res["mediane_quadranti"] = {"incidents_pc": float(med_f), "fatality_rate_tri": float(med_g)}

# ----------------------------------------------------------------------------
# 5. Robustezze
# ----------------------------------------------------------------------------
rob = {}
def store(name, m, key="l_auto"):
    rob[name] = {k: [round(float(m.params[k]), 3), round(float(m.bse[k]), 3)]
                 for k in ("l_pop", "l_auto", "l_tur", "l_dens", "l_redd") if k in m.params.index}

store("base PPML", m_inc)
sub = cs[~cs.sigla.isin(["AO", "TN", "BZ"])]
store("senza province autonome/VdA", fit_ppml("incidenti", data=sub))
sub2 = cs[~cs.provincia.isin(["Roma", "Milano"]) &
          (cs.presenze_turistiche_pc_2023 < cs.presenze_turistiche_pc_2023.quantile(.95))]
store("senza Roma, Milano, turismo estremo", fit_ppml("incidenti", data=sub2))
store("OLS log pesato per popolazione", fit_ols("l_inc", w="popolazione"))
cs["inc_tri_r"] = cs.incidenti_tri.round()
store("PPML media triennale 2021-23", fit_ppml("inc_tri_r"))
store("PPML morti media triennale", m_mor)
rob_df = pd.DataFrame(rob).T
rob_df.to_csv(os.path.join(TAB, "robustezze.csv"))
res["robustness"] = rob

# elasticita' auto condizionale vs non condizionale a popolazione
m_auto_only = fit_ppml("incidenti", fml_x="l_auto + l_tur + l_dens + l_redd + C(macroarea)")
res["auto_only_elasticity"] = [float(m_auto_only.params["l_auto"]), float(m_auto_only.bse["l_auto"])]

# salva cross-section arricchita per figure/report
cs.to_csv(os.path.join(ROOT, "data_processed", "cross_section_2023_enriched.csv"), index=False)

with open(os.path.join(OUTD, "results.json"), "w") as f:
    json.dump(res, f, indent=1, ensure_ascii=False, default=float)
print("Analisi completata. Chiavi results.json:", len(res))
