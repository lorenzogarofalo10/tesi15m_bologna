# Step 6 summary by radius — bologna_res9_v1_home_incl

This table summarizes NaN diagnostics for qK at each radius.
In this pipeline, NaN typically means the target set is not coverable within the radius.

| run | radius_km | qk_col | n_qk_nan | reason_no_supply_within_radius | reason_cannot_cover_targets | reason_unexpected_coverable | nearest_missing_target_dist_mean_km | nearest_missing_target_dist_median_km | nearest_missing_target_dist_p75_km | nan_diag_csv | nan_diag_summary_csv | nearest_dist_summary_csv |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bologna_res9_v1_home_incl | 1 | qk_r1km | 296 | 1 | 295 | 0 |  |  |  | outputs_step6/bologna_res9_v1_home_incl__qk_r1km_nan_diagnosis_r1km.csv | outputs_step6/bologna_res9_v1_home_incl__qk_r1km_nan_diagnosis_r1km_summary.csv |  |
| bologna_res9_v1_home_incl | 3 | qk_r3km | 33 | 0 | 33 | 0 |  |  |  | outputs_step6/bologna_res9_v1_home_incl__qk_r3km_nan_diagnosis_r3km.csv | outputs_step6/bologna_res9_v1_home_incl__qk_r3km_nan_diagnosis_r3km_summary.csv | outputs_step6/bologna_res9_v1_home_incl__qk_r3km_missing_targets__nearest_supply_dist_r3km__summary.csv |
| bologna_res9_v1_home_incl | 5 | qk_r5km | 9 | 0 | 9 | 0 |  |  |  | outputs_step6/bologna_res9_v1_home_incl__qk_r5km_nan_diagnosis_r5km.csv | outputs_step6/bologna_res9_v1_home_incl__qk_r5km_nan_diagnosis_r5km_summary.csv |  |


## Linked artifacts

- NaN diagnosis CSVs and summaries are referenced in `nan_diag_csv` and `nan_diag_summary_csv`.
- Nearest-missing-target distance summaries (if computed) are referenced in `nearest_dist_summary_csv`.


---

## Missing targets report (from 06d)

# Missing targets summary — bologna_res9_v1_home_incl

## Inputs
| run | qk_col | radius_km | n_nan_cells_analyzed | input_csv |
| --- | --- | --- | --- | --- |
| bologna_res9_v1_home_incl | qk_r1km | 1.0 | 295 | outputs_step6/bologna_res9_v1_home_incl__qk_r1km_nan_diagnosis_r1km.csv |
| bologna_res9_v1_home_incl | qk_r3km | 3.0 | 33 | outputs_step6/bologna_res9_v1_home_incl__qk_r3km_nan_diagnosis_r3km.csv |
| bologna_res9_v1_home_incl | qk_r5km | 5.0 | 9 | outputs_step6/bologna_res9_v1_home_incl__qk_r5km_nan_diagnosis_r5km.csv |

## Most frequent missing categories (top 15 per radius)

### qk_r1km @ 1.0km

| missing_category | n_cells | share_of_nan_cells_pct | qk_col | radius_km |
| --- | --- | --- | --- | --- |
| Culture | 231 | 78.31 | qk_r1km | 1.0 |
| Daily services | 210 | 71.19 | qk_r1km | 1.0 |
| Healthcare | 182 | 61.69 | qk_r1km | 1.0 |
| Groceries | 180 | 61.02 | qk_r1km | 1.0 |
| Education | 161 | 54.58 | qk_r1km | 1.0 |
| Civic services | 87 | 29.49 | qk_r1km | 1.0 |
| Dining | 50 | 16.95 | qk_r1km | 1.0 |
| Sport & fitness | 44 | 14.92 | qk_r1km | 1.0 |
| Parks & green | 37 | 12.54 | qk_r1km | 1.0 |
| Transport | 11 | 3.73 | qk_r1km | 1.0 |

### qk_r3km @ 3.0km

| missing_category | n_cells | share_of_nan_cells_pct | qk_col | radius_km |
| --- | --- | --- | --- | --- |
| Daily services | 32 | 96.97 | qk_r3km | 3.0 |
| Healthcare | 19 | 57.58 | qk_r3km | 3.0 |
| Education | 9 | 27.27 | qk_r3km | 3.0 |
| Culture | 6 | 18.18 | qk_r3km | 3.0 |
| Groceries | 1 | 3.03 | qk_r3km | 3.0 |

### qk_r5km @ 5.0km

| missing_category | n_cells | share_of_nan_cells_pct | qk_col | radius_km |
| --- | --- | --- | --- | --- |
| Daily services | 9 | 100.0 | qk_r5km | 5.0 |


## Most common missing patterns (top 15 per radius)

### qk_r1km @ 1.0km

| missing_pattern | n_cells | share_of_nan_cells_pct | qk_col | radius_km |
| --- | --- | --- | --- | --- |
| Culture | 49 | 16.61 | qk_r1km | 1.0 |
| Culture + Daily services + Education + Groceries + Healthcare | 27 | 9.15 | qk_r1km | 1.0 |
| Civic services + Culture + Daily services + Education + Groceries + Healthcare | 15 | 5.08 | qk_r1km | 1.0 |
| Civic services + Culture + Daily services + Education + Healthcare | 12 | 4.07 | qk_r1km | 1.0 |
| Culture + Daily services + Groceries + Healthcare | 11 | 3.73 | qk_r1km | 1.0 |
| Daily services + Groceries | 10 | 3.39 | qk_r1km | 1.0 |
| Culture + Daily services + Education + Groceries | 8 | 2.71 | qk_r1km | 1.0 |
| Civic services + Culture + Daily services + Dining + Education + Groceries + Healthcare + Parks & green + Sport & fitness | 7 | 2.37 | qk_r1km | 1.0 |
| Daily services + Groceries + Healthcare | 7 | 2.37 | qk_r1km | 1.0 |
| Culture + Daily services + Dining + Groceries + Healthcare | 7 | 2.37 | qk_r1km | 1.0 |
| Civic services + Daily services + Education + Groceries + Healthcare | 6 | 2.03 | qk_r1km | 1.0 |
| Culture + Daily services + Education + Healthcare | 6 | 2.03 | qk_r1km | 1.0 |
| Culture + Daily services + Groceries | 6 | 2.03 | qk_r1km | 1.0 |
| Civic services + Culture + Daily services + Education + Groceries + Healthcare + Parks & green | 6 | 2.03 | qk_r1km | 1.0 |
| Education | 6 | 2.03 | qk_r1km | 1.0 |

### qk_r3km @ 3.0km

| missing_pattern | n_cells | share_of_nan_cells_pct | qk_col | radius_km |
| --- | --- | --- | --- | --- |
| Daily services | 10 | 30.3 | qk_r3km | 3.0 |
| Daily services + Education + Healthcare | 9 | 27.27 | qk_r3km | 3.0 |
| Daily services + Healthcare | 6 | 18.18 | qk_r3km | 3.0 |
| Culture + Daily services + Healthcare | 3 | 9.09 | qk_r3km | 3.0 |
| Culture + Daily services | 3 | 9.09 | qk_r3km | 3.0 |
| Healthcare | 1 | 3.03 | qk_r3km | 3.0 |
| Daily services + Groceries | 1 | 3.03 | qk_r3km | 3.0 |

### qk_r5km @ 5.0km

| missing_pattern | n_cells | share_of_nan_cells_pct | qk_col | radius_km |
| --- | --- | --- | --- | --- |
| Daily services | 9 | 100.0 | qk_r5km | 5.0 |

