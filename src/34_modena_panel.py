"""
34_modena_panel.py
------------------
Modena control-city panel: section-level vote shares and turnout,
2008-2024 (15 elections; the portal's "europee 2014" layer is a duplicate
of 2009 - verified identical totals - so EU2014 is unavailable).

Same lineage outcome definitions as Bologna (script 30):
  share_right_radical : Lega + FdI/MSI-lineage + minor extreme right.
                        2008-2013 AN is inside PdL (an_in_pdl=1).
  share_right_broad   : radical + FI/PdL lineage.
  share_left_pd       : Partito Democratico.
Denominator: total valid list votes (sum of party columns).

Also: section-ID stability check (multi-tracer max correlation between
consecutive elections, as in script 33) and extraction of the seggio POINT
geometry (EPSG:3003 -> WGS84) for the future accessibility merge.

Outputs:
  data_raw/emilia/modena/modena_panel.csv
  data_raw/emilia/modena/modena_sezioni_geo.csv
  outputs_step8/step_MODENA_stability.csv
"""
import os
import re

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data_raw", "emilia", "modena")
OUT = os.path.join(ROOT, "outputs_step8")

META_PAT = re.compile(
    r"^(FID|OBJECTID|SHAPE|SEZ$|SEZ_ELETT|SEZIONE$|CIRCOSCRIZIONE|TIPODATI"
    r"|TIPO_DATI|ELEZIONE|COD_|ISCRITTI|TOTALE|SCHEDA|SCHEDE|VOTI_|VOTANTI"
    r"|NOMEFILE|ID_|NOME_|GEOM)", re.I)

# tag, year, type, file, radical cols, fi/pdl cols, pd col, an_in_pdl
REGISTRY = [
    ("POL2008", 2008, "politiche", "modena_pol2008_camera.csv",
     ["LEGA_NORD", "LA_DESTRA___FIAMMA_TRICOLORE", "FORZA_NUOVA"],
     ["IL_POPOLO_DELLA_LIBERTA_"], "PARTITO_DEMOCRATICO", 1),
    ("COM2009", 2009, "amministrative", "modena_com2009_liste.csv",
     ["LEGA_NORD", "LA_DESTRA___MPA"],
     ["IL_POPOLO_DELLA_LIBERTA__"], "PARTITO_DEMOCRATICO", 1),
    ("EU2009", 2009.5, "europee", "modena_eu2009_liste.csv",
     ["LEGA_NORD", "FIAMMA_TRICOLORE", "FORZA_NUOVA"],
     ["IL_POPOLO_DELLA_LIBERTA_"], "PARTITO_DEMOCRATICO", 1),
    ("REG2010", 2010, "regionali", "modena_reg2010_liste.csv",
     ["LEGA_NORD"],
     ["IL_POPOLO_DELLA_LIBERTA_"], "PARTITO_DEMOCRATICO", 1),
    ("POL2013", 2013, "politiche", "modena_pol2013_camera.csv",
     ["LEGA_NORD", "FRATELLI_D_ITALIA", "MOVIMENTO_SOCIALE_FIAMMA_T_",
      "LA_DESTRA", "FORZA_NUOVA", "CASAPOUND_ITALIA"],
     ["IL_POPOLO_DELLA_LIBERTA_"], "PARTITO_DEMOCRATICO", 0),
    ("COM2014", 2014, "amministrative", "modena_com2014_liste.csv",
     ["PRIMA_I_MODENESI___LEGA_NORD", "FRATELLI_D_ITALIA___A_N_"],
     ["FORZA_ITALIA_BERLUSCONI_PER_MO"], "PARTITO_DEMOCRATICO", 0),
    ("REG2014", 2014.5, "regionali", "modena_reg2014_liste.csv",
     ["LEGA_NORD", "FRATELLI_D_ITALIA_ALLEANZA_N_"],
     ["FORZA_ITALIA"], "PARTITO_DEMOCRATICO", 0),
    ("POL2018", 2018, "politiche", "modena_pol2018_camera.csv",
     ["LEGA", "FRATELLI_D_ITALIA_G__MELONI", "ITALIA_AGLI_ITALIANI",
      "CASAPOUND_ITALIA"],
     ["FORZA_ITALIA"], "PARTITO_DEMOCRATICO", 0),
    ("COM2019", 2019, "amministrative", "modena_com2019_liste.csv",
     ["LEGA___SALVINI", "GIORGIA_MELONI__FDI"],
     ["FORZA_ITALIA__BER"], "PARTITO_DEMOCRATICO", 0),
    ("EU2019", 2019.5, "europee", "modena_eu2019_liste.csv",
     ["LEGA___SALVINI", "GIORGIA_MELONI__FRATELLI_D_IT_", "FORZA_NUOVA",
      "CASAPOUND___DESTRE_UNITE"],
     ["BERLUSCONI___FORZA_ITALIA"], "PARTITO_DEMOCRATICO", 0),
    ("REG2020", 2020, "regionali", "modena_reg2020_liste.csv",
     ["LEGA", "FRATELLI_D_ITALIA"],
     ["FORZA_ITALIA"], "PARTITO_DEMOCRATICO", 0),
    ("POL2022", 2022, "politiche", "modena_pol2022_camera.csv",
     ["LEGA_SALVINI_PREMIER", "FRATELLI_DITALIA_G_MELONI",
      "ITALIA_CON_PARAGONE_ITALEXIT"],
     ["FORZA_ITALIA_BERLUSCONI_PRES"], "P_DEM_ITALIA_DEM_E_PROGR", 0),
    ("COM2024", 2024, "amministrative", "modena_com2024_liste.csv",
     ["LEGA_MODENA", "FRATELLIIT____GIORGIA_MELONI"],
     ["FORZA_ITALIA_BERLUSCONI_P__P_"], "PARTITO_DEMOCRATICO", 0),
    ("EU2024", 2024.3, "europee", "modena_eu2024_liste.csv",
     ["FRATELLI_IT__GIORGIA_MELONI", "LEGA_SALVINI_PREMIER"],
     ["FORZA_ITALIA___NOI_MODERATI"], "PARTITO_DEMOCRATICO", 0),
    ("REG2024", 2024.6, "regionali", "modena_reg2024_liste.csv",
     ["FRATELLI_IT__GIORGIA_MELONI", "LEGA_SALVINI_EMILIA_ROMAGNA"],
     ["FORZA_ITALIA"], "PARTITO_DEMOCRATICO", 0),
]

AFFLUENZE = {  # tag -> file (same-election electors/voters by sex)
    t: f"modena_{t.lower()}_affluenza.csv" for t, *_ in
    [(r[0],) for r in REGISTRY] if t != "EU2024"}
AFFLUENZE["EU2024"] = "modena_eu2024_affluenze.csv"


def sez_col(d):
    for c in ("SEZ", "SEZIONE"):
        if c in d.columns:
            return c
    raise ValueError(f"no section column in {list(d.columns)[:6]}")


def party_cols(d):
    return [c for c in d.columns
            if not META_PAT.match(c) and d[c].dtype != object]


parts, shares_by_el = [], {}
for tag, year, etype, file, radical, fi, pd_col, an_flag in REGISTRY:
    d = pd.read_csv(os.path.join(RAW, file))
    sc = sez_col(d)
    cols = party_cols(d)
    missing = [c for c in radical + fi + [pd_col] if c not in cols]
    if missing:
        raise ValueError(f"{tag}: unmapped {missing}; have {cols}")
    d = d.groupby(sc)[cols].sum()
    tot = d[cols].sum(axis=1)
    out = pd.DataFrame({
        "sezione": d.index.astype(int), "election": tag, "year": year,
        "type": etype, "an_in_pdl": an_flag,
        "total_list_votes": tot.values,
        "share_right_radical": (d[radical].sum(axis=1) / tot).values,
        "share_right_broad": (d[radical + fi].sum(axis=1) / tot).values,
        "share_left_pd": (d[pd_col] / tot).values})
    # multi-tracer shares for the stability check
    shares_by_el[(year, tag)] = {
        "pd": d[pd_col] / tot,
        "lega": d[[c for c in radical if "LEGA" in c or "PRIMA_I" in c]]
                .sum(axis=1) / tot,
        "right_broad": d[radical + fi].sum(axis=1) / tot}
    # turnout from the matching affluenze layer
    aff = pd.read_csv(os.path.join(RAW, AFFLUENZE[tag]))
    asc = sez_col(aff)
    aff = aff.groupby(asc)[["ISCRITTI_MASCHI", "ISCRITTI_FEMMINE",
                            "VOTANTI_MASCHI", "VOTANTI_FEMMINE"]].sum()
    el = (aff["ISCRITTI_MASCHI"] + aff["ISCRITTI_FEMMINE"]).replace(0, np.nan)
    aff["turnout"] = (aff["VOTANTI_MASCHI"] + aff["VOTANTI_FEMMINE"]) / el
    out = out.merge(aff[["turnout"]], left_on="sezione", right_index=True,
                    how="left")
    parts.append(out)
    print(f"{tag:8s} sezioni={len(out):3d} voti={int(out.total_list_votes.sum()):6d} "
          f"turnout={out.turnout.mean():.3f}")

panel = pd.concat(parts, ignore_index=True)
panel.to_csv(os.path.join(RAW, "modena_panel.csv"), index=False)
print("saved modena_panel.csv", panel.shape)

# ── stability check (max r across tracers, consecutive elections) ──────────
keys = sorted(shares_by_el)
rows = []
for a, b in zip(keys, keys[1:]):
    best, fam_best, n = np.nan, "", 0
    for fam in shares_by_el[a]:
        sa, sb = shares_by_el[a][fam], shares_by_el[b][fam]
        common = sa.index.intersection(sb.index)
        r = sa[common].corr(sb[common])
        if not pd.notna(best) or r > best:
            best, fam_best, n = r, fam, len(common)
    rows.append(dict(from_el=a[1], to_el=b[1], n_common=n,
                     max_r=best, tracer=fam_best))
stab = pd.DataFrame(rows)
stab.to_csv(os.path.join(OUT, "step_MODENA_stability.csv"), index=False)
print(stab.to_string(index=False, float_format=lambda x: f"{x:.3f}"))

# ── seggio geometry (EPSG:3003 Gauss-Boaga Ovest -> WGS84) ──────────────────
geo = pd.read_csv(os.path.join(RAW, "modena_eu2024_affluenze.csv"))
pts = geo["SHAPE"].str.extract(r"POINT \(([\d.]+) ([\d.]+)\)").astype(float)
geo_df = pd.DataFrame({"sezione": geo[sez_col(geo)].astype(int),
                       "x_3003": pts[0], "y_3003": pts[1]}).dropna()
try:
    from pyproj import Transformer
    tr = Transformer.from_crs(3003, 4326, always_xy=True)
    lon, lat = tr.transform(geo_df["x_3003"].values, geo_df["y_3003"].values)
    geo_df["lon"], geo_df["lat"] = lon, lat
except ImportError:
    print("pyproj missing - saved raw EPSG:3003 coordinates only")
geo_df = geo_df.drop_duplicates("sezione")
geo_df.to_csv(os.path.join(RAW, "modena_sezioni_geo.csv"), index=False)
print("saved modena_sezioni_geo.csv", geo_df.shape,
      geo_df[["lat", "lon"]].mean().round(4).to_dict()
      if "lat" in geo_df else "")
