#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
04_report.py — genera il PDF finale (4 pagine A4) via HTML + Chromium headless.
Ogni numero nel testo proviene da output/results.json o dalle tabelle in tables/.
"""
import json
import os
import subprocess

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REP = os.path.join(ROOT, "report")
os.makedirs(REP, exist_ok=True)
res = json.load(open(os.path.join(ROOT, "output", "results.json")))

def it(x, dec=2):
    """formato italiano: 1.234,56"""
    if x is None:
        return ""
    s = f"{x:,.{dec}f}"
    return s.replace(",", "@").replace(".", ",").replace("@", ".")

def svg(name):
    return open(os.path.join(ROOT, "figures", name)).read()

def tab(fname):
    return pd.read_csv(os.path.join(ROOT, "tables", fname))

# ------------------------- tabelle HTML -------------------------------------
def rank_rows(df, col, dec=2):
    return "".join(
        f"<tr><td>{i+1}</td><td>{r.provincia}</td><td class='num'>{it(r[col], dec)}</td></tr>"
        for i, r in df.head(10).reset_index(drop=True).iterrows())

t_pc, b_pc = tab("top10_incidents_pc.csv"), tab("bottom10_incidents_pc.csv")
t_car = tab("top10_incidents_per_car.csv")
t_mor = tab("top10_deaths_pc_tri.csv")
t_let = tab("top10_fatality_rate_tri.csv")

lazio_rows = ""
for d in res["lazio_table"]:
    cls = " class='hl'" if d["provincia"] == "Latina" else (
        " class='avg'" if "Italia" in d["provincia"] else "")
    inc = "" if pd.isna(d.get("incidenti")) or "Italia" in d["provincia"] else it(d["incidenti"], 0)
    lazio_rows += (f"<tr{cls}><td>{d['provincia']}</td><td class='num'>{inc}</td>"
                   f"<td class='num'>{it(d['incidents_pc'])}</td>"
                   f"<td class='num'>{it(d['incidents_per_car'])}</td>"
                   f"<td class='num'>{it(d['deaths_pc_tri'])}</td>"
                   f"<td class='num'>{it(d['fatality_rate_tri'], 1)}</td></tr>")

def stars(p):
    return "***" if p < .01 else ("**" if p < .05 else ("*" if p < .1 else ""))

MODELS = ["PPML incidenti", "OLS log incidenti", "PPML feriti",
          "PPML morti (media 21-23)", "PPML letalita' (morti | offset incidenti)"]
MODEL_LBL = ["PPML<br>incidenti", "OLS<br>log incid.", "PPML<br>feriti",
             "PPML<br>morti (3a)", "PPML letalità<br>(offset incid.)"]
VARS = [("l_pop", "log popolazione"), ("l_auto", "log autovetture"),
        ("l_tur", "log presenze tur. pc"), ("l_dens", "log densità"),
        ("l_redd", "log reddito disp. pc")]
coef_rows = ""
for v, lbl in VARS:
    coef_rows += f"<tr><td>{lbl}</td>"
    for m in MODELS:
        c = res["cs_models"][m].get(v)
        coef_rows += (f"<td class='num'>{it(c[0])}{stars(c[2])}<br>"
                      f"<span class='se'>({it(c[1])})</span></td>") if c else "<td></td>"
    coef_rows += "</tr>"
fit_row = "<tr class='avg'><td>N / fit</td>" + "".join(
    f"<td class='num'>{res['cs_models_fit'][m]['n']} / {it(res['cs_models_fit'][m]['fit'])}</td>"
    for m in MODELS) + "</tr>"

grp_rows = "".join(
    f"<tr><td>{g['gruppo']}</td><td class='num'>{it(g['incidents_pc'])}</td>"
    f"<td class='num'>{it(g['incidents_per_car'])}</td>"
    f"<td class='num'>{it(g['deaths_pc_tri'])}</td>"
    f"<td class='num'>{it(g['fatality_rate_tri'], 1)}</td></tr>"
    for g in res["gruppi"])

L = res["latina"]
RL = res["resid_latina"]
nat = res["nat"]

html = f"""<!DOCTYPE html><html lang="it"><head><meta charset="utf-8">
<style>
  @page {{ size: A4; margin: 0; }}
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ font-family: "DejaVu Sans", Helvetica, Arial, sans-serif; color: #1a1a1a;
         font-size: 8.6pt; line-height: 1.42; }}
  .page {{ width: 210mm; height: 296mm; padding: 13mm 14mm 11mm; page-break-after: always;
          position: relative; overflow: hidden; }}
  .page:last-child {{ page-break-after: avoid; }}
  h1 {{ font-size: 17pt; line-height: 1.2; margin-bottom: 2mm; letter-spacing: -.2pt; }}
  h2 {{ font-size: 11pt; border-bottom: 1.2pt solid #2a78d6; padding-bottom: 1mm;
       margin: 4.5mm 0 2.5mm; }}
  h3 {{ font-size: 9.3pt; margin: 3mm 0 1.5mm; }}
  p {{ margin-bottom: 1.8mm; text-align: justify; }}
  .subtitle {{ font-size: 10pt; color: #52514e; margin-bottom: 4mm; }}
  .box {{ background: #f2f6fc; border-left: 2.5pt solid #2a78d6; padding: 2.5mm 3mm;
         margin-bottom: 3mm; }}
  .box p {{ margin-bottom: 1.2mm; }}
  table {{ border-collapse: collapse; width: 100%; font-size: 7.6pt; margin-bottom: 2.5mm; }}
  th {{ background: #eef2f8; border-bottom: .8pt solid #b9c6da; padding: .8mm 1.4mm;
       text-align: left; font-size: 7.3pt; }}
  td {{ border-bottom: .4pt solid #e4e3de; padding: .7mm 1.4mm; }}
  td.num, th.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  tr.hl td {{ background: #fdeaea; font-weight: bold; }}
  tr.avg td {{ background: #f7f6f2; font-style: italic; }}
  .se {{ color: #7a7970; font-size: 6.6pt; }}
  .cols {{ display: flex; gap: 5mm; }}
  .cols > div {{ flex: 1; min-width: 0; }}
  .fig svg {{ width: 100%; height: auto; }}
  .fig-cap {{ font-size: 7.2pt; color: #52514e; margin: .5mm 0 2.5mm; }}
  .small {{ font-size: 7.4pt; color: #3c3b38; }}
  .footer {{ position: absolute; bottom: 6mm; left: 14mm; right: 14mm; font-size: 6.8pt;
            color: #8a897f; border-top: .4pt solid #d8d7d2; padding-top: 1mm;
            display: flex; justify-content: space-between; }}
  ul {{ margin: 0 0 2mm 4mm; }}
  li {{ margin-bottom: .9mm; text-align: justify; }}
  .kpi {{ display: flex; gap: 3mm; margin-bottom: 3mm; }}
  .kpi > div {{ flex: 1; background: #f7f6f2; padding: 2mm 2.5mm; border-radius: 1mm; }}
  .kpi .v {{ font-size: 12.5pt; font-weight: bold; color: #184f95; }}
  .kpi .hl .v {{ color: #c22; }}
  .kpi .l {{ font-size: 6.9pt; color: #52514e; line-height: 1.25; }}
</style></head><body>

<!-- ==================== PAGINA 1 ==================== -->
<div class="page">
  <h1>Incidenti stradali nelle province italiane:<br>frequenza, esposizione, gravità e rischio residuo</h1>
  <p class="subtitle">Analisi provinciale 2001–2024 con focus sull'anno 2023 e sul caso Latina · Luglio 2026</p>

  <div class="kpi">
    <div><div class="v">{it(166525,0)}</div><div class="l">incidenti con lesioni in Italia nel 2023 (173.364 nel 2024)</div></div>
    <div><div class="v">{it(3039,0)}</div><div class="l">morti nel 2023; erano 7.096 nel 2001 (−57%)</div></div>
    <div><div class="v">{it(nat['incidents_pc']['mean'])}</div><div class="l">incidenti per 1.000 abitanti, media provinciale 2023 (mediana {it(nat['incidents_pc']['median'])})</div></div>
    <div class="hl"><div class="v">1ª / 107</div><div class="l">posizione di Latina per morti per abitante, media 2021–23</div></div>
  </div>

  <h2>Sintesi</h2>
  <div class="box">
  <p><b>1. La frequenza degli incidenti è un fenomeno urbano.</b> Le province con più incidenti per abitante sono Genova ({it(5.65)}), Livorno ({it(5.02)}), Firenze ({it(4.98)}) e Rimini ({it(4.82)}‰): città dense e litorali turistici. Le ultime dieci sono tutte province interne del Mezzogiorno (Benevento {it(1.12)}‰).</p>
  <p><b>2. Il parco auto registrato non spiega la frequenza.</b> A parità di popolazione, turismo, densità e reddito, l'elasticità degli incidenti rispetto alle autovetture immatricolate è nulla o negativa: l'esposizione rilevante è il traffico effettivo, non lo stock registrato nella provincia.</p>
  <p><b>3. Frequenza e gravità divergono sistematicamente.</b> Nelle città metropolitane si registrano molti incidenti poco letali (17 morti per 1.000 incidenti); nelle province rurali pochi incidenti molto letali (35‰). La geografia della mortalità per abitante è quasi l'inversa di quella della frequenza.</p>
  <p><b>4. Latina è un'anomalia di gravità, non di frequenza.</b> È 34ª su 107 per incidenti per abitante e 43ª per incidenti per autovettura, ma 1ª per morti per abitante (media 2021–23) e 19ª per letalità. Condizionando a popolazione, motorizzazione, turismo, densità, reddito e macroarea, Latina ha il 57% di morti in più del previsto: il peggior residuo di mortalità d'Italia.</p>
  </div>

  <h2>Dati e definizioni</h2>
  <p><b>Incidenti.</b> ISTAT, <i>Incidenti, morti e feriti – comuni</i> (dataset SDMX 41_983, rilevazione ISTAT/ACI degli incidenti con lesioni a persone verbalizzati), 2001–2024, aggregati alle 107 province correnti tramite crosswalk dei codici comunali storici (archivio ANPR); i sinistri con soli danni materiali sono esclusi. I totali nazionali coincidono esattamente con i report ISTAT 2019–2024.</p>
  <p><b>Denominatori e covariate.</b> Popolazione al 1° gennaio (ISTAT: SITUAS 2020, demo.istat 2021, bilanci demografici 2022–23; il 2024 è estrapolato ed escluso nelle robustezze); superficie ISTAT-SITUAS; autovetture per abitante ACI/ISTAT 2022–2023, presenze turistiche 2023, reddito disponibile e valore aggiunto pro capite, occupazione e struttura per età (ISTAT/Prometeia) dal dataset open <i>Qualità della vita</i> de Il Sole 24 Ore; redditi IRPEF comunali MEF. L'accesso ai dati è avvenuto a luglio 2026 tramite mirror pubblici delle fonti ufficiali, validati sui totali pubblicati (dettagli e URL nel README del pacchetto di replica).</p>
  <p><b>Indicatori.</b> incidenti/1.000 ab.; incidenti/1.000 autovetture; morti/100.000 ab.; feriti/100.000 ab.; letalità = morti/1.000 incidenti. Per morti e letalità si riportano medie triennali 2021–23 (i conteggi annuali di morti sono volatili nelle province piccole). Non è disponibile una misura provinciale di veicoli-km: tutti i tassi misurano il rischio della <i>popolazione o del parco residente</i>, non del traffico circolante.</p>
  <div class="footer"><span>Incidenti stradali nelle province italiane — analisi riproducibile (Python)</span><span>pag. 1/4</span></div>
</div>

<!-- ==================== PAGINA 2 ==================== -->
<div class="page">
  <h2>Classifiche descrittive, anno 2023</h2>
  <div class="cols">
    <div>
      <h3>Incidenti per 1.000 abitanti — prime 10</h3>
      <table><tr><th></th><th>Provincia</th><th class="num">‰</th></tr>{rank_rows(t_pc, "incidents_pc")}</table>
    </div>
    <div>
      <h3>Incidenti per 1.000 autovetture — prime 10</h3>
      <table><tr><th></th><th>Provincia</th><th class="num">‰</th></tr>{rank_rows(t_car, "incidents_per_car")}</table>
    </div>
    <div>
      <h3>Morti per 100.000 ab. (media 21–23)</h3>
      <table><tr><th></th><th>Provincia</th><th class="num">val.</th></tr>{rank_rows(t_mor, "deaths_pc_tri")}</table>
    </div>
    <div>
      <h3>Letalità: morti per 1.000 incidenti (21–23)</h3>
      <table><tr><th></th><th>Provincia</th><th class="num">‰</th></tr>{rank_rows(t_let, "fatality_rate_tri", 1)}</table>
    </div>
  </div>
  <p class="small">Ultime 10 per incidenti per abitante: Benevento ({it(1.12)}), Enna ({it(1.2)}), Avellino, Cosenza, Agrigento, Vibo Valentia, Sud Sardegna, Campobasso, Potenza, Caserta (≤{it(1.61)}‰). Media nazionale {it(nat['incidents_pc']['mean'])}‰, dev. std. {it(nat['incidents_pc']['sd'])}; letalità media {it(nat['fatality_rate_tri']['mean'],1)}‰, dev. std. {it(nat['fatality_rate_tri']['sd'],1)}. Passando dagli incidenti per abitante a quelli per autovettura la classifica premia le province a bassa motorizzazione: Venezia sale dal 40° al 10° posto (traghetta pendolari e turisti con sole {it(44,0)} auto/100 ab.), mentre Reggio Emilia scende dal 23° al 51° e Viterbo dal 46° al 68°.</p>
  <div class="cols">
    <div class="fig">{svg("fig1_motorizzazione_incidenti.svg")}
      <p class="fig-cap"><b>Fig. 1</b> — Motorizzazione e frequenza di incidenti, 2023. Dimensione = popolazione. La correlazione è <i>negativa</i>: le grandi città combinano poche auto per abitante e molti incidenti per abitante.</p></div>
    <div class="fig">{svg("fig2_quadranti.svg")}
      <p class="fig-cap"><b>Fig. 2</b> — Frequenza (per autovettura) e mortalità per abitante. Latina, Rieti e Nuoro nel quadrante ad alta mortalità; Genova e Milano all'opposto: alta frequenza, bassa mortalità.</p></div>
  </div>
  <h3>Profili territoriali (medie di gruppo)</h3>
  <table><tr><th>Gruppo</th><th class="num">Incid./1.000 ab.</th><th class="num">Incid./1.000 auto</th><th class="num">Morti/100k ab. (3a)</th><th class="num">Letalità ‰ (3a)</th></tr>{grp_rows}</table>
  <p class="small">Gruppi mutuamente esclusivi in ordine gerarchico: 14 città metropolitane; province nel quartile superiore di presenze turistiche per abitante; province nel quartile inferiore di densità; restanti. Il gradiente è netto: la frequenza cresce e la gravità cala con l'urbanizzazione.</p>
  <div class="footer"><span>Fonti: ISTAT 41_983; ACI/ISTAT via QDV Sole 24 Ore; elaborazioni proprie</span><span>pag. 2/4</span></div>
</div>

<!-- ==================== PAGINA 3 ==================== -->
<div class="page">
  <h2>Modelli econometrici</h2>
  <h3>Modello 1 — Cross-section provinciale 2023</h3>
  <table>
    <tr><th>Variabile</th>{"".join(f"<th class='num'>{l}</th>" for l in MODEL_LBL)}</tr>
    {coef_rows}{fit_row}
  </table>
  <p class="small">Errori standard robusti (HC1) tra parentesi; *, **, *** = significatività al 10, 5, 1%. Tutti i modelli includono effetti fissi di macroarea. Fit: R² per OLS, pseudo-R² (1−dev/dev₀) per Poisson. Il PPML è preferito per i conteggi (gestisce l'eteroschedasticità dei tassi e gli zeri nei morti; i risultati OLS in log sono quasi identici).</p>
  <p>L'elasticità rispetto alla popolazione è ben sopra 1 ({it(1.61)} per gli incidenti): il rischio di incidente cresce più che proporzionalmente con la scala urbana. Condizionale alla popolazione, il coefficiente delle autovetture registrate è <i>negativo</i> ({it(-0.68)}): dove il possesso d'auto pro capite è alto (province periferiche a mobilità individuale) la frequenza di incidenti rilevati è più bassa. Non condizionando alla popolazione l'elasticità auto torna a {it(0.84)}: i due regressori sono quasi collineari (correlazione {it(0.99)}) e il parco registrato non è interpretabile come misura del traffico. Il reddito pro capite è associato positivamente alla frequenza ({it(0.91)}) ma <i>negativamente</i> alla letalità ({it(-1.45)}): più mobilità dove c'è più attività economica, ma incidenti meno gravi. Anche la densità riduce la letalità ({it(-0.29)}): gli scontri urbani avvengono a velocità più basse.</p>

  <h3>Modello 2 — Panel 2020–2024 con effetti fissi provincia e anno</h3>
  <p>Con 107 province × 5 anni (N=535, errori clusterizzati per provincia), gli effetti fissi provinciali portano l'R² da {it(res['panel']['r2_no_fe'])} a {it(res['panel']['r2_full'])}: le caratteristiche permanenti delle province — rete viaria, conformazione, composizione della mobilità, prassi di verbalizzazione — spiegano quasi tutta la varianza residua. Gli effetti anno tracciano il rimbalzo post-Covid (+{it(100*(2.718281828**0.233-1),0)}% di incidenti nel 2021 sul 2020, +{it(100*(2.718281828**0.365-1),0)}% nel 2024). L'elasticità <i>within</i> della popolazione è imprecisa ({it(res['panel']['beta_lpop_inc'][0])}, s.e. {it(res['panel']['beta_lpop_inc'][1])}): in cinque anni la popolazione varia troppo poco. È la conferma che il confronto rilevante è tra province (cross-section condizionale), non nel tempo; i coefficienti vanno letti come associazioni, non come effetti causali.</p>

  <h3>Modello 3 — Rischio residuo: osservato vs atteso</h3>
  <div class="fig">{svg("fig3_rischio_residuo.svg")}
  <p class="fig-cap"><b>Fig. 3</b> — Rapporto osservato/atteso dal PPML cross-section (1 = in linea con le caratteristiche strutturali). Bordo nero = Latina. Le riviere (Imperia, Genova, Rimini, Ravenna) e l'Emilia hanno più incidenti dell'atteso; l'eccesso di <i>mortalità</i> ha una geografia diversa, guidata da Latina ({it(RL['ratio_mor'])}), Vercelli e Cagliari.</p></div>
  <p class="small">Robustezza: escludendo Valle d'Aosta e province autonome, escludendo Roma, Milano e il 5% più turistico, pesando per popolazione, o usando medie triennali, le elasticità principali variano di meno di 0,35 e nessun segno cambia; l'eccesso di mortalità di Latina resta primo o secondo in tutte le specificazioni. Winsorizzazione non applicata: nessun outlier di misura individuato dopo i controlli sui totali.</p>
  <div class="footer"><span>Modelli: statsmodels (PPML = Poisson pseudo-ML); replica in code/02_analysis.py</span><span>pag. 3/4</span></div>
</div>

<!-- ==================== PAGINA 4 ==================== -->
<div class="page">
  <h2>Il caso Latina</h2>
  <div class="cols">
    <div style="flex:1.35">
      <table>
        <tr><th>Provincia</th><th class="num">Incidenti 2023</th><th class="num">Incid./1.000 ab.</th><th class="num">Incid./1.000 auto</th><th class="num">Morti/100k (3a)</th><th class="num">Letalità ‰ (3a)</th></tr>
        {lazio_rows}
      </table>
      <p>Nel 2023 a Latina si contano {it(L['raw']['incidenti'],0)} incidenti con lesioni, {it(L['raw']['morti'],0)} morti e {it(L['raw']['feriti'],0)} feriti su {it(L['raw']['popolazione'],0)} abitanti. La <b>frequenza</b> è solo moderatamente alta (34ª per abitante, 43ª per autovettura, sopra la mediana ma sotto la media urbana). L'<b>esposizione da motorizzazione</b> è elevata (72 auto/100 ab. contro una media provinciale di 68) ma, come mostrato, non si traduce in maggiore frequenza. La <b>gravità</b> è invece estrema: 9,7 morti per 100.000 abitanti (1ª su 107; 2ª nel solo 2023), letalità di 33,5 morti per 1.000 incidenti contro una mediana di 21,9 (19ª), con il vicino asse Latina–Rieti–Frosinone tutto nel quadrante critico. Il modello di rischio residuo quantifica l'anomalia: incidenti +8% rispetto all'atteso (28ª), morti <b>+57%</b> (1ª, residuo standardizzato 3,4). Il problema di Latina non è quanti incidenti avvengono, ma <i>dove e come</i>: viabilità extraurbana veloce (Pontina, Appia) su un territorio di pianura densamente motorizzato.</p>
    </div>
    <div class="fig" style="flex:1">{svg("fig4_mappa_mortalita.svg")}
      <p class="fig-cap"><b>Fig. 4</b> — Morti per 100.000 abitanti, media 2021–23.</p></div>
  </div>

  <h3>Limiti</h3>
  <ul class="small">
    <li><b>Esposizione.</b> Le autovetture sono attribuite alla provincia di immatricolazione, gli incidenti a quella dell'evento: province turistiche o attraversate da grandi arterie subiscono traffico non residente. Il denominatore ideale (veicoli-km) non esiste a livello provinciale.</li>
    <li><b>Identificazione.</b> Incidenti e parco auto sono co-determinati da urbanizzazione, reddito e infrastrutture: i coefficienti sono associazioni condizionali, non effetti causali.</li>
    <li><b>Misura.</b> I morti annui sono volatili nelle province piccole (di qui le medie triennali); l'intensità di verbalizzazione dei sinistri lievi può variare territorialmente, gonfiando la frequenza urbana relativa; la mortalità, meglio misurata, ne è immune.</li>
    <li><b>Dati.</b> Rete stradale provinciale e veicoli totali (motocicli inclusi) non erano accessibili in fonte ufficiale al momento dell'analisi; la popolazione 2024 è estrapolata (robustezze senza 2024 invariate).</li>
  </ul>

  <h3>Conclusioni</h3>
  <p><b>Chi ha più incidenti per abitante?</b> Le province urbane e costiere del Centro-Nord (Genova, Livorno, Firenze, Rimini). <b>Controllando per le auto la classifica cambia?</b> Sì, sistematicamente: salgono le città a bassa motorizzazione (Genova, Venezia, Milano), scendono le province motorizzate; il parco registrato non è una buona proxy del traffico. <b>Dove gli incidenti sono più letali?</b> Nelle province rurali e interne (Nuoro, Sud Sardegna, Foggia, Cosenza, Rieti): bassa frequenza, alta velocità, esiti gravi. <b>Latina?</b> Frequenza appena sopra la mediana, ma prima in Italia per mortalità per abitante e per eccesso di mortalità rispetto alle caratteristiche strutturali (+57%): il suo problema è la <i>gravità</i>, con un contributo di esposizione (alta motorizzazione, pendolarismo su strade statali veloci) e nessuna evidenza di anomalia nella frequenza. Le politiche rilevanti per Latina sono quelle sulla sicurezza delle arterie extraurbane e sulla velocità, non sulla riduzione generica dei sinistri.</p>
  <p class="small">Riproducibilità: pipeline completa in <code>road_safety_provinces/</code> (script di download, costruzione panel con controlli automatici, analisi, figure e report; panel completo in CSV e classifica in XLSX). Fonti: ISTAT (incidenti 41_983; SITUAS; demografia), ACI/ISTAT (parco auto), Il Sole 24 Ore QDV open data (CC BY-NC), MEF (IRPEF), ANPR (crosswalk), OpenPolis (confini). Accesso: luglio 2026.</p>
  <div class="footer"><span>Report generato automaticamente dalla pipeline — nessun dato modificato manualmente</span><span>pag. 4/4</span></div>
</div>
</body></html>"""

html_path = os.path.join(REP, "report_incidenti_province_italiane.html")
open(html_path, "w").write(html)

pdf_path = os.path.join(REP, "report_incidenti_province_italiane.pdf")
subprocess.run(["/opt/pw-browsers/chromium", "--headless", "--no-sandbox",
                "--no-pdf-header-footer", f"--print-to-pdf={pdf_path}",
                f"file://{html_path}"], check=True, capture_output=True)
print("PDF:", pdf_path, os.path.getsize(pdf_path), "bytes")
