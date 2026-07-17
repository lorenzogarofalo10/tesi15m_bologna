"""
33_milano_stability.py
----------------------
Section-ID stability test for the Milan electoral series (1979-2024),
mirroring the check that exposed Bologna's 1996->99 renumbering.

For every election: section-level vote share of the main left-lineage list
(PCI -> PDS -> DS -> Ulivo -> PD), identified by name pattern with fallback
to the largest list. Then correlate the share across consecutive elections
on the section ID. High r (>.7) = same numbering; a collapse locates a
renumbering between the two dates. Each election is also correlated with
EU2024 directly (= usability with today's crosswalk).

Output: outputs_step8/step_MILANO_stability.csv
"""
import os
import re

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data_raw", "milano", "elezioni")
OUT = os.path.join(ROOT, "outputs_step8")

FILES = [  # (year, type, file)
    (1979.0, "pol", "milano_pol1979_camera.csv"),
    (1979.5, "eu", "milano_eu1979_liste.csv"),
    (1980.0, "reg", "milano_reg1980_liste.csv"),
    (1980.1, "com", "milano_com1980_liste.csv"),
    (1983.0, "pol", "milano_pol1983_camera.csv"),
    (1984.0, "eu", "milano_eu1984_liste.csv"),
    (1985.0, "reg", "milano_reg1985_liste.csv"),
    (1985.1, "com", "milano_com1985_liste.csv"),
    (1987.0, "pol", "milano_pol1987_camera.csv"),
    (1989.0, "eu", "milano_eu1989_liste.csv"),
    (1990.0, "reg", "milano_reg1990_liste.csv"),
    (1990.1, "com", "milano_com1990_liste.csv"),
    (1992.0, "pol", "milano_pol1992_camera.csv"),
    (1993.0, "com", "milano_com1993_liste.csv"),
    (1994.0, "pol", "milano_pol1994_camera_prop.csv"),
    (1994.5, "eu", "milano_eu1994_liste.csv"),
    (1995.0, "reg", "milano_reg1995_liste.csv"),
    (1996.0, "pol", "milano_pol1996_camera_prop.csv"),
    (1997.0, "com", "milano_com1997_liste.csv"),
    (1999.0, "eu", "milano_eu1999_liste.csv"),
    (2000.0, "reg", "milano_reg2000_liste.csv"),
    (2001.0, "pol", "milano_pol2001_camera_prop.csv"),
    (2001.1, "com", "milano_com2001_liste.csv"),
    (2004.0, "eu", "milano_eu2004_liste.csv"),
    (2005.0, "reg", "milano_reg2005_liste.csv"),
    (2006.0, "pol", "milano_pol2006_camera.csv"),
    (2006.5, "com", "milano_com2006_liste.csv"),
    (2008.0, "pol", "milano_pol2008_camera.csv"),
    (2009.0, "eu", "milano_eu2009_liste.csv"),
    (2010.0, "reg", "milano_reg2010_liste.csv"),
    (2011.0, "com", "milano_com2011_liste.csv"),
    (2013.0, "pol", "milano_pol2013_camera.csv"),
    (2013.1, "reg", "milano_reg2013_liste.csv"),
    (2014.0, "eu", "milano_eu2014_liste.csv"),
    (2016.0, "com", "milano_com2016_liste.csv"),
    (2018.0, "pol", "milano_pol2018_camera.csv"),
    (2018.1, "reg", "milano_reg2018_liste.csv"),
    (2019.0, "eu", "milano_eu2019_liste.csv"),
    (2021.0, "com", "milano_com2021_liste.csv"),
    (2022.0, "pol", "milano_pol2022_camera.csv"),
    (2023.0, "reg", "milano_reg2023_liste.csv"),
    (2024.0, "eu", "milano_eu2024_liste.csv"),
]

# tracer families: a single party's geography can genuinely shift between
# adjacent elections (e.g. PD 2013->2014, the Renzi surge, r=.14 while M5S
# r=.85 on the same pair), so ID stability = MAX correlation across families.
FAMILIES = {
    "left": [r"^PARTITO DEMOCRATICO DELLA SINISTRA", r"^PARTITO DEMOCRATICO",
             r"^PART\.? DEMOCRATICO", r"^PD\b",
             r"^DEMOCRATICI DI SINISTRA|^D\.?S\b", r"ULIVO",
             r"^CENTRO SINISTRA",
             r"^PARTITO COMUNISTA ITALIANO|^P\.?C\.?I\.?$", r"^P\.?D\.?S\.?$"],
    "lega": [r"^LEGA"],
    "m5s": [r"^MOVIMENTO 5|^M5S|^MOVIMENTO CINQUE"],
    "fi_pdl": [r"^FORZA ITALIA", r"^POPOLO LIBERT|^IL POPOLO DELLA LIBERT",
               r"^PDL\b"],
    "msi_an_fdi": [r"^FRATELLI D'ITALIA|^F\.?LLI D'ITALIA",
                   r"^ALLEANZA NAZIONALE|^AN\b",
                   r"^MOVIMENTO SOCIALE|^M\.?S\.?I"],
    "dc": [r"^DEMOCRAZIA CRISTIANA|^D\.?C\.?$"],
    "psi": [r"^PARTITO SOCIALISTA|^P\.?S\.?I\.?$"],
}
MIN_CITY_SHARE = 0.02      # tracer must be a real list, not noise


def load_shares(file):
    """dict family -> section share, for families present above threshold."""
    path = os.path.join(RAW, file)
    try:
        d = pd.read_csv(path, sep=";", encoding="utf-8")
    except UnicodeDecodeError:
        d = pd.read_csv(path, sep=";", encoding="latin-1")
    d["Lista"] = d["Lista"].astype(str).str.strip().str.upper()
    tot_by_list = d.groupby("Lista")["Voti"].sum()
    g = d.groupby("Sezione")["Voti"].sum()
    out = {}
    for fam, pats in FAMILIES.items():
        pick = None
        for pat in pats:
            hits = tot_by_list[tot_by_list.index.str.contains(pat, regex=True)]
            if len(hits):
                pick = hits.idxmax()
                break
        if pick is None or tot_by_list[pick] / tot_by_list.sum() < MIN_CITY_SHARE:
            continue
        v = d[d["Lista"] == pick].groupby("Sezione")["Voti"].sum()
        out[fam] = (v / g).fillna(0)
    return out, len(g)


def max_corr(da, db):
    """max share correlation across families present in both elections."""
    best, fam_best, n = float("nan"), "", 0
    for fam in set(da) & set(db):
        sa, sb = da[fam], db[fam]
        common = sa.index.intersection(sb.index)
        if len(common) < 30:
            continue
        r = sa[common].corr(sb[common])
        if not pd.notna(best) or r > best:
            best, fam_best, n = r, fam, len(common)
    return best, fam_best, n


shares = {}
for year, etype, f in FILES:
    sh, nsec = load_shares(f)
    shares[(year, etype, f)] = sh
    print(f"{year:7.1f} {etype:4s} {f:34s} n_sez={nsec:5d} "
          f"tracers={sorted(sh)}")

keys = sorted(shares)
ref = shares[keys[-1]]                       # EU2024
rows = []
for a, b in zip(keys, keys[1:]):
    r, fam, n = max_corr(shares[a], shares[b])
    r24, fam24, _ = max_corr(shares[a], ref)
    rows.append(dict(
        from_el=a[2].replace("milano_", "").replace(".csv", ""),
        to_el=b[2].replace("milano_", "").replace(".csv", ""),
        year_from=a[0], year_to=b[0], n_common=n,
        max_r=r, tracer=fam, max_r_eu2024=r24, tracer24=fam24))
res = pd.DataFrame(rows)
res.to_csv(os.path.join(OUT, "step_MILANO_stability.csv"), index=False)
print()
print(res.to_string(index=False, float_format=lambda x: f"{x:.3f}"))
