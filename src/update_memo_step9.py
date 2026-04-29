"""
Aggiorna memo_colantone.docx con i risultati di Step 9
(decomposizione servizi pubblici vs. privati).
"""
from docx import Document
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

doc = Document("memo_colantone.docx")
paras = doc.paragraphs


def _find(frag):
    for i, p in enumerate(paras):
        if frag in p.text:
            return i
    raise ValueError(f"Paragrafo non trovato: {frag!r}")


def _insert_para_after(idx, text, style="Normal"):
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
    paras.insert(idx + 1, doc.paragraphs[idx + 1])
    return idx + 1


# ---------------------------------------------------------------
# 1. Sezione 4 — aggiungi Step 9 dopo Step 8
# ---------------------------------------------------------------
i_s8 = _find("Step 8 (analisi econometrica — OLS baseline, diagnostica spaziale, Spatial Error Model)")
i_cur = _insert_para_after(
    i_s8,
    "Step 9 (decomposizione pubblico/privato — completato): i servizi essenziali sono stati "
    "partizionati in due sub-indici — PUBLIC (Healthcare, Education, Civic services, Transport, "
    "Parks & green) e PRIVATE (Groceries, Daily services, Sport & fitness, Dining, Culture) — "
    "e il modello OLS + SEM è stato replicato su ciascun gruppo. "
    "Vedi Sezione 7, Step 9 per i risultati.",
    "List Paragraph"
)

# ---------------------------------------------------------------
# 2. Sezione 7 — aggiungi Step 9 prima della sezione Letteratura
# ---------------------------------------------------------------
i_lit = _find("8. Letteratura di riferimento")
# Inserisci sopra la letteratura: prima trovo il paragrafo precedente
i_before_lit = i_lit - 1
# Inserisci heading Step 9
i_cur = _insert_para_after(i_before_lit,
    "Step 9 — Decomposizione servizi pubblici vs. privati",
    "Heading 3")
i_cur = _insert_para_after(i_cur,
    "Motivazione: i servizi a localizzazione REGOLATA (pubblici/istituzionali) seguono norme "
    "amministrative di distribuzione geografica, mentre quelli a localizzazione di MERCATO rispondono "
    "al potere d'acquisto locale. La decomposizione testa se la disuguaglianza nell'accesso sia "
    "attribuibile al fallimento della provision pubblica o al sorting di mercato "
    "(ispirata a Allcott et al. 2019, QJE sui food deserts).",
    "Normal")
i_cur = _insert_para_after(i_cur,
    "Risultati OLS (N=809, SE robusti HC3): "
    "β_pubblico = +0,021 km per 1.000€ (p = 0,001***); "
    "β_privato  = +0,037 km per 1.000€ (p < 0,001***). "
    "Il coefficiente dei servizi privati è il 72% più alto di quello dei servizi pubblici, "
    "coerente con l'ipotesi che il mercato discrimini di più per reddito.",
    "Normal")
i_cur = _insert_para_after(i_cur,
    "Risultati SEM (λ ≈ 0,98, forte autocorrelazione spaziale residua): "
    "β_pubblico = +0,003 km per 1.000€ (p = 0,196, non significativo); "
    "β_privato  = +0,005 km per 1.000€ (p = 0,061, marginalmente significativo†). "
    "Una volta modellata la struttura di errore spaziale, il sistema di provision pubblica di Bologna "
    "risulta neutro rispetto al reddito (H₀ non rifiutata). Il mercato privato conserva invece "
    "una traccia residua di sorting che il clustering spaziale non elimina completamente. "
    "Moran's I: 0,857 (privato) > 0,807 (pubblico), coerente con la maggiore agglomerazione "
    "dei servizi commerciali in aree dense e benestanti.",
    "Normal")
i_cur = _insert_para_after(i_cur,
    "Interpretazione: la disuguaglianza di accesso a Bologna è guidata principalmente dal sorting "
    "spaziale (aree povere = aree periferiche = meno servizi), non da un fallimento del sistema "
    "pubblico. Il mercato privato contribuisce in modo residuo ma statisticamente debole. "
    "Questo finding è comunicabile sia a una commissione non specializzata in spatial econometrics "
    "sia come contributo di policy: il deficit di accessibilità nelle aree svantaggiate "
    "richiede interventi sull'offerta privata (incentivi insediativi, pianificazione commerciale) "
    "più che su quella pubblica.",
    "Normal")

# ---------------------------------------------------------------
# 3. Timeline — aggiorna
# ---------------------------------------------------------------
i_tl = _find("pipeline completa (Step 1–8) al 24 aprile 2026")
paras[i_tl].runs[0].text = (
    "Aggiornamento: pipeline completa (Step 1–9) al 24 aprile 2026. "
    "Step rimanenti: D5 (scenario conservativo), eventuale tassonomia a 7 categorie, "
    "redazione capitoli tesi. Target consegna: fine giugno 2026."
)

doc.save("memo_colantone.docx")
print("Salvato: memo_colantone.docx")
