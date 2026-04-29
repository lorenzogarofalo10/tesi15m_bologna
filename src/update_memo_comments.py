"""
Risponde ai 6 commenti di Lorenzo sul memo_colantone.docx.
Rispetta il formato del documento aggiornato:
  - Heading 1/2: titoli di sezione
  - Normal: testo corpo
  - List Paragraph + bold primo run: voci elenco con etichetta in grassetto
"""
from docx import Document
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docx.shared import Pt
from copy import deepcopy

doc = Document("memo_colantone.docx")
paras = doc.paragraphs


# ── helpers ──────────────────────────────────────────────────────────────────

def _find(frag):
    for i, p in enumerate(paras):
        if frag in p.text:
            return i
    raise ValueError(f"Non trovato: {frag!r}")


def _replace_normal(idx, text):
    """Sostituisce il testo di un paragrafo Normal mantenendo lo stile."""
    p = paras[idx]
    for run in p.runs:
        run.text = ""
    if p.runs:
        p.runs[0].text = text
    else:
        p.add_run(text)


def _insert_after(idx, text, style="Normal", bold_label=None):
    """
    Inserisce un paragrafo dopo idx.
    Se bold_label è valorizzato, il testo viene spezzato in due run:
      - primo run: bold_label in grassetto
      - secondo run: resto del testo normale
    Restituisce il nuovo indice.
    """
    ref = paras[idx]._element
    new_p = OxmlElement("w:p")

    # stile
    new_pr = OxmlElement("w:pPr")
    new_ps = OxmlElement("w:pStyle")
    new_ps.set(qn("w:val"), style)
    new_pr.append(new_ps)
    new_p.append(new_pr)

    if bold_label:
        # run 1: bold
        r1 = OxmlElement("w:r")
        rpr1 = OxmlElement("w:rPr")
        b1 = OxmlElement("w:b")
        rpr1.append(b1)
        r1.append(rpr1)
        t1 = OxmlElement("w:t")
        t1.text = bold_label
        t1.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        r1.append(t1)
        new_p.append(r1)
        # run 2: normale
        r2 = OxmlElement("w:r")
        t2 = OxmlElement("w:t")
        t2.text = text
        t2.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        r2.append(t2)
        new_p.append(r2)
    else:
        r = OxmlElement("w:r")
        t = OxmlElement("w:t")
        t.text = text
        t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        r.append(t)
        new_p.append(r)

    ref.addnext(new_p)
    paras.insert(idx + 1, doc.paragraphs[idx + 1])
    return idx + 1


def _delete_para(idx):
    """Rimuove il paragrafo all'indice idx dall'XML e dalla lista."""
    p = paras[idx]
    p._element.getparent().remove(p._element)
    paras.pop(idx)


# ═══════════════════════════════════════════════════════════════════
# COMMENTO [0] — kfreq e qK: più meccanico e preciso
# ═══════════════════════════════════════════════════════════════════

i_kfreq_intro = _find("kdist misura se le categorie sono raggiungibili, ma non quante")
_replace_normal(
    i_kfreq_intro,
    "Kdist risponde alla domanda \"raggiungo tutte le categorie?\", ma non cattura "
    "né la quantità dell'offerta né la sua qualità. Per questo ho costruito due indicatori "
    "complementari calcolati su raggi fissi r ∈ {1, 3, 5} km."
)

# Aggiorna il bullet kfreq (para successivo, List Paragraph bold)
i_kfreq_bullet = _find("kfreq: proxy della densità di POI per categoria")
p_kfreq = paras[i_kfreq_bullet]
for run in p_kfreq.runs:
    run.text = ""
# Primo run bold
if p_kfreq.runs:
    p_kfreq.runs[0].bold = True
    p_kfreq.runs[0].text = "kfreq_r (copertura a raggio fisso): "
    if len(p_kfreq.runs) > 1:
        p_kfreq.runs[1].text = (
            "per ogni cella home, conta quante delle 10 categorie essenziali hanno "
            "almeno una cella supply entro r km. Valori: 0–10; viene espresso come "
            "frazione sul totale (0–1). Nella specifica r = 1 km: media 0,91, mediana 0,96, "
            "min 0,34 — ovvero la cella meno servita copre solo 3–4 categorie su 10 entro 1 km."
        )
    else:
        p_kfreq.add_run(
            "per ogni cella home, conta quante delle 10 categorie essenziali hanno "
            "almeno una cella supply entro r km. Valori: 0–10; viene espresso come "
            "frazione sul totale (0–1). Nella specifica r = 1 km: media 0,91, mediana 0,96, "
            "min 0,34 — ovvero la cella meno servita copre solo 3–4 categorie su 10 entro 1 km."
        )

# Aggiorna il bullet qK
i_qk_bullet = _find("qK (qualità di copertura a raggio fisso)")
p_qk = paras[i_qk_bullet]
for run in p_qk.runs:
    run.text = ""
if p_qk.runs:
    p_qk.runs[0].bold = True
    p_qk.runs[0].text = "qK_r (indice di qualità della copertura): "
    if len(p_qk.runs) > 1:
        p_qk.runs[1].text = (
            "indice di Jaccard tra il set di categorie coperto da Kdist "
            "(greedy cover ordinato per distanza) e il set di categorie "
            "coperto dal greedy cover ordinato per log(n_POIs) entro r km. "
            "qK_r = |Kdist-set ∩ kfreq-set| / |Kdist-set ∪ kfreq-set|. "
            "Valori vicini a 1 indicano che i servizi più vicini sono anche quelli "
            "con più offerta: nella pratica, qK_r1km è basso (media 0,18), "
            "segnalando che i servizi più vicini e quelli più forniti spesso non coincidono. "
            "Il 12% delle celle ha qK_r1km = 0 (nessuna sovrapposizione). "
            "Utilizzato come variabile dipendente alternativa nel robustness check Step D."
        )
    else:
        p_qk.add_run(
            "indice di Jaccard tra il set di categorie coperto da Kdist "
            "(greedy cover ordinato per distanza) e il set di categorie "
            "coperto dal greedy cover ordinato per log(n_POIs) entro r km. "
            "qK_r = |Kdist-set ∩ kfreq-set| / |Kdist-set ∪ kfreq-set|. "
            "Valori vicini a 1 indicano che i servizi più vicini sono anche quelli "
            "con più offerta: nella pratica, qK_r1km è basso (media 0,18), "
            "segnalando che i servizi più vicini e quelli più forniti spesso non coincidono. "
            "Il 12% delle celle ha qK_r1km = 0 (nessuna sovrapposizione). "
            "Utilizzato come variabile dipendente alternativa nel robustness check Step D."
        )


# ═══════════════════════════════════════════════════════════════════
# COMMENTO [1] — Descrittive sulle 10 categorie (dopo la lista)
# ═══════════════════════════════════════════════════════════════════

i_after_cats = _find(
    "La scelta di queste categorie è inevitabilmente normativa"
)
# Inserisci prima del paragrafo "La scelta..." un blocco descrittivo
i_cur = i_after_cats - 1
i_cur = _insert_after(
    i_cur,
    "La tabella seguente mostra il numero di celle H3 supply (risoluzione 9, ~150 m) "
    "che contengono almeno un POI per ciascuna categoria, calcolato sul dataset OSM "
    "aggiornato al 2023–2024 per il Comune di Bologna. Le categorie con meno celle supply "
    "sono quelle che generano il maggior numero di \"bottleneck\" nel calcolo di Kdist.",
    "Normal"
)
category_rows = [
    ("Transport",      513, "categoria più distribuita; fermate bus e tram permeano l'intera città"),
    ("Parks & green",  402, "parchi comunali e giardini, concentrati ma diffusi"),
    ("Dining",         331, "bar, ristoranti, caffè — forte concentrazione nel centro storico"),
    ("Sport & fitness",292, "palestre e impianti; presenza anche in periferia"),
    ("Civic services", 207, "anagrafe, poste, biblioteche — una per quartiere circa"),
    ("Daily services", 213, "parrucchieri, edicole, tabacchi — capillari"),
    ("Groceries",      192, "supermercati e negozi alimentari"),
    ("Healthcare",     163, "farmacie, ambulatori SSN, medici di base"),
    ("Education",      140, "scuole primarie e secondarie; distribuzione per bacino d'utenza"),
    ("Culture",        106, "categoria più rada; cinema, teatri, musei — perlopiù nel centro"),
]
for cat, n, note in category_rows:
    i_cur = _insert_after(i_cur, f"{n} celle supply — {note}", "List Paragraph",
                          bold_label=f"{cat}: ")


# ═══════════════════════════════════════════════════════════════════
# COMMENTO [2] — IDISE: definizione precisa
# ═══════════════════════════════════════════════════════════════════

i_idise = _find("Indice di deprivazione economica:")
_replace_normal(
    i_idise,
    "Indice di deprivazione economica (IDISE 2021): "
    "l'ISTAT pubblica l'Indice di Disagio Socio-Economico (IDISE) a livello di sezione "
    "censuaria, qui aggregato per area statistica. È un indice composito di 9 sub-indicatori "
    "(dis1–dis9): tasso di disoccupazione, tasso di occupazione (invertito), quota senza diploma, "
    "affollamento abitativo, quota in affitto, famiglie monoparentali, anziani soli, quota stranieri, "
    "edifici ante 1971. Normalizzato a 100 = media nazionale; valori > 100 indicano maggiore disagio. "
    "Disponibile per 68 delle 92 aree statistiche di Bologna (535 celle home su 821; "
    "range 96,4–105,2; media 100,2). "
    "Utilizzato come variabile socioeconomica alternativa nel robustness check Step D."
)
# Aggiorna il primo run bold
p_idise = paras[i_idise]
if p_idise.runs:
    p_idise.runs[0].bold = True


# ═══════════════════════════════════════════════════════════════════
# COMMENTO [3] — Step B: ripristino variabili e riscrittura meccanica
# ═══════════════════════════════════════════════════════════════════

# Para 71: intro formula — aggiorna
i_stepb_intro = _find("Modello stimato (N=809, SE robusti HC3):")
_replace_normal(
    i_stepb_intro,
    "Modello stimato (N=809, errori standard robusti HC3, stimatore Eicker-Huber-White). "
    "Variabile dipendente: kdist_maxdist_km (raggio minimo in km per coprire le 10 categorie). "
    "Specificazione:"
)

# Para 72: era solo "." — sostituiscilo con la formula
i_formula = i_stepb_intro + 1
_replace_normal(
    i_formula,
    "kdist_i = α + β₁·reddito_mediano_k_i + β₂·dist_center_km_i "
    "+ Σⱼ γⱼ·OMI_zone_j + β₃·log(1 + n_contribuenti_i) + β₄·colli_dummy_i + εᵢ"
)

# Para 73: era il risultato con variabili mancanti — riscrivi
i_stepb_res = _find("Risultati: R² = 0,505.")
_replace_normal(
    i_stepb_res,
    "Risultati: R² = 0,505; F = 83,4 (p < 0,001). "
    "reddito_mediano_k: β = +0,031 km per 1.000€ (p < 0,001***) — a parità di posizione "
    "geografica e morfologia, le aree più ricche hanno accessibilità leggermente peggiore "
    "(i servizi si concentrano in zone dense/commerciali, non nelle aree residenziali benestanti). "
    "dist_center_km: β = +0,138 km per km (p < 0,001***) — predittore dominante: "
    "ogni km di distanza dal centro aggiunge 138 m al raggio di copertura. "
    "log(n_contribuenti): β = −0,059 (p < 0,001***) — aree più popolose hanno accesso migliore "
    "(agglomerazione della domanda attrae offerta). "
    "colli_dummy (San Luca): β = +0,199 (p = 0,23, n.s.) — isolamento collinare non è "
    "statisticamente significativo dopo aver controllato per posizione e tipo di zona."
)

# Aggiungi bullet con la definizione di ciascuna variabile indipendente
i_cur = i_stepb_res
vars_defs = [
    ("reddito_mediano_k",
     "reddito imponibile IRPEF mediano per contribuente (Open Data Comune di Bologna, "
     "anno 2023), aggregato per area statistica, espresso in migliaia di euro. "
     "Scelta del mediano — anziché della media — per robustezza rispetto a contribuenti "
     "ad alto reddito (es. area San Luca: media 71.398€, mediano 28.267€)."),
    ("dist_center_km",
     "distanza haversine tra il centroide della cella H3 e Piazza Maggiore (km). "
     "Proxy della posizione geografica nel gradiente centro-periferia."),
    ("C(omi_zone_type)",
     "effetti fissi per tipo di zona OMI (Agenzia delle Entrate): Centrale, "
     "Semicentrale [categoria di riferimento], Periferica, Residenziale, Commerciale. "
     "Cattura la morfologia del mercato immobiliare e la densità commerciale strutturale."),
    ("log(1 + n_contribuenti)",
     "logaritmo naturale del numero di contribuenti residenti nell'area statistica (2023). "
     "Proxy per la dimensione demografica del bacino di domanda; "
     "aree più popolose attraggono più offerta di servizi."),
    ("colli_dummy",
     "indicatore binario per l'area statistica 'San Luca' (Colli). "
     "Controlla per la privazione volontaria da isolamento geografico: "
     "alta quota di reddito ma kdist elevata per ragioni topografiche, "
     "non per scarsa offerta urbana."),
]
for label, desc in vars_defs:
    i_cur = _insert_after(i_cur, desc, "List Paragraph", bold_label=f"{label}: ")


# ═══════════════════════════════════════════════════════════════════
# COMMENTO [4] — Step C: motivazione econometrica e meccanica del SEM
# ═══════════════════════════════════════════════════════════════════

i_moran = _find("Moran’s I sui residui OLS: I = 0,850")
_replace_normal(
    i_moran,
    "Diagnostica spaziale. L'OLS assume errori iid (indipendenti e identicamente distribuiti). "
    "Su una griglia H3 questa assunzione è quasi certamente violata: l'accessibilità di una cella "
    "dipende strutturalmente da quella dei 6 esagoni adiacenti (condividono infrastrutture, "
    "POI di confine, morfologia). Per testarlo, calcolo il Moran's I di Anselin (1988) sui residui OLS, "
    "usando una matrice di pesi Queen basata sul k-ring H3 (6 vicini), row-standardizzata. "
    "Risultato: I = 0,850 (z = 35,3, p < 0,001) — autocorrelazione spaziale fortissima. "
    "Un I vicino a 1 indica che celle con residui positivi (accessibilità peggiore del previsto) "
    "si raggruppano spazialmente, e analogamente per i residui negativi. "
    "Gli OLS sono consistenti ma inefficienti, e le inferenze sui p-value sono distorte."
)

i_sem = _find("Spatial Error Model (ML, PySAL/spreg): λ = 0,977")
_replace_normal(
    i_sem,
    "Scelta del modello spaziale. I Lagrange Multiplier test (Anselin & Bera 1998) "
    "distinguono tra due modelli alternativi: il Spatial Lag Model (SLM, y = ρWy + Xβ + ε, "
    "spillover diretti di accessibilità) e il Spatial Error Model (SEM, y = Xβ + u, u = λWu + ε, "
    "errori correlati spazialmente). I Robust LM indicano preferenza per il SEM "
    "(RLM-Error = 149,0 >> RLM-Lag = 13,9). "
    "Il SEM è stimato con Maximum Likelihood (libreria spreg/PySAL): "
    "λ = 0,977 (p < 0,001) — quasi tutta la varianza residua è spazialmente strutturata. "
    "Nel SEM il coefficiente del reddito crolla da β = +0,031 (OLS) a β = +0,002 (p = 0,47, n.s.): "
    "la correlazione OLS income–kdist era dovuta al co-clustering spaziale delle due variabili "
    "(aree povere e aree con accesso peggiore co-localizzate in periferia), non a un effetto "
    "causale del reddito sull'accessibilità. "
    "Confronto AIC: SEM (−523) >> SLM (+393) >> OLS (+1.552)."
)


# ═══════════════════════════════════════════════════════════════════
# COMMENTO [5] — Step 9: motivazione meccanica, letteratura, variabili
# ═══════════════════════════════════════════════════════════════════

i_step9_mot = _find(
    "i servizi a localizzazione REGOLATA (pubblici/istituzionali) seguono norme amministrative"
)
_replace_normal(
    i_step9_mot,
    "Motivazione e disegno dell'analisi. In Italia la localizzazione di alcuni servizi essenziali "
    "è regolata da norme amministrative che usano criteri demografici — non reddituali — "
    "per l'assegnazione territoriale: SSN e ambulatori (DLgs 502/1992, LEA), scuole pubbliche "
    "(DPR 233/1998, dimensionamento scolastico), verde urbano (DM 1444/1968, 9 m²/abitante). "
    "I servizi privati, invece, si localizzano in risposta alla domanda di mercato, "
    "correlata con il potere d'acquisto locale. "
    "La decomposizione testa se la disuguaglianza di accesso sia attribuibile al fallimento "
    "della provision pubblica o al sorting di mercato, seguendo la logica di "
    "Allcott et al. (2019, QJE) sui food deserts negli USA — che mostrano come le differenze "
    "di accesso alimentare per reddito siano quasi interamente spiegate dalla domanda, non dall'offerta."
)

i_step9_ols = _find("Risultati OLS (N=809, SE robusti HC3): β_pubblico = +0,021")
_replace_normal(
    i_step9_ols,
    "Costruzione delle variabili. Le 10 categorie essenziali sono partizionate in due gruppi: "
    "PUBLIC (Healthcare, Education, Civic services, Transport, Parks & green) e "
    "PRIVATE (Groceries, Daily services, Sport & fitness, Dining, Culture). "
    "Per ciascun gruppo viene ricalcolato il greedy cover algorithm (lo stesso di Kdist) "
    "usando come target solo le categorie del gruppo: kdist_pub e kdist_prv sono i raggi minimi "
    "per coprire rispettivamente le 5 categorie pubbliche e le 5 private. "
    "Entrambe le variabili coprono il 100% delle 820 celle home "
    "(mediana kdist_pub = 0,60 km; mediana kdist_prv = 0,69 km). "
    "Il modello OLS e SEM viene poi stimato separatamente per ciascun gruppo "
    "con la stessa specificazione baseline (reddito_mediano_k + dist_center_km + OMI FE + controlli). "
    "Risultati OLS (N=809, HC3): β_pubblico = +0,021 km per 1.000€ (p = 0,001***); "
    "β_privato = +0,037 km per 1.000€ (p < 0,001***). "
    "Il coefficiente privato è il 72% più alto di quello pubblico, coerente con l'ipotesi "
    "che il mercato discrimini maggiormente per reddito."
)


# ═══════════════════════════════════════════════════════════════════
# Salva
# ═══════════════════════════════════════════════════════════════════
doc.save("memo_colantone.docx")
print("Salvato: memo_colantone.docx")
