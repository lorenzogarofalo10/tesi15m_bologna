import os
import numpy as np
import pandas as pd
import geopandas as gpd

RUN_TAG = os.environ.get("RUN_TAG", "bologna_res9_v1_home_incl")
DATA_DIR = "data_processed"
OUT_DIR = "outputs_step6"
os.makedirs(OUT_DIR, exist_ok=True)

RES_GPKG = os.path.join(DATA_DIR, f"{RUN_TAG}_results_h3_clean.gpkg")
if not os.path.exists(RES_GPKG):
    raise FileNotFoundError(RES_GPKG)

gdf = gpd.read_file(RES_GPKG, layer="results")

cols = ["h3", "kdist_cells", "kdist_maxdist_km", "kdist_bottleneck_cat",
        "qk_r1km", "qk_r3km", "qk_r5km"]
for c in cols:
    if c not in gdf.columns:
        gdf[c] = np.nan

df = gdf[cols].copy()
home = df[df["kdist_maxdist_km"].notna()].copy()

print("RUN_TAG:", RUN_TAG)
print("Home rows:", len(home), "| Bottleneck non-null:", home["kdist_bottleneck_cat"].notna().sum())

# group summary
grp = home.groupby("kdist_bottleneck_cat", dropna=False).agg(
    n_home=("h3", "size"),
    kdist_km_mean=("kdist_maxdist_km", "mean"),
    kdist_km_median=("kdist_maxdist_km", "median"),
    kdist_km_p75=("kdist_maxdist_km", lambda s: s.quantile(0.75)),
    share_qk1_defined=("qk_r1km", lambda s: s.notna().mean()),
    qk1_mean=("qk_r1km", "mean"),
).reset_index()

grp["share_home_pct"] = grp["n_home"] / len(home) * 100
grp["share_qk1_defined"] = grp["share_qk1_defined"] * 100

# tidy
for c in ["kdist_km_mean","kdist_km_median","kdist_km_p75","qk1_mean","share_home_pct","share_qk1_defined"]:
    grp[c] = grp[c].astype(float).round(3)

grp = grp.sort_values(["n_home"], ascending=False)

out_csv = os.path.join(OUT_DIR, f"{RUN_TAG}__bottleneck_summary.csv")
grp.to_csv(out_csv, index=False)

print("\nTop bottlenecks:")
print(grp.head(12).to_string(index=False))
print("\nSaved:", out_csv)