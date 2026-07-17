"""
42_milano_panel.py
------------------
Milan (second treated city) section-level vote-share panel, 1999-2024 —
the era with stable section IDs (script 33: renumbering 1997->99).

Same lineage outcomes as Bologna/Modena (scripts 30/34), built from the
uniform long-format files (Sezione;Lista;Voti). Milan's list names are
abbreviated and change spelling across elections, so parties are matched
by family regex; every matched label is PRINTED per election for audit,
with explicit exclusions for known traps (NUOVO CENTRO DESTRA is not
"destra radicale", CENTRO SINISTRA is not PD-only, etc.).

Output: data_raw/milano/elezioni/milano_panel.csv
"""
import os
import re

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data_raw", "milano", "elezioni")

FILES = [  # tag, year, type, file
    ("EU1999", 1999, "europee", "milano_eu1999_liste.csv"),
    ("REG2000", 2000, "regionali", "milano_reg2000_liste.csv"),
    ("POL2001", 2001, "politiche", "milano_pol2001_camera_prop.csv"),
    ("COM2001", 2001.1, "amministrative", "milano_com2001_liste.csv"),
    ("EU2004", 2004, "europee", "milano_eu2004_liste.csv"),
    ("REG2005", 2005, "regionali", "milano_reg2005_liste.csv"),
    ("POL2006", 2006, "politiche", "milano_pol2006_camera.csv"),
    ("COM2006", 2006.5, "amministrative", "milano_com2006_liste.csv"),
    ("POL2008", 2008, "politiche", "milano_pol2008_camera.csv"),
    ("EU2009", 2009, "europee", "milano_eu2009_liste.csv"),
    ("REG2010", 2010, "regionali", "milano_reg2010_liste.csv"),
    ("COM2011", 2011, "amministrative", "milano_com2011_liste.csv"),
    ("POL2013", 2013, "politiche", "milano_pol2013_camera.csv"),
    ("REG2013", 2013.1, "regionali", "milano_reg2013_liste.csv"),
    ("EU2014", 2014, "europee", "milano_eu2014_liste.csv"),
    ("COM2016", 2016, "amministrative", "milano_com2016_liste.csv"),
    ("POL2018", 2018, "politiche", "milano_pol2018_camera.csv"),
    ("REG2018", 2018.1, "regionali", "milano_reg2018_liste.csv"),
    ("EU2019", 2019, "europee", "milano_eu2019_liste.csv"),
    ("COM2021", 2021, "amministrative", "milano_com2021_liste.csv"),
    ("POL2022", 2022, "politiche", "milano_pol2022_camera.csv"),
    ("REG2023", 2023, "regionali", "milano_reg2023_liste.csv"),
    ("EU2024", 2024, "europee", "milano_eu2024_liste.csv"),
]

LEGA = r"^LEGA"
MSI_AN_FDI = (r"FRATELLI D.?ITALIA|F\.?LLI D.?ITALIA|^ALLEANZA NAZIONALE"
              r"|^AN\b|^A\.?N\.?$|MOVIMENTO SOCIALE|^M\.?S\.?I|FIAMMA"
              r"|^LA DESTRA|^DESTRA\b|CASAPOUND|FORZA NUOVA"
              r"|ITALIA AGLI ITALIANI|ALTERNATIVA SOCIALE|MUSSOLINI"
              r"|ITALEXIT|ITALIA SOVRANA")
FI_PDL = (r"^FORZA ITALIA|POPOLO LIBERT|POPOLO DELLA LIBERT|^PDL\b"
          r"|^BERLUSCONI")
PD = (r"^PARTITO DEMOCRATICO|^PART\.? DEMOCRATICO|^PD\b"
      r"|^DEMOCRATICI DI SINISTRA|^D\.?S\b|ULIVO")
EXCLUDE = r"NUOVO CENTRO DESTRA|CENTRO SINISTRA|^PDS MILANO\b$"


def fam(name):
    if re.search(EXCLUDE, name):
        return None
    if re.search(LEGA, name):
        return "lega"
    if re.search(MSI_AN_FDI, name):
        return "msi_an_fdi"
    if re.search(FI_PDL, name):
        return "fi_pdl"
    if re.search(PD, name):
        return "pd"
    return None


parts = []
for tag, year, etype, f in FILES:
    try:
        d = pd.read_csv(os.path.join(RAW, f), sep=";", encoding="utf-8")
    except UnicodeDecodeError:
        d = pd.read_csv(os.path.join(RAW, f), sep=";", encoding="latin-1")
    d["Lista"] = d["Lista"].astype(str).str.strip().str.upper()
    d["fam"] = d["Lista"].map(fam)
    labels = (d[d["fam"].notna()].groupby("fam")["Lista"]
              .unique().to_dict())
    print(f"== {tag}")
    for k, v in sorted(labels.items()):
        print(f"   {k:10s} {list(v)}")
    tot = d.groupby("Sezione")["Voti"].sum()
    out = pd.DataFrame({"sezione": tot.index.astype(int),
                        "total_list_votes": tot.values})
    for name, fams in [("share_right_radical", ["lega", "msi_an_fdi"]),
                       ("share_right_broad", ["lega", "msi_an_fdi",
                                              "fi_pdl"]),
                       ("share_left_pd", ["pd"])]:
        v = (d[d["fam"].isin(fams)].groupby("Sezione")["Voti"].sum()
             .reindex(tot.index, fill_value=0))
        out[name] = (v / tot).values
    out["election"], out["year"], out["type"] = tag, year, etype
    out["an_in_pdl"] = int(2008 <= year < 2013)
    parts.append(out)

panel = pd.concat(parts, ignore_index=True)
panel = panel[panel["total_list_votes"] > 0]
# REG2000: DS ran inside the joint "CENTRO SINISTRA" list -> PD-lineage
# share is not identified (would be a spurious 0)
panel.loc[panel["election"] == "REG2000", "share_left_pd"] = np.nan
# NB: in 2004-2006 the PD lineage is the joint Ulivo list (as in script 33);
# slightly broader than Bologna's DS-only definition for those years.
panel.to_csv(os.path.join(RAW, "milano_panel.csv"), index=False)
print(panel.groupby("election").agg(
    n=("sezione", "size"), votes=("total_list_votes", "sum"),
    radical=("share_right_radical", "mean"),
    pd_=("share_left_pd", "mean")).round(3).to_string())
print("saved milano_panel.csv", panel.shape)
