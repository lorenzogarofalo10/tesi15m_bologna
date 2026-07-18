#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
00_download_data.py — acquisizione dati grezzi (idempotente: salta i file gia' presenti).

CONTESTO DI RETE. L'analisi e' stata sviluppata in un ambiente con uscita di rete
limitata ai soli host GitHub: i portali ufficiali (esploradati.istat.it, opv.aci.it,
demo.istat.it, dati.mit.gov.it) non erano raggiungibili direttamente. I dati sono
quindi stati scaricati da MIRROR PUBBLICI su GitHub delle fonti ufficiali e
VALIDATI sui totali pubblicati da ISTAT (vedi 01_build_panel.py, che interrompe
la build se i totali nazionali 2019-2024 non coincidono al singolo incidente).
Chi riproduce l'analisi con rete piena puo' sostituire i mirror con le fonti
primarie indicate accanto a ciascun file.

FILE / FONTE PRIMARIA / MIRROR USATO (accesso: luglio 2026)

1. istat_41_983_incidenti_morti_feriti_comuni_2001_2024.csv.gz
   Fonte primaria: ISTAT, dataset SDMX 41_983 "Incidenti, morti e feriti - comuni"
     https://esploradati.istat.it/SDMXWS/rest/data/41_983 (formato SDMX-CSV)
   Mirror: https://raw.githubusercontent.com/MatteoAzze/Capstone-Incidenti-Stradali/main/Capstone%20Incidenti.zip
     (file Data/raw/incidenti_istat.csv, export integrale del dataset, poi gzip)

2. istat_situas_comuni_superficie_popolazione_2020.csv
   Fonte primaria: ISTAT SITUAS, "Principali statistiche geografiche sui comuni"
   Mirror: stesso archivio zip del punto 1 (file "Popolazione Situas.csv")

3. anpr_archivio_comuni.csv
   Fonte: Ministero dell'Interno / ANPR (archivio storico dei comuni)
   https://raw.githubusercontent.com/italia/anpr/master/src/archivi/ANPR_archivio_comuni.csv

4. opendatasicilia_popolazione_2021.csv
   Fonte primaria: ISTAT demo.istat.it, popolazione residente 1.1.2021 per comune
   Mirror: https://raw.githubusercontent.com/opendatasicilia/comuni-italiani/main/dati/popolazione_2021.csv

5. italy_geopop_*_italy_pop.feather, italy_geopop_*_italy_provinces.feather
   Fonte primaria: ISTAT, popolazione residente per eta' al 1.1.2022 e 1.1.2023
   Mirror: pacchetto PyPI "italy-geopop" (dati inclusi nel pacchetto)

6. 202*_QDV*_001.csv
   Fonte: Il Sole 24 Ore, "Qualita' della vita" open data (licenza CC BY-NC 4.0);
   fonti originali degli indicatori usati: ACI/ISTAT (tasso di motorizzazione),
   ISTAT (presenze turistiche, densita', dipendenza anziani, occupazione),
   Prometeia/Istituto Tagliacarne (reddito disponibile, valore aggiunto)
   https://raw.githubusercontent.com/IlSole24ORE/QDV{2020..2025}/main/<file>.csv

7. mef_irpef_comuni.csv
   Fonte: MEF - Dipartimento Finanze, "Redditi e principali variabili IRPEF su base
   comunale", anno d'imposta 2024 (file gia' presente nel repository della tesi)

8. openpolis_limits_IT_provinces.geojson
   Fonte: OpenPolis geojson-italy (confini provinciali ISTAT)
   https://raw.githubusercontent.com/openpolis/geojson-italy/master/geojson/limits_IT_provinces.geojson
"""
import gzip
import io
import os
import shutil
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data_raw")
os.makedirs(RAW, exist_ok=True)

URLS = {
    "anpr_archivio_comuni.csv":
        "https://raw.githubusercontent.com/italia/anpr/master/src/archivi/ANPR_archivio_comuni.csv",
    "opendatasicilia_popolazione_2021.csv":
        "https://raw.githubusercontent.com/opendatasicilia/comuni-italiani/main/dati/popolazione_2021.csv",
    "openpolis_limits_IT_provinces.geojson":
        "https://raw.githubusercontent.com/openpolis/geojson-italy/master/geojson/limits_IT_provinces.geojson",
    "20201214_QDV2020_001.csv":
        "https://raw.githubusercontent.com/IlSole24ORE/QDV2020/main/20201214_QDV2020_001.csv",
    "20211213_QDV2021_001.csv":
        "https://raw.githubusercontent.com/IlSole24ORE/QDV2021/main/20211213_QDV2021_001.csv",
    "20221213_QDV2022_001.csv":
        "https://raw.githubusercontent.com/IlSole24ORE/QDV2022/main/20221213_QDV2022_001.csv",
    "20231204_QDV2023_001.csv":
        "https://raw.githubusercontent.com/IlSole24ORE/QDV2023/main/20231204_QDV2023_001.csv",
    "20241216_QDV2024_001.csv":
        "https://raw.githubusercontent.com/IlSole24ORE/QDV2024/main/20241216_QDV2024_001.csv",
    "20251201_QDV2025_001.csv":
        "https://raw.githubusercontent.com/IlSole24ORE/QDV2025/main/20251201_QDV2025_001.csv",
}
CAPSTONE_ZIP = ("https://raw.githubusercontent.com/MatteoAzze/Capstone-Incidenti-Stradali/"
                "main/Capstone%20Incidenti.zip")


def fetch(url, dest):
    if os.path.exists(dest):
        print("skip (esiste):", os.path.basename(dest))
        return
    print("download:", url)
    with urllib.request.urlopen(url, timeout=300) as r, open(dest, "wb") as f:
        shutil.copyfileobj(r, f)


def main():
    for fname, url in URLS.items():
        fetch(url, os.path.join(RAW, fname))

    inc_gz = os.path.join(RAW, "istat_41_983_incidenti_morti_feriti_comuni_2001_2024.csv.gz")
    situas = os.path.join(RAW, "istat_situas_comuni_superficie_popolazione_2020.csv")
    if not (os.path.exists(inc_gz) and os.path.exists(situas)):
        print("download archivio incidenti (36 MB):", CAPSTONE_ZIP)
        with urllib.request.urlopen(CAPSTONE_ZIP, timeout=600) as r:
            zf = zipfile.ZipFile(io.BytesIO(r.read()))
        with zf.open("Capstone Incidenti/Data/raw/incidenti_istat.csv") as src, \
                gzip.open(inc_gz, "wb", compresslevel=9) as dst:
            shutil.copyfileobj(src, dst)
        with zf.open("Capstone Incidenti/Data/raw/Popolazione Situas.csv") as src, \
                open(situas, "wb") as dst:
            shutil.copyfileobj(src, dst)

    # dati italy-geopop dal pacchetto PyPI (pip install italy-geopop)
    try:
        import italy_geopop
        p = os.path.dirname(italy_geopop.__file__)
        for y in (2022, 2023):
            for kind in ("italy_pop", "italy_provinces"):
                src = os.path.join(p, "data", f"{y}_{kind}.feather")
                dst = os.path.join(RAW, f"italy_geopop_{y}_{kind}.feather")
                if not os.path.exists(dst):
                    shutil.copy(src, dst)
    except ImportError:
        print("NOTA: pip install italy-geopop per i file di popolazione 2022-23")

    # IRPEF MEF: presente nella root del repository della tesi
    irpef_src = os.path.join(os.path.dirname(ROOT),
                             "Redditi_e_principali_variabili_IRPEF_su_base_comunale_CSV_2024.csv")
    irpef_dst = os.path.join(RAW, "mef_irpef_comuni.csv")
    if not os.path.exists(irpef_dst) and os.path.exists(irpef_src):
        shutil.copy(irpef_src, irpef_dst)
    print("Download completato.")


if __name__ == "__main__":
    main()
