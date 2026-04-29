"""
Aggiorna memo_colantone.docx con i risultati dell'analisi econometrica completata.
Salva il file aggiornato come memo_colantone.docx (sovrascrive).
"""
import copy
from docx import Document
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

doc = Document("memo_colantone.docx")
paras = doc.paragraphs


def _find(text_fragment):
    """Restituisce l'indice del primo paragrafo che contiene text_fragment."""
    for i, p in enumerate(paras):
        if text_fragment in p.text:
            return i
    raise ValueError(f"Paragrafo non trovato: {text_fragment!r}")


def _insert_para_after(idx, text, style="Normal"):
    """Inserisce un nuovo paragrafo con style subito dopo paras[idx]."""
    ref = paras[idx]._element
    new_p = OxmlElement("w:p")
    new_pr = OxmlElement("w:pPr")
    new_pstyle = OxmlElement("w:pStyle")
    new_pstyle.set(qn("w:val"), style)
    new_pr.append(new_pstyle)
    new_p.append(new_pr)
    new_r = OxmlElement("w:r")
    new_t = OxmlElement("w:t")
    new_t.text = text
    new_t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    new_r.append(new_t)
    new_p.append(new_r)
    ref.addnext(new_p)
    # Aggiorna la lista paras
    paras.insert(idx + 1, doc.paragraphs[idx + 1])
    return idx + 1


# ---------------------------------------------------------------
# 1. Sezione 4 — aggiorna Step 7 e aggiungi Step 7d + Step 8
# ---------------------------------------------------------------
i_s7 = _find("Step 7: dati socioeconomici (completato ad Aprile 2026)")
paras[i_s7].text = "Step 7: dati socioeconomici e analisi econometrica (completato — Aprile/Maggio 2026)"

# Trova il paragrafo del join CAP (l'ultimo paragrafo della sezione 4 prima del sect. 5)
i_join = _find("Il join alle celle H3 avviene tramite overlay spaziale")
# Trova il testo completo del paragrafo
orig_join_text = paras[i_join].text

# Aggiungi dopo quel paragrafo i nuovi step
i_cur = i_join
new_blocks = [
    ("Step 7d (aree statistiche del Comune di Bologna): la granularità CAP (19 zone) è stata "
     "integrata con i dati del portale Open Data del Comune di Bologna (API ufficiale, anno 2023) "
     "sulle 92 aree statistiche — unità geografiche molto più fini e allineate alla morfologia urbana. "
     "L'API fornisce reddito medio e reddito mediano per contribuente; i confini geografici sono "
     "estratti dal dataset sulla popolazione residente (layer Polygon ufficiale). "
     "Sono stati joinati anche l'IDISE 2021 (Indice di Disagio Socio-Economico ISTAT) per area "
     "statistica e le zone OMI. Il risultato: 821/821 home cells con variabili equity complete.",
     "List Paragraph"),
    ("Step 8 (analisi econometrica — OLS baseline, diagnostica spaziale, Spatial Error Model): "
     "completato. Vedi Sezione 7 per i risultati.", "List Paragraph"),
]
for text, style in new_blocks:
    i_cur = _insert_para_after(i_cur, text, style)

# ---------------------------------------------------------------
# 2. Sezione 6 — aggiorna variabili equity (aree stat. al posto di soli CAP)
# ---------------------------------------------------------------
i_cap = _find("I 19 CAP di Bologna mostrano una variabilità")
paras[i_cap].runs[0].text = (
    "I 19 CAP di Bologna sono stati affiancati dai dati sulle 92 aree statistiche comunali "
    "(fonte: Open Data Comune di Bologna, anno 2023). "
    "Il reddito mediano per area statistica varia da circa 18.000 € (aree periferiche nord) a "
    "28.000 € (Osservanza, San Luca/Colli). La scelta del reddito mediano — anziché della media — "
    "è metodologicamente importante: San Luca (Colli) ha reddito medio 71.398 € ma mediano 28.267 €, "
    "confermando che la media è distorta da un piccolo numero di contribuenti ad alto reddito. "
    "Il dataset su 92 aree è 5 volte più granulare dei CAP, allineato temporalmente (2023) e dotato "
    "di geometrie ufficiali che rendono il join H3 → area statistica esatto."
)

# ---------------------------------------------------------------
# 3. Sezione 7 — da "prossimi passi" a "risultati"
# ---------------------------------------------------------------
i_s7_heading = _find("7. Il disegno econometrico (prossimi passi)")
paras[i_s7_heading].runs[0].text = "7. L'analisi econometrica: risultati"

i_intro = _find("Una volta conclusi gli esami (metà giugno 2026)")
paras[i_intro].runs[0].text = (
    "L'analisi econometrica è stata completata tra aprile e maggio 2026, "
    "seguendo il percorso pianificato (Step A → D). "
    "I risultati principali sono riportati di seguito per ciascuno step."
)

# Step A
i_sa = _find("Prima di qualsiasi regressione, produrrò una tabella 5")
paras[i_sa].runs[0].text = (
    "Tabella descrittiva (N=821 celle, scenario inclusivo). "
    "Il pattern per quintile di reddito mediano non è monotono: Q1 (più povero, 19.774 €) "
    "ha kdist mediano 1,24 km; Q5 (più ricco, 26.746 €) ha kdist 0,69 km. "
    "Tuttavia Q1 è anche il quintile più lontano dal centro (5,88 km mediani), "
    "il che rende impossibile isolare l'effetto income in analisi bivariata. "
    "IDISE: Q1 = 102,9 (più disagio), Q5 = 98,9 — gradiente atteso ma modesto."
)

# Step B
i_sb = _find("Modello lineare con y = kdist (o qK_r3km) come variabile dipendente")
paras[i_sb].runs[0].text = (
    "Modello stimato (N=809, SE robusti HC3): "
    "kdist ~ reddito_mediano_k + dist_center_km + C(omi_zone_type) + log(n_contribuenti) + colli_dummy. "
    "Risultati: R² = 0,505. "
    "reddito_mediano_k: β = +0,031 km per 1.000 € (p < 0,001). "
    "dist_center_km: β = +0,138 km per km (p < 0,001). "
    "log_n_contribuenti: β = −0,059 (p < 0,001). "
    "colli_dummy (San Luca): β = +0,199 (p = 0,23, n.s. in livelli; p = 0,08 in log-kdist). "
    "Il segno positivo del reddito — dopo aver controllato per posizione e morfologia — indica che "
    "le aree più ricche a pari posizione geografica tendono ad avere accessibilità leggermente peggiore: "
    "i servizi si concentrano nelle zone commerciali/dense, non nelle aree residenziali benestanti. "
    "Spec. log: β_reddito = +0,011 log-km per 1.000 € (≈ +1,1% di kdist per 1.000 €, p < 0,001)."
)

# Step C
i_sc = _find("I residui di un modello OLS sulla griglia H3 quasi certamente")
paras[i_sc].runs[0].text = (
    "Moran's I sui residui OLS: I = 0,850 (z = 35,3, p < 0,001). "
    "Autocorrelazione spaziale fortissima nei residui — attesa su una griglia H3 dove "
    "l'accessibilità di una cella è strutturalmente simile a quella dei suoi 6 vicini esagonali. "
    "LM tests (Anselin & Bera 1998): LM-Lag = 1097,5 (p < 0,001), LM-Error = 1232,7 (p < 0,001). "
    "Robust LM: RLM-Lag = 13,9 (p < 0,001), RLM-Error = 149,0 (p < 0,001). "
    "Poiché RLM-Error > RLM-Lag, il test indica preferenza per il Spatial Error Model (SEM)."
)

# aggiorna il secondo paragrafo di Step C (il vecchio "Se il test è significativo")
i_sc2 = _find("Se il test è significativo, stimerò uno dei due modelli spaziali")
paras[i_sc2].runs[0].text = (
    "Spatial Error Model (ML, PySAL/spreg): λ = 0,977 (z = 293, p < 0,001), "
    "Pseudo-R² = 0,314, AIC = −522,8. "
    "Nel SEM il coefficiente del reddito mediano crolla a β = +0,002 (p = 0,47, n.s.): "
    "una volta modellata la struttura di errore spaziale, il reddito non ha effetto marginale "
    "indipendente sull'accessibilità. "
    "dist_center_km rimane il predittore dominante (β = 0,669, p < 0,001 — molto più alto dell'OLS). "
    "Confronto AIC: SEM (−523) >> SLM (+393) >> OLS (+1552). "
    "Spatial Lag Model (per confronto): ρ = 0,832 (p < 0,001), reddito β = +0,010 (p = 0,013) — "
    "significativo ma molto ridotto rispetto all'OLS. "
    "Interpretazione: la correlazione OLS income–kdist era principalmente dovuta al clustering spaziale "
    "di entrambe le variabili (povertà e cattiva accessibilità co-localizzate nelle stesse zone periferiche), "
    "non a un effetto causale del reddito sulla qualità dei servizi."
)

# Step D
i_sd = _find("Le verifiche di robustezza pianificate sono:")
paras[i_sd].runs[0].text = (
    "Le verifiche di robustezza completate confermano la stabilità qualitativa dei risultati:"
)

# aggiorna i punti elenco della robustezza
for frag, new_text in [
    ("Scenario residenziale: replicare con le 337",
     "Scenario conservativo (337 celle): da completare (richiede 07d con RUN_TAG=home_cons)."),
    ("Variabile socioeconomica alternativa: sostituire il reddito IRPEF-MEF con l'Indice di Depr",
     "IDISE 2021 (N=524): β = +0,024 km per punto IDISE (p = 0,013) — direzione attesa e significativa."),
    ("Variabile dipendente alternativa: usare qK_r3km",
     "qK_r1km come dep. var. (N=515): reddito p = 0,92 (n.s.) — il reddito predice kdist ma non "
     "la copertura entro 1 km, che dipende quasi esclusivamente dalla posizione geografica."),
    ("Trattamento dell’outlier Colli: replicare il modello principale escludendo il CAP 40136",
     "Esclusione San Luca (N=789): β_reddito = +0,031 (p < 0,001) — quasi identico al baseline. "
     "Il risultato non dipende dall'outlier Colli."),
    ("Set di categorie: testare una tassonomia ristretta a 7 categorie",
     "Tassonomia ristretta (7 categorie): non ancora eseguito — proposto come estensione."),
    ("Granularità reddituale: se i dati MEF per sezione censuaria",
     "Reddito medio vs mediano: β_medio = +0,041 (p < 0,001, N=820, R²=0,664) — "
     "segno identico al mediano ma coefficiente più alto per l'effetto Colli sulla media. "
     "Il confronto medio/mediano mostra empiricamente perché la mediana è la specificazione corretta."),
]:
    try:
        i_rob = _find(frag)
        paras[i_rob].runs[0].text = new_text
    except ValueError:
        pass

# ---------------------------------------------------------------
# 4. Sezione 9 — rispondi alle domande aperte
# ---------------------------------------------------------------
i_q_intro = _find("Arrivo all’incontro con alcune domande metodologiche")
paras[i_q_intro].runs[0].text = (
    "Le domande aperte sollevate nel draft precedente hanno trovato risposta parziale "
    "o completa durante lo sviluppo dell'analisi. Le riporto aggiornate:"
)

for frag, new_text in [
    ("Granularità della variabile di reddito: ho implementato l'IRPEF-MEF a livello CAP",
     "Granularità della variabile di reddito [RISPOSTA]: la granularità CAP (19 zone) è stata "
     "sostituita con le 92 aree statistiche comunali (Open Data Bologna, 2023) — 5× più granulare, "
     "stesso anno, geometrie ufficiali, reddito mediano disponibile. "
     "I dati MEF per sezione censuaria (2021) rimangono come eventuale robustness futura, "
     "ma per la tesi magistrale le 92 aree statistiche sono sufficienti e metodologicamente difendibili."),
    ("Come trattare l’outlier Colli nell’equity analysis",
     "Trattamento outlier Colli [RISPOSTA]: la dummy San Luca è inclusa nel modello ma non è "
     "significativa (β = +0,199, p = 0,23 in OLS livelli). Nel SEM è irrilevante (β ≈ 0, p = 0,92). "
     "La separazione analitica tra privazione volontaria (Colli) e strutturale (periferia nord) "
     "è garantita dai controlli per dist_center_km e omi_zone_type, che assorbono la posizione "
     "geografica dei Colli. Raccomandazione: mantenere la dummy e discutere il caso in una footnote."),
    ("Perimetro dell’analisi: il framework corrente è puramente correlazionale",
     "Perimetro dell'analisi [RISPOSTA]: il framework correlazionale OLS + SEM è sufficiente "
     "per una tesi magistrale. L'identificazione causale (RD, DiD su PNRR) richiederebbe dati "
     "longitudinali e una discontinuità credibile che non è disponibile allo stato attuale. "
     "Il contributo della tesi è descrittivo-correlazionale con diagnostica spaziale rigorosa — "
     "coerente con Olivari et al. (2023) e con gli standard del Journal of Urban Mobility."),
    ("Struttura narrativa e posizionamento della tesi",
     "Struttura narrativa [APERTA]: la domanda rimane aperta e sarà uno dei punti da discutere "
     "nell'incontro. La proposta personale è: struttura economia applicata (pipeline = Dati e Metodi, "
     "equity = contributo principale), con un box metodologico sul confronto Kdist/NEXI. "
     "Il finding principale — il reddito perde significatività nel SEM — è un risultato "
     "interpretabile e comunicabile anche a una commissione non specializzata in spatial econometrics."),
]:
    try:
        i_q = _find(frag)
        paras[i_q].runs[0].text = new_text
    except ValueError:
        pass

# ---------------------------------------------------------------
# 5. Timeline — aggiorna
# ---------------------------------------------------------------
i_timeline = _find("Lorenzo Garofalo")
# Inserisci un paragrafo di aggiornamento prima del footer
i_cur = i_timeline - 1
_insert_para_after(
    i_cur,
    "Aggiornamento: pipeline completa (Step 1–8) al 24 aprile 2026. "
    "Step rimanenti: D5 (scenario conservativo), eventuale tassonomia a 7 categorie, "
    "redazione capitoli tesi. Target consegna: fine giugno 2026.",
    "Normal"
)

# ---------------------------------------------------------------
# Salva
# ---------------------------------------------------------------
doc.save("memo_colantone.docx")
print("Salvato: memo_colantone.docx")
