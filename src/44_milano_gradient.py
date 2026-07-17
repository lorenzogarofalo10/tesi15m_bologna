"""
44_milano_gradient.py
---------------------
Accessibility-vote gradient for Milan (second treated city: Sala's
"citta a 15 minuti", 2020-21), 1999-2024, H3 address-weighted tmin.

Spec mirrors Modena's (36): controls = IRPEF income (CAP), distance from
the Duomo, log list votes; per-election HC1, pooled clustered by section.

Outputs: outputs_step8/step_MILANO_gradient.csv
         outputs_step8/step_MILANO_prepost.csv
         figures/fig_milano_gradient.png / .pdf
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data_raw", "milano")
OUT = os.path.join(ROOT, "outputs_step8")

panel = pd.read_csv(os.path.join(RAW, "elezioni", "milano_panel.csv"))
acc = pd.read_csv(os.path.join(RAW, "milano_sezioni_access.csv"))

d = panel.merge(acc[["sezione", "tmin_walk_h3", "dist", "reddito_k"]],
                on="sezione")
d["log_votes"] = np.log(d["total_list_votes"])
d.to_csv(os.path.join(RAW, "milano_panel_tmin.csv"), index=False)
print(f"panel with tmin: {d.shape}, {d['sezione'].nunique()} sezioni")

OUTCOMES = ["share_right_radical", "share_right_broad", "share_left_pd"]
SPEC = "tmin_walk_h3 + reddito_k + dist + log_votes"

rows = []
for tag, sub in d.groupby("election"):
    for y in OUTCOMES:
        s = sub.dropna(subset=[y, "tmin_walk_h3", "reddito_k"])
        if len(s) < 100:
            continue
        r = smf.ols(f"{y} ~ {SPEC}", data=s).fit(cov_type="HC1")
        m = s[y].mean()
        rows.append(dict(
            election=tag, year=s["year"].iloc[0], type=s["type"].iloc[0],
            outcome=y, N=int(r.nobs),
            beta_pp=100 * r.params["tmin_walk_h3"],
            se_pp=100 * r.bse["tmin_walk_h3"],
            p=r.pvalues["tmin_walk_h3"], mean_y=100 * m,
            rel_pct=100 * r.params["tmin_walk_h3"] / m,
            rel_se=100 * r.bse["tmin_walk_h3"] / m))
res = pd.DataFrame(rows).sort_values(["outcome", "year"])
res.to_csv(os.path.join(OUT, "step_MILANO_gradient.csv"), index=False)
print(res.to_string(index=False, float_format=lambda x: f"{x:.3f}"))

pp = []
d["post"] = (d["year"] >= 2021).astype(int)
for y in OUTCOMES:
    s = d.dropna(subset=[y, "tmin_walk_h3", "reddito_k"])
    r = smf.ols(f"{y} ~ C(election) + tmin_walk_h3*post + reddito_k*post "
                f"+ dist*post + log_votes*post", data=s).fit(
        cov_type="cluster", cov_kwds={"groups": s["sezione"]})
    pp.append(dict(outcome=y, N=int(r.nobs),
                   beta_pre_pp=100 * r.params["tmin_walk_h3"],
                   se_pre_pp=100 * r.bse["tmin_walk_h3"],
                   delta_post_pp=100 * r.params["tmin_walk_h3:post"],
                   se_delta_pp=100 * r.bse["tmin_walk_h3:post"],
                   p_delta=r.pvalues["tmin_walk_h3:post"]))
ppd = pd.DataFrame(pp)
ppd.to_csv(os.path.join(OUT, "step_MILANO_prepost.csv"), index=False)
print()
print(ppd.to_string(index=False, float_format=lambda x: f"{x:.4f}"))

MARK = {"europee": "o", "politiche": "s", "amministrative": "^",
        "regionali": "D"}
fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), sharex=True)
for ax, (yv, col, ttl) in zip(axes, [
        ("share_right_radical", "#b03a2e", "(a) Radical right"),
        ("share_left_pd", "#1f4e79", "(b) PD lineage")]):
    ax.axhline(0, color="0.4", lw=0.8)
    ax.axvline(2020.5, color="0.6", lw=0.9, ls="--")
    s = res[res.outcome == yv]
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
fig.suptitle("Accessibility-vote gradient, MILANO 1999-2024 (second treated "
             "city; H3 civic-weighted tmin; controls: IRPEF income, distance "
             "from Duomo, log votes)", fontsize=10)
fig.tight_layout()
for ext in ("png", "pdf"):
    fig.savefig(os.path.join(ROOT, "figures", f"fig_milano_gradient.{ext}"),
                dpi=200)
print("saved figures/fig_milano_gradient.png/.pdf")
