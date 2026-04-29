import os
import shutil
from pathlib import Path
import pandas as pd

# -----------------------
# Helpers
# -----------------------
DATA_DIR = Path("data_processed")
FIG_DIR  = Path("figures")

def require_exists(p: Path):
    if not p.exists():
        raise FileNotFoundError(f"Missing required file: {p}")

def out_for(run_tag: str, name: str) -> Path:
    return DATA_DIR / f"{run_tag}_{name}"

def fig_for(run_tag: str, name: str) -> Path:
    return FIG_DIR / f"{run_tag}_{name}.png"

def copy_if_exists(src: Path, dst: Path):
    if src.exists():
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        return True
    return False

def md_table(df: pd.DataFrame) -> str:
    # simple markdown table writer (no tabulate dependency)
    cols = list(df.columns)
    lines = []
    lines.append("| " + " | ".join(cols) + " |")
    lines.append("| " + " | ".join(["---"] * len(cols)) + " |")
    for _, r in df.iterrows():
        vals = [str(r[c]) for c in cols]
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines) + "\n"

# -----------------------
# Inputs (env)
# -----------------------
SUPPLY_RUN_TAG    = os.environ.get("SUPPLY_RUN_TAG", "bologna_res9_15min_v1")
HOME_INCL_RUN_TAG = os.environ.get("HOME_INCL_RUN_TAG", "bologna_res9_v1_home_incl")
HOME_CONS_RUN_TAG = os.environ.get("HOME_CONS_RUN_TAG", "bologna_res9_v1_home_cons")

OUT_DIR = Path(os.environ.get("OUT_DIR", "outputs_step1"))
PACK_NAME = f"step1_pack__supply_{SUPPLY_RUN_TAG}__incl_{HOME_INCL_RUN_TAG}__cons_{HOME_CONS_RUN_TAG}"
PACK_DIR = OUT_DIR / PACK_NAME

print("SUPPLY_RUN_TAG   :", SUPPLY_RUN_TAG)
print("HOME_INCL_RUN_TAG:", HOME_INCL_RUN_TAG)
print("HOME_CONS_RUN_TAG:", HOME_CONS_RUN_TAG)
print("PACK_DIR         :", PACK_DIR)

PACK_DIR.mkdir(parents=True, exist_ok=True)

# -----------------------
# 1) Load scenarios + compute comparison table
# -----------------------
RADII = [1, 3, 5]

def load_kdist_and_sens(run_tag: str):
    kdist_path = out_for(run_tag, "kdist.parquet")
    sens_path  = out_for(run_tag, "kfreqproxy_radius_sensitivity.parquet")
    require_exists(kdist_path)
    require_exists(sens_path)
    kdist = pd.read_parquet(kdist_path)
    sens  = pd.read_parquet(sens_path)
    return kdist, sens

def summarize(run_tag: str) -> dict:
    kdist, sens = load_kdist_and_sens(run_tag)

    row = {"run": run_tag}

    # home used = non-null kdist
    home_used = kdist["kdist_cells"].notna().sum()
    row["n_home_used"] = int(home_used)

    # kdist cells
    row["kdist_cells_mean"]   = float(kdist["kdist_cells"].mean())
    row["kdist_cells_median"] = float(kdist["kdist_cells"].median())
    row["kdist_cells_p75"]    = float(kdist["kdist_cells"].quantile(0.75))
    row["kdist_cells_p90"]    = float(kdist["kdist_cells"].quantile(0.90))
    row["kdist_cells_max"]    = float(kdist["kdist_cells"].max())

    # kdist km
    row["kdist_km_mean"]   = float(kdist["kdist_maxdist_km"].mean())
    row["kdist_km_median"] = float(kdist["kdist_maxdist_km"].median())
    row["kdist_km_p75"]    = float(kdist["kdist_maxdist_km"].quantile(0.75))
    row["kdist_km_p90"]    = float(kdist["kdist_maxdist_km"].quantile(0.90))
    row["kdist_km_max"]    = float(kdist["kdist_maxdist_km"].max())

    # qK + kfreq per radius
    for R in RADII:
        qcol = f"qk_r{R}km"
        kcol = f"kfreq_cells_r{R}km"

        q = sens[qcol] if qcol in sens.columns else pd.Series(dtype=float)
        k = sens[kcol] if kcol in sens.columns else pd.Series(dtype=float)

        row[f"share_defined_qk_r{R}_pct"] = float(q.notna().mean() * 100) if len(q) else float("nan")
        row[f"qk_mean_r{R}"] = float(q.mean()) if len(q) else float("nan")
        row[f"qk_median_r{R}"] = float(q.median()) if len(q) else float("nan")
        row[f"qk_p75_r{R}"] = float(q.quantile(0.75)) if len(q) else float("nan")

        row[f"kfreq_mean_r{R}"] = float(k.mean()) if len(k) else float("nan")
        row[f"kfreq_median_r{R}"] = float(k.median()) if len(k) else float("nan")

    return row

df_cmp = pd.DataFrame([summarize(HOME_INCL_RUN_TAG), summarize(HOME_CONS_RUN_TAG)])

# rounding
for c in df_cmp.columns:
    if c == "run":
        continue
    if "share_defined" in c:
        df_cmp[c] = df_cmp[c].round(1)
    elif "cells_" in c:
        df_cmp[c] = df_cmp[c].round(2)
    else:
        df_cmp[c] = df_cmp[c].round(3)

# order columns (nice)
cols = [
    "run","n_home_used",
    "kdist_cells_mean","kdist_cells_median","kdist_cells_p75","kdist_cells_p90","kdist_cells_max",
    "kdist_km_mean","kdist_km_median","kdist_km_p75","kdist_km_p90","kdist_km_max",
]
for R in RADII:
    cols += [
        f"share_defined_qk_r{R}_pct",
        f"qk_mean_r{R}", f"qk_median_r{R}", f"qk_p75_r{R}",
        f"kfreq_mean_r{R}", f"kfreq_median_r{R}",
    ]
df_cmp = df_cmp[cols]

print("\n=== Step 1 comparison (incl vs cons) ===\n")
print(df_cmp.to_string(index=False))

cmp_csv = PACK_DIR / "compare_home_incl_vs_cons_STEP1.csv"
cmp_md  = PACK_DIR / "compare_home_incl_vs_cons_STEP1.md"
df_cmp.to_csv(cmp_csv, index=False)
cmp_md.write_text(md_table(df_cmp), encoding="utf-8")

# -----------------------
# 2) Copy key artifacts (coverage + figures)
# -----------------------
# Coverage (supply): produced by 05e_coverage_report_v2.py
copy_if_exists(out_for(SUPPLY_RUN_TAG, "coverage_summary.csv"), PACK_DIR / "coverage_supply_summary.csv")
copy_if_exists(out_for(SUPPLY_RUN_TAG, "coverage_stats.csv"),   PACK_DIR / "coverage_supply_stats.csv")

# Home coverage (optional): produced by 05f_home_coverage_report.py
copy_if_exists(out_for(SUPPLY_RUN_TAG, "home_coverage_summary.csv"), PACK_DIR / "coverage_home_summary.csv")
copy_if_exists(out_for(SUPPLY_RUN_TAG, "home_coverage_stats.csv"),   PACK_DIR / "coverage_home_stats.csv")

# Figures: supply coverage maps/hists (if you created them)
copy_if_exists(fig_for(SUPPLY_RUN_TAG, "FULL_poi_count"),      PACK_DIR / "fig_supply_FULL_poi_count.png")
copy_if_exists(fig_for(SUPPLY_RUN_TAG, "FULL_n_categories"),   PACK_DIR / "fig_supply_FULL_n_categories.png")
copy_if_exists(fig_for(SUPPLY_RUN_TAG, "hist_poi_count"),      PACK_DIR / "fig_supply_hist_poi_count.png")
copy_if_exists(fig_for(SUPPLY_RUN_TAG, "hist_n_categories"),   PACK_DIR / "fig_supply_hist_n_categories.png")

# Figures: home_incl and home_cons (kdist + qk maps)
def copy_maps(run_tag: str, prefix: str):
    copy_if_exists(fig_for(run_tag, "FULL_kdist_maxdist_km"), PACK_DIR / f"fig_{prefix}_FULL_kdist_maxdist_km.png")
    # qk maps
    copy_if_exists(fig_for(run_tag, "FULL_qk_r1km"), PACK_DIR / f"fig_{prefix}_FULL_qk_r1km.png")
    copy_if_exists(fig_for(run_tag, "FULL_qk_r3km"), PACK_DIR / f"fig_{prefix}_FULL_qk_r3km.png")
    copy_if_exists(fig_for(run_tag, "FULL_qk_r5km"), PACK_DIR / f"fig_{prefix}_FULL_qk_r5km.png")

copy_maps(HOME_INCL_RUN_TAG, "home_incl")
copy_maps(HOME_CONS_RUN_TAG, "home_cons")

# -----------------------
# 3) README (thesis notes)
# -----------------------
readme = f"""# Step 1 — Thesis Pack

This folder aggregates the key deliverables for **Step 1**:
- **Supply data quality / coverage** (categories + POI density)
- **Home definition scenarios** (inclusive vs conservative)
- **Accessibility outputs**: Kdist and qK maps

## Run tags used
- Supply (stable): `{SUPPLY_RUN_TAG}`
- Home (main): `{HOME_INCL_RUN_TAG}`
- Home (sensitivity): `{HOME_CONS_RUN_TAG}`

## Files
- `compare_home_incl_vs_cons_STEP1.csv` / `.md`  
  Comparison table (includes p90/max tails for Kdist).
- `coverage_supply_summary.csv`, `coverage_supply_stats.csv` (if present)  
  Category coverage for the supply layer (from 05e).
- `coverage_home_summary.csv`, `coverage_home_stats.csv` (if present)  
  Category coverage restricted to home cells (from 05f).
- `fig_*` PNGs: maps and histograms for thesis figures.

## Notes for writing (very short)
- **home_incl** is the main scenario (coverage is realistic city-wide).
- **home_cons** is a robustness/sensitivity test (only dense residential cells).
"""
(PACK_DIR / "README_STEP1.md").write_text(readme, encoding="utf-8")

print("\nSaved Step 1 pack to:")
print(" -", PACK_DIR)
print("\nKey outputs:")
print(" -", cmp_csv)
print(" -", cmp_md)
print(" -", PACK_DIR / "README_STEP1.md")