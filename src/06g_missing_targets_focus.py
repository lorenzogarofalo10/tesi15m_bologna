import os
import ast
import numpy as np
import pandas as pd
import geopandas as gpd

# -----------------------
# ENV
# -----------------------
RUN_TAG = os.environ.get("RUN_TAG", "bologna_res9_v1_home_incl")
SUPPLY_RUN_TAG = os.environ.get("SUPPLY_RUN_TAG", None)
OUT_DIR = os.environ.get("OUT_DIR", "outputs_step6")
os.makedirs(OUT_DIR, exist_ok=True)

R3 = float(os.environ.get("R3", "3"))
R5 = float(os.environ.get("R5", "5"))

if SUPPLY_RUN_TAG is None:
    raise ValueError("Set SUPPLY_RUN_TAG (e.g. SUPPLY_RUN_TAG=bologna_res9_15min_v1)")

DATA_DIR = "data_processed"
RES_GPKG = os.path.join(DATA_DIR, f"{RUN_TAG}_results_h3_clean.gpkg")
SUPPLY_CELL_CAT = os.path.join(DATA_DIR, f"{SUPPLY_RUN_TAG}_cell_categories.parquet")

def require(p):
    if not os.path.exists(p):
        raise FileNotFoundError(p)

require(RES_GPKG)
require(SUPPLY_CELL_CAT)

# -----------------------
# Helpers
# -----------------------
def parse_missing(val):
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return []
    if isinstance(val, list):
        return [str(x).strip() for x in val if str(x).strip()]
    s = str(val).strip()
    if s == "" or s.lower() in {"nan", "none"}:
        return []
    # list-ish
    if (s.startswith("[") and s.endswith("]")) or (s.startswith("(") and s.endswith(")")):
        try:
            out = ast.literal_eval(s)
            if isinstance(out, (list, tuple, set)):
                return [str(x).strip() for x in out if str(x).strip()]
        except Exception:
            pass
    # csv-ish
    parts = [p.strip() for p in s.split(",")]
    return [p for p in parts if p]

def load_diag(radius_km: float, qk_col: str):
    r = int(radius_km)
    path = os.path.join(OUT_DIR, f"{RUN_TAG}__{qk_col}_nan_diagnosis_r{r}km.csv")
    require(path)
    df = pd.read_csv(path)
    if "h3" not in df.columns:
        raise ValueError(f"Missing column h3 in {path}")
    return path, df

def summarize_diag(df, radius_km: float, qk_col: str):
    # only “cannot cover targets”
    df = df[df["reason"].astype(str).str.contains("cannot_cover_targets", na=False)].copy()
    df["missing_list"] = df["missing_targets_within_radius"].apply(parse_missing)
    df["missing_pattern"] = df["missing_list"].apply(lambda x: " + ".join(sorted(x)) if len(x) else "(none)")

    # by category
    rows = []
    for lst in df["missing_list"]:
        for c in lst:
            rows.append(c)
    if rows:
        by_cat = pd.Series(rows, dtype="object").value_counts().rename_axis("missing_category").reset_index(name="n_cells")
        by_cat["share_pct"] = (by_cat["n_cells"] / len(df) * 100).round(2)
    else:
        by_cat = pd.DataFrame(columns=["missing_category", "n_cells", "share_pct"])

    # by pattern
    by_pat = df["missing_pattern"].value_counts().rename_axis("missing_pattern").reset_index(name="n_cells")
    by_pat["share_pct"] = (by_pat["n_cells"] / len(df) * 100).round(2)

    # rows
    rows_df = df[["h3", "n_supply_within_radius", "missing_targets_within_radius", "missing_pattern"]].copy()
    rows_df["qk_col"] = qk_col
    rows_df["radius_km"] = float(radius_km)

    meta = {
        "run": RUN_TAG,
        "supply_run": SUPPLY_RUN_TAG,
        "qk_col": qk_col,
        "radius_km": float(radius_km),
        "n_nan_cells_total": int(len(df)),
    }
    return meta, by_cat, by_pat, rows_df

def add_supply_global_coverage(by_cat: pd.DataFrame, supply_cell_cat: pd.DataFrame):
    """For each missing category, add how common it is in the entire supply."""
    if len(by_cat) == 0:
        return by_cat
    # supply_cell_cat has: h3, category(list), n_categories
    all_cats = supply_cell_cat["category"].tolist()
    counts = {}
    for lst in all_cats:
        for c in lst:
            counts[c] = counts.get(c, 0) + 1
    by_cat = by_cat.copy()
    by_cat["n_supply_cells_with_cat_global"] = by_cat["missing_category"].map(counts).fillna(0).astype(int)
    by_cat["share_supply_cells_global_pct"] = (
        by_cat["n_supply_cells_with_cat_global"] / len(supply_cell_cat) * 100
    ).round(2)
    return by_cat

def md_table(df, max_rows=15):
    if df is None or len(df) == 0:
        return "_(empty)_\n"
    d = df.head(max_rows).copy()
    header = "| " + " | ".join(d.columns) + " |\n"
    sep = "| " + " | ".join(["---"] * len(d.columns)) + " |\n"
    body = ""
    for _, r in d.iterrows():
        body += "| " + " | ".join(str(r[c]) for c in d.columns) + " |\n"
    return header + sep + body

# -----------------------
# Load supply (global coverage helper)
# -----------------------
supply = pd.read_parquet(SUPPLY_CELL_CAT)
supply = supply[supply["n_categories"] > 0].copy()

# -----------------------
# Run summaries
# -----------------------
specs = [
    ("qk_r3km", R3),
    ("qk_r5km", R5),
]

all_meta = []
sections = []

for qk_col, r in specs:
    path, df = load_diag(r, qk_col)
    meta, by_cat, by_pat, rows_df = summarize_diag(df, r, qk_col)
    meta["input_csv"] = path

    by_cat = add_supply_global_coverage(by_cat, supply)

    # save
    base = os.path.join(OUT_DIR, f"{RUN_TAG}__missing_focus_r{int(r)}km")
    meta_path = base + "__meta.csv"
    cat_path  = base + "__by_category.csv"
    pat_path  = base + "__by_pattern.csv"
    rows_path = base + "__rows.csv"

    pd.DataFrame([meta]).to_csv(meta_path, index=False)
    by_cat.to_csv(cat_path, index=False)
    by_pat.to_csv(pat_path, index=False)
    rows_df.to_csv(rows_path, index=False)

    all_meta.append(meta)
    sections.append((qk_col, r, meta_path, cat_path, pat_path, rows_path, by_cat, by_pat))

# markdown report
md_path = os.path.join(OUT_DIR, f"{RUN_TAG}__missing_focus_report.md")
with open(md_path, "w", encoding="utf-8") as f:
    f.write(f"# Step 6.1 — Missing targets focus ({RUN_TAG})\n\n")
    f.write(f"Supply run: `{SUPPLY_RUN_TAG}`\n\n")
    f.write("## Overview\n\n")
    f.write(md_table(pd.DataFrame(all_meta), max_rows=10))
    f.write("\n")

    for (qk_col, r, *_rest, by_cat, by_pat) in sections:
        f.write(f"\n## {qk_col} @ {r} km — missing targets among NaN cells (cannot-cover)\n\n")
        f.write("### Missing categories (top 15)\n\n")
        f.write(md_table(by_cat.sort_values("n_cells", ascending=False), max_rows=15))
        f.write("\n### Missing patterns (top 15)\n\n")
        f.write(md_table(by_pat.sort_values("n_cells", ascending=False), max_rows=15))
        f.write("\n")

print("Saved:")
print(" -", md_path)
for qk_col, r in specs:
    base = os.path.join(OUT_DIR, f"{RUN_TAG}__missing_focus_r{int(r)}km")
    print(" -", base + "__meta.csv")
    print(" -", base + "__by_category.csv")
    print(" -", base + "__by_pattern.csv")
    print(" -", base + "__rows.csv")