# Confronto inter-città: fattibilità (memo, luglio 2026)

Obiettivo: replicare il gradiente accessibilità→voto (script 30–32) in una
seconda città per capire se il pattern bolognese — gradiente stabile dal 1999,
raddoppio del gradiente della destra radicale post-2021 — è (a) generale nelle
grandi città del Nord, (b) specifico dei luoghi dove la "città dei 15 minuti"
è diventata agenda politica.

## Disegno

Due comparatori con ruoli diversi:

| Città | Ruolo | 15MC come agenda | Dati elettorali per sezione |
|---|---|---|---|
| **Milano** | secondo "trattato" (test di generalità) | sì — "città a 15 minuti" di Sala, 2020–21, Piazze Aperte | eccellente: 1979–2024 |
| **Torino** | controllo (test di specificità) | no (agenda debole/assente nel periodo) | buono ma meno profondo |

Se il salto post-2021 del gradiente radicale compare a Bologna e Milano ma non
a Torino, la lettura "salience della 15-minute city" si rafforza; se compare
ovunque è un trend nazionale (FdI-izzazione delle periferie) e va
reinterpretato.

## Milano — stato dei dati (verificato via API, campioni scaricati)

Portale: dati.comune.milano.it (CKAN). ~323 dataset elettorali.

- **Voti di lista per sezione**: europee 1979, 1984, 1989, 1994, 1999, 2004,
  2009, 2014, 2019, 2024 (`ds1124…ds1194`, `ds2747`); politiche camera 1979,
  1983, 1987, 1992, 1996, 2001, … 2022; comunali 1993–2021. Serie europee
  ininterrotta di 10 elezioni — meglio di Bologna (dove manca EU2004).
- **Formato**: lungo e uniforme (`Sezione;Municipio;Lista;Voti`), un file per
  elezione. ~1.248 sezioni nel 2024. Attenzione: alcuni CSV vecchi sono ZIP
  mascherati (estensione .csv) e encoding latin-1.
- **Crosswalk geografico**: `ds2741` abbinamenti civici→sezione 2024 (51k
  civici, 1.238 sezioni, scaricato e validato); "stradario" per le
  consultazioni 2004/2009/2014 (`ds1098/1108/1116`) → il crosswalk storico
  esiste anche per gli anni intermedi. Shapefile sezioni: repo
  gabrielepinto/dati-sezioni-elettorali (Milano inclusa).
- Campioni validati in `data_raw/milano/elezioni/`: EU2019 (1.247 sezioni,
  574k voti), EU2024 (1.248 sezioni, 505k voti), civici 2024.

## Torino — stato dei dati (probe superficiale)

Portale aperTO + elezioni.comune.torino.it (xls/csv per sezione, 919 sezioni);
dataset "associazione indirizzi e seggi elettorali" per il crosswalk. La
profondità storica dell'archivio machine-readable va verificata (le pagine
risultati coprono almeno 2016+; per gli anni '90–2000 probabilmente serve
scraping di elezionistorico.interno.gov.it, che però è per sezione solo in
parte).

## Cosa serve oltre ai voti: l'accessibilità

Il collo di bottiglia non sono i dati elettorali ma **replicare tmin_walk**:

1. OSM pbf: Milano è in `nord-ovest-latest.osm.pbf` (Geofabrik), ~2 GB — la
   pipeline attuale usa `nord-est` per Bologna. Torino idem (nord-ovest).
2. Rerun della pipeline H3 + ORS locale (docker già in `docker/`) con un
   `config_milano.py` (bbox, taxonomy invariata). Stima: ore di calcolo, non
   giorni; ORS regge una città alla volta.
3. Controlli: redditi IRPEF per CAP/zona (MEF, disponibili per tutti i
   comuni), densità (ISTAT sezioni di censimento), pendenza (DEM), quota 65+.
   Tutto replicabile con le stesse fonti nazionali già usate per Bologna.

## Rischi noti (lezioni da Bologna)

- **Rinumerazione sezioni**: a Bologna il merge per ID è valido solo dal 1999
  (rinumerazione 1996→99, corr .12 attraverso il break). PRIMA di usare la
  serie milanese occorre il test di stabilità: correlazione della quota PD per
  sezione tra elezioni adiacenti lungo tutta la serie 1979–2024; dove crolla,
  si aggrega (i file milanesi hanno `Municipio`; il vecchio stradario permette
  ricostruzioni più fini).
- Il numero di sezioni Milano è cresciuto/calato nel tempo (attorno a
  1.240–1.600): attendersi almeno un break.
- Percentuali/denominatori: usare sempre somma voti di lista come denominatore
  (come negli script Bologna), mai i campi percentuale precalcolati.

## Test di stabilità ID sezione — ESEGUITO (script 33, luglio 2026)

Serie completa scaricata: 34 file in `data_raw/milano/elezioni/` (10 europee
1979–2024, 12 politiche camera 1979–2022, 10 comunali consiglio 1980–2021,
10 regionali 1980–2023). Formato uniforme `Sezione;Lista;Voti`.

Metodo: quota per sezione di più famiglie-tracciante (PCI→PDS→DS→PD, Lega,
M5S, FI/PdL, MSI/AN/FdI, DC, PSI), correlazione tra elezioni consecutive,
statistica = MAX tra le famiglie. Il max è essenziale: il solo lignaggio PD
dà r=0.14 su reg2013→eu2014 (boom Renzi = riallineamento politico genuino)
mentre M5S dà 0.85 sulla stessa coppia.

Risultati (`outputs_step8/step_MILANO_stability.csv`):
- **1979–1997**: vecchia numerazione (~2.160→2.086 sezioni), internamente
  stabilissima (max_r 0.76–0.99), ma NON mappabile su oggi (r con EU2024
  ≈ −0.12…0.17).
- **1997→1999: rinumerazione** (2.086→1.250 sezioni, r=0.60 attraverso il
  break) — stesso fenomeno di Bologna (lì 1996→99, 693→452).
- **1999–2024**: nessun altro break netto; max_r consecutive 0.6–0.95.
  La mappabilità su EU2024 cresce gradualmente (0.25 nel 1999 → 0.62–0.80
  dal 2013): deriva incrementale (micro-risezionamenti) + riallineamento,
  non rotture. Merge per ID: credibile dal 1999, robusto dal 2013; da
  validare con gli stradari 2004/2009/2014 (`ds1098/1108/1116`).

Nota tecnica: i CSV pre-2021 sono ZIP con estensione .csv, encoding latin-1.

## Città emiliane come controlli — RICOGNIZIONE ESEGUITA (luglio 2026)

Modena, Reggio Emilia e Parma sono controlli migliori di Milano/Torino:
stessa subcultura politica di Bologna, dimensione media, densità più
comparabile, agenda 15MC debole o assente nel periodo. Milano inoltre è a sua
volta "trattata" (agenda Sala) e più densa/accessibile — utile come secondo
trattato, non come controllo.

| Città | Per sezione | Formato | Crosswalk | Post-2021 |
|---|---|---|---|---|
| **Modena** | 16 elezioni 2008–2024, ~190 sez. | CSV via GeoServer WFS, wide, **geometria POINT inclusa** | indirizzario sezioni (range civici per via, scaricato) | ✓ POL2022, EU2024, COM2024, REG2024 |
| **Parma** | 1996–2022 | Excel, sito elezioni.comune.parma.it | da verificare | ✓ AMM2022 (EU2024 da verificare) |
| **Reggio E.** | solo 2014–2020 | CSV CKAN | dataset sezioni (indirizzi) | ✗ nulla dopo il 2020 sul portale |

**Raccomandazione**: Modena come controllo primario (serie completa
2008–2024 a cavallo del 2021, geometria già inclusa, portale CKAN+WFS
scriptabile — campioni validati in `data_raw/emilia/modena/`); Parma come
controllo secondario/profondità storica (per sezione dal 1996, ma file
Excel da parsare e portale ASP.NET). Reggio inutilizzabile per il pre/post
senza una richiesta dati al servizio elettorale (mancano 2022–2024).

Nota Modena: coordinate in Gauss-Boaga/Monte Mario (EPSG:3003 circa,
x≈1.65M) — riproiettare. URL WFS con `outputformat=csv`; il layer affluenze
usa `CQL_FILTER=COD_ELEZIONE='...'`.

L'accessibilità per Modena/Parma richiede lo stesso rerun della pipeline dei
casi Milano/Torino, ma su città più piccole (calcolo molto più leggero);
Modena è nel pbf nord-est già in `data_raw/`, come Bologna.

## Modena — PIPELINE COMPLETA ESEGUITA (script 34-36, luglio 2026)

- Panel 15 elezioni 2008–2024 × ~190 sezioni (`modena_panel.csv`), stesse
  definizioni lineage di Bologna. EU2014 indisponibile: il layer del portale
  è un duplicato del 2009 (verificato: totali identici) — segnalabile al
  Comune. Stabilità ID sezioni: max_r 0.86–0.97 su tutta la serie, nessuna
  rinumerazione.
- Accessibilità: ORS dedicato (porta 8081, `docker-compose-ors-modena.yml`,
  grafo da `modena.osm.pbf` ritagliato dal nord-est). POI dal pbf con la
  taxonomy Bologna (8.001 POI). `tmin_walk` per seggio = max sulle 10
  categorie essenziali del tempo a piedi al più vicino (MVP: origini =
  punti seggio, verde come centroidi — non area). Mediana 12.2 min,
  63% sezioni ≤15 min, bottleneck tipico Culture.
- **Risultato (diff-in-diff del gradiente, preliminare)**: a Modena il
  gradiente destra radicale è stabile (~+0.07–0.13 pp/min) e NON salta dopo
  il 2021: Δpost=+0.031, p=0.18 (`step_MODENA_prepost.csv`). A Bologna:
  Δpost=+0.101, p=0.005. Il salto bolognese non è un trend regionale/nazionale
  delle periferie emiliane — coerente con la lettura salience 15MC.
  PD Modena: gradiente si ATTENUA post-2021 (+0.081, p=0.01 verso zero).
  Caveat: controlli preliminari (dist centro + log elettori; manca reddito),
  SE HC1/cluster-sezione, tmin a punto-seggio.

## Reddito IRPEF Modena + triple-diff (script 37-38, luglio 2026)

- Reddito: MEF sub-comunale filtrato a F257 (6 CAP, `07a` riusato via env);
  seggio→CAP assegnato offline dal pbf (majority vote dei 25 addr:postcode
  più vicini — OSM non ha poligoni postal_code per Modena). Col reddito nel
  set di controlli il risultato Modena regge: Δpost destra radicale +0.029,
  p=0.21.
- **Triple-diff** (`step_TRIPLEDIFF.csv`): 9 elezioni same-day in entrambe
  le città (POL 08/13/18/22, EU 09/19/24, REG 20/24), FE elezione×città,
  controlli reddito+dist ×città×post, cluster per sezione. Il tmin ha scale
  diverse (BO: media H3 per sezione; MO: punto-seggio, coda grassa del
  forese), quindi tre scale:
  | outcome | minuti | rango pct | z within-city |
  |---|---|---|---|
  | destra radicale (β₄) | +0.106, p=.011 | +4.06 pp, p=.003 | +0.05, n.s. |
  | PD | −0.052, n.s. | −1.01, n.s. | −1.03, p=.015 |
  | affluenza | −0.007, n.s. | −3.74, p=.005 | n.s. |
  Lettura onesta: il rafforzamento post-2021 del gradiente radicale è
  maggiore a Bologna in 2 scale su 3 (minuti e rango); la z è dominata dalla
  deriva nazionale visibile anche a Modena (Δpost_MO +0.05/min, p≈.04).
  In più, post-2021 il gradiente di AFFLUENZA si fa relativamente più
  negativo a Bologna (rango, p=.005): smobilitazione relativa delle sezioni
  meno accessibili — coerente col segnale del referendum 2025.

### Simmetrizzazione della misura (script 39-40) — RISULTATO FINALE

Il triple-diff baseline confronta misure asimmetriche (BO=media H3,
MO=punto seggio). Due fix:
- `39_bologna_seggio_tmin.py`: tmin BO ricalcolato a punto-seggio (81
  plessi→437 sezioni, ORS 8080, POI della tesi; mediana 8.0 min, 87% c15;
  corr 0.50 con la misura H3 — caveat: i seggi sono scuole, t_Education≈0).
- `40_modena_tmin_h3.py`: tmin MO alzato allo standard H3 — indirizzi OSM
  (via+civico) → sezione via indirizzario ufficiale (match vie 46%, 79k
  indirizzi), snap a 2.032 celle H3 res9, tmin per cella via ORS, media
  pesata per indirizzi per sezione (mediana 18.6 min; corr 0.85 col seggio).

Tre varianti in `step_TRIPLEDIFF.csv` (β₄ = tmin×post×BO, destra radicale):
| variante | minuti | rango | z |
|---|---|---|---|
| baseline (BO H3, MO seggio) | +0.106 p=.011 | +4.06 p=.003 | n.s. |
| symmetric-low (entrambe seggio) | n.s. | n.s. | −0.80 p=.049 |
| **symmetric-high (entrambe H3)** | **+0.146 p=.0002** | **+3.30 p=.001** | **+0.67 p=.025** |

Con la misura di qualità più alta e simmetrica il risultato è robusto su
TUTTE le scale; la variante low (entrambe le misure degradate) è nulla —
pattern classico da errore di misura attenuante. Con la misura H3, Modena
diventa un controllo perfetto: pooled Modena-only β_pre=+0.009,
Δpost=−0.008, p=.68 (destra radicale); piatto anche PD e affluenza.
Il finding affluenza (rango, baseline) NON sopravvive alla simmetrizzazione
→ da trattare come suggestivo, non headline. Destra larga: nulla ovunque
(conferma ricomposizione interna alla destra, non crescita).

## Milano come secondo trattato — ESEGUITO (script 42-45, luglio 2026)

- Panel 23 elezioni 1999-2024 × ~1.250 sezioni (`42_milano_panel.py`),
  classificazione per famiglia con audit stampato; PD non identificabile a
  REG2000 (lista unica "Centro Sinistra" → NaN); 2004-06 lignaggio PD =
  liste Ulivo (più largo del DS-only bolognese, flag).
- Accessibilità (`43_milano_tmin_h3.py`): civici georeferenziati UFFICIALI
  (ds634, 65k civici WGS84) → join esatto su CODICE_VIA+numero col
  crosswalk civici→sezione (35k matched, 69%, 1.225 sezioni) → 1.330 celle
  H3 → ORS Milano (:8082, pbf nord-ovest ritagliato). Mediana 7.3 min,
  93% sezioni ≤15' (la città più accessibile delle tre). Lezione ORS: su
  grafi densi le destinazioni del matrix vanno selezionate PER CHUNK di
  origini (solo vicine), altrimenti si supera maximum_visited_nodes.
- Reddito: MEF F205, 38 CAP (range 20.6k-94.7k€), match 98.7%.
- **Gradiente Milano** (`44`): pre-2021 ≈ 0 (−0.026, n.s.); post-2021
  Δ=+0.244 pp/min (p<10⁻⁴) su radicale E +0.214 su destra larga —
  a Milano si inclina tutta la destra, a Bologna solo la radicale.

### Test a tre città (`45_threecity_test.py`, step_THREECITY.csv)

7 elezioni nazionali same-day (POL 08/13/18/22, EU 09/19/24), tutte le
città a misura H3, β = tmin×post×trattata vs Modena:

| contrasto | rango pct | z | minuti |
|---|---|---|---|
| BO vs MO | +4.25, p=.0008 | +1.01, p=.008 | +0.210, p<.0001 |
| MI vs MO | +4.93, p<.0001 | +0.99, p=.007 | +0.266, p<.0001 |
| BO+MI vs MO | +4.76, p<.0001 | +1.00, p=.005 | +0.248, p<.0001 |

**Il pattern predetto dall'ipotesi salience si realizza esattamente:
entrambe le città trattate mostrano l'irripidimento post-2021 del
gradiente destra radicale su TUTTE le scale; il controllo resta piatto
(Δpost_MO ≈ 0 ovunque).** Destra larga: significativa solo per Milano
(lì si sposta tutta la destra); PD: nulla. Caveat: due trattate e un
controllo restano tre città — inferenza qualitativa, non asintotica;
possibile confondente: qualunque shock post-2021 specifico delle città
grandi/trattate e correlato all'accessibilità.

## Batteria anti-p-hacking (script 46, luglio 2026) — CORREZIONE IMPORTANTE

Placebo test (tagli finti al 2013 e 2017.5 sul solo campione pre-2021) +
event study (gap del gradiente trattata-vs-Modena elezione per elezione,
base POL2008). `step_PLACEBO.csv`, `step_EVENTSTUDY.csv`,
`fig_eventstudy_threecity.png`.

**Bologna PASSA il placebo**: tagli finti n.s. (rango p=.14/.16, z
p=.31/.27; minuti marginale p=.04/.06), event study piatto 2008-2018
(gap 0.2→1.0, tutti n.s.), poi 2019 +2.8 (p=.08), 2022 +4.2 (p=.01),
2024 +6.0 (p=.001). Break nella finestra 2019-2022, coerente con
l'adozione 2021 (con l'onestà che il primo movimento è al 2019, quando il
dibattito su prossimità/mobilità bolognese era già acceso ma la 15MC non
formalizzata).

**Milano NON passa il placebo**: tagli finti significativi (rango p=.0001
al 2013, p=.0003 al 2017.5); event study in crescita CONTINUA dal 2013
(+1.3, p=.048) e già a +6.1 nel 2019 — PRIMA dell'adozione di Sala.
Il "salto post-2021" milanese dello script 45 cattura un decennio di
divergenza graduale (riallineamento centro-periferia delle metropoli,
era Sala-vs-Salvini), non un break di policy.

**Reinterpretazione onesta del disegno**: Milano va declassata da
"conferma della salience" a caso di riallineamento metropolitano di lungo
periodo; il test chiave resta Bologna vs Modena, che sopravvive alla
batteria. Ne discende che il confondente "shock delle grandi città" è
reale (Milano lo incarna) e serve **Torino** come controllo grande:
se Torino (metropoli, agenda 15MC debole) mostra la stessa deriva
graduale di Milano, il break bolognese 2019-22 resta l'unico legato alla
policy. aperTO ha 237 dataset (europee 1999-2024, regionali 2000-2024,
per sezione, CSV/XLS) ma l'API CKAN risponde 403 a curl: servono header
browser o download via pagina.

## Prossimi passi operativi

1. Scaricare l'intera serie milanese voti-di-lista (10 europee + politiche +
   comunali) — ~30 file, script analogo al blocco download di Bologna.
2. Test stabilità ID sezione (come sopra) → definire le ere utilizzabili.
3. `config_milano.py` + rerun pipeline accessibilità su nord-ovest pbf.
4. Panel Milano con le stesse definizioni lineage (radicale/larga/PD) di
   `30_build_historical_panel.py` — le mappature liste vanno rifatte per le
   liste civiche milanesi (Milano in Comune, ecc.).
5. Decidere su Torino dopo aver quantificato la profondità dell'archivio.
