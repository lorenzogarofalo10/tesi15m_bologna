import os
import ast
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib.pyplot as plt

# -----------------------
# ENV / config
# -----------------------
RUN_TAG = os.environ.get("RUN_TAG", "bologna_res9_v1_home_incl")
OUT_DIR = os.environ.get("OUT_DIR", "figures")
STEP6_DIR = os.environ.get("STEP6_DIR", "outputs_step6")
DATA_DIR = os.environ.get("DATA_DIR", "data_processed")

RADII = [1, 3, 5]

RES_GPKG = os.path.join(DATA_DIR, f"{RUN_TAG}_results_h3_clean.gpkg")
LAYER = "results"

os.makedirs(OUT_DIR, exist_ok=True)

def require(path: str, what: str = ""):
    if not os.path.exists(path):
        raise FileNotFoundError(f"Missing {what or 'file'}: {path}")

def parse_missing_list(val):
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return []
    if isinstance(val, list):
        return [str(x).strip() for x in val if str(x).strip()]
    s = str(val).strip()
    if s == "" or s.lower() in {"nan", "none"}:
        return []
    if (s.startswith("[") and s.endswith("]")) or (s.startswith("(") and s.endswith(")")):
        try:
            out = ast.literal_eval(s)
            if isinstance(out, (list, tuple, set)):
                return [str(x).strip() for x in out if str(x).strip()]
        except Exception:
            pass
    for sep in ["|", ";", "/", ","]:
        if sep in s:
            parts = [p.strip() for p in s.split(sep)]
            return [p for p in parts if p]
    return [s]

def safe_read_csv(path: str) -> pd.DataFrame | None:
    if not os.path.exists(path):
        return None
    try:
        return pd.read_csv(path)
    except Exception as e:
        print(f"[WARN] failed reading {path}: {e}")
        return None

def fig_path(name: str) -> str:
    return os.path.join(OUT_DIR, f"{RUN_TAG}__{name}")

def plot_bool_map(city_gdf, grid_gdf, col, title, out_png):
    fig, ax = plt.subplots(figsize=(8, 8))
    city_gdf.plot(ax=ax, color="#f2f2f2", edgecolor="black", linewidth=1.0, zorder=1)

    data = grid_gdf.copy()
    v = data[col].fillna(False)
    false_gdf = data[~v].copy()
    true_gdf  = data[v].copy()

    if len(false_gdf):
        false_gdf.plot(ax=ax, color="#f2f2f2", edgecolor="none", zorder=2)
    if len(true_gdf):
        true_gdf.plot(ax=ax, color="black", edgecolor="none", zorder=3, alpha=0.35)

    ax.set_title(title)
    ax.set_axis_off()
    plt.tight_layout()
    plt.savefig(out_png, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print("Saved ->", out_png)

def plot_categorical_map(city_gdf, grid_gdf, col, title, out_png):
    fig, ax = plt.subplots(figsize=(8, 8))
    city_gdf.plot(ax=ax, color="#f2f2f2", edgecolor="black", linewidth=1.0, zorder=1)

    data = grid_gdf.copy()
    nod = data[data[col].isna()].copy()
    has = data[~data[col].isna()].copy()

    if len(nod):
        nod.plot(ax=ax, color="#f2f2f2", edgecolor="none", zorder=2)

    if len(has):
        cats = has[col].astype(str)
        codes, uniques = pd.factorize(cats)
        has["_code"] = codes
        has.plot(ax=ax, column="_code", legend=True, linewidth=0, zorder=3)

        leg = ax.get_legend()
        if leg:
            texts = leg.get_texts()
            for i, t in enumerate(texts):
                try:
                    idx = int(t.get_text())
                    if 0 <= idx < len(uniques):
                        t.set_text(str(uniques[idx]))
                except Exception:
                    pass

    ax.set_title(title)
    ax.set_axis_off()
    plt.tight_layout()
    plt.savefig(out_png, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print("Saved ->", out_png)

def plot_gap_hist(gaps_km: np.ndarray, title: str, out_png: str):
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.hist(gaps_km, bins=30)
    ax.set_title(title)
    ax.set_xlabel("Gap to nearest missing target beyond threshold (km)")
    ax.set_ylabel("Count")
    plt.tight_layout()
    plt.savefig(out_png, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print("Saved ->", out_png)

def plot_gap_box(gap_df: pd.DataFrame, title: str, out_png: str):
    fig, ax = plt.subplots(figsize=(9, 4.5))
    top = gap_df["missing_category"].value_counts().head(10).index.tolist()
    sub = gap_df[gap_df["missing_category"].isin(top)].copy()
    groups = [sub[sub["missing_category"] == c]["gap_km"].to_numpy() for c in top]
    ax.boxplot(groups, labels=top, vert=True, showfliers=False)
    ax.set_title(title)
    ax.set_ylabel("Gap (km)")
    ax.tick_params(axis="x", rotation=30)
    plt.tight_layout()
    plt.savefig(out_png, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print("Saved ->", out_png)

# -----------------------
# Load results grid
# -----------------------
require(RES_GPKG, "results gpkg")

print("RUN_TAG:", RUN_TAG)
print("RES_GPKG:", RES_GPKG)

gdf = gpd.read_file(RES_GPKG, layer=LAYER)

for col in ["h3", "geometry", "kdist_maxdist_km", "qk_r1km", "qk_r3km", "qk_r5km"]:
    if col not in gdf.columns:
        gdf[col] = np.nan
gdf["h3"] = gdf["h3"].astype(str)

home_mask = gdf["kdist_maxdist_km"].notna()
print("Full grid:", len(gdf), "| Home cells (kdist defined):", int(home_mask.sum()))

# background shape (approx): convex hull of grid, in 4326
city_bg_geom = gdf.to_crs(32632).unary_union.convex_hull
city_bg = gpd.GeoDataFrame(geometry=[city_bg_geom], crs="EPSG:32632").to_crs(4326)

readme_lines = []
readme_lines.append(f"# Step 6 maps — {RUN_TAG}\n")
readme_lines.append(f"- Results: `{RES_GPKG}`\n")
readme_lines.append(f"- Diagnosis inputs folder: `{STEP6_DIR}`\n")
readme_lines.append(f"- Outputs folder: `{OUT_DIR}`\n\n")
readme_lines.append("Generated for radii: " + ", ".join([f"{r}km" for r in RADII]) + "\n\n")

for r in RADII:
    qk_col = f"qk_r{r}km"
    coverable_col = f"coverable_r{r}"
    gdf[coverable_col] = home_mask & gdf[qk_col].notna()

    out_png = fig_path(f"STEP6_coverable_r{r}km.png")
    plot_bool_map(
        city_bg,
        gdf,
        coverable_col,
        f"{RUN_TAG} — Coverable within {r} km (qK defined) [home cells only]",
        out_png,
    )

    diag_path = os.path.join(STEP6_DIR, f"{RUN_TAG}__{qk_col}_nan_diagnosis_r{r}km.csv")
    diag_df = safe_read_csv(diag_path)

    primary_col = f"primary_missing_r{r}"
    gdf[primary_col] = np.nan

    if diag_df is None:
        readme_lines.append(f"## r={r}km\n")
        readme_lines.append(f"- No diagnosis file found: `{diag_path}` → skipped missing-category map.\n\n")
        continue

    if "reason" in diag_df.columns:
        diag_df = diag_df[diag_df["reason"].astype(str).str.contains("cannot_cover_targets", na=False)].copy()

    nearest_path = os.path.join(
        STEP6_DIR,
        f"{RUN_TAG}__{qk_col}_missing_targets__nearest_supply_dist_r{r}km.csv",
    )
    nearest_df = safe_read_csv(nearest_path)

    primary_map = {}

    if nearest_df is not None:
        cols = set(nearest_df.columns)
        distc = None
        for cand in ["nearest_supply_dist_km", "nearest_dist_km", "nearest_supply_km", "nearest_dist"]:
            if cand in cols:
                distc = cand
                break
        if ("h3" in cols) and ("missing_category" in cols) and distc:
            nearest_df = nearest_df.copy()
            nearest_df["h3"] = nearest_df["h3"].astype(str)
            nearest_df = nearest_df.sort_values(distc, ascending=True)
            tmp = nearest_df.groupby("h3").head(1)
            primary_map = dict(zip(tmp["h3"], tmp["missing_category"].astype(str)))
        else:
            print(f"[WARN] nearest file exists but missing expected columns: {nearest_path}")

    if not primary_map and ("missing_targets_within_radius" in diag_df.columns):
        diag_df["missing_list"] = diag_df["missing_targets_within_radius"].apply(parse_missing_list)
        diag_df["primary_missing"] = diag_df["missing_list"].apply(lambda x: sorted(x)[0] if len(x) else np.nan)
        primary_map = dict(zip(diag_df["h3"].astype(str), diag_df["primary_missing"].astype(str)))

    not_coverable_h3 = set(gdf.loc[home_mask & (~gdf[coverable_col]), "h3"].astype(str).tolist())
    gdf.loc[gdf["h3"].isin(not_coverable_h3), primary_col] = gdf.loc[gdf["h3"].isin(not_coverable_h3), "h3"].map(primary_map)

    out_png2 = fig_path(f"STEP6_primary_missing_r{r}km.png")
    plot_categorical_map(
        city_bg,
        gdf[home_mask].copy(),
        primary_col,
        f"{RUN_TAG} — Primary missing target within {r} km (only non-coverable home cells)",
        out_png2,
    )

    readme_lines.append(f"## r={r}km\n")
    readme_lines.append(f"- Coverable map: `STEP6_coverable_r{r}km.png`\n")
    readme_lines.append(f"- Missing-category map: `STEP6_primary_missing_r{r}km.png`\n")
    readme_lines.append(f"- Diagnosis input: `{diag_path}`\n")
    if nearest_df is not None:
        readme_lines.append(f"- Nearest-distance input: `{nearest_path}`\n")
    readme_lines.append("\n")

    # Gap plots (if nearest file exists)
    if nearest_df is not None and len(nearest_df):
        cols = set(nearest_df.columns)
        distc = None
        for cand in ["nearest_supply_dist_km", "nearest_dist_km", "nearest_supply_km", "nearest_dist"]:
            if cand in cols:
                distc = cand
                break
        if distc:
            nd = nearest_df.copy()
            nd["gap_km"] = nd[distc].astype(float) - float(r)
            nd = nd[nd["gap_km"] > 0].copy()
            if len(nd):
                out_hist = fig_path(f"STEP6_gap_hist_r{r}km.png")
                plot_gap_hist(
                    nd["gap_km"].to_numpy(),
                    f"{RUN_TAG} — Gap to nearest missing target beyond {r} km (all missing targets)",
                    out_hist,
                )
                out_box = fig_path(f"STEP6_gap_box_by_category_r{r}km.png")
                plot_gap_box(
                    nd.rename(columns={"missing_category": "missing_category"}),
                    f"{RUN_TAG} — Gap by missing category beyond {r} km (top-10 categories)",
                    out_box,
                )

readme_path = fig_path("STEP6_README.md")
with open(readme_path, "w", encoding="utf-8") as f:
    f.write("\n".join(readme_lines))

print("\nDone.")
print("README ->", readme_path)
