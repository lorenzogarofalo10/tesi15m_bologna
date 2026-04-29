# Step 6.1 — Missing targets focus (bologna_res9_v1_home_incl)

Supply run: `bologna_res9_15min_v1`

## Overview

| run | supply_run | qk_col | radius_km | n_nan_cells_total | input_csv |
| --- | --- | --- | --- | --- | --- |
| bologna_res9_v1_home_incl | bologna_res9_15min_v1 | qk_r3km | 3.0 | 33 | outputs_step6/bologna_res9_v1_home_incl__qk_r3km_nan_diagnosis_r3km.csv |
| bologna_res9_v1_home_incl | bologna_res9_15min_v1 | qk_r5km | 5.0 | 9 | outputs_step6/bologna_res9_v1_home_incl__qk_r5km_nan_diagnosis_r5km.csv |


## qk_r3km @ 3.0 km — missing targets among NaN cells (cannot-cover)

### Missing categories (top 15)

| missing_category | n_cells | share_pct | n_supply_cells_with_cat_global | share_supply_cells_global_pct |
| --- | --- | --- | --- | --- |
| Daily services | 32 | 96.97 | 213 | 25.69 |
| Healthcare | 19 | 57.58 | 163 | 19.66 |
| Education | 9 | 27.27 | 140 | 16.89 |
| Culture | 6 | 18.18 | 106 | 12.79 |
| Groceries | 1 | 3.03 | 192 | 23.16 |

### Missing patterns (top 15)

| missing_pattern | n_cells | share_pct |
| --- | --- | --- |
| Daily services | 10 | 30.3 |
| Daily services + Education + Healthcare | 9 | 27.27 |
| Daily services + Healthcare | 6 | 18.18 |
| Culture + Daily services + Healthcare | 3 | 9.09 |
| Culture + Daily services | 3 | 9.09 |
| Healthcare | 1 | 3.03 |
| Daily services + Groceries | 1 | 3.03 |


## qk_r5km @ 5.0 km — missing targets among NaN cells (cannot-cover)

### Missing categories (top 15)

| missing_category | n_cells | share_pct | n_supply_cells_with_cat_global | share_supply_cells_global_pct |
| --- | --- | --- | --- | --- |
| Daily services | 9 | 100.0 | 213 | 25.69 |

### Missing patterns (top 15)

| missing_pattern | n_cells | share_pct |
| --- | --- | --- |
| Daily services | 9 | 100.0 |

