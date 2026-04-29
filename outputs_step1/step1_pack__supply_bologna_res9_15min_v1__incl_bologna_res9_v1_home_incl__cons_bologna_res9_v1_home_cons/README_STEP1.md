# Step 1 — Thesis Pack

This folder aggregates the key deliverables for **Step 1**:
- **Supply data quality / coverage** (categories + POI density)
- **Home definition scenarios** (inclusive vs conservative)
- **Accessibility outputs**: Kdist and qK maps

## Run tags used
- Supply (stable): `bologna_res9_15min_v1`
- Home (main): `bologna_res9_v1_home_incl`
- Home (sensitivity): `bologna_res9_v1_home_cons`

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
