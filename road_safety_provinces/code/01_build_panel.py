#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
01_build_panel.py
Costruisce il panel provinciale su sicurezza stradale (province italiane, confini correnti).

Input (data_raw/):
  - istat_41_983_incidenti_morti_feriti_comuni_2001_2024.csv.gz  (ISTAT SDMX 41_983, comuni 2001-2024)
  - anpr_archivio_comuni.csv                (archivio storico comuni ANPR - crosswalk codici)
  - istat_situas_comuni_superficie_popolazione_2020.csv (ISTAT SITUAS: superficie, pop 2020)
  - opendatasicilia_popolazione_2021.csv    (pop. residente 1.1.2021, fonte demo.istat)
  - italy_geopop_2022/2023_italy_pop.feather (pop. per comune/eta', 1.1.2022 e 1.1.2023, ISTAT)
  - italy_geopop_2023_italy_provinces.feather (anagrafica province correnti)
  - 202*_QDV*_001.csv                       (Il Sole 24 Ore QDV: covariate provinciali)
  - mef_irpef_comuni.csv                    (MEF, redditi IRPEF per comune, a.i. 2024)

Output (data_processed/):
  - provincial_road_safety_panel.csv   panel provincia x anno 2001-2024
  - crosswalk_comuni_province.csv      crosswalk codice comune (storico) -> provincia corrente
  - qa_log.txt                         log dei controlli automatici
"""
import gzip
import io
import json
import os
import sys
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data_raw")
OUT = os.path.join(ROOT, "data_processed")
os.makedirs(OUT, exist_ok=True)

qa_lines = []


def qa(msg, ok=True):
    tag = "OK " if ok else "FAIL"
    line = f"[{tag}] {msg}"
    print(line)
    qa_lines.append(line)
    if not ok:
        qa_lines.append("!! BUILD INTERROTTO")
        with open(os.path.join(OUT, "qa_log.txt"), "w") as f:
            f.write("\n".join(qa_lines))
        sys.exit(1)


# ----------------------------------------------------------------------------
# 1. Anagrafica province correnti (107) + macroaree
# ----------------------------------------------------------------------------
prov = pd.read_feather(os.path.join(RAW, "italy_geopop_2023_italy_provinces.feather"))
prov = prov.rename(columns={"province": "provincia", "province_code": "cod_prov",
                            "province_short": "sigla", "region": "regione",
                            "region_code": "cod_reg"})
prov["cod_prov"] = prov["cod_prov"].astype(int)
qa(f"anagrafica province: {len(prov)} (atteso 107)", len(prov) == 107)

MACROAREA = {  # ripartizioni ISTAT per codice regione
    1: "Nord-Ovest", 2: "Nord-Ovest", 3: "Nord-Ovest", 7: "Nord-Ovest",
    4: "Nord-Est", 5: "Nord-Est", 6: "Nord-Est", 8: "Nord-Est",
    9: "Centro", 10: "Centro", 11: "Centro", 12: "Centro",
    13: "Sud", 14: "Sud", 15: "Sud", 16: "Sud", 17: "Sud", 18: "Sud",
    19: "Isole", 20: "Isole",
}
prov["macroarea"] = prov["cod_reg"].astype(int).map(MACROAREA)
CITTA_METRO = {1, 15, 10, 48, 58, 63, 72, 80, 87, 82, 89, 92, 27, 37}  # 14 citta' metropolitane (cod. prov.)
prov["citta_metropolitana"] = prov["cod_prov"].isin(CITTA_METRO).astype(int)

# ----------------------------------------------------------------------------
# 2. Crosswalk codice comune (qualsiasi vintage 2001-2024) -> provincia corrente
# ----------------------------------------------------------------------------
an = pd.read_csv(os.path.join(RAW, "anpr_archivio_comuni.csv"), dtype=str)
an["CODISTAT"] = an["CODISTAT"].str.zfill(6)
att = an[an["STATO"] == "A"].copy()
att["cod_prov_curr"] = att["IDPROVINCIAISTAT"].astype(int)
# a) codici attualmente validi
cw_active = att.set_index("CODISTAT")["cod_prov_curr"].to_dict()
# b) codici cessati -> stesso comune (codice catastale stabile) -> provincia corrente
cat2prov = att.set_index("CODCATASTALE")["cod_prov_curr"].to_dict()
ces = an[an["STATO"] == "C"].copy()
cw_hist = {}
for cod, catast in zip(ces["CODISTAT"], ces["CODCATASTALE"]):
    if cod not in cw_active and catast in cat2prov:
        cw_hist[cod] = cat2prov[catast]
# c) fallback per prefisso (comuni soppressi senza erede omonimo): il prefisso
#    storico viene riportato alla provincia corrente per le province riformate
PREFIX_FALLBACK = {104: 90, 105: 91, 106: 111, 107: 111}  # OT->SS, OG->NU, VS/CI->SU


def to_prov(cod6):
    if cod6 in cw_active:
        return cw_active[cod6]
    if cod6 in cw_hist:
        return cw_hist[cod6]
    p = int(cod6[:3])
    return PREFIX_FALLBACK.get(p, p)


# ----------------------------------------------------------------------------
# 3. Incidenti, morti, feriti per comune 2001-2024 -> province correnti
# ----------------------------------------------------------------------------
inc = pd.read_csv(os.path.join(RAW, "istat_41_983_incidenti_morti_feriti_comuni_2001_2024.csv.gz"),
                  dtype={"REF_AREA": str},
                  usecols=["REF_AREA", "DATA_TYPE", "RESULT", "TIME_PERIOD", "OBS_VALUE"])
inc["var"] = np.where(inc["DATA_TYPE"].eq("ROADACC"), "incidenti",
              np.where(inc["RESULT"].eq("M"), "morti", "feriti"))
raw_tot = inc.pivot_table(index="TIME_PERIOD", columns="var", values="OBS_VALUE", aggfunc="sum")

inc["cod_prov"] = inc["REF_AREA"].map(to_prov)
unmapped = inc.loc[~inc["cod_prov"].isin(set(prov["cod_prov"])), "REF_AREA"].unique()
qa(f"codici comune non mappati a una provincia corrente: {len(unmapped)}", len(unmapped) == 0)

panel = (inc.pivot_table(index=["cod_prov", "TIME_PERIOD"], columns="var",
                         values="OBS_VALUE", aggfunc="sum", fill_value=0)
            .reset_index().rename(columns={"TIME_PERIOD": "anno"}))
panel.columns.name = None

# controllo: l'aggregazione preserva i totali nazionali
agg_tot = panel.groupby("anno")[["incidenti", "morti", "feriti"]].sum()
qa("totali nazionali preservati dall'aggregazione comune->provincia",
   bool(np.allclose(agg_tot.values, raw_tot[["incidenti", "morti", "feriti"]].values)))

# controllo con i valori pubblicati ISTAT (report annuali incidenti stradali)
ISTAT_PUBLISHED = {2019: (172183, 3173, 241384), 2020: (118298, 2395, 159248),
                   2021: (151875, 2875, 204728), 2022: (165889, 3159, 223475),
                   2023: (166525, 3039, 224634), 2024: (173364, 3030, 233853)}
for y, (i_, m_, f_) in ISTAT_PUBLISHED.items():
    r = agg_tot.loc[y]
    qa(f"totale nazionale {y}: incidenti {int(r['incidenti'])}=={i_}, morti {int(r['morti'])}=={m_}, feriti {int(r['feriti'])}=={f_}",
       int(r["incidenti"]) == i_ and int(r["morti"]) == m_ and int(r["feriti"]) == f_)

# panel bilanciato 107 province x 24 anni
full = pd.MultiIndex.from_product([sorted(prov["cod_prov"]), range(2001, 2025)],
                                  names=["cod_prov", "anno"]).to_frame(index=False)
panel = full.merge(panel, on=["cod_prov", "anno"], how="left").fillna(
    {"incidenti": 0, "morti": 0, "feriti": 0})
qa(f"panel bilanciato: {panel.shape[0]} righe (atteso {107*24})", panel.shape[0] == 107 * 24)
qa("nessun duplicato provincia-anno", not panel.duplicated(["cod_prov", "anno"]).any())
qa("coerenza: feriti >= 0, incidenti>0 dove morti+feriti>0",
   bool(((panel["incidenti"] > 0) | ((panel["morti"] + panel["feriti"]) == 0)).all()))

# ----------------------------------------------------------------------------
# 4. Popolazione provinciale 1.1.2020-1.1.2023 (esatta) + 2024 (stima dichiarata)
# ----------------------------------------------------------------------------
# 2020: SITUAS (pop. residente 2020, superficie kmq 2020)
sit = pd.read_csv(os.path.join(RAW, "istat_situas_comuni_superficie_popolazione_2020.csv"),
                  sep=";", dtype=str, encoding="utf-8-sig")
sit["cod6"] = sit["Codice Comune (alfanumerico)"].str.zfill(6)
sit["pop2020"] = pd.to_numeric(sit["Popolazione residente"], errors="coerce")
sit["kmq"] = pd.to_numeric(sit["Superficie (Kmq)"].str.replace(",", "."), errors="coerce")
sit["cod_prov"] = sit["cod6"].map(to_prov)
area = sit.groupby("cod_prov")["kmq"].sum().rename("superficie_kmq")
pop20 = sit.groupby("cod_prov")["pop2020"].sum()

# 2021: opendatasicilia (demo.istat 1.1.2021)
ods = pd.read_csv(os.path.join(RAW, "opendatasicilia_popolazione_2021.csv"), dtype=str)
ods["pop"] = pd.to_numeric(ods["pop_res_21"], errors="coerce")
ods["cod_prov"] = ods["pro_com_t"].str.zfill(6).map(to_prov)
pop21 = ods.groupby("cod_prov")["pop"].sum()

# 2022, 2023: italy-geopop (ISTAT 1 gennaio, per eta')
def pop_geopop(year):
    d = pd.read_feather(os.path.join(RAW, f"italy_geopop_{year}_italy_pop.feather"))
    d["cod6"] = d["municipality_code"].astype(int).astype(str).str.zfill(6)
    d["cod_prov"] = d["cod6"].map(to_prov)
    return d

g22, g23 = pop_geopop(2022), pop_geopop(2023)
pop22 = g22.groupby("cod_prov")["tot"].sum()
pop23 = g23.groupby("cod_prov")["tot"].sum()
# quota 18-34 anni al 1.1.2023
sh1834 = (g23[g23["age"].between(18, 34)].groupby("cod_prov")["tot"].sum() / pop23 * 100
          ).rename("quota_pop_18_34")

pop = pd.DataFrame({2020: pop20, 2021: pop21, 2022: pop22, 2023: pop23})
qa("popolazione: 107 province in tutti gli anni 2020-2023",
   pop.notna().all().all() and len(pop) == 107)
for y, lo, hi in [(2020, 59.0e6, 60.0e6), (2021, 58.9e6, 59.4e6),
                  (2022, 58.8e6, 59.2e6), (2023, 58.8e6, 59.1e6)]:
    qa(f"pop nazionale {y}: {pop[y].sum()/1e6:.3f} mln in [{lo/1e6}, {hi/1e6}]",
       lo <= pop[y].sum() <= hi)
# 2024: estrapolazione geometrica dichiarata (tasso 2022->2023), robustezza senza 2024 in analisi
pop[2024] = (pop[2023] * (pop[2023] / pop[2022]).clip(0.97, 1.03)).round()
pop_long = pop.stack().rename("popolazione").reset_index()
pop_long.columns = ["cod_prov", "anno", "popolazione"]
pop_long["pop_stimata"] = (pop_long["anno"] == 2024).astype(int)

panel = panel.merge(pop_long, on=["cod_prov", "anno"], how="left")

# ----------------------------------------------------------------------------
# 5. Covariate QDV (Il Sole 24 Ore, fonti originali ACI/ISTAT/Prometeia/Tagliacarne)
# ----------------------------------------------------------------------------
def qdv(fname, indicatore):
    d = pd.read_csv(os.path.join(RAW, fname))
    d.columns = [c.upper().strip() for c in d.columns]
    d = d[d["INDICATORE"].astype(str).str.strip().str.lower() == indicatore.lower()]
    d = d[["CODICE PROVINCIA ISTAT (STORICO)", "VALORE"]].dropna()
    d.columns = ["cod_prov", "val"]
    d["cod_prov"] = d["cod_prov"].astype(int)
    return d.set_index("cod_prov")["val"]

# tasso di motorizzazione (auto ogni 100 abitanti) - fonte Aci/Istat
mot23 = qdv("20251201_QDV2025_001.csv", "Tasso di motorizzazione")   # anno 2023
mot22 = qdv("20241216_QDV2024_001.csv", "Tasso di motorizzazione")   # anno 2022
tur23 = qdv("20241216_QDV2024_001.csv", "Presenze turistiche")       # 2023, per kmq
red23 = qdv("20251201_QDV2025_001.csv", "Reddito medio disponibile pro capite")
va23 = qdv("20251201_QDV2025_001.csv", "Valore aggiunto per abitante")
occ24 = qdv("20251201_QDV2025_001.csv", "Tasso di occupazione")
dip23 = qdv("20251201_QDV2025_001.csv", "Indice di dipendenza anziani")
qdv_inc_rate23 = qdv("20251201_QDV2025_001.csv", "Incidenti stradali")  # morti+feriti /1000 ab, cross-check
mort_extra = qdv("20251201_QDV2025_001.csv", "Mortalità stradale in ambito extraurbano")

for name, s in [("mot23", mot23), ("mot22", mot22), ("tur23", tur23), ("red23", red23),
                ("va23", va23), ("occ24", occ24), ("dip23", dip23),
                ("qdv_inc_rate23", qdv_inc_rate23), ("mort_extra", mort_extra)]:
    qa(f"QDV {name}: 107 province", len(s) == 107)

cs = prov.set_index("cod_prov").copy()
cs["superficie_kmq"] = area
cs["auto_per_100ab_2023"] = mot23
cs["auto_per_100ab_2022"] = mot22
cs["presenze_turistiche_per_kmq_2023"] = tur23
cs["reddito_disponibile_pc_2023"] = red23
cs["valore_aggiunto_pc_2023"] = va23
cs["tasso_occupazione_2024"] = occ24
cs["indice_dipendenza_anziani_2023"] = dip23
cs["qdv_morti_feriti_1000ab_2023"] = qdv_inc_rate23
cs["mortalita_stradale_extraurbana_idx"] = mort_extra
cs["quota_pop_18_34_2023"] = sh1834

# ----------------------------------------------------------------------------
# 6. Reddito IRPEF (MEF, anno d'imposta 2024): reddito complessivo pro contribuente
# ----------------------------------------------------------------------------
ir = pd.read_csv(os.path.join(RAW, "mef_irpef_comuni.csv"), sep=";", dtype=str)
ir["cod6"] = ir["Codice Istat Comune"].str.zfill(6)
ir["cod_prov"] = ir["cod6"].map(to_prov)
for c in ["Numero contribuenti", "Reddito complessivo - Ammontare in euro",
          "Reddito complessivo - Frequenza"]:
    ir[c] = pd.to_numeric(ir[c], errors="coerce")
irp = ir.groupby("cod_prov").agg(contrib=("Numero contribuenti", "sum"),
                                 redd=("Reddito complessivo - Ammontare in euro", "sum"))
cs["reddito_irpef_medio_2024"] = irp["redd"] / irp["contrib"]
qa("IRPEF: reddito medio calcolato per 107 province",
   cs["reddito_irpef_medio_2024"].notna().sum() == 107)

# ----------------------------------------------------------------------------
# 7. Merge finale, indicatori, salvataggio
# ----------------------------------------------------------------------------
panel = panel.merge(cs.reset_index(), on="cod_prov", how="left")
panel["densita_ab_kmq"] = panel["popolazione"] / panel["superficie_kmq"]

# autovetture (livelli) per 2022 e 2023 da tasso ACI x popolazione
panel["autovetture"] = np.nan
for y, m in [(2022, "auto_per_100ab_2022"), (2023, "auto_per_100ab_2023")]:
    mask = panel["anno"] == y
    panel.loc[mask, "autovetture"] = panel.loc[mask, m] * panel.loc[mask, "popolazione"] / 100

# indicatori
panel["incidents_pc"] = panel["incidenti"] / panel["popolazione"] * 1000
panel["deaths_pc"] = panel["morti"] / panel["popolazione"] * 100000
panel["injured_pc"] = panel["feriti"] / panel["popolazione"] * 100000
panel["incidents_per_car"] = panel["incidenti"] / panel["autovetture"] * 1000
panel["fatality_rate"] = np.where(panel["incidenti"] > 0,
                                  panel["morti"] / panel["incidenti"] * 1000, np.nan)
panel["severity_idx"] = np.where(panel["incidenti"] > 0,
                                 (panel["morti"] + panel["feriti"]) / panel["incidenti"], np.nan)
panel["presenze_turistiche_pc_2023"] = (panel["presenze_turistiche_per_kmq_2023"]
                                        * panel["superficie_kmq"] / panel["popolazione"])

# cross-check con QDV: (morti+feriti)/1000 ab 2023
chk = panel[panel["anno"] == 2023].copy()
chk["mycalc"] = (chk["morti"] + chk["feriti"]) / chk["popolazione"] * 1000
corr = chk[["mycalc", "qdv_morti_feriti_1000ab_2023"]].corr().iloc[0, 1]
mad = (chk["mycalc"] - chk["qdv_morti_feriti_1000ab_2023"]).abs().median()
qa(f"cross-check QDV/Istat morti+feriti per 1000 ab 2023: corr={corr:.4f}, median abs diff={mad:.3f}",
   corr > 0.98)

crosswalk = pd.DataFrame(
    [(k, v, "attivo") for k, v in cw_active.items()] +
    [(k, v, "cessato->catastale") for k, v in cw_hist.items()],
    columns=["cod_comune", "cod_prov_corrente", "metodo"])
crosswalk.to_csv(os.path.join(OUT, "crosswalk_comuni_province.csv"), index=False)

panel = panel.sort_values(["cod_prov", "anno"])
panel.to_csv(os.path.join(OUT, "provincial_road_safety_panel.csv"), index=False)
qa(f"salvato panel: {panel.shape[0]} righe x {panel.shape[1]} colonne")

with open(os.path.join(OUT, "qa_log.txt"), "w") as f:
    f.write("\n".join(qa_lines) + "\n")
print("\nBuild completato.")
