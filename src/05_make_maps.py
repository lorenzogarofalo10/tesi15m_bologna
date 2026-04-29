import os
import numpy as np
import geopandas as gpd
import matplotlib.pyplot as plt

# per mappe interattive
import folium
from branca.colormap import linear

IN_GPKG = "data_processed/bologna_results_h3_clean.gpkg"
LAYER = "results"
OUT_DIR = "figures"
os.makedirs(OUT_DIR, exist_ok=True)

gdf = gpd.read_file(IN_GPKG, layer=LAYER)

# assicurati CRS WGS84 per folium
if gdf.crs is None:
    gdf = gdf.set_crs("EPSG:4326")
else:
    gdf = gdf.to_crs("EPSG:4326")

# centro mappa
centroid = gdf.union_all().centroid
center = [centroid.y, centroid.x]

def save_folium_choropleth(gdf, col, out_html, caption, quantiles=True, clip_zeros=False):
    data = gdf[[col, "geometry"]].copy()

    # gestisci NaN
    data = data.dropna(subset=[col]).copy()

    vals = data[col].astype(float).values
    if clip_zeros:
        # utile per qK: se vuoi comprimere i molti zeri
        vals_nonzero = vals[vals > 0]
        vmin = float(np.min(vals_nonzero)) if len(vals_nonzero) else 0.0
        vmax = float(np.max(vals_nonzero)) if len(vals_nonzero) else 1.0
    else:
        vmin, vmax = float(np.min(vals)), float(np.max(vals))

    # colormap
    cmap = linear.YlGnBu_09.scale(vmin, vmax)
    cmap.caption = caption

    m = folium.Map(location=center, zoom_start=12, tiles="cartodbpositron")

    def style_fn(feat):
        v = feat["properties"].get(col)
        if v is None:
            return {"fillOpacity": 0, "weight": 0}
        try:
            v = float(v)
        except Exception:
            return {"fillOpacity": 0, "weight": 0}

        # se clip_zeros: metti i veri zero in grigio chiaro
        if clip_zeros and v == 0:
            return {"fillColor": "#dddddd", "color": "#666666", "weight": 0.2, "fillOpacity": 0.4}

        return {"fillColor": cmap(v), "color": "#444444", "weight": 0.2, "fillOpacity": 0.7}

    folium.GeoJson(
        data,
        name=col,
        style_function=style_fn,
        tooltip=folium.GeoJsonTooltip(fields=[col], aliases=[col]),
    ).add_to(m)

    cmap.add_to(m)
    folium.LayerControl().add_to(m)
    m.save(out_html)
    print(f"Saved HTML -> {out_html}")

def save_static_map(gdf, col, out_png, title, bins=7, log=False):
    data = gdf[[col, "geometry"]].copy()
    # project in metri per plot migliore
    data = data.to_crs(epsg=32632)

    vals = data[col].astype(float)
    if log:
        vals = np.log1p(vals.clip(lower=0))
        data[col] = vals

    # dropna
    data = data.dropna(subset=[col])

    fig, ax = plt.subplots(figsize=(8, 8))
    data.plot(
        column=col,
        ax=ax,
        legend=True,
        scheme="quantiles",
        k=bins,
        linewidth=0.1,
    )
    ax.set_title(title)
    ax.set_axis_off()
    plt.tight_layout()
    plt.savefig(out_png, dpi=300)
    plt.close(fig)
    print(f"Saved PNG -> {out_png}")

# --- 1) Kdist (km)
save_folium_choropleth(
    gdf, "kdist_maxdist_km",
    os.path.join(OUT_DIR, "map_kdist_maxdist_km.html"),
    caption="Kdist: max distance to cover all categories (km)"
)
save_static_map(
    gdf, "kdist_maxdist_km",
    os.path.join(OUT_DIR, "map_kdist_maxdist_km.png"),
    title="Kdist: max distance to cover all categories (km)"
)

# --- 2) qK @ 1km (molti zeri -> clip_zeros=True)
save_folium_choropleth(
    gdf, "qk_r1km",
    os.path.join(OUT_DIR, "map_qk_r1km.html"),
    caption="qK (Jaccard) within 1 km",
    clip_zeros=True
)
save_static_map(
    gdf, "qk_r1km",
    os.path.join(OUT_DIR, "map_qk_r1km.png"),
    title="qK (Jaccard) within 1 km"
)

# --- 3) qK @ 3km
save_folium_choropleth(
    gdf, "qk_r3km",
    os.path.join(OUT_DIR, "map_qk_r3km.html"),
    caption="qK (Jaccard) within 3 km",
    clip_zeros=True
)
save_static_map(
    gdf, "qk_r3km",
    os.path.join(OUT_DIR, "map_qk_r3km.png"),
    title="qK (Jaccard) within 3 km"
)

# --- Distribuzioni (istogrammi)
def hist(col, out_png, title):
    vals = gdf[col].dropna().astype(float).values
    fig, ax = plt.subplots(figsize=(7,4))
    ax.hist(vals, bins=40)
    ax.set_title(title)
    ax.set_xlabel(col)
    ax.set_ylabel("count")
    plt.tight_layout()
    plt.savefig(out_png, dpi=300)
    plt.close(fig)
    print(f"Saved PNG -> {out_png}")

hist("kdist_maxdist_km", os.path.join(OUT_DIR, "hist_kdist_maxdist_km.png"), "Distribution of Kdist max distance (km)")
hist("qk_r1km", os.path.join(OUT_DIR, "hist_qk_r1km.png"), "Distribution of qK within 1 km")
hist("qk_r3km", os.path.join(OUT_DIR, "hist_qk_r3km.png"), "Distribution of qK within 3 km")

print("All done. Open the HTML files in your browser, and use PNGs in your thesis.")
