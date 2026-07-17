"""
31_turnout_historical.py
------------------------
Section-level turnout panel, Bologna 2008-2025 (12 elections), merged with
today's accessibility map. Earlier elections (1999-2006) publish votes cast
but NOT registered electors by section, so turnout cannot be computed there.

For regionali 2020/2024 the affluenza dataset is not by section; votanti is
approximated as valid list votes + blank + null + contested ballots
(president-only ballots missing -> slight undercount, flagged approx=1).

Outputs:
  data_raw/elezioni/sezioni_turnout_historical.csv
  outputs_step8/step_TURNOUT_gradient.csv
  figures/fig_turnout_gradient_2008_2025.png / .pdf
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


def rd(name):
    return pd.read_csv(os.path.join(RAW, name), sep=";")


def sums(d, cols):
    return d[cols].sum(axis=1)


# tag, year, type, approx, loader -> DataFrame(sezione, elettori, votanti)
REGISTRY = [
    # NB: in the 2008 file the "votanti" column is the turnout PERCENTAGE
    ("POL2008", 2008, "politiche", 0, lambda: rd(
        "politiche2008_affluenza.csv")
        .assign(el=lambda d: d["elettori"],
                vo=lambda d: sums(d, ["votanti_maschi", "votanti_femmine"]))),
    ("AMM2011", 2011, "amministrative", 0, lambda: rd(
        "amministrative2011_affluenza.csv")
        .assign(el=lambda d: d["elettori"],
                vo=lambda d: sums(d, ["voti_validi", "voti_contestati",
                                      "schede_bianche", "schede_nulle"]))),
    ("POL2013", 2013, "politiche", 0, lambda: rd(
        "politiche2013_affluenza.csv")
        .assign(el=lambda d: sums(d, ["elettori_maschi_25",
                                      "elettori_femmine_25"]),
                vo=lambda d: sums(d, ["votanti_maschi", "votanti_femmine"]))),
    ("EU2014", 2014, "europee", 0, lambda: rd("europee2014_affluenza.csv")
        .rename(columns={"nr_sez": "sezione"})
        .assign(el=lambda d: d["iscr_tot"], vo=lambda d: d["vot_tot"])),
    ("AMM2016", 2016, "amministrative", 0, lambda: rd(
        "amministrative2016_liste.csv")
        .assign(el=lambda d: d["iscritti"],
                vo=lambda d: d["totale_votanti"])),
    ("POL2018", 2018, "politiche", 0, lambda: pd.concat(
        [rd("politiche2018_c6.csv"), rd("politiche2018_c7.csv")],
        ignore_index=True)
        .rename(columns={"sezione_elettorale": "sezione"})
        .assign(el=lambda d: d["iscritti"],
                vo=lambda d: d["totale_votanti"])),
    ("EU2019", 2019, "europee", 0, lambda: rd("europee2019_affluenza.csv")
        .rename(columns={"ni_sez": "sezione"})
        .assign(el=lambda d: d["totale_iscr"],
                vo=lambda d: d["totale_votan"])),
    ("REG2020", 2020, "regionali", 1, lambda: rd("regionali2020_liste.csv")
        .rename(columns={"ni_sez": "sezione"})
        .assign(el=lambda d: d["totale_iscritti"],
                vo=lambda d: sums(d, ["totale_voti_validi_liste",
                                      "schede_bianche", "schede_nulle",
                                      "schede_contestate_e_non_attribuite"]))),
    ("AMM2021", 2021, "amministrative", 0, lambda: rd(
        "amministrative2021_affluenza.csv")
        .assign(el=lambda d: d["elettori"], vo=lambda d: d["votanti"])),
    ("POL2022", 2022, "politiche", 0, lambda: rd(
        "politiche2022_affluenza.csv")
        .assign(el=lambda d: d["elettori"], vo=lambda d: d["votanti"])),
    ("EU2024", 2024, "europee", 0, lambda: rd("europee2024_affluenza.csv")
        .assign(el=lambda d: d["elettori"], vo=lambda d: d["votanti"])),
    ("REG2024", 2024.5, "regionali", 1, lambda: rd("regionali2024_liste.csv")
        .assign(el=lambda d: d["totale_iscritti"],
                vo=lambda d: sums(d, ["totale_voti_validi_liste",
                                      "schede_bianche", "schede_nulle",
                                      "schede_contestate_e_non_attribuite"]))),
    ("REF2025", 2025, "referendum", 0, lambda: rd(
        "referendum2025_affluenza.csv")
        .assign(el=lambda d: d["elettori"], vo=lambda d: d["votanti"])),
]

parts = []
for tag, year, etype, approx, load in REGISTRY:
    d = load()
    g = (d.groupby("sezione")[["el", "vo"]].sum().reset_index())
    g = g[g["el"] > 0]
    parts.append(pd.DataFrame({
        "sezione": g["sezione"].astype(int), "election": tag, "year": year,
        "type": etype, "approx": approx, "elettori": g["el"],
        "votanti": g["vo"], "turnout": g["vo"] / g["el"]}))
panel = pd.concat(parts, ignore_index=True)

base = pd.read_csv(os.path.join(RAW, "sezioni_panel.csv"))
acc = base[base["election"] == "EU2024"][
    ["sezione", "tmin", "tail15", "reddito_k", "dist", "slope", "density_k",
     "share_65", "asc_mode"]].drop_duplicates("sezione")
panel = panel.merge(acc, on="sezione", how="left")
panel.to_csv(os.path.join(RAW, "sezioni_turnout_historical.csv"), index=False)

print("=== merge diagnostics ===")
print(panel.groupby("election").agg(
    n=("sezione", "size"), matched=("tmin", lambda s: s.notna().sum()),
    mean_turnout=("turnout", "mean")).to_string(
        float_format=lambda x: f"{x:.3f}"))

CONTROLS = "reddito_k + dist + slope + density_k + share_65"
rows = []
for tag, sub in panel.groupby("election"):
    d = sub.dropna(subset=["turnout", "tmin", "reddito_k", "dist", "slope",
                           "density_k", "share_65", "asc_mode"])
    d = d[d["turnout"] <= 1]
    r = smf.ols(f"turnout ~ tmin + {CONTROLS}", data=d).fit(
        cov_type="cluster", cov_kwds={"groups": d["asc_mode"]})
    m = d["turnout"].mean()
    rows.append(dict(election=tag, year=d["year"].iloc[0],
                     type=d["type"].iloc[0], approx=int(d["approx"].iloc[0]),
                     N=int(r.nobs), beta_pp=100 * r.params["tmin"],
                     se_pp=100 * r.bse["tmin"], p=r.pvalues["tmin"],
                     mean_turnout=100 * m,
                     rel_pct=100 * r.params["tmin"] / m,
                     rel_se=100 * r.bse["tmin"] / m))
res = pd.DataFrame(rows).sort_values("year")
res.to_csv(os.path.join(OUT, "step_TURNOUT_gradient.csv"), index=False)
print(res.to_string(index=False, float_format=lambda x: f"{x:.3f}"))

MARK = {"europee": "o", "politiche": "s", "amministrative": "^",
        "regionali": "D", "referendum": "v"}
fig, ax = plt.subplots(figsize=(7.5, 4.6))
ax.axhline(0, color="0.4", lw=0.8)
ax.axvline(2020.5, color="0.6", lw=0.9, ls="--")
for etype, m in MARK.items():
    ss = res[res["type"] == etype]
    if ss.empty:
        continue
    ax.errorbar(ss["year"], ss["beta_pp"], yerr=1.96 * ss["se_pp"], fmt=m,
                color="#2e6e4e", capsize=2.5, ms=5, lw=1, label=etype)
st = res.sort_values("year")
ax.plot(st["year"], st["beta_pp"], color="#2e6e4e", lw=0.8, alpha=0.5)
ax.annotate("15MC adopted\n(2021)", xy=(2020.7, ax.get_ylim()[1] * 0.85),
            fontsize=8, color="0.35")
ax.set_ylabel("β(tmin) on turnout (p.p. per minute)", fontsize=9)
ax.set_title("Accessibility-turnout gradient, Bologna 2008-2025\n"
             "(extended controls, SEs clustered by statistical area; "
             "regionali turnout approximated)", fontsize=9.5)
ax.spines[["top", "right"]].set_visible(False)
ax.legend(fontsize=8, frameon=False)
fig.tight_layout()
for ext in ("png", "pdf"):
    fig.savefig(os.path.join(ROOT, "figures",
                             f"fig_turnout_gradient_2008_2025.{ext}"), dpi=200)
print("saved figures/fig_turnout_gradient_2008_2025.png/.pdf")
