# Incidenti stradali nelle province italiane — analisi riproducibile

Analisi provinciale (107 province, confini correnti) degli incidenti stradali con
lesioni a persone: frequenza, esposizione, gravità e rischio residuo condizionale,
con focus sul caso **Latina**. Periodo: 2001–2024 (serie incidenti), cross-section
principale 2023, panel con denominatori 2020–2024.

## Deliverable

| File | Contenuto |
|---|---|
| `report/report_incidenti_province_italiane.pdf` | Report finale, 4 pagine A4 |
| `data_processed/provincial_road_safety_panel.csv` | Panel provincia × anno 2001–2024 (2.568 righe) |
| `tables/classifica_province.xlsx` | Classifica completa 107 province + residui + panel |
| `data_processed/crosswalk_comuni_province.csv` | Crosswalk codici comune storici → provincia corrente |
| `data_processed/qa_log.txt` | Log dei controlli automatici della build |
| `methodological_notes.md` | Note metodologiche dettagliate |

## Riproduzione

```bash
pip install pandas numpy statsmodels matplotlib openpyxl xlsxwriter italy-geopop
python3 code/00_download_data.py   # idempotente; i dati grezzi sono gia' in data_raw/
python3 code/01_build_panel.py     # crosswalk + panel + controlli automatici (blocca se falliscono)
python3 code/02_analysis.py        # descrittive, modelli, residui, robustezze
python3 code/03_figures.py         # 4 figure SVG
python3 code/04_report.py          # PDF via Chromium headless (path in script)
python3 code/05_make_xlsx.py       # classifica completa in XLSX
```

Il PDF richiede un binario Chromium/Chrome (`--headless --print-to-pdf`); nel
container usato è `/opt/pw-browsers/chromium` (adattare il path in `04_report.py`).
Nessun file di dati viene modificato manualmente in alcun passaggio.

## Fonti (accesso: luglio 2026)

| Dato | Fonte primaria | Come acquisito |
|---|---|---|
| Incidenti, morti, feriti per comune 2001–2024 | ISTAT, dataset SDMX **41_983** «Incidenti, morti e feriti – comuni» (esploradati.istat.it) | Mirror pubblico GitHub dell'export SDMX integrale, **validato**: i totali nazionali 2019–2024 coincidono esattamente con i report ISTAT (es. 2023: 166.525 incidenti, 3.039 morti, 224.634 feriti) |
| Superficie e popolazione 2020 per comune | ISTAT SITUAS | Mirror (stesso archivio) |
| Popolazione 1.1.2021 per comune | ISTAT demo.istat.it | Mirror opendatasicilia/comuni-italiani |
| Popolazione per età 1.1.2022 e 1.1.2023 | ISTAT | Pacchetto PyPI `italy-geopop` |
| Tasso di motorizzazione 2022–2023 (auto/100 ab.) | **ACI/ISTAT** | Il Sole 24 Ore, open data «Qualità della vita» 2024–2025 (CC BY-NC 4.0) |
| Presenze turistiche 2023, reddito disponibile, valore aggiunto, occupazione, indice dipendenza anziani | ISTAT / Prometeia / Tagliacarne | Il Sole 24 Ore QDV (c.s.) |
| Redditi IRPEF per comune (a.i. 2024) | MEF – Dipartimento Finanze | File CSV ufficiale (nel repo della tesi) |
| Archivio storico comuni (crosswalk) | Ministero dell'Interno / ANPR | github.com/italia/anpr |
| Confini provinciali | ISTAT via OpenPolis geojson-italy | GitHub |

URL puntuali in `code/00_download_data.py`. **Nota di contesto**: l'ambiente di
esecuzione aveva rete limitata ai soli host GitHub; i portali ufficiali non erano
raggiungibili direttamente. Tutti i mirror sono copie non modificate di dati
ufficiali e la pipeline verifica i totali contro le pubblicazioni ISTAT prima di
proseguire (vedi `data_processed/qa_log.txt`).

## Struttura

```
road_safety_provinces/
├── data_raw/          dati grezzi (mai modificati)
├── data_processed/    panel, crosswalk, qa_log
├── code/              00_download → 05_xlsx (pipeline ordinata)
├── output/            results.json (numeri citati nel report)
├── figures/           4 figure SVG (+ PNG di anteprima)
├── tables/            tabelle CSV + classifica_province.xlsx
└── report/            HTML sorgente + PDF finale
```

## Risultato principale

Latina è **34ª/107** per incidenti per abitante e **43ª** per incidenti per
autovettura, ma **1ª** per morti per abitante (media 2021–23) e **1ª** per eccesso
di mortalità rispetto al previsto dato popolazione, motorizzazione, turismo,
densità, reddito e macroarea (**+57%**, residuo standardizzato 3,4). Il problema
di Latina è la **gravità** degli incidenti, non la loro frequenza.
