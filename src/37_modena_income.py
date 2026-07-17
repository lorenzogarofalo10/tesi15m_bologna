"""
37_modena_income.py
-------------------
Assign each Modena electoral section (seggio point) to its CAP and attach
MEF-IRPEF income (avg_reddito_compl, share high/low), mirroring Bologna's
07a/07b2. CAP polygons: OSM boundary=postal_code via Overpass; points not
covered by any polygon get the nearest polygon (few hundred metres cases).

Method: OSM has no boundary=postal_code relations for Modena, so the CAP
is assigned offline from the pbf: every addr:postcode point in
modena.osm.pbf votes, each seggio takes the majority CAP among its
k=25 nearest addressed objects.

Inputs:  data_processed/modena/irpef_modena_clean.csv   (script 07a, F257)
         data_raw/emilia/modena/modena_sezioni_geo.csv
         docker/ors-docker/files/modena.osm.pbf
Output:  data_raw/emilia/modena/modena_sezioni_reddito.csv
"""
import os
from collections import Counter

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data_raw", "emilia", "modena")
PBF = os.path.join(ROOT, "docker", "ors-docker", "files", "modena.osm.pbf")
CAPS = {"41121", "41122", "41123", "41124", "41125", "41126"}
K = 25

from pyrosm import OSM

osm = OSM(PBF)
addr = osm.get_data_by_custom_criteria(
    custom_filter={"addr:postcode": True}, filter_type="keep",
    keep_nodes=True, keep_ways=True, keep_relations=False)
addr = addr[addr["addr:postcode"].isin(CAPS)].copy()
addr = addr.set_geometry(addr.geometry.centroid)
addr["lat"] = addr.geometry.y
addr["lon"] = addr.geometry.x
print(f"{len(addr)} addressed objects with a Modena-city CAP")
print(addr["addr:postcode"].value_counts().sort_index().to_string())

geo = pd.read_csv(os.path.join(RAW, "modena_sezioni_geo.csv"))
alat, alon = addr["lat"].values, addr["lon"].values
acap = addr["addr:postcode"].values


def haversine_km(lat1, lon1, lat2, lon2):
    lat1, lon1 = np.radians(lat1), np.radians(lon1)
    lat2, lon2 = np.radians(lat2), np.radians(lon2)
    a = (np.sin((lat2 - lat1) / 2) ** 2
         + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2)
    return 6371.0 * 2 * np.arcsin(np.sqrt(a))


caps_assigned = []
for la, lo in zip(geo["lat"], geo["lon"]):
    dist = haversine_km(la, lo, alat, alon)
    nn = np.argsort(dist)[:K]
    caps_assigned.append(Counter(acap[nn]).most_common(1)[0][0])
geo["cap"] = caps_assigned
print(geo["cap"].value_counts().sort_index().to_string())

irpef = pd.read_csv(os.path.join(ROOT, "data_processed", "modena",
                                 "irpef_modena_clean.csv"))
irpef["cap"] = irpef["cap"].astype(str).str.zfill(5)
out = geo.merge(irpef[["cap", "avg_reddito_compl", "share_high_income",
                       "share_low_income"]], on="cap", how="left")
out["reddito_k"] = out["avg_reddito_compl"] / 1000.0
assert out["reddito_k"].notna().all(), "unmatched CAP in IRPEF table"
out.to_csv(os.path.join(RAW, "modena_sezioni_reddito.csv"), index=False)
print(out.groupby("cap")["reddito_k"].first().round(2).to_string())
print("saved modena_sezioni_reddito.csv")
