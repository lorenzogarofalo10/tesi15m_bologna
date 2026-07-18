# Note metodologiche

## 1. Unità territoriale e crosswalk

L'unità è la provincia/città metropolitana/provincia autonoma nei **confini
correnti (107 unità)**: 14 città metropolitane, le province autonome di Trento e
Bolzano, la Valle d'Aosta e la provincia di Sud Sardegna (ist. 2016) incluse.

I dati ISTAT 41_983 sono per comune con codici del vintage dell'anno di
riferimento. La riaggregazione alle province correnti usa un crosswalk in tre
passi (vedi `code/01_build_panel.py`):

1. codici comunali attivi → provincia corrente (archivio ANPR, stato "A");
2. codici cessati → aggancio tramite **codice catastale** (stabile nei passaggi
   di provincia e nelle ridenominazioni) al record attivo → provincia corrente;
3. residuo (comuni soppressi senza erede omonimo) → prefisso provinciale storico,
   con mappa dedicata per le province sarde riformate (104 Olbia-Tempio→Sassari,
   105 Ogliastra→Nuoro, 106 Medio Campidano e 107 Carbonia-Iglesias→Sud Sardegna).

Con questo schema **zero codici restano non mappati** e i totali nazionali sono
preservati esattamente (controllo bloccante in build). Le fusioni di comuni
intra-provinciali sono irrilevanti al livello provinciale.

## 2. Periodi e mescolanza di annate (dichiarata)

- **Serie incidenti/morti/feriti**: 2001–2024, omogenea (rilevazione ISTAT/ACI
  degli incidenti con lesioni; esclusi i sinistri con soli danni materiali).
- **Cross-section principale: 2023** — tutte le variabili al medesimo anno:
  incidenti 2023, popolazione 1.1.2023, autovetture 2023 (ACI), presenze
  turistiche 2023, reddito disponibile 2023.
- **Panel con denominatori: 2020–2024.** Popolazione al 1° gennaio esatta per
  2020–2023 da tre fonti ISTAT coerenti tra loro (SITUAS, demo.istat,
  bilanci per età); il **2024 è estrapolato** geometricamente dal tasso di
  variazione 2022→2023 (clip ±3%), marcato `pop_stimata=1`; le robustezze senza
  2024 non cambiano i risultati.
- Covariate QDV con anni di riferimento leggermente diversi (occupazione 2024,
  dipendenza anziani 2023, motorizzazione 2022 e 2023): usate solo nella
  cross-section e dichiarate nelle intestazioni delle colonne.
- Il reddito IRPEF MEF (a.i. 2024) è usato come covariata strutturale di
  controllo alternativa; nel modello principale il reddito è il disponibile
  pro capite 2023 (Prometeia via QDV).

## 3. Scelte di modello

- **Poisson pseudo-ML (PPML)** come specificazione principale per i conteggi:
  coerente con dipendenti non negative, gestisce gli zeri (morti in province
  piccole), stime robuste all'eteroschedasticità (HC1); l'OLS sui logaritmi è
  riportato come confronto e dà coefficienti quasi identici per gli incidenti.
  La sovradispersione è affrontata con errori robusti (equivalente in pratica
  a un negative binomial per la stima puntuale PPML, che resta consistente).
- **Letalità** modellata come PPML dei morti con offset log(incidenti):
  equivale a un modello del tasso morti/incidenti.
- **Panel FE**: OLS con dummies provincia e anno (107×5), errori clusterizzati
  per provincia; per i morti PPML con FE. Nel breve periodo la variazione
  within di popolazione/motorizzazione è minima: il panel serve a quantificare
  quanto della varianza è assorbita da caratteristiche permanenti (R² da 0,84
  a 0,996), non a stimare elasticità strutturali.
- **Rischio residuo**: rapporto osservato/atteso e residui standardizzati di
  Pearson dal PPML cross-section; per i morti si usa la media triennale
  2021–23 per ridurre il rumore dei conteggi piccoli.
- **Medie triennali** per morti e letalità in tutte le classifiche (istruzione
  del punto "possibili problemi metodologici"): il rank di Latina è robusto
  (1ª su media triennale, 4ª nel solo 2023).

## 4. Limiti dei dati (sintesi operativa)

1. Autovetture attribuite alla provincia di immatricolazione ≠ traffico
   effettivo; niente veicoli-km provinciali.
2. Traffico di attraversamento e turistico non catturato dai denominatori
   residenti (mitigato controllando per presenze turistiche pro capite).
3. Parco veicolare completo (motocicli, merci) non disponibile nell'ambiente
   di lavoro: l'indicatore per veicolo totale non è stato costruito; quota
   motocicli non disponibile.
4. Rete stradale provinciale (MIT) non accessibile: la densità/superficie e le
   macroaree ne assorbono parte dell'effetto; il residuo di Latina va letto
   anche alla luce della dotazione di statali veloci (Pontina, Appia).
5. Possibile eterogeneità territoriale nella verbalizzazione dei sinistri
   lievi: distorce la frequenza, non la mortalità.
6. Nessuna interpretazione causale: incidenti, parco auto, reddito e densità
   sono co-determinati.
7. Licenza QDV Sole 24 Ore: CC BY-NC 4.0 (uso non commerciale, attribuito).

## 5. Controlli automatici (bloccanti, vedi `qa_log.txt`)

- 107 province in anagrafica, in ogni anno del panel e in ogni covariata;
- zero codici comune non mappati; zero duplicati provincia-anno;
- coerenza incidenti/vittime (feriti≥0; incidenti>0 dove morti+feriti>0);
- **totali nazionali 2019–2024 identici alle pubblicazioni ISTAT** (al singolo
  incidente/morto/ferito);
- popolazione nazionale per anno entro gli intervalli ufficiali;
- cross-check indipendente: (morti+feriti)/1.000 ab. 2023 calcolato dal panel
  vs indicatore «Incidenti stradali» QDV2025 (fonte ISTAT): correlazione
  0,9997, scarto mediano 0,017.
