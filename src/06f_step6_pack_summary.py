import os
import pandas as pd

OUT_DIR = os.environ.get("OUT_DIR", "outputs_step6")
os.makedirs(OUT_DIR, exist_ok=True)

RUN_TAG = os.environ.get("RUN_TAG", "bologna_res9_v1_home_incl")
APPENDIX_RUN_TAG = os.environ.get("APPENDIX_RUN_TAG", "").strip()
RADII = [int(x) for x in os.environ.get("RADII", "1,3,5").split(",")]

def p(*parts):
    return os.path.join(OUT_DIR, *parts)

def require_or_none(path):
    return path if os.path.exists(path) else None

def read_csv_or_empty(path, cols=None):
    if path is None:
        return pd.DataFrame(columns=cols or [])
    return pd.read_csv(path)

def read_md_or_empty(path):
    if path is None:
        return ""
    with open(path, "r", encoding="utf-8") as f:
        return f.read()

def to_md_table(df: pd.DataFrame, max_rows=50):
    if df is None or len(df) == 0:
        return "_(empty)_\n"
    d = df.head(max_rows).copy()
    header = "| " + " | ".join(d.columns) + " |\n"
    sep = "| " + " | ".join(["---"] * len(d.columns)) + " |\n"
    body = ""
    for _, r in d.iterrows():
        body += "| " + " | ".join(str(r[c]) for c in d.columns) + " |\n"
    return header + sep + body

def infer_nan_diag_path(run_tag, qk_col, r):
    return require_or_none(p(f"{run_tag}__{qk_col}_nan_diagnosis_r{int(r)}km.csv"))

def infer_nan_summary_path(run_tag, qk_col, r):
    return require_or_none(p(f"{run_tag}__{qk_col}_nan_diagnosis_r{int(r)}km_summary.csv"))

def infer_missing_targets_md_path(run_tag):
    return require_or_none(p(f"{run_tag}__missing_targets_summary.md"))

def infer_nearest_dist_summary_path(run_tag, qk_col, r):
    return require_or_none(p(f"{run_tag}__{qk_col}_missing_targets__nearest_supply_dist_r{int(r)}km__summary.csv"))

def summarize_one_run(run_tag: str) -> pd.DataFrame:
    rows = []
    for r in RADII:
        qk_col = f"qk_r{r}km"

        diag_path = infer_nan_diag_path(run_tag, qk_col, r)
        diag_sum_path = infer_nan_summary_path(run_tag, qk_col, r)

        diag = read_csv_or_empty(diag_path)
        diag_sum = read_csv_or_empty(diag_sum_path, cols=["reason", "n"])

        n_nan = int(len(diag)) if len(diag) else 0

        reason_counts = {}
        if len(diag_sum):
            for _, rr in diag_sum.iterrows():
                reason_counts[str(rr["reason"])] = int(rr["n"])

        # nearest distance summary (optional)
        nd_sum_path = infer_nearest_dist_summary_path(run_tag, qk_col, r)
        nd_sum = read_csv_or_empty(nd_sum_path)

        dist_median = ""
        dist_p75 = ""
        dist_mean = ""
        if len(nd_sum):
            def pick(cols):
                for c in cols:
                    if c in nd_sum.columns:
                        try:
                            return float(nd_sum[c].iloc[0])
                        except Exception:
                            return None
                return None

            m = pick(["nearest_dist_km_mean", "nearest_dist_mean_km", "dist_km_mean"])
            md = pick(["nearest_dist_km_median", "nearest_dist_median_km", "dist_km_median"])
            p75 = pick(["nearest_dist_km_p75", "nearest_dist_p75_km", "dist_km_p75"])

            dist_mean = round(m, 3) if m is not None else ""
            dist_median = round(md, 3) if md is not None else ""
            dist_p75 = round(p75, 3) if p75 is not None else ""

        rows.append({
            "run": run_tag,
            "radius_km": r,
            "qk_col": qk_col,
            "n_qk_nan": n_nan,
            "reason_no_supply_within_radius": reason_counts.get("no_supply_within_radius", 0),
            "reason_cannot_cover_targets": reason_counts.get("supply_within_radius_but_cannot_cover_targets", 0),
            "reason_unexpected_coverable": reason_counts.get("unexpected_nan_target_coverable_within_radius", 0),
            "nearest_missing_target_dist_mean_km": dist_mean,
            "nearest_missing_target_dist_median_km": dist_median,
            "nearest_missing_target_dist_p75_km": dist_p75,
            "nan_diag_csv": (diag_path or ""),
            "nan_diag_summary_csv": (diag_sum_path or ""),
            "nearest_dist_summary_csv": (nd_sum_path or ""),
        })

    return pd.DataFrame(rows)

def write_outputs(run_tag: str):
    df = summarize_one_run(run_tag)

    out_csv = p(f"{run_tag}__STEP6_summary_by_radius.csv")
    out_md  = p(f"{run_tag}__STEP6_summary_by_radius.md")

    df.to_csv(out_csv, index=False)

    with open(out_md, "w", encoding="utf-8") as f:
        f.write(f"# Step 6 summary by radius — {run_tag}\n\n")
        f.write("This table summarizes NaN diagnostics for qK at each radius.\n")
        f.write("In this pipeline, NaN typically means the target set is not coverable within the radius.\n\n")
        f.write(to_md_table(df, max_rows=50))
        f.write("\n\n## Linked artifacts\n\n")
        f.write("- NaN diagnosis CSVs and summaries are referenced in `nan_diag_csv` and `nan_diag_summary_csv`.\n")
        f.write("- Nearest-missing-target distance summaries (if computed) are referenced in `nearest_dist_summary_csv`.\n")

        md_path = infer_missing_targets_md_path(run_tag)
        if md_path is not None:
            f.write("\n\n---\n\n")
            f.write("## Missing targets report (from 06d)\n\n")
            f.write(read_md_or_empty(md_path))

    print("Saved:")
    print(" -", out_csv)
    print(" -", out_md)

def main():
    print("OUT_DIR:", OUT_DIR)
    print("RADII:", RADII)
    print("MAIN RUN_TAG:", RUN_TAG)
    write_outputs(RUN_TAG)

    if APPENDIX_RUN_TAG:
        print("\nAPPENDIX RUN_TAG:", APPENDIX_RUN_TAG)
        write_outputs(APPENDIX_RUN_TAG)

if __name__ == "__main__":
    main()
