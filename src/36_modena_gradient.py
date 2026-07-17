"""
36_modena_gradient.py
---------------------
Accessibility-vote gradient for the control city Modena, 2008-2024,
mirroring the Bologna specification as closely as the data allow.

Spec: controls are distance from Piazza Grande, log electorate size and
CAP-level IRPEF income (script 37; no slope/density yet); per-election SEs
are HC1, pooled SEs clustered by section. Outcomes and lineage definitions
identical to Bologna (script 30/34).

If Bologna's post-2021 radical-right jump is 15MC-salience-driven, Modena
(no 15MC agenda) should show a flat gradient path around 2021.

Outputs:
  outputs_step8/step_MODENA_gradient.csv
  outputs_step8/step_MODENA_prepost.csv
  figures/fig_modena_gradient.png / .pdf
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data_raw", "emilia", "modena")
OUT = os.path.join(ROOT, "outputs_step8")

PIAZZA_GRANDE = (44.6447, 10.9254)

panel = pd.read_csv(os.path.join(RAW, "modena_panel.csv"))
tmin = pd.read_csv(os.path.join(RAW, "modena_sezioni_tmin.csv"))
geo = pd.read_csv(os.path.join(RAW, "modena_sezioni_reddito.csv"))

lat0, lon0 = np.radians(PIAZZA_GRANDE[0]), np.radians(PIAZZA_GRANDE[1])
la, lo = np.radians(geo["lat"]), np.radians(geo["lon"])
geo["dist"] = 6371 * 2 * np.arcsin(np.sqrt(
    np.sin((la - lat0) / 2) ** 2
    + np.cos(la) * np.cos(lat0) * np.sin((lo - lon0) / 2) ** 2))

tmin_h3 = pd.read_csv(os.path.join(RAW, "modena_sezioni_tmin_h3.csv"))
d = (panel.merge(tmin[["sezione", "tmin_walk", "score15"]], on="sezione")
     .merge(tmin_h3[["sezione", "tmin_walk_h3"]], on="sezione", how="left")
     .merge(geo[["sezione", "dist", "reddito_k", "cap"]], on="sezione"))
d["log_votes"] = np.log(d["total_list_votes"])
d.to_csv(os.path.join(RAW, "modena_panel_tmin.csv"), index=False)
print(f"panel with tmin: {d.shape}, "
      f"{d['sezione'].nunique()} sezioni x {d['election'].nunique()} elezioni")

OUTCOMES = ["share_right_radical", "share_right_broad", "share_left_pd",
            "turnout"]
SPEC = "tmin_walk + reddito_k + dist + log_votes"

rows = []
for tag, sub in d.groupby("election"):
    for tv, meas in [("tmin_walk", "seggio"), ("tmin_walk_h3", "h3")]:
        for y in OUTCOMES:
            s = sub.dropna(subset=[y, tv, "dist"])
            r = smf.ols(f"{y} ~ {tv} + reddito_k + dist + log_votes",
                        data=s).fit(cov_type="HC1")
            m = s[y].mean()
            rows.append(dict(
                election=tag, year=s["year"].iloc[0], type=s["type"].iloc[0],
                measure=meas, outcome=y, N=int(r.nobs),
                beta_pp=100 * r.params[tv],
                se_pp=100 * r.bse[tv], p=r.pvalues[tv],
                mean_y=100 * m, rel_pct=100 * r.params[tv] / m,
                rel_se=100 * r.bse[tv] / m))
res = pd.DataFrame(rows).sort_values(["measure", "outcome", "year"])
res.to_csv(os.path.join(OUT, "step_MODENA_gradient.csv"), index=False)
print(res.to_string(index=False, float_format=lambda x: f"{x:.3f}"))

# ── pooled pre/post 2021 (same logic as script 32) ──────────────────────────
pp = []
d["post"] = (d["year"] >= 2021).astype(int)
for y in OUTCOMES:
    s = d.dropna(subset=[y, "tmin_walk", "dist"])
    r = smf.ols(f"{y} ~ C(election) + tmin_walk*post + reddito_k*post "
                f"+ dist*post + log_votes*post", data=s).fit(
        cov_type="cluster", cov_kwds={"groups": s["sezione"]})
    pp.append(dict(outcome=y, N=int(r.nobs),
                   beta_pre_pp=100 * r.params["tmin_walk"],
                   se_pre_pp=100 * r.bse["tmin_walk"],
                   delta_post_pp=100 * r.params["tmin_walk:post"],
                   se_delta_pp=100 * r.bse["tmin_walk:post"],
                   p_delta=r.pvalues["tmin_walk:post"]))
ppd = pd.DataFrame(pp)
ppd.to_csv(os.path.join(OUT, "step_MODENA_prepost.csv"), index=False)
print()
print(ppd.to_string(index=False, float_format=lambda x: f"{x:.4f}"))

# ── figure ──────────────────────────────────────────────────────────────────
MARK = {"europee": "o", "politiche": "s", "amministrative": "^",
        "regionali": "D"}
fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), sharex=True)
for ax, (yv, col, ttl) in zip(axes, [
        ("share_right_radical", "#b03a2e", "(a) Radical right (Lega+FdI+)"),
        ("share_left_pd", "#1f4e79", "(b) PD")]):
    ax.axhline(0, color="0.4", lw=0.8)
    ax.axvline(2020.5, color="0.6", lw=0.9, ls="--")
    s = res[(res.outcome == yv) & (res.measure == "h3")]
    for etype, m in MARK.items():
        ss = s[s["type"] == etype]
        ax.errorbar(ss["year"], ss["rel_pct"], yerr=1.96 * ss["rel_se"],
                    fmt=m, color=col, capsize=2.5, ms=5, lw=1, label=etype)
    st = s.sort_values("year")
    ax.plot(st["year"], st["rel_pct"], color=col, lw=0.8, alpha=0.5)
    ax.set_ylabel("β(tmin)/mean share (% per minute)", fontsize=8.5)
    ax.set_title(ttl, fontsize=10)
    ax.spines[["top", "right"]].set_visible(False)
axes[0].legend(fontsize=8, frameon=False)
fig.suptitle("Accessibility-vote gradient, MODENA 2008-2024 (control city; "
             "controls: IRPEF income (CAP), distance from centre, log electorate)",
             fontsize=10)
fig.tight_layout()
for ext in ("png", "pdf"):
    fig.savefig(os.path.join(ROOT, "figures", f"fig_modena_gradient.{ext}"),
                dpi=200)
print("saved figures/fig_modena_gradient.png/.pdf")
