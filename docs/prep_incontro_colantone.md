# Preparazione incontro con Colantone — 29 luglio 2026

Documento di lavoro personale. Per ogni step: **cosa ho fatto**, **cosa è venuto
fuori**, **le domande da referee** che può fare e **come rispondo**.
Tutti i numeri sono rigenerabili dagli script citati; nessuno è a memoria.

---

## 0. I primi tre minuti (come aprire)

> «La tesi ha due parti. La prima misura l'accessibilità pedonale ai servizi
> essenziali a Bologna e testa se sia diseguale per reddito: la risposta,
> sotto inferenza corretta, è **no** — non c'è gradiente di reddito, c'è
> invece una **coda localizzata** di deprivazione. La seconda parte, che è
> la novità da quando ci siamo visti, chiede se la geografia
> dell'accessibilità sia diventata **politicamente saliente** dopo che
> Bologna ha adottato la 15-minute city nel 2021. La risposta preliminare è
> sì, ma l'ho sottoposta a una batteria anti-p-hacking che ha **falsificato
> uno dei due casi trattati** (Milano) e lasciato in piedi l'altro
> (Bologna vs Modena). Vorrei discutere con lei se questo disegno regge e
> quanto spingere sulla causalità.»

Tre cose che voglio ottenere dall'incontro (§ Parte III):
1. **Framing**: la parte elettorale è un capitolo della tesi o un paper a sé?
2. **Identificazione**: fin dove posso spingermi con tre città? Vale la pena
   il disegno case-popolari (ERP)?
3. **Priorità**: manoscritto ora, o prima Torino come quarto controllo?

---

# PARTE I — La tesi core (RQ1: accessibilità ed equità)

## Step 1–3 · Misurazione dell'accessibilità

**Cosa ho fatto.** Tutti i POI OpenStreetMap del comune classificati in 10
categorie essenziali (tassonomia in `taxonomy_bologna.py`, ispirata ad
Abbiasov et al. 2024), assegnati a una griglia esagonale H3 res-9 (~150 m).
Per ogni cella residenziale calcolo **tmin_walk** = minuti a piedi per
coprire *tutte* e 10 le categorie, con routing reale su rete stradale via
OpenRouteService self-hosted (non distanze euclidee). Indicatori
complementari: kdist (haversine, robustezza), kfreq, qK.

**Risultato.** tmin mediano ≈ 8,3 minuti; 91,5% della popolazione entro i
15 minuti.

### Domande da referee

**Q: «Perché il *massimo* sulle categorie e non una media pesata? Il massimo
è l'operatore più fragile che esista.»**
R: Il massimo implementa letteralmente la definizione di 15-minute city
("tutti i bisogni essenziali entro 15 minuti"): basta un servizio mancante
per non essere una 15-minute neighbourhood. Ma ha ragione che è fragile, e
**questa fragilità è diventata un risultato metodologico della tesi**
(vedi D7, sotto): mostro che con basket estesi il massimo *fabbrica*
disuguaglianza spuria. Ho anche un access score in stile Abbiasov (media
pesata di percentile rank per categoria, `02f_access_score.py`) come
alternativa, e i risultati principali non cambiano.

**Q: «OSM è notoriamente incompleto e non uniformemente: nei quartieri
poveri mappano meno. Il suo nullo non è semplicemente rumore di misura?»**
R: L'ho testato contro registri ufficiali (step 15): farmacie 95% entro
150 m dalla posizione ufficiale (mediana 9 m), scuole ~68%. La scuola è la
categoria peggiore, quindi ho rifatto tutto **aumentando il layer Education
con le coordinate del registro** (step 16): il kdist mediano si sposta di
24 metri e il β sul reddito resta invariato. Se il bias fosse
sistematicamente correlato al reddito, quell'esercizio avrebbe dovuto
muovere il coefficiente. Il caveat che accetto: non ho un registro per
tutte e 10 le categorie, quindi la validazione è su due.

**Q: «Il lato offerta non è accessibilità: un supermercato aperto tre ore
al giorno conta come uno aperto sempre.»**
R: Vero, ed è un limite dichiarato: misuro *supply-side potential
accessibility*, non accessibilità rivelata. Non ho dati di mobilità
individuale (né GPS né survey). È esattamente il vincolo che separa il mio
lavoro da Abbiasov et al., che usano dati di smartphone. Lo dichiaro nel
capitolo Data come scope condition, non lo nascondo.

**Q: «Perché solo a piedi? La periferia usa l'auto e il bus.»**
R: Ho anche bici (cycling-regular con penalità di pendenza, cruciale per i
Colli) e transit con GTFS TPER. Il walking è il baseline perché è la metrica
del concetto di 15-minute city di Moreno. La decomposizione modale è
robustezza, non risultato principale.

---

## Step 7–8 · Equity: il risultato nullo

**Cosa ho fatto.** Regressione di tmin_walk sul reddito mediano di area
statistica (89 zone, dato comunale), con controlli geografici (distanza dal
centro, FE zona OMI, densità, dummy Colli), celle pesate per popolazione.
**Punto cruciale di inferenza**: il reddito varia solo tra 88 aree mentre le
regressioni girano su ~809 celle, quindi tutte le SE sono clusterizzate a
livello di area statistica; in più replico l'intero esercizio aggregato a
N=88.

**Risultato.** β reddito = 0,102 con p = 0,31 (HC3) e **p = 0,46
clusterizzato**; p = 0,37 aggregando a N=88. SEM: β=0,059 n.s. (λ=0,886).
SLM: β=0,167, p=0,025 — l'unica variante marginalmente significativa,
riportata come robustezza.

### Domande da referee

**Q: «Un nullo non è un risultato. Ha potenza statistica sufficiente per
distinguerlo da un'incapacità di rilevare?»**
R: È la domanda giusta e ho la risposta quantitativa: il partial R² del
reddito è **0,0020** nella specificazione baseline e 0,0003 in quella
estesa. Non è un intervallo di confidenza largo attorno a un effetto
plausibile: è un effetto stimato preciso e vicino a zero. In più, i controlli
che *funzionano* (street density, densità abitativa) sono significativi con
lo stesso campione — quindi non è che il disegno non veda nulla.

**Q: «Il clustering a 88 aree è generoso: l'autocorrelazione spaziale
sopravvive anche tra aree contigue.»**
R: Per questo riporto anche SEM e SLM, che modellano esplicitamente la
dipendenza spaziale, e Moran's I. Il λ del SEM è 0,886: c'è moltissima
autocorrelazione, e infatti il β lì scende a 0,059 n.s. L'unica specifica
in cui il reddito è significativo (SLM, p=0,025) è quella in cui il lag
della dipendente cattura parte dell'effetto — la riporto ma non ci
costruisco sopra.

**Q: «Sta condizionando sul mediatore. Se metto la densità e la mixité
d'uso, ovviamente il reddito non conta più.»**
R: Ho impostato la questione esattamente in questi termini
(Cinelli-Forney-Pearl 2022, step I/J/K in `08_ols_equity.py`). La
`landuse_entropy` ha il coefficiente −3,21*** che è la firma tipica del
mediatore, e infatti **la escludo dalla specificazione preferita**. Il β sul
reddito è n.s. sia con i soli good controls (+0,10 → +0,04) sia senza
controlli: non è la scelta dei controlli a produrre il nullo.

**Q: «Il reddito per area statistica è una media: sta buttando via tutta la
variazione within-area, dove sta la vera disuguaglianza.»**
R: Vero, ed è un limite strutturale del dato fiscale italiano sub-comunale.
È anche il motivo per cui l'inferenza deve clusterizzare lì. Ma noti che
questo lavora *contro* di me solo se il segnale è within-area; il claim che
smonto in letteratura ("le periferie povere sono meno accessibili") è
between-area, e su quello ho il dato giusto.

---

## Step D7 · Perché il basket esteso non ribalta il nullo

**Cosa ho fatto.** Con il basket esteso a 16 categorie compare un gradiente
apparente (β=0,803, p=0,005 clusterizzato). L'ho decomposto per categoria.

**Risultato.** L'intero gradiente sta in **Entertainment (17 POI in tutta
Bologna)**; Entertainment + Other services (11 POI) sono il collo di
bottiglia per il 94% delle celle sotto l'operatore max. Con qualunque regola
ex-ante di POI minimi (≥25/50/100/200) il gradiente è **zero** (tutti
p > 0,4). Verifica con routing ORS: solo Entertainment è significativa
(β=1,60, p=0,0002); il MAX su 16 dà β=0,73 (p=0,007) che **crolla a 0,016
(p=0,97) togliendo Entertainment**.

### Domande da referee

**Q: «Non sta scegliendo il basket che le dà il risultato che vuole?»**
R: Al contrario: la regola dei POI minimi è **ex-ante e parametrica** — la
applico a quattro soglie diverse e mostro tutto. E la direzione è
scomoda per me: il basket ampio darebbe un risultato "pubblicabile"
(disuguaglianza!), il mio esercizio lo distrugge. Se stessi cercando un
risultato, terrei il primo.

**Q: «E allora qual è il contributo? Che se conti male, misuri male?»**
R: Il contributo è che **gli indici max-based, standard in questa
letteratura, fabbricano disuguaglianza spuria ogni volta che una categoria
è sottile**. È una critica che si applica a lavori pubblicati, non solo al
mio: chiunque usi "tempo per coprire tutte le N categorie" con N grande sta
stimando la geografia della categoria più rara, non l'accessibilità.

---

## Step 23–25 · Il risultato distributivo (il positivo della tesi)

**Cosa ho fatto.** CDF pesate per popolazione per quintile di reddito, e
mappa della coda.

**Risultato.** Q2–Q5 sono indistinguibili (90–94% entro 15 minuti); il
quintile più povero è al **74,9%**. Non è un gradiente: è una **coda**. 111
celle del quintile inferiore oltre i 15 minuti, ≈7.300 residenti,
concentrati in sei aree nominabili: Villaggio della Barca (≈3.300 ab.),
Rigosa, Ospedale Bellaria, Mulino del Gomito, Savena Abbandonato, Roveri.

### Domande da referee

**Q: «Sei aree su una città: non è aneddotica?»**
R: È il punto: la disuguaglianza di accesso a Bologna **non è una proprietà
distribuzionale continua, è un fenomeno localizzato**. Questo cambia la
policy implication in modo netto: non serve una politica redistributiva
diffusa, servono interventi mirati su sei luoghi identificabili. Ed è
falsificabile — chiunque può rifare la mappa.

**Q: «Come fa a sapere che quelle aree sono povere e non semplicemente
periferiche?»**
R: Perché sono definite *dentro* il quintile di reddito più basso e la
regressione controlla per distanza dal centro. Il quintile più basso in
posizioni centrali non ha il problema; la coda è congiuntamente periferica e
povera. Questo è anche il ponte con la seconda parte della tesi.

---

# PARTE II — L'estensione elettorale (RQ2: salienza politica)

> **La domanda**: la geografia dell'accessibilità è lenta a cambiare, ma la
> sua *salienza politica* può cambiare in fretta. Se la 15-minute city
> diventa bandiera politica (Bologna, 2021), il gradiente
> accessibilità→voto dovrebbe irripidirsi *dopo* l'adozione, senza che la
> geografia sottostante sia cambiata.

## Step A · Panel elettorale storico Bologna (script 30)

**Cosa ho fatto.** Panel di **21 elezioni 1994–2024 per sezione elettorale**
(europee, politiche, comunali, regionali) dagli open data comunali, con
mappature di lignaggio **esplicite elezione per elezione** (non keyword
matching): destra radicale = Lega + MSI/AN/FdI + destre minori; destra larga
= radicale + FI/PdL; sinistra = PDS→DS→PD.

**Scoperta metodologica.** Bologna ha **rinumerato le sezioni tra 1996 e
1999** (693→452). L'ho verificato empiricamente: la quota DS per sezione
correla 0,93–0,97 tra elezioni adiacenti dal 1999, ma **0,12 attraverso il
break**. Quindi il merge per ID è valido solo dal 1999; il 1994–96 lo
analizzo solo a livello delle 18 zone statistiche.

### Domande da referee

**Q: «Sta usando l'accessibilità di OGGI per spiegare voti del 1999. È un
anacronismo.»**
R: È la scelta consapevole del disegno, e ha una logica: la geografia
dell'accessibilità è **slow-moving** (l'impianto urbano di Bologna non è
cambiato molto in 25 anni), mentre la salienza politica cambia in fretta.
Se usassi misure contemporanee a ogni elezione confonderei i due
movimenti. Detto ciò, il limite è reale e va dichiarato: se qualche zona ha
cambiato dotazione di servizi in modo consistente, la mia misura è con
errore per gli anni lontani — errore che **attenua** verso zero, quindi
lavora contro il mio risultato, non a favore.

**Q: «Chi le dice che ha classificato bene i partiti? "Destra radicale" è
una categoria contestabile.»**
R: Per questo riporto **tre outcome separati** e non uno solo: radicale,
larga, PD. E la differenza tra i primi due è sostanziale nel risultato
(vedi Step C): se avessi barato sulla classificazione, non avrei un pattern
così netto e asimmetrico. Le mappature sono nel codice, elezione per
elezione, ispezionabili. Il caso ambiguo dichiarato: 2008–2011 AN è dentro
il PdL, quindi la componente radicale in quegli anni è solo Lega + micro
destre — lo segnalo con un flag `an_in_pdl` e si vede nella serie.

**Q: «Inferenza ecologica: dal voto di sezione non può dire nulla sugli
individui.»**
R: D'accordo, e non lo faccio. Il claim è sulle **unità geografiche**: le
zone meno accessibili votano diversamente. È lo stesso livello di claim di
tutta la letteratura su backlash geografico (Rodríguez-Pose, Colantone-Stanig
sul voto per area). Non dico "chi vive lontano dai servizi vota FdI", dico
"le sezioni meno accessibili spostano il voto verso FdI".

**Q: «Bologna ha 445 sezioni. Come le ha assegnate alla griglia di
accessibilità, e può fidarsi del join?»**
R: **Risolto prima dell'incontro** (era ancora aperto quando ho iniziato a
prepararmi). Il join originale usava i **centroidi** delle celle H3 (≈150 m)
dentro i poligoni di sezione: un assegnamento binario, punto-in-poligono.
Con sezioni di dimensione molto diseguale questo escludeva sistematicamente
le sezioni piccole — **solo 302/437 (69%)** entravano nelle regressioni, con
copertura dal 56% nel centro denso (Porto-Saragozza) all'87% in periferia
(Borgo Panigale-Reno). Ho verificato che la perdita non fosse selettiva sul
voto (le sezioni escluse avevano quota destra radicale 0,228 vs 0,239 nel
resto — praticamente identiche), ma restava rumore evitabile.
**Fix**: overlay geometrico pesato per area — ogni esagono viene intersecato
con i poligoni di sezione, e se un esagono è a cavallo di due sezioni la sua
popolazione/accessibilità viene ripartita in proporzione alla frazione di
area (interpolazione areale standard, la stessa logica del dasymetric
mapping). Risultato: copertura **437/437 (100%)**, universo completo.
Ho ripropagato il fix a valle su tutta la catena (panel storico, test
pre/post, triple-diff, test a tre città, placebo/event study) e **tutti i
risultati chiave reggono** — anzi il test principale si rafforza
leggermente (dettagli sotto). Lo presento così: ho trovato un problema
facendomi la domanda che lei mi avrebbe fatto, l'ho corretto, e il risultato
non dipendeva da quell'errore.

---

## Step B · Affluenza (script 31)

**Cosa ho fatto.** Panel affluenza per sezione **2008–2025** (prima del 2008
i dataset danno i votanti ma non gli elettori per sezione, quindi il tasso
non è calcolabile).

**Risultato.** Nessun gradiente affluenza-accessibilità in nessuna elezione
ordinaria. **Unica eccezione: il referendum 2025** (−0,25 punti di affluenza
per minuto di tmin, p=0,007).

### Domande da referee

**Q: «Un solo risultato significativo su tredici test: è cherry-picking.»**
R: Lo tratto esattamente per quello che è: un'osservazione **suggestiva, non
un finding**. Ha però una lettura teorica coerente ex-ante — nelle
consultazioni a bassa salienza e senza mobilitazione di partito, il costo di
andare a votare morde di più dove i servizi (e i seggi) sono lontani. E nel
triple-diff il risultato sull'affluenza **non sopravvive** alla
simmetrizzazione delle misure: infatti l'ho declassato per iscritto.

---

## Step C · Test pre/post 2021 su Bologna (script 32)

**Cosa ho fatto.** Regressione pooled 1999–2024 con FE di elezione,
`tmin × post2021`, **tutti i controlli interagiti con post** (così il
coefficiente non cattura un cambiamento nella relazione dei controlli), SE
clusterizzate per sezione.

**Risultato (destra radicale, con il join area-weighted corretto).**
β pre = 0,060 pp/min (se 0,026); **Δ post = +0,111 (se 0,038), p = 0,004**
→ il gradiente quasi raddoppia (N=8.303 su 437 sezioni × 19 elezioni).
- Destra **larga**: Δ = +0,066, p = 0,12 → debole/nullo.
- PD: Δ = +0,053, p = 0,29 (n.s.).
- Affluenza: n.s. tranne referendum 2025 (−0,225 pp/min, p=0,038).
- Contrasto same-type più pulito, europee 2019 vs 2024: Δ = +0,136, p=0,004.

**Interpretazione**: non è che le zone poco accessibili diventino più di
destra in blocco; **dentro la destra il voto si radicalizza** dove si
cammina peggio.

### Domande da referee

**Q: «Il 2021 non è esogeno. Lepore vince PERCHÉ quel tema era saliente, non
il contrario.»**
R: È l'obiezione più seria e la accetto in parte. Due argomenti: (i) il
placebo e l'event study (Step G) mostrano che il gradiente è **piatto fino
al 2018** e si muove tra 2019 e 2022 — se la salienza fosse endogena a una
domanda politica preesistente, dovrei vedere un trend crescente prima; (ii)
uso elezioni **nazionali** (politiche, europee) come outcome principale nei
confronti tra città, dove l'agenda locale bolognese non è sulla scheda: se
il tema locale cambia il voto per FdI alle europee, è salienza, non
selezione del candidato.

**Q: «Perché il 2021 e non il 2020 o il 2022? Ha scelto il taglio che
funziona?»**
R: Il 2021 è la data dell'insediamento di Lepore con la 15-minute city nel
programma — è **pre-registrabile, non scelto ex-post**. E l'event study
(Step G) non impone alcun taglio: mostra il profilo temporale completo, dove
il movimento è visibile a partire dal 2019 e consolidato nel 2022–24. Il
fatto che il primo movimento sia al 2019 lo dichiaro come tensione onesta
del disegno (il dibattito bolognese su mobilità/prossimità era già acceso;
la 15MC non era ancora formalizzata).

**Q: «Sorting: chi non sopporta le politiche di prossimità si trasferisce.»**
R: In 3 anni e su questo margine il sorting residenziale è implausibile come
spiegazione principale, e comunque il sorting spiegherebbe un cambiamento
nella *composizione* delle sezioni — ma le sezioni hanno reddito e struttura
demografica stabili nel periodo (controllo per reddito interagito con post).
Non ho però dati di migrazione residenziale intra-comunale: è un limite.

---

## Step D · Modena come città di controllo (script 34–37, 40)

**Perché Modena.** Stessa subcultura politica (Emilia rossa), dimensione
media, **nessuna agenda 15-minute city**, dati per sezione disponibili
2008–2024. Milano/Torino sarebbero controlli peggiori perché sono
metropoli (e Milano, si vedrà, è essa stessa "trattata").

**Cosa ho fatto.** (i) Panel 15 elezioni 2008–2024 × 190 sezioni via
GeoServer WFS; (ii) **replica completa della pipeline di accessibilità**:
istanza ORS dedicata su pbf ritagliato, POI dal pbf con la stessa
tassonomia, tmin per cella H3, aggregato a sezione pesando per indirizzi
(indirizzi OSM → sezione tramite l'**indirizzario ufficiale** del Comune);
(iii) reddito IRPEF MEF per CAP.

**Risultato.** Con la misura H3 (quella comparabile a Bologna): β pre =
+0,009, **Δ post = −0,008, p = 0,68**. Piatto anche su PD e affluenza.
Modena è un controllo pulito.

### Domande da referee

**Q: «Modena è un terzo di Bologna e non ha università di quelle dimensioni.
Il common trend è credibile?»**
R: Il common trend non lo assumo cieco: lo **mostro**. Nell'event study
(Step G) il gap Bologna-Modena è statisticamente zero per tre elezioni
consecutive (2009, 2013, 2018) prima di muoversi. È esattamente il test
di pre-trend che si chiederebbe a un DiD.

**Q: «Ha costruito la misura di accessibilità di Modena in modo diverso da
quella di Bologna: sta confrontando mele e pere.»**
R: È stata la mia stessa preoccupazione e l'ho affrontata **in entrambe le
direzioni** (Step E): ho ricalcolato Bologna al livello grezzo di Modena
(punto-seggio) e Modena al livello fine di Bologna (media H3 pesata per
indirizzi). Il risultato regge solo con le misure **simmetriche e fini**, e
sparisce con quelle simmetriche e grezze — che è il pattern che ci si
aspetta dall'attenuazione da errore di misura, non da un artefatto.

**Q: «Il reddito per CAP a Modena è più grezzo dell'area statistica di
Bologna: controllo asimmetrico.»**
R: Vero (6 CAP vs 88 aree). È un limite; nota però che il controllo grezzo
rende il *controllo* meno efficace, quindi se ci fosse un effetto reddito
confondente a Modena, dovrei vedere *più* segnale spurio lì, non meno.
Vedo zero.

---

## Step E · Triple-diff e simmetrizzazione delle misure (script 38–39)

**Cosa ho fatto.** `y = FE(elezione×città) + tmin×post×Bologna + controlli
interagiti città×post`, sulle **9 elezioni tenute lo stesso giorno** nelle
due città, SE clusterizzate per sezione. Tre varianti di misura × tre scale
del tmin (minuti grezzi, rango percentile within-city, z within-city).

**Risultato (destra radicale, β del triplo prodotto):**

| variante misura | minuti | rango pct | z |
|---|---|---|---|
| baseline (BO fine, MO grezza) | +0,119 (p=,006) | +3,84 (p=,003) | n.s. |
| entrambe grezze (punto-seggio) | n.s. | n.s. | −0,69 (p=,08, segno opposto) |
| **entrambe fini (H3)** | **+0,159 (p=,0001)** | **+3,08 (p=,001)** | +0,55 (p=,051, marginale) |

### Domande da referee

**Q: «Tre varianti per tre scale sono nove test. Quanti ne ha provati prima
di trovare quello che funziona?»**
R: Li riporto **tutti e nove**, in un unico CSV, incluso quello che non
funziona. Il motivo per cui esistono tre scale è che le distribuzioni di
tmin nelle due città sono diverse (Modena ha la coda lunga del forese),
quindi i minuti grezzi non sono ovviamente comparabili. Il pattern non è
"uno su nove funziona": è che **tutte e tre le scale concordano quando la
misura è simmetrica e fine**, e nessuna funziona quando la misura è
degradata in entrambe le città. È la firma dell'attenuazione classica.

**Q: «Oppure la misura fine è overfittata e quella grezza è la verità.»**
R: La misura fine ha una giustificazione ex-ante indipendente dal risultato:
la popolazione vive negli **indirizzi**, non nei seggi (che sono scuole, e
infatti nella misura punto-seggio il tempo alla categoria Education è quasi
zero per costruzione — un difetto identificabile a priori). Non è che ho
scelto la misura che funziona: ho scelto la misura che è concettualmente
corretta e *poi* ho verificato che il degrado la distrugge.

---

## Step F · Milano come seconda città trattata (script 42–45)

**Cosa ho fatto.** Milano ha adottato la "città a 15 minuti" (Sala,
2020–21): se l'ipotesi salienza è giusta, il pattern dovrebbe replicarsi.
Panel di 23 elezioni 1999–2024 × ~1.250 sezioni; accessibilità con i
**civici georeferenziati ufficiali** (join esatto con il crosswalk
civici→sezione, il caso meglio strumentato delle tre città).

**Risultato apparente.** Δ post-2021 = **+0,244 pp/min, p < 10⁻⁴** sulla
destra radicale — e anche sulla destra larga (+0,214). Nel test a tre città,
BO e MI entrambe significative contro Modena su tutte le scale.

**Sembrava la conferma perfetta. Non lo è (vedi Step G).**

---

## Step G · Batteria anti-p-hacking: placebo + event study (script 46)

**Cosa ho fatto.** Due test che *cercano di rompere* il risultato:
1. **Placebo cutoff**: rifaccio il triple-diff sul solo campione **pre-2021**
   con date finte (2013, 2017,5). Se il risultato vero fosse un trend
   differenziale, i placebo dovrebbero essere significativi.
2. **Event study**: gap del gradiente trattata-vs-Modena **elezione per
   elezione** (base 2008), senza imporre alcun taglio.

**Risultato — Bologna PASSA (numeri col join corretto):**
- Placebo n.s. (rango p=0,18 e 0,16; z p=0,52 e 0,32; solo i minuti grezzi
  marginali, p=0,08 e 0,06).
- Event study: 2009 +0,02 (n.s.) · 2013 +0,08 (n.s.) · 2018 +0,60 (n.s.) ·
  **2019 +2,71 (p=0,079) · 2022 +4,27 (p=0,005) · 2024 +5,22 (p=0,001)**.

**Risultato — Milano NON passa:**
- Placebo **significativi** (rango p=0,0001 al 2013; p=0,0003 al 2017,5).
- Event study: crescita **continua dal 2013** (+1,33, p=0,048), già a
  **+6,10 nel 2019** — cioè *prima* dell'adozione di Sala.

**Reinterpretazione onesta.** Il "salto post-2021" di Milano era un artefatto
del taglio: cattura un decennio di **riallineamento centro-periferia
metropolitano** (era Sala-vs-Salvini), non un break di policy. Milano va
declassata da "conferma" a **incarnazione del confondente metropolitano**.
Il test portante resta **Bologna vs Modena**.

### Domande da referee

**Q: «Quindi il suo secondo caso trattato la falsifica. Perché dovrei
credere al primo?»**
R: Perché i due hanno **firme temporali diverse e distinguibili**: Milano
cresce gradualmente per un decennio, Bologna è piatta per dieci anni e poi
salta in una finestra di tre. Se ci fosse un unico fenomeno metropolitano di
fondo, Bologna dovrebbe assomigliare a Milano — e non lo fa. Il fatto che il
mio stesso disegno abbia falsificato uno dei due casi è la prova che i test
hanno potere: se fosse una macchina per confermare, avrebbe confermato
entrambi.

**Q: «Il primo movimento di Bologna è al 2019, prima dell'adozione. Anche il
suo caso buono ha un problema di anticipazione.»**
R: È la tensione che dichiaro apertamente. Tre letture possibili, tutte
onesti: (i) anticipazione — il dibattito bolognese su prossimità e mobilità
era già acceso nel 2019, e la campagna 2021 lo formalizza; (ii) il 2019 è
un'europea con l'ondata Lega-Salvini che può aver mosso indipendentemente;
(iii) il coefficiente 2019 è marginale (p=0,084) e potrebbe essere rumore.
Quello che *non* posso dire è che il break sia netto sul 2021: dico che è
**nella finestra 2019–2022**.

**Q: «E se fosse semplicemente il Covid? Bologna e Milano l'hanno vissuto
diversamente da Modena.»**
R: Confondente serissimo e non completamente escludibile. Argomenti parziali:
il Covid colpisce Milano molto più duramente di Bologna, ma il pattern
temporale di Bologna (break netto) è diverso da quello di Milano (trend); e
la variabile che interagisce è l'accessibilità **pedonale ai servizi**, che
è proprio ciò che il Covid ha reso saliente ovunque — quindi dovrei vedere
un movimento anche a Modena, che non c'è. Ma se lei mi chiede se posso
separare "salienza 15MC" da "salienza prossimità post-Covid": **no, non
posso**, e lo scriverò.

---

## Step H · Il meccanismo (la domanda che mi farà di sicuro)

Il coefficiente dice *che* il gradiente si irripidisce, non *perché*. Ci
sono almeno **quattro meccanismi osservazionalmente equivalenti** nei miei
dati, con implicazioni di policy molto diverse:

1. **Salienza della deprivazione.** La 15MC dà un nome a un disagio
   preesistente: chi è mal servito ora sa di esserlo, e vota contro chi
   governa. *(È l'interpretazione che propongo.)*
2. **Backlash da costo imposto.** L'agenda di prossimità porta con sé
   Città 30, ZTL, pedonalizzazioni — costi concentrati su chi vive lontano
   e usa l'auto. Il voto non è contro la *mancanza* di servizi ma contro la
   *politica* che rende più costoso raggiungerli. *(È il meccanismo classico
   dei gilet gialli e delle LTN londinesi — e il più vicino alla sua
   letteratura.)*
3. **Attivazione di un cleavage centro-periferia** che l'accessibilità
   semplicemente *proxy*: la 15MC è solo il segnale che rende politica una
   frattura territoriale già presente.
4. **Offerta politica.** FdI/Lega hanno campagnato *esplicitamente* contro
   la 15-minute city (a Bologna contro Città 30). Il gradiente potrebbe
   riflettere targeting elettorale, non domanda dal basso.

**Come li distinguerei (materiale per la discussione):**
- (2) vs (1): l'esposizione a Città 30 e alle ZTL è **georeferenziabile**.
  Se il gradiente è guidato dall'esposizione alla misura restrittiva più che
  dalla scarsità di servizi, entrando entrambe nella stessa regressione
  dovrebbe vincere la prima. **Non l'ho ancora fatto: è il test singolo più
  informativo che mi resta.**
- (4): guardare se il gradiente compare anche in elezioni dove la 15MC non
  era in campagna (europee 2019 → sì, c'è già un movimento) e confrontare
  con l'intensità della campagna locale.
- (3): è la lettura più conservativa; ci convivo, perché anche in quel caso
  il contributo (la geografia dell'accessibilità è diventata politicamente
  rilevante) resta.

**Onestà**: oggi **non posso separare (1) da (2)**, e lo scriverò. Il dato
che mi fa propendere per una componente di salienza è che il gradiente si
muove sulla destra **radicale** e non sulla destra **larga**: un puro costo
imposto dovrebbe spostare il voto verso l'opposizione in generale, mentre
una radicalizzazione selettiva assomiglia di più a un fenomeno di
identità/grievance.

---

# PARTE III — Dubbi aperti (le cose su cui voglio il suo parere)

**1. Quanto spingere sulla causalità.**
Il disegno attuale è un DiD/triple-diff con **due città e un controllo**:
l'inferenza sui cluster-città è qualitativa, non asintotica. Opzioni:
(a) restare descrittivo-comparativo e vendere il pattern temporale;
(b) aggiungere città fino ad avere una vera dimensione cross-sectional
(ma ogni città costa una pipeline di accessibilità);
(c) cambiare fonte di identificazione (vedi punto 3).
**Domanda per lui**: con quante città il triple-diff diventa difendibile in
sede di referee? Vale la pena Torino (controllo metropolitano non trattato,
risponde direttamente al confondente "grandi città" incarnato da Milano)?

**2. Il trattamento non è mai stato definito quantitativamente.**
Oggi "trattata" è una dummy città×post basata sull'adozione retorica
dell'agenda. Sarebbe più forte una **dose**: numero/estensione di interventi
di prossimità effettivamente realizzati (Bologna: Città 30, piazze
scolastiche, zone 30). Esistono open data comunali per costruirla.
**Domanda**: vale il costo, o è aprire un fronte che non si chiude entro la
tesi?

**3. L'idea "case popolari" (ERP) per la causalità.**
L'assegnazione ERP è per graduatoria, ma **quale alloggio** viene offerto è
quasi-random condizionatamente alla posizione in graduatoria e al momento —
disegno tipo MTO osservazionale. Con gli indirizzi ACER potrei incrociare
stock ERP × accessibilità × voto di sezione. **Blocco attuale**: gli
indirizzi non sono in open data, servirebbe accesso civico o convenzione.
**Domanda**: è un capitolo 2 realistico per la magistrale o è materiale da
dottorato?

**4. Framing complessivo.**
La parte 1 (nullo + coda) e la parte 2 (salienza politica) sono due paper o
un unico argomento? La mia lettura: la parte 1 stabilisce che
**l'accessibilità non è distribuita come il reddito** (quindi il gradiente
elettorale non è reddito travestito), la parte 2 mostra che è comunque
diventata politicamente rilevante. **Domanda**: regge come narrazione unica
o è meglio separarle?

**5. Cosa fare del risultato sull'affluenza.**
Sopravvive a Bologna (referendum 2025) ma non alla simmetrizzazione nel
triple-diff. Lo tengo come sezione esplorativa o lo taglio?

**6. Il test su Città 30 / ZTL (vedi Step H).**
È il test che distingue "salienza della deprivazione" da "backlash contro il
costo imposto" — i due meccanismi principali, con implicazioni di policy
opposte. I dati sono georeferenziabili dagli open data comunali.
**Domanda**: è questo il prossimo esperimento da fare, prima ancora di
aggiungere città?

---

# PARTE IV — Trappole da evitare nell'incontro

- **Non dire «ho trovato un effetto causale della 15-minute city sul voto».**
  Dire: «il gradiente si irripidisce dopo l'adozione, il controllo no, e il
  pattern sopravvive a placebo ed event study».
- **Non nascondere il fallimento di Milano.** È il pezzo che dimostra che i
  test hanno potere. Presentarlo io per primo, prima che lo chieda lui.
- **Non difendere il nullo della parte 1 come "assenza di prova".**
  Dire partial R² = 0,002: è un effetto stimato preciso e nullo.
- **Non promettere Torino + ERP + manoscritto entro la stessa scadenza.**
  Chiedere a lui quale priorità.
- Se chiede «e la letteratura?»: il ponte teorico è
  Colantone-Stanig (backlash geografico), Rodríguez-Pose ("places that don't
  matter"), Abbiasov et al. 2024 (misura), e la letteratura sul backlash
  contro politiche verdi/mobilità (gilet gialli, LTN a Londra, ZTL).

---

# Appendice A — Numeri chiave da avere in testa

| Fatto | Numero |
|---|---|
| Popolazione entro 15' a Bologna | 91,5% |
| tmin mediano Bologna | 8,3 min |
| β reddito (baseline, clusterizzato) | 0,102 · p=0,46 · partial R²=0,002 |
| Quintile più povero entro 15' | 74,9% (vs 90–94% Q2–Q5) |
| Coda deprivata | 111 celle · ≈7.300 residenti · 6 aree |
| Basket esteso senza Entertainment | β 0,73 → 0,016 (p=0,97) |
| Elezioni nel panel Bologna | 21 (1994–2024), usabili dal 1999 |
| Rinumerazione sezioni BO | 1996→99, 693→452, corr 0,12 vs 0,93–0,97 |
| Gradiente destra radicale BO pre-2021 | +0,060 pp/min |
| Δ post-2021 (BO) | **+0,111 · p=0,004** (quasi raddoppio) |
| Δ post-2021 destra larga (BO) | +0,066 · p=0,12 (debole/nullo) |
| Δ post-2021 Modena (misura H3) | +0,029 · p=0,21 (piatto) |
| Triple-diff BO vs MO (misure simmetriche fini) | +0,159/min · p=0,0001 |
| Event study BO | 2009/2013/2018 n.s. → 2019 +2,7 → 2022 +4,3 → 2024 +5,2 |
| Placebo BO (2013 / 2017,5) | n.s. (p=0,18 / 0,16) |
| Placebo MI (2013 / 2017,5) | **significativi** (p=0,0001 / 0,0003) |
| Sezioni: totali → usate nelle regressioni | BO 445 → **437** (dopo fix join area-weighted) · MO 190 → 186 · MI ~1.250 → 1.209 |
| Join originale (centroide-in-poligono) | copriva solo 302/437 (69%), non selettivo sul voto ma corretto prima dell'incontro |

# Appendice B — Mappa degli script (se chiede «dov'è il codice?»)

| Script | Cosa fa |
|---|---|
| `01`–`06` | POI → H3, kdist/tmin via ORS, mappe, diagnostica |
| `07`–`09` | Reddito/OMI/aree statistiche, regressioni equity, decomposizione pub/priv |
| `15`–`25` | Validazione registri, D7/basket, figure e tabelle della tesi |
| `30` | Panel elettorale storico Bologna 1994–2024 |
| `31` | Panel affluenza 2008–2025 |
| `32` | Test pre/post 2021 (Bologna) |
| `33` | Test di stabilità ID sezione Milano (multi-tracciante) |
| `34`–`37`, `40` | Modena: panel, tmin ORS, reddito, misura H3 |
| `38`–`39` | Triple-diff + simmetrizzazione misure |
| `41` | Figura BO vs MO |
| `42`–`45` | Milano: panel, tmin, gradiente, test tre città |
| `46` | **Placebo + event study (la batteria anti-p-hacking)** |
| `47` | **Fix del join cella→sezione (area-weighted, sistemato pre-incontro)** |
| `00b` | Downloader idempotente di tutti i dati elettorali |

Figure pronte da mostrare: `fig_eventstudy_threecity.png` (la più
importante), `fig_bo_vs_mo_gradient.png`, `fig_gradient_1994_2024.png`,
`fig_cdf_income_quintile.png`, `fig_q1_tail_map.png`.
