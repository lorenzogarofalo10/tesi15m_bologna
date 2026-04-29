import os
import pandas as pd

# Compare two runs (home scenarios) produced with same supply
RUNS = [
    "bologna_res9_v1_home_incl",
    "bologna_res9_v1_home_cons",
]

DATA_DIR = "data_processed"
OUT_CSV = os.path.join(DATA_DIR, "compare_home_incl_vs_cons.csv")
OUT_MD  = os.path.join(DATA_DIR, "compare_home_incl_vs_cons.md")

RADII = [1, 3, 5]

def _require(path: str):
    if not os.path.exists(path):
        raise FileNotFoundError(f"Missing required file: {path}")

def load(run_tag: str):
    kdist_path = os.path.join(DATA_DIR, f"{run_tag}_kdist.parquet")
    sens_path  = os.path.join(DATA_DIR, f"{run_tag}_kfreqproxy_radius_sensitivity.parquet")
    _require(kdist_path)
    _require(sens_path)
    return pd.read_parquet(kdist_path), pd.read_parquet(sens_path)

def summarize_run(run_tag: str) -> dict:
    kdist, sens = load(run_tag)

    row = {"run": run_tag}

    # --- HOME count (non-null kdist rows)
    # (kdist.parquet in your pipeline contains only used home cells; still keep robust)
    if "kdist_cells" in kdist.columns:
        row["n_home_used"] = int(kdist["kdist_cells"].notna().sum())
    else:
        row["n_home_used"] = len(kdist)

    # --- kdist summary
    row["kdist_cells_mean"]   = float(kdist["kdist_cells"].mean())
    row["kdist_cells_median"] = float(kdist["kdist_cells"].median())
    row["kdist_cells_p75"]    = float(kdist["kdist_cells"].quantile(0.75))

    row["kdist_km_mean"]   = float(kdist["kdist_maxdist_km"].mean())
    row["kdist_km_median"] = float(kdist["kdist_maxdist_km"].median())
    row["kdist_km_p75"]    = float(kdist["kdist_maxdist_km"].quantile(0.75))

    # --- kfreq/qk per radius
    for R in RADII:
        qcol = f"qk_r{R}km"
        kcol = f"kfreq_cells_r{R}km"

        if qcol in sens.columns:
            q = sens[qcol]
            row[f"share_defined_qk_r{R}_pct"] = float(q.notna().mean() * 100.0)
            row[f"qk_mean_r{R}"]   = float(q.mean())
            row[f"qk_median_r{R}"] = float(q.median())
            row[f"qk_p75_r{R}"]    = float(q.quantile(0.75))
        else:
            row[f"share_defined_qk_r{R}_pct"] = float("nan")
            row[f"qk_mean_r{R}"] = float("nan")
            row[f"qk_median_r{R}"] = float("nan")
            row[f"qk_p75_r{R}"] = float("nan")

        if kcol in sens.columns:
            k = sens[kcol]
            row[f"kfreq_mean_r{R}"]   = float(k.mean())
            row[f"kfreq_median_r{R}"] = float(k.median())
        else:
            row[f"kfreq_mean_r{R}"] = float("nan")
            row[f"kfreq_median_r{R}"] = float("nan")

    return row

def to_md(df: pd.DataFrame) -> str:
    header = "| " + " | ".join(df.columns) + " |"
    sep    = "| " + " | ".join(["---"] * len(df.columns)) + " |"
    lines = [header, sep]
    for _, r in df.iterrows():
        vals = [str(r[c]) for c in df.columns]
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines) + "\n"

def main():
    rows = [summarize_run(r) for r in RUNS]
    df = pd.DataFrame(rows)

    # rounding/format
    for c in df.columns:
        if c == "run":
            continue
        if "share_defined" in c:
            df[c] = df[c].round(1)
        elif "cells_" in c or "kfreq_" in c:
            df[c] = df[c].round(2)
        else:
            df[c] = df[c].round(3)

    # nice column order
    cols = [
        "run", "n_home_used",
        "kdist_cells_mean", "kdist_cells_median", "kdist_cells_p75",
        "kdist_km_mean", "kdist_km_median", "kdist_km_p75",
    ]
    for R in RADII:
        cols += [
            f"share_defined_qk_r{R}_pct",
            f"qk_mean_r{R}", f"qk_median_r{R}", f"qk_p75_r{R}",
            f"kfreq_mean_r{R}", f"kfreq_median_r{R}",
        ]
    df = df[cols]

    # print readable
    pd.set_option("display.width", 240)
    pd.set_option("display.max_columns", 999)
    print("\n=== Compare home scenarios (incl vs cons) ===\n")
    print(df.to_string(index=False))

    # save
    df.to_csv(OUT_CSV, index=False)
    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write(to_md(df))

    print("\nSaved:")
    print(" -", OUT_CSV)
    print(" -", OUT_MD)

if __name__ == "__main__":
    main()