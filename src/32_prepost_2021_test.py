"""
32_prepost_2021_test.py
-----------------------
Formal test of whether the accessibility-vote gradient changed after
Bologna adopted the 15-minute-city agenda (2021).

Design (section-level panel, 1999-2024 elections only - stable section IDs):
  y_ie = a_e + b1*tmin_i + b2*(tmin_i x post_e) + X_i'g + (X_i x post_e)'d + u
with election fixed effects, all controls interacted with post (so b2 is not
picking up a change in the correlated controls), SEs clustered by SECTION
(repeated observations of the same place). post = elections from the 2021
comunali onwards (AMM2021, POL2022, EU2024, REG2024).

Also reports same-type pairwise contrasts (europee 2019 vs 2024, regionali
2020 vs 2024, amministrative 2016 vs 2021, politiche 2018 vs 2022) from a
seemingly-unrelated stacked regression, and the same test for turnout.

Output: outputs_step8/step_PREPOST2021_test.csv (long: one row per test)
"""
import os

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data_raw", "elezioni")
OUT = os.path.join(ROOT, "outputs_step8")

CTRL = ["reddito_k", "dist", "slope", "density_k", "share_65"]
NEEDED = ["tmin"] + CTRL + ["asc_mode"]


def pooled_test(df, y, sample_name):
    d = df.dropna(subset=[y] + NEEDED).copy()
    d["post"] = (d["year"] >= 2021).astype(int)
    if d["post"].nunique() < 2:
        return None
    rhs = "tmin*post + " + " + ".join(f"{c}*post" for c in CTRL)
    r = smf.ols(f"{y} ~ C(election) + {rhs}", data=d).fit(
        cov_type="cluster", cov_kwds={"groups": d["sezione"]})
    return dict(
        test=sample_name, outcome=y, N=int(r.nobs),
        n_elections=d["election"].nunique(),
        beta_pre_pp=100 * r.params["tmin"],
        se_pre_pp=100 * r.bse["tmin"],
        delta_post_pp=100 * r.params["tmin:post"],
        se_delta_pp=100 * r.bse["tmin:post"],
        p_delta=r.pvalues["tmin:post"])


rows = []

# ── vote shares ─────────────────────────────────────────────────────────────
panel = pd.read_csv(os.path.join(RAW, "sezioni_panel_historical.csv"))
panel = panel[panel["level"] == "sezione"].copy()
panel["sezione"] = panel["sezione"].astype(int)

PAIRS = [("europee", "EU2019", "EU2024"),
         ("regionali", "REG2020", "REG2024"),
         ("amministrative", "AMM2016", "AMM2021"),
         ("politiche", "POL2018", "POL2022")]

for y in ["share_right_radical", "share_right_broad", "share_left_pd"]:
    t = pooled_test(panel, y, "pooled 1999-2024")
    if t:
        rows.append(t)
    for etype, pre, post_tag in PAIRS:
        sub = panel[panel["election"].isin([pre, post_tag])]
        t = pooled_test(sub, y, f"{etype}: {pre} vs {post_tag}")
        if t:
            rows.append(t)

# ── turnout ─────────────────────────────────────────────────────────────────
turn = pd.read_csv(os.path.join(RAW, "sezioni_turnout_historical.csv"))
turn = turn[turn["turnout"] <= 1]
rows.append(pooled_test(turn, "turnout", "pooled 2008-2025"))
# REF2025 has no same-type pre counterpart; also report without it
rows.append(pooled_test(turn[turn["election"] != "REF2025"], "turnout",
                        "pooled 2008-2024"))
for etype, pre, post_tag in PAIRS:
    sub = turn[turn["election"].isin([pre, post_tag])]
    t = pooled_test(sub, "turnout", f"{etype}: {pre} vs {post_tag}")
    if t:
        rows.append(t)

res = pd.DataFrame([r for r in rows if r])
res.to_csv(os.path.join(OUT, "step_PREPOST2021_test.csv"), index=False)
print(res.to_string(index=False, float_format=lambda x: f"{x:.4f}"))
