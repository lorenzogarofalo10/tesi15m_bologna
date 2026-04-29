import geopandas as gpd
import pandas as pd

GPKG_CELLS = "data_processed/bologna_h3_cells.gpkg"
KDIST = "data_processed/bologna_kdist.parquet"
SENS = "data_processed/bologna_kfreqproxy_radius_sensitivity.parquet"
OUT_GPKG = "data_processed/bologna_results_h3.gpkg"

cells = gpd.read_file(GPKG_CELLS)

kdist = pd.read_parquet(KDIST)
sens = pd.read_parquet(SENS)

df = cells.merge(kdist, on="h3", how="left").merge(sens, on="h3", how="left")

# salva layer unico
df.to_file(OUT_GPKG, layer="results", driver="GPKG")
print(f"Saved -> {OUT_GPKG} (layer: results)")
print(df.columns)
