#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
05_make_xlsx.py — esporta classifica_province.xlsx (classifica completa 107 province)
con fogli: Classifica2023, RischioResiduo, Panel2020_2024, Legenda.
"""
import os

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
cs = pd.read_csv(os.path.join(ROOT, "data_processed", "cross_section_2023_enriched.csv"))
panel = pd.read_csv(os.path.join(ROOT, "data_processed", "provincial_road_safety_panel.csv"))

cols = ["provincia", "sigla", "regione", "macroarea", "popolazione", "incidenti", "morti",
        "feriti", "incidents_pc", "incidents_per_car", "deaths_pc", "injured_pc",
        "fatality_rate", "deaths_pc_tri", "fatality_rate_tri", "auto_per_100ab_2023",
        "densita_ab_kmq", "presenze_turistiche_pc_2023", "reddito_disponibile_pc_2023"]
cls = cs[cols].copy()
for c in ["incidents_pc", "incidents_per_car", "deaths_pc", "injured_pc", "fatality_rate",
          "deaths_pc_tri", "fatality_rate_tri"]:
    cls["rank_" + c] = cls[c].rank(ascending=False).astype(int)
cls = cls.sort_values("rank_deaths_pc_tri").round(3)

resid = cs[["provincia", "sigla", "incidenti", "pred_inc", "ratio_inc", "z_inc",
            "morti_tri", "pred_mor", "ratio_mor", "z_mor", "quadrante"]].copy()
resid["rank_ratio_mor"] = resid.ratio_mor.rank(ascending=False).astype(int)
resid = resid.sort_values("rank_ratio_mor").round(3)

pan = panel[panel.anno.between(2020, 2024)][
    ["provincia", "sigla", "anno", "popolazione", "pop_stimata", "incidenti", "morti",
     "feriti", "incidents_pc", "deaths_pc", "injured_pc", "fatality_rate"]].round(3)

legenda = pd.DataFrame([
    ["incidents_pc", "Incidenti con lesioni per 1.000 abitanti (2023)"],
    ["incidents_per_car", "Incidenti per 1.000 autovetture registrate (ACI, 2023)"],
    ["deaths_pc", "Morti per 100.000 abitanti (2023)"],
    ["injured_pc", "Feriti per 100.000 abitanti (2023)"],
    ["fatality_rate", "Letalita': morti per 1.000 incidenti (2023)"],
    ["*_tri", "Media triennale 2021-2023"],
    ["ratio_inc / ratio_mor", "Osservato/atteso dal modello Poisson PML cross-section "
     "(popolazione, autovetture, turismo, densita', reddito, macroarea)"],
    ["z_inc / z_mor", "Residuo standardizzato di Pearson"],
    ["rank_*", "Posizione in classifica: 1 = valore piu' alto (peggiore)"],
    ["pop_stimata", "1 = popolazione estrapolata (solo 2024)"],
    ["Fonti", "ISTAT 41_983; ACI/ISTAT via Il Sole 24 Ore QDV (CC BY-NC); MEF; ANPR. "
     "Accesso: luglio 2026. Dettagli in README.md"],
], columns=["campo", "descrizione"])

out = os.path.join(ROOT, "tables", "classifica_province.xlsx")
with pd.ExcelWriter(out, engine="xlsxwriter") as xw:
    for name, df in [("Classifica2023", cls), ("RischioResiduo", resid),
                     ("Panel2020_2024", pan), ("Legenda", legenda)]:
        df.to_excel(xw, sheet_name=name, index=False, freeze_panes=(1, 1))
        ws = xw.sheets[name]
        hdr = xw.book.add_format({"bold": True, "bg_color": "#EEF2F8", "border": 1})
        for j, c in enumerate(df.columns):
            ws.write(0, j, c, hdr)
            width = max(12, min(48, int(df[c].astype(str).str.len().max() or 10) + 2))
            ws.set_column(j, j, width)
print("scritto", out)
