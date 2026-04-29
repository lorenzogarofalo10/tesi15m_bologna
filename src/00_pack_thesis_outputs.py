import os
import shutil
from pathlib import Path
from datetime import datetime

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FIG_DIR = PROJECT_ROOT / "figures"
DP_DIR = PROJECT_ROOT / "data_processed"
OUT_STEP1 = PROJECT_ROOT / "outputs_step1"
OUT_STEP6 = PROJECT_ROOT / "outputs_step6"
PACK_DIR = PROJECT_ROOT / "thesis_pack"

# ---------
# Config via env
# ---------
SUPPLY_RUN_TAG   = os.environ.get("SUPPLY_RUN_TAG", "bologna_res9_15min_v1")
HOME_INCL_RUN_TAG = os.environ.get("HOME_INCL_RUN_TAG", "bologna_res9_v1_home_incl")
HOME_CONS_RUN_TAG = os.environ.get("HOME_CONS_RUN_TAG", "bologna_res9_v1_home_cons")

def mkdir(p: Path):
    p.mkdir(parents=True, exist_ok=True)

def copy_if_exists(src: Path, dst: Path, rows_manifest: list):
    if not src.exists():
        return
    mkdir(dst.parent)
    shutil.copy2(src, dst)
    rows_manifest.append((str(src.relative_to(PROJECT_ROOT)), str(dst.relative_to(PROJECT_ROOT))))

def copy_glob(src_dir: Path, pattern: str, dst_dir: Path, rows_manifest: list, rename_prefix: str = ""):
    if not src_dir.exists():
        return
    mkdir(dst_dir)
    for p in sorted(src_dir.glob(pattern)):
        name = p.name
        if rename_prefix:
            name = f"{rename_prefix}{name}"
        dst = dst_dir / name
        shutil.copy2(p, dst)
        rows_manifest.append((str(p.relative_to(PROJECT_ROOT)), str(dst.relative_to(PROJECT_ROOT))))

def write_readme(dst_dir: Path, title: str, bullets: list[str]):
    mkdir(dst_dir)
    fp = dst_dir / "README.md"
    with open(fp, "w", encoding="utf-8") as f:
        f.write(f"# {title}\n\n")
        f.write(f"_Generated: {datetime.now().isoformat(timespec='seconds')}_\n\n")
        for b in bullets:
            f.write(f"- {b}\n")

def main():
    rows_manifest = []
    mkdir(PACK_DIR)

    # ----------------
    # STEP 1
    # ----------------
    step1 = PACK_DIR / "STEP1"
    mkdir(step1)

    # supply
    sdir = step1 / f"supply__{SUPPLY_RUN_TAG}"
    copy_if_exists(DP_DIR / f"{SUPPLY_RUN_TAG}_coverage_summary.csv", sdir / "tables" / "coverage_summary.csv", rows_manifest)
    copy_if_exists(DP_DIR / f"{SUPPLY_RUN_TAG}_coverage_stats.csv",   sdir / "tables" / "coverage_stats.csv", rows_manifest)

    copy_if_exists(FIG_DIR / f"{SUPPLY_RUN_TAG}_FULL_poi_count.png",      sdir / "figures" / "FULL_poi_count.png", rows_manifest)
    copy_if_exists(FIG_DIR / f"{SUPPLY_RUN_TAG}_FULL_n_categories.png",   sdir / "figures" / "FULL_n_categories.png", rows_manifest)
    copy_if_exists(FIG_DIR / f"{SUPPLY_RUN_TAG}_hist_poi_count.png",      sdir / "figures" / "hist_poi_count.png", rows_manifest)
    copy_if_exists(FIG_DIR / f"{SUPPLY_RUN_TAG}_hist_n_categories.png",   sdir / "figures" / "hist_n_categories.png", rows_manifest)

    write_readme(
        sdir,
        f"STEP 1 — Supply data quality ({SUPPLY_RUN_TAG})",
        [
            "Coverage summary/stats exported from 05e_* scripts.",
            "Maps/histograms of POI count and number of categories per H3 cell.",
            "This folder is meant to be referenced directly in Overleaf.",
        ],
    )

    # home incl
    idir = step1 / f"home_incl__{HOME_INCL_RUN_TAG}"
    copy_if_exists(OUT_STEP1 / "compare_home_incl_vs_cons.csv", idir / "tables" / "compare_home_incl_vs_cons.csv", rows_manifest)
    copy_if_exists(OUT_STEP1 / "compare_home_incl_vs_cons.md",  idir / "tables" / "compare_home_incl_vs_cons.md", rows_manifest)

    copy_if_exists(FIG_DIR / f"{HOME_INCL_RUN_TAG}_FULL_kdist_maxdist_km.png", idir / "figures" / "FULL_kdist_maxdist_km.png", rows_manifest)
    copy_if_exists(FIG_DIR / f"{HOME_INCL_RUN_TAG}_FULL_qk_r1km.png",          idir / "figures" / "FULL_qk_r1km.png", rows_manifest)
    copy_if_exists(FIG_DIR / f"{HOME_INCL_RUN_TAG}_FULL_qk_r3km.png",          idir / "figures" / "FULL_qk_r3km.png", rows_manifest)
    copy_if_exists(FIG_DIR / f"{HOME_INCL_RUN_TAG}_FULL_qk_r5km.png",          idir / "figures" / "FULL_qk_r5km.png", rows_manifest)

    write_readme(
        idir,
        f"STEP 1 — Home scenario (inclusive) ({HOME_INCL_RUN_TAG})",
        [
            "Primary scenario for thesis: HOME_MODE=buildings_or_landuse.",
            "Maps show kdist max distance and qK at 1/3/5 km.",
            "Comparison vs conservative scenario is stored in tables/ (if present).",
        ],
    )

    # home cons
    cdir = step1 / f"home_cons__{HOME_CONS_RUN_TAG}"
    copy_if_exists(FIG_DIR / f"{HOME_CONS_RUN_TAG}_FULL_kdist_maxdist_km.png", cdir / "figures" / "FULL_kdist_maxdist_km.png", rows_manifest)
    copy_if_exists(FIG_DIR / f"{HOME_CONS_RUN_TAG}_FULL_qk_r1km.png",          cdir / "figures" / "FULL_qk_r1km.png", rows_manifest)
    copy_if_exists(FIG_DIR / f"{HOME_CONS_RUN_TAG}_FULL_qk_r3km.png",          cdir / "figures" / "FULL_qk_r3km.png", rows_manifest)
    copy_if_exists(FIG_DIR / f"{HOME_CONS_RUN_TAG}_FULL_qk_r5km.png",          cdir / "figures" / "FULL_qk_r5km.png", rows_manifest)

    write_readme(
        cdir,
        f"STEP 1 — Home scenario (conservative) ({HOME_CONS_RUN_TAG})",
        [
            "Sensitivity scenario: HOME_MODE=buildings_only + HOME_MIN_BUILDINGS threshold.",
            "Used to show robustness / alternative definition of residential cells.",
        ],
    )

    # ----------------
    # STEP 6
    # ----------------
    step6 = PACK_DIR / "STEP6" / f"home_incl__{HOME_INCL_RUN_TAG}"
    mkdir(step6)

    copy_glob(OUT_STEP6, f"{HOME_INCL_RUN_TAG}__*bottleneck*.csv", step6 / "tables", rows_manifest)
    copy_glob(OUT_STEP6, f"{HOME_INCL_RUN_TAG}__*problem*.csv",    step6 / "tables", rows_manifest)
    copy_glob(OUT_STEP6, f"{HOME_INCL_RUN_TAG}__*missing_targets*.csv", step6 / "tables", rows_manifest)
    copy_glob(OUT_STEP6, f"{HOME_INCL_RUN_TAG}__*nan_diagnosis*.csv",   step6 / "tables", rows_manifest)
    copy_glob(OUT_STEP6, f"{HOME_INCL_RUN_TAG}__*missing_targets_summary*.csv", step6 / "tables", rows_manifest)
    copy_glob(OUT_STEP6, f"{HOME_INCL_RUN_TAG}__*missing_targets_summary*.md",  step6 / "tables", rows_manifest)

    copy_glob(FIG_DIR, f"{HOME_INCL_RUN_TAG}__STEP6_*.png", step6 / "figures", rows_manifest)

    write_readme(
        step6,
        f"STEP 6 — Diagnostics / problem cells ({HOME_INCL_RUN_TAG})",
        [
            "Bottleneck summary (which category is last to be satisfied).",
            "Problem cells exports (top kdist, low qK, qK NaN analysis).",
            "Missing-target diagnostics by radius + maps.",
        ],
    )

    # ----------------
    # Manifest
    # ----------------
    manifest_path = PACK_DIR / "manifest.csv"
    with open(manifest_path, "w", encoding="utf-8") as f:
        f.write("src,dst\n")
        for a, b in rows_manifest:
            f.write(f"{a},{b}\n")

    print("OK: thesis_pack created at:", PACK_DIR)
    print("Manifest:", manifest_path)

if __name__ == "__main__":
    main()
