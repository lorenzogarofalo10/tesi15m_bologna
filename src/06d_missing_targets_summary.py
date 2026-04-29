import os
import ast
import pandas as pd

# -----------------------
# ENV / Params
# -----------------------
RUN_TAG = os.environ.get("RUN_TAG", "bologna_res9_v1_home_incl")
OUT_DIR = os.environ.get("OUT_DIR", "outputs_step6")
os.makedirs(OUT_DIR, exist_ok=True)

# supporto: puoi passare più diagnosi in una volta
# esempio: QK_SPECS="qk_r1km:1,qk_r3km:3,qk_r5km:5"
QK_SPECS = os.environ.get("QK_SPECS", "qk_r1km:1,qk_r3km:3,qk_r5km:5")

# se vuoi usare un solo file specifico:
# INPUT_CSV=outputs_step6/<...>.csv
INPUT_CSV = os.environ.get("INPUT_CSV", "").strip()

# -----------------------
# Helpers
# -----------------------
def _default_path(run_tag: str, qk_col: str, radius_km: float) -> str:
    # match dei nomi generati da 06c:
    # outputs_step6/<RUN>__qk_r1km_nan_diagnosis_r1km.csv
    r = int(float(radius_km))
    return os.path.join(OUT_DIR, f"{run_tag}__{qk_col}_nan_diagnosis_r{r}km.csv")

def parse_missing(val):
    """
    parse robusto di missing_targets_within_radius
    gestisce:
      - lista python in stringa: "['A','B']"
      - lista con virgole: "A, B"
      - separatori: | ; /
      - NaN / vuoto -> []
    """
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return []
    if isinstance(val, list):
        return [str(x).strip() for x in val if str(x).strip()]
    s = str(val).strip()
    if s == "" or s.lower() in {"nan", "none"}:
        return []
    # prova literal_eval (formato lista)
    if (s.startswith("[") and s.endswith("]")) or (s.startswith("(") and s.endswith(")")):
        try:
            out = ast.literal_eval(s)
            if isinstance(out, (list, tuple, set)):
                return [str(x).strip() for x in out if str(x).strip()]
        except Exception:
            pass
    # fallback: split su separatori comuni
    for sep in ["|", ";", "/", ","]:
        if sep in s:
            parts = [p.strip() for p in s.split(sep)]
            return [p for p in parts if p]
    return [s]

def summarize_one(df, qk_col, radius_km):
    # filtra solo i casi dove il reason indica “non copribile”
    df = df.copy()
    if "reason" in df.columns:
        df = df[df["reason"].astype(str).str.contains("cannot_cover_targets", na=False)].copy()

    # espandi missing targets
    df["missing_list"] = df["missing_targets_within_radius"].apply(parse_missing)

    # conteggio per categoria mancante
    rows = []
    for lst in df["missing_list"]:
        for c in lst:
            rows.append(c)
    s = pd.Series(rows, dtype="object")
    if len(s) == 0:
        freq = pd.DataFrame(columns=["missing_category", "n_cells", "share_of_nan_cells_pct"])
    else:
        freq = s.value_counts().rename_axis("missing_category").reset_index(name="n_cells")
        freq["share_of_nan_cells_pct"] = (freq["n_cells"] / len(df) * 100).round(2)

    # top pattern di combinazioni mancanti
    df["missing_pattern"] = df["missing_list"].apply(lambda x: " + ".join(sorted(x)) if len(x) else "(none)")
    patt = (
        df["missing_pattern"]
        .value_counts()
        .rename_axis("missing_pattern")
        .reset_index(name="n_cells")
    )
    patt["share_of_nan_cells_pct"] = (patt["n_cells"] / len(df) * 100).round(2)

    meta = {
        "run": RUN_TAG,
        "qk_col": qk_col,
        "radius_km": float(radius_km),
        "n_nan_cells_analyzed": int(len(df)),
    }

    return meta, freq, patt, df

# -----------------------
# Load inputs
# -----------------------
specs = []
if INPUT_CSV:
    # modalità single-file
    specs = [("custom", None, INPUT_CSV)]
else:
    # modalità multi-file da QK_SPECS
    for token in QK_SPECS.split(","):
        token = token.strip()
        if not token:
            continue
        qk_col, r = token.split(":")
        qk_col = qk_col.strip()
        r = float(r.strip())
        specs.append((qk_col, r, _default_path(RUN_TAG, qk_col, r)))

all_meta = []
all_freq = []
all_patt = []
all_rows = []

for qk_col, r, path in specs:
    if not os.path.exists(path):
        print(f"[WARN] missing input: {path} (skip)")
        continue

    df = pd.read_csv(path)
    if "missing_targets_within_radius" not in df.columns:
        raise ValueError(f"missing column missing_targets_within_radius in {path}")

    meta, freq, patt, df2 = summarize_one(df, qk_col, r)
    meta["input_csv"] = path

    all_meta.append(meta)

    if len(freq):
        freq2 = freq.copy()
        freq2["qk_col"] = qk_col
        freq2["radius_km"] = float(r)
        all_freq.append(freq2)

    if len(patt):
        patt2 = patt.copy()
        patt2["qk_col"] = qk_col
        patt2["radius_km"] = float(r)
        all_patt.append(patt2)

    # salva anche la tabella “annotata” (con missing_list/pattern)
    df2["qk_col"] = qk_col
    df2["radius_km"] = float(r)
    all_rows.append(df2)

if not all_meta:
    raise RuntimeError("No input diagnosis files found. Check QK_SPECS or INPUT_CSV.")

meta_df = pd.DataFrame(all_meta)
freq_df = pd.concat(all_freq, ignore_index=True) if all_freq else pd.DataFrame()
patt_df = pd.concat(all_patt, ignore_index=True) if all_patt else pd.DataFrame()
rows_df = pd.concat(all_rows, ignore_index=True) if all_rows else pd.DataFrame()

# -----------------------
# Save outputs
# -----------------------
base = os.path.join(OUT_DIR, f"{RUN_TAG}__missing_targets_summary")

meta_path = base + "__meta.csv"
freq_path = base + "__by_category.csv"
patt_path = base + "__by_pattern.csv"
rows_path = base + "__rows_annotated.csv"
md_path   = base + ".md"

meta_df.to_csv(meta_path, index=False)
if len(freq_df): freq_df.to_csv(freq_path, index=False)
if len(patt_df): patt_df.to_csv(patt_path, index=False)
if len(rows_df): rows_df.to_csv(rows_path, index=False)

# Markdown quick report (no tabulate dependency)
def to_md_table(df, max_rows=15):
    if df is None or len(df) == 0:
        return "_(empty)_\n"
    d = df.head(max_rows).copy()
    header = "| " + " | ".join(d.columns) + " |\n"
    sep = "| " + " | ".join(["---"] * len(d.columns)) + " |\n"
    body = ""
    for _, r in d.iterrows():
        body += "| " + " | ".join(str(r[c]) for c in d.columns) + " |\n"
    return header + sep + body

with open(md_path, "w", encoding="utf-8") as f:
    f.write(f"# Missing targets summary — {RUN_TAG}\n\n")
    f.write("## Inputs\n")
    f.write(to_md_table(meta_df, max_rows=20))
    f.write("\n## Most frequent missing categories (top 15 per radius)\n\n")
    if len(freq_df):
        for (qk_col, r), sub in freq_df.groupby(["qk_col", "radius_km"]):
            f.write(f"### {qk_col} @ {r}km\n\n")
            f.write(to_md_table(sub.sort_values("n_cells", ascending=False), max_rows=15))
            f.write("\n")
    else:
        f.write("_(empty)_\n\n")

    f.write("\n## Most common missing patterns (top 15 per radius)\n\n")
    if len(patt_df):
        for (qk_col, r), sub in patt_df.groupby(["qk_col", "radius_km"]):
            f.write(f"### {qk_col} @ {r}km\n\n")
            f.write(to_md_table(sub.sort_values("n_cells", ascending=False), max_rows=15))
            f.write("\n")
    else:
        f.write("_(empty)_\n\n")

print("\nSaved:")
print(" -", meta_path)
if len(freq_df): print(" -", freq_path)
if len(patt_df): print(" -", patt_path)
if len(rows_df): print(" -", rows_path)
print(" -", md_path)