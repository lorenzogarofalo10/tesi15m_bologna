"""
30_build_historical_panel.py
----------------------------
Long historical panel of section-level vote shares, Bologna 1994-2024,
harmonised across 17 elections (europee, politiche, amministrative,
regionali) with EXPLICIT per-election party mappings (no keyword magic).

Lineage-consistent outcome definitions:
  share_right_radical : Lega (all labels) + MSI/AN/FdI lineage + minor
                        extreme right (Fiamma, Forza Nuova, La Destra,
                        Alternativa Sociale, CasaPound, Destra Italiana).
                        CAVEAT: 2008-2011 AN is inside PdL, so the radical
                        component is Lega + micro-right only (flagged
                        an_in_pdl=1); interpret the dip accordingly.
  share_right_broad   : radical + Forza Italia / PdL lineage. Immune to
                        the AN->PdL->FdI reshuffles; preferred for the
                        long-run gradient.
  share_left_pd       : PDS -> DS -> PD lineage (comunali '95/'99: the
                        PDS/DS list ran as "DUE TORRI").
Denominator: total valid list votes in the section.

Sections are matched to TODAY's accessibility map (sezioni_panel.csv,
EU2024 rows) on the section number. VERIFIED: Bologna renumbered its
sections between 1996 and 1999 (693 -> 452), so section IDs are stable
1999-2024 (share_left corr .93-.97 across adjacent elections) but
meaningless across the break (corr .12). Elections up to 1996 are
therefore analysed at the level of the 18 statistical ZONES (unchanged
1994-2024), bivariate slope only - descriptive, no controls possible
with 18 observations.

Outputs:
  data_raw/elezioni/sezioni_panel_historical.csv
  outputs_step8/step_HISTORICAL_long_gradient.csv
  figures/fig_gradient_1994_2024.png / .pdf
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data_raw", "elezioni")
OUT = os.path.join(ROOT, "outputs_step8")
os.makedirs(OUT, exist_ok=True)


def rd(name, **kw):
    return pd.read_csv(os.path.join(RAW, name), sep=";", **kw)


# ── election registry ───────────────────────────────────────────────────────
# long format: one row per sezione x lista (sez, party, votes columns)
# wide format: one row per sezione, one column per lista (cols = ALL valid
#              party-vote columns -> denominator; radical/broad/pd subsets)

LONG = [
    # tag, year, type, file, sez_col, party_col, vote_col, radical, fi_pdl, pd
    ("EU1994", 1994, "europee", "europee1994_liste.csv",
     "sezione", "descrizione_lista", "voti_validi",
     ["LEGA NORD", "LEGA ALPINA LUMBARDA", "ALLEANZA NAZIONALE"],
     ["FORZA ITALIA"],
     ["PARTITO DEMOCRATICO DELLA SINISTRA"]),
    ("AMM1995", 1995, "amministrative", "amministrative1995_liste.csv",
     "sezione", "descrizione_lista", "voti_validi",
     ["ALLEANZA NAZIONALE", "LEGA NORD", "MOVIMENTO SOCIALE"],
     [],                          # FI had no own list (civic lists instead)
     ["DUE TORRI"]),              # PDS list, Vitali
    ("POL1996", 1996, "politiche", "politiche1996_camera.csv",
     "sezione", "descrizione_lista", "voti_validi",
     ["ALLEANZA NAZIONALE", "LEGA NORD", "MOVIMENTO SOCIALE - FIAMMA TRICOLORE"],
     ["FORZA ITALIA"],
     ["PARTITO DEMOCRATICO DELLA SINISTRA"]),
    ("EU1999", 1999, "europee", "europee1999_liste.csv",
     "sezione", "descrizione_lista", "voti_validi",
     ["LEGA NORD", "MOVIMENTO SOCIALE FIAMMA TRICOLORE", "PATTO SEGNI - A.N."],
     ["FORZA ITALIA"],
     ["DEMOCRATICI DI SINISTRA"]),
    ("AMM1999", 1999.5, "amministrative", "amministrative1999_liste.csv",
     "sezione", "descrizione_lista", "voti_validi",
     ["ALLEANZA NAZIONALE", "LEGA NORD", "DESTRA ITALIANA"],
     ["FORZA ITALIA"],
     ["DUE TORRI"]),              # DS list, Bartolini
    ("AMM2004", 2004, "amministrative", "amministrative2004_liste.csv",
     "sezione", "descrizione_lista", "voti_validi",
     ["ALLEANZA NAZIONALE", "LEGA NORD", "ALTERNATIVA SOCIALE"],
     ["FORZA ITALIA"],
     ["DEMOCRATICI DI SINISTRA"]),
    ("POL2006", 2006, "politiche", "politiche2006_senato.csv",
     "sezione", "nome_lista", "voti_validi",
     ["ALLEANZA NAZIONALE", "LEGA NORD", "M.S.FIAMMA TRICOLORE",
      "ALTERNATIVA SOCIALE"],
     ["FORZA ITALIA"],
     ["DEMOCRATICI DI SINISTRA"]),
    ("POL2022", 2022, "politiche", "politiche2022_camera_pluri.csv",
     "sezione", "nome_lista", "voti_validi",
     ["LEGA PER SALVINI PREMIER", "FRATELLI D'ITALIA CON GIORGIA MELONI",
      "ITALEXIT PER L'ITALIA"],
     ["FORZA ITALIA"],
     ["PARTITO DEMOCRATICO - ITALIA DEMOCRATICA E PROGRESSISTA"]),
]

WIDE = [
    # tag, year, type, file, sez_col, party_cols, radical, fi_pdl, pd, an_in_pdl
    ("POL2001", 2001, "politiche", "politiche2001_camera.csv", "sezioni",
     ["forza_italia", "paese_nuovo", "alleanza_nazionale", "il_girasole",
      "nuovo_psi", "rifondazione_comunista", "lega_nord", "democrazia_europea",
      "lista_pannella_bonino", "partito_dei_comunisti_italiani", "c_c_d_c_d_u",
      "democratici_di_sinistra", "abolizione_scorporo", "la_margherita",
      "lista_di_pietro"],
     ["alleanza_nazionale", "lega_nord"], ["forza_italia"],
     ["democratici_di_sinistra"], 0),
    ("POL2008", 2008, "politiche", "politiche2008_camera.csv", "sezione",
     ["italia_dei_valori", "partito_democratico", "la_destra_fiamma_tricolore",
      "u_d_c_e_democratici_di_centro", "partito_comunista_lavoratori",
      "sinistra_critica", "associazione_difesa_vita", "lega_nord",
      "il_popolo_della_liberta", "partito_liberale_italiano",
      "unione_democratica_consumatori", "forza_nuova", "partito_socialista",
      "la_sinistra_l_arcobaleno", "per_il_bene_comune"],
     ["lega_nord", "la_destra_fiamma_tricolore", "forza_nuova"],
     ["il_popolo_della_liberta"], ["partito_democratico"], 1),
    ("AMM2009", 2009, "amministrative", "amministrative2009_liste.csv",
     "sezione",
     ["forza_nuova", "lega_nord", "italia_dei_valori", "sinistra_per_bologna",
      "partito_democratico", "bologna_citta_libera", "bologna_2014",
      "bologna_al_centro", "verdi_per_bologna", "rifondazione_comunista",
      "fiamma_tricolore", "9_quartieri", "stefano_morselli_sindaco",
      "popolo_delle_liberta", "alfredo_cazzola_sindaco", "terzo_polo_centro",
      "pasquino", "giorgio_guazzaloca", "altra_citta", "lista_civica_grillo",
      "co_da_cons", "partito_comunista", "bologna_futura"],
     ["lega_nord", "fiamma_tricolore", "forza_nuova"],
     ["popolo_delle_liberta"], ["partito_democratico"], 1),
    ("EU2009", 2009.5, "europee", "europee2009_liste.csv", "sezione",
     ["liberal_democratici_riformisti", "partito_comunista", "lega_nord",
      "sinistra_e_liberta", "rifondazione_comunista", "fiamma_tricolore",
      "popolo_della_liberta", "lista_bonino_pannella", "unione_di_centro",
      "italia_dei_valori", "forza_nuova", "partito_democratico",
      "sudtiroler_volkspartei", "l_autonomia"],
     ["lega_nord", "fiamma_tricolore", "forza_nuova"],
     ["popolo_della_liberta"], ["partito_democratico"], 1),
    ("AMM2011", 2011, "amministrative", "amministrative2011_liste.csv",
     "sezione",
     ["partito_comunista_dei_lavoratori", "la_destra_storace", "forza_nuova",
      "bologna_capitale", "agire_insieme_civicamente_a_bologna",
      "popolari_d_italia_domani", "partito_repubblicano_italiano",
      "lista_nettuno", "stefano_aldrovandi_sindaco", "movimento_cinque_stelle",
      "popolo_della_liberta", "lega_nord", "italia_dei_valori",
      "sinistra_per_bologna", "con_amelia_per_bologna", "partito_democratico",
      "laici_socialisti_riformisti"],
     ["lega_nord", "la_destra_storace", "forza_nuova"],
     ["popolo_della_liberta"], ["partito_democratico"], 1),
    ("POL2013", 2013, "politiche", "politiche2013_camera.csv", "sezione",
     ["fiamma_tricolore", "moderati_in_rivoluzione", "grande_sud", "lega_nord",
      "p_d_l", "la_destra", "intesa_popolare", "fratelli_d_italia",
      "io_amo_l_italia", "forza_nuova", "rivoluzione_civile", "lista_giannino",
      "partito_comunista", "centro_democratico", "p_d", "s_e_l", "m5s",
      "lista_amnistia", "casapound", "p_r_i", "f_l", "u_d_c", "lista_monti"],
     ["lega_nord", "fratelli_d_italia", "fiamma_tricolore", "la_destra",
      "forza_nuova", "casapound"],
     ["p_d_l"], ["p_d"], 0),
    ("EU2014", 2014, "europee", "europee2014_liste.csv", "sezione",
     ["movimento_5_stelle_beppegrillo_it_28841", "partito_democratico_102459",
      "forza_italia_19610", "svp_146", "nuovo_centro_destra_udc_5606",
      "fratelli_d_italia_alleanza_nazionale_4718", "scelta_europea_986",
      "italia_dei_valori_517", "io_cambio_maie_133",
      "verdi_europei_green_italia_2044", "l_altra_europa_con_tsipras_16709",
      "lega_nord_die_freiheitlichen_basta_eururo_6128"],
     ["fratelli_d_italia_alleanza_nazionale_4718",
      "lega_nord_die_freiheitlichen_basta_eururo_6128"],
     ["forza_italia_19610"], ["partito_democratico_102459"], 0),
    ("AMM2016", 2016, "amministrative", "amministrative2016_liste.csv",
     "sezione",
     ["movimento_5_stelle_beppegrillo_it", "giustizia_onore_liberta",
      "il_popolo_della_famiglia", "insieme_bologna", "forza_italia",
      "riprendiamoci_bologna", "fratelli_d_italia_alleanza_nazionale",
      "uniti_si_vince", "lega_nord", "verdi_europei_green_italia",
      "coalizione_civica", "partito_comunista_dei_lavoratori",
      "partito_democratico", "cittadini_per_bologna",
      "bologna_viva_futuro_adesso", "bologna_metropolitana_fa_centro",
      "citta_comune_con_amelia"],
     ["fratelli_d_italia_alleanza_nazionale", "lega_nord"],
     ["forza_italia"], ["partito_democratico"], 0),
    ("EU2019", 2019, "europee", "europee2019_liste.csv", "sezione_elettorale",
     ["europa_verde_8423", "lega_salvini_40282",
      "giorgia_meloni_fratelli_d_italia_8592", "partito_pirata_632",
      "il_popolo_della_famiglia_569", "partito_animalista_1108",
      "partito_democratico_74474", "la_sinistra_7555", "ppa_popolo_partite_iva_167",
      "piu_europa_9315", "movimento_5_stelle_20008", "popolari_per_l_italia_402",
      "forza_nuova_206", "berlusconi_forza_italia_10683", "svp_95",
      "partito_comunista_1811", "casapound_destre_unite_321"],
     ["lega_salvini_40282", "giorgia_meloni_fratelli_d_italia_8592",
      "forza_nuova_206", "casapound_destre_unite_321"],
     ["berlusconi_forza_italia_10683"], ["partito_democratico_74474"], 0),
    ("REG2020", 2020, "regionali", "regionali2020_liste.csv", "ni_sez",
     ["bonaccini_presidente",
      "emilia_romagna_coraggiosa_ecologista_progressista", "europa_verde",
      "forza_italia", "fratelli_d_italia", "giovani_per_l_ambiente",
      "l_altra_emilia_romagna", "lega", "movimento_3v_vaccini_vogliamo_verita",
      "movimento_5_stelle", "partito_comunista", "partito_democratico",
      "piu_europa_psi_pri", "potere_al_popolo",
      "progetto_emilia_romagna_rete_civica_borgonzoni_presidente",
      "volt_emilia_romagna"],
     ["lega", "fratelli_d_italia"], ["forza_italia"],
     ["partito_democratico"], 0),
    ("AMM2021", 2021, "amministrative", "amministrative2021_liste.csv",
     "sezione",
     ["3v_verita_liberta", "anche_tu_conti",
      "battistini_sindaco_bologna_ci_piace",
      "bfc_bologna_forum_civico_insieme_per_bologna",
      "coalizione_civica_per_bologna_coraggiosa_ecologista_solidale",
      "europa_verde_verdi", "forza_italia", "fratelli_d_italia",
      "il_popolo_della_famiglia", "lega_salvini_premier",
      "lista_civica_per_bologna_italexit", "matteo_lepore_sindaco",
      "movimento_24_agosto_equita_territoriale", "movimento_5_stelle_2050",
      "partito_comunista_dei_lavoratori", "partito_democratico_lepore_sindaco",
      "potere_al_popolo", "psi_volt", "sinistra_unita_per_bologna"],
     ["lega_salvini_premier", "fratelli_d_italia",
      "lista_civica_per_bologna_italexit"],
     ["forza_italia"], ["partito_democratico_lepore_sindaco"], 0),
    ("EU2024", 2024, "europee", "europee2024_liste.csv", "sezione",
     ["alleanza_verdi_e_sinistra", "alternativa_popolare",
      "azione_siamo_europei", "forza_italia_noi_moderati_ppe",
      "fratelli_d_italia", "lega_salvini_premier", "liberta",
      "movimento_5_stelle", "pace_terra_dignita", "partito_democratico",
      "stati_uniti_d_europa", "sudtiroler_volkspartei_svp"],
     ["fratelli_d_italia", "lega_salvini_premier"],
     ["forza_italia_noi_moderati_ppe"], ["partito_democratico"], 0),
    ("REG2024", 2024.5, "regionali", "regionali2024_liste.csv", "sezione",
     ["alleanza_verdi_e_sinistra_coalizioni_civiche_possibile",
      "civici_con_de_pascale_presidente",
      "emilia_romagna_per_la_pace_l_ambiente_e_il_lavoro",
      "forza_italia_berlusconi_ugolini_presidente_noi_moderati",
      "fratelli_d_italia_giorgia_meloni", "lealta_coerenza_verita_luca_teodori",
      "lega_salvini_emilia_romagna_il_popolo_della_famiglia",
      "movimento_5_stelle", "partito_democratico_de_pascale_presidente",
      "rete_civica_elena_ugolini_presidente",
      "riformisti_emilia_romagna_futura_de_pascale_presidente"],
     ["fratelli_d_italia_giorgia_meloni",
      "lega_salvini_emilia_romagna_il_popolo_della_famiglia"],
     ["forza_italia_berlusconi_ugolini_presidente_noi_moderati"],
     ["partito_democratico_de_pascale_presidente"], 0),
]


# elections before the 1996->1999 section renumbering: section IDs do not
# map to today's map; analysed at zona level instead
PRE_RENUMBER = {"EU1994", "AMM1995", "POL1996"}


def norm_zona(s):
    return "".join(ch for ch in str(s).upper() if ch.isalnum())


def from_long(tag, year, etype, file, sez, party, vote, radical, fi, pdl,
              by=None):
    d = rd(file)
    d[party] = d[party].str.strip()
    if by == "zona":
        d[sez] = d["descrizione_zona"].map(norm_zona)
    g = d.groupby([sez, party])[vote].sum().unstack(fill_value=0)
    missing = [p for p in radical + fi + pdl if p not in g.columns]
    if missing:
        raise ValueError(f"{tag}: unmapped labels {missing}")
    tot = g.sum(axis=1)
    return pd.DataFrame({
        "sezione": g.index if by == "zona" else g.index.astype(int),
        "election": tag, "year": year,
        "type": etype, "an_in_pdl": 0,
        "total_list_votes": tot.values,
        "share_right_radical": (g[radical].sum(axis=1) / tot).values,
        "share_right_broad": (g[radical + fi].sum(axis=1) / tot).values,
        "share_left_pd": (g[pdl].sum(axis=1) / tot).values})


def from_wide(tag, year, etype, file, sez, cols, radical, fi, pdl, an_flag):
    d = rd(file)
    missing = [c for c in cols if c not in d.columns]
    if missing:
        raise ValueError(f"{tag}: missing columns {missing}")
    d = d.groupby(sez)[cols].sum()          # collapses split rows if any
    tot = d[cols].sum(axis=1)
    return pd.DataFrame({
        "sezione": d.index.astype(int), "election": tag, "year": year,
        "type": etype, "an_in_pdl": an_flag,
        "total_list_votes": tot.values,
        "share_right_radical": (d[radical].sum(axis=1) / tot).values,
        "share_right_broad": (d[radical + fi].sum(axis=1) / tot).values,
        "share_left_pd": (d[pdl].sum(axis=1) / tot).values})


def pol2018():
    """Camera 2018, two collegio files with per-collegio vote suffixes."""
    import re
    frames = []
    for f in ["politiche2018_c6.csv", "politiche2018_c7.csv"]:
        d = rd(f)
        d.columns = [re.sub(r"_\d+$", "", c) for c in d.columns]
        frames.append(d)
    d = pd.concat(frames, ignore_index=True)
    cols = [c for c in d.columns
            if c not in ("sezione_elettorale", "iscritti", "differenza")
            and not c.startswith(("totale_", "percentuale"))]
    d = d.groupby("sezione_elettorale")[cols].sum()
    tot = d[cols].sum(axis=1)
    radical = ["lega", "fratelli_d_italia", "italia_agli_italiani",
               "casapound"]
    return pd.DataFrame({
        "sezione": d.index.astype(int), "election": "POL2018", "year": 2018,
        "type": "politiche", "an_in_pdl": 0,
        "total_list_votes": tot.values,
        "share_right_radical": (d[radical].sum(axis=1) / tot).values,
        "share_right_broad": (d[radical + ["forza_italia"]].sum(axis=1)
                              / tot).values,
        "share_left_pd": (d["partito_democratico"] / tot).values})


parts = ([pol2018()]
         + [from_long(*e) for e in LONG if e[0] not in PRE_RENUMBER]
         + [from_wide(*e) for e in WIDE]
         + [from_long(*e, by="zona") for e in LONG if e[0] in PRE_RENUMBER])
panel = pd.concat(parts, ignore_index=True)
panel = panel[panel["total_list_votes"] > 0]
panel["level"] = np.where(panel["election"].isin(PRE_RENUMBER),
                          "zona", "sezione")

# ── crosswalk: today's accessibility + controls ─────────────────────────────
base = pd.read_csv(os.path.join(RAW, "sezioni_panel.csv"))
acc = base[base["election"] == "EU2024"][
    ["sezione", "tmin", "tail15", "reddito_k", "dist", "slope", "density_k",
     "share_65", "asc_mode"]].drop_duplicates("sezione")

# zona-level accessibility: today's sections carry the zona name
sez2zona = rd("europee2024_liste.csv")[["sezione", "zona"]]
sez2zona["zona"] = sez2zona["zona"].map(norm_zona)
acc_zona = (acc.merge(sez2zona, on="sezione")
            .groupby("zona")[["tmin", "reddito_k", "dist", "slope",
                              "density_k", "share_65"]].mean().reset_index())

is_sez = panel["level"] == "sezione"
p_sez = panel[is_sez].copy()
p_sez["sezione"] = p_sez["sezione"].astype(int)
p_sez = p_sez.merge(acc, on="sezione", how="left")
p_zona = panel[~is_sez].merge(acc_zona.rename(columns={"zona": "sezione"}),
                              on="sezione", how="left")
panel = pd.concat([p_sez, p_zona], ignore_index=True)
panel.to_csv(os.path.join(RAW, "sezioni_panel_historical.csv"), index=False)

print("=== merge diagnostics (units with accessibility / total) ===")
diag = panel.groupby(["election", "level"]).agg(
    n=("sezione", "size"), matched=("tmin", lambda s: s.notna().sum()),
    votes=("total_list_votes", "sum")).sort_index()
print(diag.to_string())

# ── gradient over time, same spec as script 29 ──────────────────────────────
CONTROLS = "reddito_k + dist + slope + density_k + share_65"
rows = []
for tag, sub in panel.groupby("election"):
    level = sub["level"].iloc[0]
    if level == "sezione":
        d = sub.dropna(subset=["tmin", "reddito_k", "dist", "slope",
                               "density_k", "share_65", "asc_mode"])
        if len(d) < 50:
            continue
    else:                       # 18 zones: bivariate, descriptive only
        d = sub.dropna(subset=["tmin"])
    for y in ["share_right_radical", "share_right_broad", "share_left_pd"]:
        if level == "sezione":
            r = smf.ols(f"{y} ~ tmin + {CONTROLS}", data=d).fit(
                cov_type="cluster", cov_kwds={"groups": d["asc_mode"]})
        else:
            r = smf.ols(f"{y} ~ tmin", data=d).fit(cov_type="HC1")
        m = d[y].mean()
        rows.append(dict(
            election=tag, year=d["year"].iloc[0], type=d["type"].iloc[0],
            level=level,
            an_in_pdl=int(d["an_in_pdl"].iloc[0]), outcome=y, N=int(r.nobs),
            beta_pp=100 * r.params["tmin"], se_pp=100 * r.bse["tmin"],
            p=r.pvalues["tmin"], mean_share=100 * m,
            rel_pct=100 * r.params["tmin"] / m,
            rel_se=100 * r.bse["tmin"] / m))
res = pd.DataFrame(rows).sort_values(["outcome", "year"])
res.to_csv(os.path.join(OUT, "step_HISTORICAL_long_gradient.csv"), index=False)
print(res.to_string(index=False, float_format=lambda x: f"{x:.3f}"))

# ── figure ──────────────────────────────────────────────────────────────────
MARK = {"europee": "o", "politiche": "s", "amministrative": "^",
        "regionali": "D"}
fig, axes = plt.subplots(1, 2, figsize=(12, 4.8), sharex=True)
for ax, (out_var, col, ttl) in zip(axes, [
        ("share_right_broad", "#b03a2e",
         "(a) Broad right (Lega + MSI/AN/FdI + FI/PdL)"),
        ("share_left_pd", "#1f4e79", "(b) PDS/DS/PD lineage")]):
    ax.axhline(0, color="0.4", lw=0.8)
    ax.axvline(2020.5, color="0.6", lw=0.9, ls="--")
    s = res[res.outcome == out_var]
    for etype, m in MARK.items():
        for lvl, fill in [("sezione", "full"), ("zona", "none")]:
            ss = s[(s["type"] == etype) & (s["level"] == lvl)]
            if ss.empty:
                continue
            lab = etype if lvl == "sezione" else None
            ax.errorbar(ss["year"], ss["rel_pct"], yerr=1.96 * ss["rel_se"],
                        fmt=m, color=col, capsize=2.5, ms=5, lw=1,
                        fillstyle=fill, label=lab)
    st = s[s["level"] == "sezione"].sort_values("year")
    ax.plot(st["year"], st["rel_pct"], color=col, lw=0.8, alpha=0.5)
    ax.axvspan(1993.5, 1997, color="0.92", zorder=0)
    ax.set_ylabel("β(tmin) / mean share (% per minute)", fontsize=8.5)
    ax.set_title(ttl, fontsize=10)
    ax.spines[["top", "right"]].set_visible(False)
axes[0].annotate("15MC adopted\n(2021)", xy=(2020.8, axes[0].get_ylim()[1] * .8),
                 fontsize=8, color="0.35")
axes[0].legend(fontsize=8, frameon=False, loc="best")
axes[1].annotate("hollow = zona level (18 obs, no controls):\n"
                 "pre-1997 sections not mappable (renumbering)",
                 xy=(0.02, 0.02), xycoords="axes fraction", fontsize=7,
                 color="0.35")
fig.suptitle("Accessibility-vote gradient, Bologna 1994-2024 "
             "(today's accessibility map; section level with extended "
             "controls from 1999, SEs clustered by statistical area)",
             fontsize=10.5)
fig.tight_layout()
for ext in ("png", "pdf"):
    fig.savefig(os.path.join(ROOT, "figures",
                             f"fig_gradient_1994_2024.{ext}"), dpi=200)
print("saved figures/fig_gradient_1994_2024.png/.pdf")
