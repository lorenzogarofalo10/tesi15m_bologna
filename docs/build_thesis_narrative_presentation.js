const pptxgen = require("pptxgenjs");
const path = require("path");

const FIG = "/Users/lorenzogarofalo/Desktop/tesi15m_bologna/figures";
const FIG_EN = "/Users/lorenzogarofalo/Desktop/tesi15m_bologna/figures/en_deck";

// ── palette: restrained, print-like ─────────────────────────────────────
const INK = "1A1A1A";      // body text
const HEAD = "1B2A4A";     // titles, section heads
const ACCENT = "8C2F26";   // the one accent — part numerals, key emphasis
const MUTED = "5A5A5A";    // secondary / captions
const RULE = "C7C7C7";     // thin hairlines
const RULE_DARK = "8A8A8A";// table top/bottom rules
const OK = "3B6E55";       // muted green, "null confirmed" markers only
const WHITE = "FFFFFF";
const SERIF = "CMU Serif";       // actual Computer Modern (LaTeX/Overleaf default)
const SANS = "CMU Sans Serif";   // actual Computer Modern Sans

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5 in
const PW = 13.33, PH = 7.5;
const MX = 0.7;             // left/right text margin
const CW = PW - 2 * MX;     // content width

let figN = 0;

function hrule(slide, y, x1 = MX, x2 = PW - MX, color = RULE, w = 0.75) {
  slide.addShape("line", { x: x1, y, w: x2 - x1, h: 0,
    line: { color, width: w } });
}

function vrule(slide, x, y1, y2, color = RULE, w = 0.75) {
  slide.addShape("line", { x, y: y1, w: 0, h: y2 - y1,
    line: { color, width: w } });
}

function footer(slide, n) {
  slide.addText("Measuring the 15-Minute City in Bologna", {
    x: MX, y: PH - 0.4, w: 7, h: 0.28, fontFace: SANS, fontSize: 8.5,
    color: MUTED, isTextBox: true, margin: 0,
  });
  slide.addText(String(n), {
    x: PW - MX - 0.4, y: PH - 0.4, w: 0.4, h: 0.28, fontFace: SANS,
    fontSize: 8.5, color: MUTED, align: "right", isTextBox: true, margin: 0,
  });
}

// running header: "I  ·  METHOD" + thin rule beneath, in place of a badge
function header(slide, numeral, label) {
  const runs = numeral
    ? [
        { text: numeral, options: { color: ACCENT, bold: true } },
        { text: "   ·   " + label.toUpperCase(), options: { color: MUTED } },
      ]
    : [{ text: label.toUpperCase(), options: { color: MUTED } }];
  slide.addText(runs, { x: MX, y: 0.45, w: CW, h: 0.32, fontFace: SANS,
    fontSize: 11, charSpacing: 1.5, isTextBox: true, margin: 0,
    valign: "bottom" });
  hrule(slide, 0.85);
}

function title(slide, txt, opts = {}) {
  slide.addText(txt, {
    x: MX, y: opts.y || 1.05, w: opts.w || CW, h: opts.h || 0.85,
    fontFace: SERIF, fontSize: opts.size || 27, bold: true, color: HEAD,
    isTextBox: true, margin: 0,
  });
}

function caption(slide, txt, y) {
  figN += 1;
  slide.addText([
    { text: `Figure ${figN}.  `, options: { bold: true, italic: true } },
    { text: txt, options: { italic: true } },
  ], { x: MX, y, w: CW, h: 0.35, fontFace: SERIF, fontSize: 11.5,
    color: MUTED, isTextBox: true, margin: 0, align: "center" });
}

// booktabs-style regression table: headers + one or more "sections" of rows
// (a section break draws a mid-rule; the final row always gets a bottom rule).
// Each row: { label, cells: [string,...] } — a cell may contain "\n" to
// stack "coef" over "(se)" the way a printed regression table does.
function regTable(slide, opts) {
  const { x = MX, y, w = CW, colW, headers, sections, fontSize = 11.5,
    labelAlign = "left", preferredCol = null } = opts;
  const topB = [{ pt: 1.25, color: RULE_DARK }, { pt: 0 }, { pt: 0.75, color: RULE_DARK }, { pt: 0 }];
  const midB = [{ pt: 0 }, { pt: 0 }, { pt: 0 }, { pt: 0 }];
  const sectB = [{ pt: 0.75, color: RULE_DARK }, { pt: 0 }, { pt: 0 }, { pt: 0 }];
  const botB = [{ pt: 0 }, { pt: 0 }, { pt: 1.25, color: RULE_DARK }, { pt: 0 }];

  const rows = [headers.map((h, j) => ({ text: h, options: {
    bold: true, italic: true, color: j === preferredCol ? ACCENT : HEAD,
    fontSize, border: topB,
    align: j === 0 ? labelAlign : "center", valign: "middle" } }))];

  sections.forEach((section, si) => {
    section.forEach((r, ri) => {
      const isFirstOfSection = ri === 0 && si > 0;
      const isLastOfAll = si === sections.length - 1 && ri === section.length - 1;
      let border = midB;
      if (isFirstOfSection) border = sectB;
      if (isLastOfAll) border = isFirstOfSection ? botB.map((b, k) => k === 0 ? { pt: 0.75, color: RULE_DARK } : b) : botB;
      const cells = [r.label, ...r.cells];
      const inPreferredCol = (j) => j === preferredCol || (r.accent && j > 0);
      rows.push(cells.map((c, j) => ({ text: c, options: {
        fontSize, color: j === 0 ? (r.accent ? ACCENT : HEAD) : (inPreferredCol(j) ? ACCENT : INK),
        bold: j === 0 || inPreferredCol(j) || !!r.bold,
        border, align: j === 0 ? labelAlign : "center", valign: "middle" } })));
    });
  });

  slide.addTable(rows, { x, y, w, fontFace: SERIF, colW, autoPage: false });
}

// ═══════════════════════════════════════════════════════════════════════
// S1 — TITLE
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  hrule(s, 1.55, 1.4, PW - 1.4, RULE, 1);
  s.addText("MSc THESIS  ·  ECONOMICS & PUBLIC POLICY", {
    x: 0, y: 1.9, w: PW, h: 0.4, fontFace: SANS, fontSize: 12.5,
    color: MUTED, charSpacing: 2, align: "center", isTextBox: true, margin: 0,
  });
  s.addText("Measuring the 15-Minute City in Bologna", {
    x: 0.8, y: 2.7, w: PW - 1.6, h: 1.3, fontFace: SERIF, fontSize: 38,
    bold: true, color: HEAD, align: "center", isTextBox: true, margin: 0,
  });
  s.addText("From walking accessibility to the ballot box: the thesis story in five acts", {
    x: 1.2, y: 3.9, w: PW - 2.4, h: 0.55, fontFace: SERIF, fontSize: 16,
    italic: true, color: MUTED, align: "center", isTextBox: true, margin: 0,
  });
  hrule(s, 6.55, 1.4, PW - 1.4, RULE, 1);
  s.addText("Lorenzo Garofalo   ·   Advisor: Prof. Italo Colantone   ·   September 2026", {
    x: 0, y: 6.7, w: PW, h: 0.4, fontFace: SANS, fontSize: 11.5,
    color: MUTED, align: "center", isTextBox: true, margin: 0,
  });
}

// ═══════════════════════════════════════════════════════════════════════
// S2 — RESEARCH QUESTIONS
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  header(s, null, "Where the thesis starts");
  title(s, "Two questions");

  s.addText([
    { text: "RQ1.  ", options: { bold: true, color: ACCENT, fontSize: 17 } },
    { text: "Is Bologna an unequally accessible city?  ", options: { bold: true, color: HEAD, fontSize: 17 } },
    { text: "I measure walking time to essential services on a hexagonal grid, and test whether accessibility depends on income.", options: { color: INK, fontSize: 14 } },
  ], { x: MX, y: 2.25, w: CW, h: 1.3, fontFace: SERIF, isTextBox: true,
    margin: 0, valign: "top", lineSpacingMultiple: 1.25 });

  hrule(s, 3.85);

  s.addText([
    { text: "RQ2.  ", options: { bold: true, color: ACCENT, fontSize: 17 } },
    { text: "Does walking accessibility predict how people vote?  ", options: { bold: true, color: HEAD, fontSize: 17 } },
    { text: "An extension proposed after our first meeting: has the geography of accessibility become politically salient since Bologna adopted the 15-minute city (2021)?", options: { color: INK, fontSize: 14 } },
  ], { x: MX, y: 4.15, w: CW, h: 1.4, fontFace: SERIF, isTextBox: true,
    margin: 0, valign: "top", lineSpacingMultiple: 1.25 });

  s.addText("RQ2 is framed openly as correlational — this design does not support a strong causal claim.", {
    x: MX, y: 6.35, w: CW, h: 0.4, fontFace: SERIF, fontSize: 12.5,
    italic: true, color: MUTED, isTextBox: true, margin: 0 });
  footer(s, 2);
}

// ═══════════════════════════════════════════════════════════════════════
// S3 — ROADMAP, FIVE ACTS
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  header(s, null, "How the thesis unfolds");
  title(s, "The story in five acts");

  const acts = [
    ["I", "Is there variation in accessibility?", "A stylized fact: ten essential categories, then sixteen."],
    ["II", "What explains it?", "Income, prices, age, and immigrant composition — four candidate predictors."],
    ["III", "Who is left out?", "Zooming in on the deprived tail: six areas, profiled and mapped to votes."],
    ["IV", "Has it become political?", "The electoral extension: twenty-one elections, one formal test."],
    ["V", "A sharper test", "Proposal: looking for a measurable, dated shock."],
  ];
  let y = 1.95;
  acts.forEach(([num, head, sub], i) => {
    s.addText(num + ".", { x: MX, y, w: 0.55, h: 0.4, fontFace: SERIF,
      fontSize: 16, bold: true, color: ACCENT, isTextBox: true, margin: 0 });
    s.addText(head, { x: 1.3, y, w: 8.0, h: 0.4, fontFace: SERIF,
      fontSize: 16, bold: true, color: HEAD, isTextBox: true, margin: 0 });
    s.addText(sub, { x: 1.3, y: y + 0.38, w: 10.5, h: 0.35, fontFace: SERIF,
      fontSize: 12.5, italic: true, color: MUTED, isTextBox: true, margin: 0 });
    y += 0.92;
    if (i < acts.length - 1) hrule(s, y - 0.12, 1.3, PW - MX, "E5E5E5", 0.5);
  });

  hrule(s, y + 0.15);
  s.addText("Agreed with Colantone: each act is a block of analysis — either ready, or explicitly flagged here as proposed and not yet run.", {
    x: MX, y: y + 0.3, w: CW, h: 0.4, fontFace: SERIF, fontSize: 12.5,
    italic: true, color: MUTED, isTextBox: true, margin: 0 });
  footer(s, 3);
}

// ═══════════════════════════════════════════════════════════════════════
// S4 — ACT I: METHOD
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  header(s, "I", "Method");
  title(s, "How accessibility is measured");

  const items = [
    ["A hexagonal H3 grid.", "Roughly 150 metres per side (resolution 9) — a literature standard, introduced by Uber, now widely used in spatial economics for its efficiency and uniformity."],
    ["Residential cells.", "A cell counts as “home” if OpenStreetMap tags at least one building or land parcel inside it as residential."],
    ["Ten essential categories.", "Groceries, healthcare, education, civic services, daily services, transport, parks and green space, sport, dining, culture — following Moreno et al. (2021)."],
    ["tmin_walk.", "Walking minutes — real street-network routing, not straight-line distance — to reach all ten categories from the cell's centre. The binding constraint is the slowest category to reach."],
  ];
  let y = 2.0;
  items.forEach(([h, b]) => {
    s.addText([
      { text: h + "  ", options: { bold: true, color: HEAD } },
      { text: b, options: { color: INK } },
    ], { x: MX, y, w: CW, h: 0.95, fontFace: SERIF, fontSize: 14.5,
      isTextBox: true, margin: 0, valign: "top", lineSpacingMultiple: 1.2 });
    y += 1.12;
  });
  footer(s, 4);
}

// ═══════════════════════════════════════════════════════════════════════
// S5 — ACT I: TWO DIFFERENT GEOGRAPHIES (map)
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  header(s, "I", "The visual evidence");
  title(s, "Two different geographies");

  s.addImage({ path: path.join(FIG, "fig_income_access_map.png"),
    x: 1.9, y: 2.0, w: 9.5, h: 4.36 });
  caption(s, "Walking time to the ten essential categories (left) does not trace the income map (right).", 6.42);
  footer(s, 5);
}

// ═══════════════════════════════════════════════════════════════════════
// S6 — ACT I: RESULT (headline stat)
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  header(s, "I", "Result");
  title(s, "91.5% of the city is within reach");

  s.addText("91.5%", { x: MX, y: 2.5, w: 5.6, h: 1.4, fontFace: SERIF,
    fontSize: 62, bold: true, color: HEAD, isTextBox: true, margin: 0 });
  s.addText("of residents live within a 15-minute walk of all ten essential services.", {
    x: MX, y: 3.95, w: 5.6, h: 0.9, fontFace: SERIF, fontSize: 15,
    color: INK, isTextBox: true, margin: 0, valign: "top" });

  vrule(s, 7.0, 2.55, 5.0);
  s.addText("The remaining 8.5% is not spread evenly across the city. Act III returns to exactly where they live.", {
    x: 7.4, y: 2.65, w: 5.2, h: 2.2, fontFace: SERIF, fontSize: 14,
    italic: true, color: MUTED, isTextBox: true, margin: 0, valign: "top" });
  footer(s, 6);
}

// ═══════════════════════════════════════════════════════════════════════
// S7 — ACT I: EXTENDING TO 16 CATEGORIES (category chart)
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  header(s, "I", "Why the extended basket misleads");
  title(s, "Only Entertainment moves", { size: 26 });

  s.addImage({ path: path.join(FIG, "fig_category_income_gradient.png"),
    x: 0.7, y: 1.95, w: 6.35, h: 4.66 });
  caption(s, "Category-level income gradient; grey = essential basket, red = added in the extended basket.", 6.55);

  vrule(s, 7.4, 2.0, 6.35);
  s.addText([
    { text: "An income gradient appears on the extended basket — ", options: { color: INK } },
    { text: "but it is carried by a single category: Entertainment, 17 venues across the whole city.", options: { color: ACCENT, bold: true } },
  ], { x: 7.7, y: 2.05, w: 5.0, h: 1.2, fontFace: SERIF, fontSize: 14,
    isTextBox: true, margin: 0, valign: "top", lineSpacingMultiple: 1.2 });
  s.addText("Apply any minimum-POI rule ex ante (≥25 / 50 / 100 / 200 venues per category), and the gradient disappears under both the max and the count operator — all p > 0.4.", {
    x: 7.7, y: 3.35, w: 5.0, h: 1.3, fontFace: SERIF, fontSize: 13,
    color: MUTED, isTextBox: true, margin: 0, valign: "top", lineSpacingMultiple: 1.15 });
  hrule(s, 4.85, 7.7, 12.63, RULE, 0.75);
  s.addText([
    { text: "Note.  ", options: { bold: true, italic: true, color: HEAD } },
    { text: "Max-based accessibility indices, standard in this literature, manufacture spurious inequality whenever a single category is thin.", options: { italic: true, color: MUTED } },
  ], { x: 7.7, y: 5.0, w: 5.0, h: 1.5, fontFace: SERIF, fontSize: 12.5,
    isTextBox: true, margin: 0, valign: "top", lineSpacingMultiple: 1.2 });
  footer(s, 7);
}

// ═══════════════════════════════════════════════════════════════════════
// S8 — ACT II: INCOME ACROSS SPECIFICATIONS (spec chart)
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  header(s, "II", "Testing income, five ways");
  title(s, "A null result across every specification", { size: 25 });

  s.addImage({ path: path.join(FIG, "fig_specification_chart.png"),
    x: 2.6, y: 1.95, w: 8.13, h: 4.58 });
  caption(s, "Income coefficient on tmin_walk, five specifications, HC3 vs. clustered 95% CIs.", 6.55);
  footer(s, 8);
}

// ═══════════════════════════════════════════════════════════════════════
// S8b — ACT II: FULL REGRESSION TABLE (main result)
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  header(s, "II", "The full regression table");
  title(s, "Dep. var.: tmin_walk (minutes)", { size: 23 });

  regTable(s, {
    y: 1.85, fontSize: 10.5, preferredCol: 2,
    colW: [3.6, 2.08, 2.08, 2.08, 2.08],
    headers: ["", "(1) WLS, HC3", "(2) WLS, cluster\n(preferred)", "(3) SEM", "(4) SLM"],
    sections: [
      [
        { label: "Median income (€1,000)", cells: ["0.102\n(0.100)", "0.102\n(0.139)", "0.059\n(0.085)", "0.167**\n(0.074)"] },
        { label: "Distance to centre (km)", cells: ["1.331***\n(0.165)", "1.331***\n(0.288)", "5.853***\n(0.504)", "0.726***\n(0.158)"] },
        { label: "log(taxpayers)", cells: ["-1.151***\n(0.256)", "-1.151***\n(0.308)", "-0.311*\n(0.177)", "-0.693***\n(0.166)"] },
        { label: "Colli dummy", cells: ["1.552\n(2.145)", "1.552\n(1.693)", "-1.630\n(1.767)", "-2.036\n(1.285)"] },
      ],
      [
        { label: "λ / ρ (spatial)", cells: ["—", "—", "0.886", "0.734"] },
        { label: "OMI zone FE", cells: ["Yes", "Yes", "Yes", "Yes"] },
        { label: "N", cells: ["809", "809", "809", "809"] },
        { label: "R² / pseudo-R²", cells: ["0.347", "0.347", "0.410", "0.833"] },
      ],
    ],
  });

  s.addText([
    { text: "Preferred specification: column (2).  ", options: { bold: true, color: ACCENT } },
    { text: "WLS with population weights, SEs clustered by statistical area (88 clusters) — the correct inference given the panel's spatial structure. Columns (1) HC3 and (3)–(4) SEM/SLM are robustness checks, not headline results.", options: { color: MUTED } },
  ], { x: MX, y: 5.15, w: CW, h: 0.55, fontFace: SERIF, fontSize: 11,
    italic: true, isTextBox: true, margin: 0, valign: "top",
    lineSpacingMultiple: 1.15 });
  s.addText("Significance: *** p<0.01, ** p<0.05, * p<0.10.  Caution: SEM/SLM pseudo-R² is not comparable to OLS R² — it mechanically absorbs spatial autocorrelation in tmin_walk itself, not genuine explanatory power.", {
    x: MX, y: 5.75, w: CW, h: 0.4, fontFace: SERIF, fontSize: 11,
    italic: true, color: MUTED, isTextBox: true, margin: 0, valign: "top" });
  s.addText("Income stays statistically indistinguishable from zero in the preferred specification and under HC3 — only the spatial-lag model shows significance, where it is dominated by the spatial autoregressive term.", {
    x: MX, y: 6.3, w: CW, h: 0.5, fontFace: SERIF, fontSize: 12.5,
    color: INK, isTextBox: true, margin: 0, valign: "top" });
  footer(s, 9);
}

// ═══════════════════════════════════════════════════════════════════════
// S9 — ACT II: HOUSING PRICES
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  header(s, "II", "And what about prices?");
  title(s, "Housing prices don't capitalize on accessibility either", { size: 23 });

  s.addText("HOUSING PRICES  ·  real OMI data", { x: MX, y: 2.3, w: CW, h: 0.35,
    fontFace: SANS, fontSize: 12, bold: true, color: MUTED,
    charSpacing: 1, isTextBox: true, margin: 0 });
  s.addText([
    { text: "β = €0.0068  ", options: { bold: true, color: HEAD, fontSize: 32 } },
    { text: "per m² per minute", options: { color: MUTED, fontSize: 15 } },
  ], { x: MX, y: 2.7, w: CW, h: 0.75, fontFace: SERIF, isTextBox: true,
    margin: 0, valign: "bottom" });
  s.addText("p = 0.47   ·   N = 29 OMI zones   ·   no detectable capitalization", {
    x: MX, y: 3.55, w: CW, h: 0.4, fontFace: SERIF, fontSize: 14,
    color: OK, bold: true, isTextBox: true, margin: 0 });

  hrule(s, 4.4);
  s.addText([
    { text: "A reassuring reading.  ", options: { bold: true, color: HEAD } },
    { text: "Neither income nor prices behave like the kind of variation where money buys better access to services — not directly, and not through prices capitalizing on accessibility.", options: { color: INK } },
  ], { x: MX, y: 4.6, w: CW, h: 0.8, fontFace: SERIF, fontSize: 14,
    isTextBox: true, margin: 0, valign: "top", lineSpacingMultiple: 1.2 });
  footer(s, 10);
}

// ═══════════════════════════════════════════════════════════════════════
// S10 — ACT II: DEMOGRAPHIC COMPOSITION (age + foreign-resident share)
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  header(s, "II", "Colantone's suggestion, tested");
  title(s, "Two more nulls: age and foreign-resident share", { size: 23 });

  const blocks = [
    ["AGE STRUCTURE", "p = 0.59 – 0.93", "share over-65 and under-15, all specifications (HC3)", "no signal, either direction", MX],
    ["FOREIGN-RESIDENT SHARE", "β = -8.25", "p = 0.0095 (HC3)  →  p = 0.16 once clustered by area", "same pattern as income: vanishes under the correct SEs", 7.0],
  ];
  blocks.forEach(([label, stat, sub, sub2, x]) => {
    s.addText(label, { x, y: 2.25, w: 5.6, h: 0.3, fontFace: SANS,
      fontSize: 11.5, bold: true, color: MUTED, charSpacing: 1,
      isTextBox: true, margin: 0 });
    s.addText(stat, { x, y: 2.6, w: 5.6, h: 0.75, fontFace: SERIF,
      fontSize: 28, bold: true, color: HEAD, isTextBox: true, margin: 0 });
    s.addText(sub, { x, y: 3.4, w: 5.6, h: 0.45, fontFace: SERIF,
      fontSize: 12.5, color: MUTED, isTextBox: true, margin: 0, valign: "top" });
    s.addText(sub2, { x, y: 3.85, w: 5.6, h: 0.5, fontFace: SERIF,
      fontSize: 13, bold: true, color: OK, isTextBox: true, margin: 0,
      valign: "top" });
  });
  vrule(s, 6.65, 2.25, 4.35);

  hrule(s, 4.75);
  s.addText([
    { text: "Four different lenses — income, prices, age structure, immigrant composition — ", options: { bold: true, color: HEAD } },
    { text: "and none of them tracks who is well served and who isn't. That is the actual stylized fact Act II establishes.", options: { color: INK } },
  ], { x: MX, y: 4.95, w: CW, h: 0.75, fontFace: SERIF, fontSize: 14,
    isTextBox: true, margin: 0, valign: "top", lineSpacingMultiple: 1.2 });
  s.addText("Foreign-resident share: data at the same 89-area resolution as income (Comune di Bologna, 2024) — not the coarser 18-zone series flagged at the last meeting.", {
    x: MX, y: 5.85, w: CW, h: 0.4, fontFace: SERIF, fontSize: 12,
    italic: true, color: MUTED, isTextBox: true, margin: 0 });
  footer(s, 11);
}

// ═══════════════════════════════════════════════════════════════════════
// S10b — ACT II: FULL REGRESSION TABLES (age, foreign-resident share)
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  header(s, "II", "The full regression tables");
  title(s, "Dep. var.: tmin_walk (minutes)", { size: 23 });

  s.addText("Panel A — age structure", { x: MX, y: 1.95, w: CW, h: 0.3,
    fontFace: SANS, fontSize: 11.5, bold: true, color: MUTED,
    charSpacing: 1, isTextBox: true, margin: 0 });
  regTable(s, {
    y: 2.3, colW: [4.2, 2.5, 2.5, 2.73],
    headers: ["Variable", "β", "SE (HC3)", "p"],
    sections: [[
      { label: "Residents over 65", cells: ["-0.839", "6.021", "0.889"] },
      { label: "Residents under 15", cells: ["6.005", "16.449", "0.715"] },
    ]],
  });
  s.addText("Controls: income, distance to centre, log(taxpayers), Colli dummy, OMI zone-type FE.  N = 809, R² = 0.354.", {
    x: MX, y: 3.25, w: CW, h: 0.3, fontFace: SERIF, fontSize: 11,
    italic: true, color: MUTED, isTextBox: true, margin: 0 });

  s.addText("Panel B — foreign-resident share", { x: MX, y: 3.85, w: CW, h: 0.3,
    fontFace: SANS, fontSize: 11.5, bold: true, color: MUTED,
    charSpacing: 1, isTextBox: true, margin: 0 });
  regTable(s, {
    y: 4.2, colW: [4.2, 2.5, 2.5, 2.73],
    headers: ["Spec.", "β", "SE", "p"],
    sections: [[
      { label: "No income control — HC3", cells: ["-8.254", "3.184", "0.010"] },
      { label: "No income control — cluster (89 ASC)", cells: ["-8.254", "5.887", "0.161"] },
      { label: "With income control — cluster (preferred)", cells: ["-11.534", "8.005", "0.150"], accent: true },
      { label: "( income itself, same spec )", cells: ["-0.118", "0.171", "0.492"] },
    ]],
  });
  s.addText("No-income spec: N = 821. With-income spec: N = 809. Both WLS, population-weighted, controlling for distance to centre. Preferred: clustered SEs, with income as a control — coefficient rises to -11.5 (from -8.25) and its SE widens accordingly, consistent with mild collinearity between income and foreign-resident share.", {
    x: MX, y: 5.95, w: CW, h: 0.55, fontFace: SERIF, fontSize: 10.5,
    italic: true, color: MUTED, isTextBox: true, margin: 0, valign: "top",
    lineSpacingMultiple: 1.1 });
  s.addText("The foreign-share coefficient survives HC3 (p = 0.01) but not clustering by statistical area (p = 0.15–0.16) in any spec — the same fragility pattern seen throughout Act II.", {
    x: MX, y: 6.55, w: CW, h: 0.4, fontFace: SERIF, fontSize: 12,
    color: INK, isTextBox: true, margin: 0, valign: "top" });
  footer(s, 12);
}

// ═══════════════════════════════════════════════════════════════════════
// S11 — ACT III: THE PROOF (CDF chart)
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  header(s, "III", "The proof, not just the label");
  title(s, "Quintiles 2–5 overlap. The poorest doesn't.", { size: 25 });

  s.addImage({ path: path.join(FIG, "fig_cdf_income_quintile.png"),
    x: 3.35, y: 1.95, w: 6.63, h: 4.42 });
  caption(s, "Population-weighted CDF of tmin_walk by income quintile of the statistical area.", 6.5);
  footer(s, 13);
}

// ═══════════════════════════════════════════════════════════════════════
// S12 — ACT III: THE DEPRIVED TAIL (map)
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  header(s, "III", "Who is left out");
  title(s, "Not a gradient: a tail");

  s.addImage({ path: path.join(FIG, "fig_q1_tail_map.png"), x: 7.5, y: 1.85,
    w: 5.2, h: 4.35 });

  const stats = [["111", "cells in the poorest income quintile beyond 15 minutes"],
                 ["≈7,345", "residents affected"],
                 ["6", "nameable, mappable areas"]];
  let y = 2.05;
  stats.forEach(([n, l]) => {
    s.addText(n, { x: MX, y, w: 1.7, h: 0.6, fontFace: SERIF,
      fontSize: 27, bold: true, color: ACCENT, isTextBox: true, margin: 0 });
    s.addText(l, { x: 2.5, y: y + 0.03, w: 4.3, h: 0.6, fontFace: SERIF,
      fontSize: 13, color: INK, isTextBox: true, margin: 0, valign: "middle" });
    y += 0.78;
  });
  hrule(s, y + 0.05, MX, 6.7);
  s.addText("Quintiles 2-5 are statistically indistinguishable (90-94% within 15 minutes). The poorest quintile: 74.9%. The gap is not spread out — it is concentrated.", {
    x: MX, y: y + 0.2, w: 6.0, h: 1.1, fontFace: SERIF, fontSize: 13,
    color: INK, isTextBox: true, margin: 0, valign: "top", lineSpacingMultiple: 1.15 });
  s.addText("Villaggio della Barca · Rigosa · Ospedale Bellaria · Mulino del Gomito · Savena Abbandonato · Roveri", {
    x: MX, y: 6.15, w: 6.0, h: 0.5, fontFace: SERIF, fontSize: 12,
    italic: true, color: ACCENT, isTextBox: true, margin: 0 });
  footer(s, 14);
}

// ═══════════════════════════════════════════════════════════════════════
// S13 — ACT III: MULTIDIMENSIONAL PROFILE (booktabs table)
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  header(s, "III", "New analysis, requested at the meeting");
  title(s, "The six areas are not alike", { size: 25 });

  const head = ["Area", "Pop.", "Income €t", "Over 65", "IDISE", "Radical right", "PD"];
  const rows = [
    ["Villaggio della Barca", "6,355", "20.1", "24.5%", "102", "23.3%", "42.1%"],
    ["Rigosa", "1,365", "19.7", "25.4%", "102", "24.6%", "39.2%"],
    ["Ospedale Bellaria", "713", "17.8", "54.2%", "n/a*", "29.7%", "33.4%"],
    ["Mulino del Gomito", "559", "15.2", "15.8%", "105", "27.2%", "31.5%"],
    ["Savena Abbandonato", "1,060", "21.1", "16.9%", "n/a*", "25.3%", "36.3%"],
    ["Roveri", "343", "14.3", "11.2%", "n/a*", "29.5%", "34.2%"],
  ];
  const totRow = ["CITY AVERAGE", "370,598", "23.6", "24.6%", "100", "23.1%", "36.8%"];

  const topB = [{ pt: 1.25, color: RULE_DARK }, { pt: 0 }, { pt: 0.75, color: RULE_DARK }, { pt: 0 }];
  const midB = [{ pt: 0 }, { pt: 0 }, { pt: 0 }, { pt: 0 }];
  const preTotB = [{ pt: 0.75, color: RULE_DARK }, { pt: 0 }, { pt: 0 }, { pt: 0 }];
  const totB = [{ pt: 0.75, color: RULE_DARK }, { pt: 0 }, { pt: 1.25, color: RULE_DARK }, { pt: 0 }];

  const tblRows = [head.map(h => ({ text: h, options: {
    bold: true, italic: true, color: HEAD, fontSize: 12, border: topB,
    align: "center" } }))];
  rows.forEach((r) => {
    tblRows.push(r.map((c, j) => ({ text: c, options: {
      fontSize: 12, color: INK, bold: j === 0, border: midB,
      align: j === 0 ? "left" : "center" } })));
  });
  tblRows.push(totRow.map((c, j) => ({ text: c, options: {
    fontSize: 12, bold: true, color: HEAD, border: totB,
    align: j === 0 ? "left" : "center" } })));

  s.addTable(tblRows, {
    x: MX, y: 1.95, w: CW, fontFace: SERIF,
    colW: [3.1, 1.5, 1.6, 1.2, 1.2, 1.9, 1.43],
    autoPage: false,
  });

  s.addText("* n/a: IDISE not published by ISTAT below a minimum census-population threshold — these are very small areas by resident count.", {
    x: MX, y: 5.05, w: CW, h: 0.3, fontFace: SERIF, fontSize: 10.5,
    italic: true, color: MUTED, isTextBox: true, margin: 0 });

  s.addText([
    { text: "Villaggio della Barca  ", options: { bold: true, color: HEAD } },
    { text: "— the largest area, 6,355 residents — shows no rightward shift: 23.3% matches the city average, and PD support runs above it.", options: { color: INK } },
  ], { x: MX, y: 5.65, w: 5.9, h: 1.1, fontFace: SERIF, fontSize: 12.5,
    isTextBox: true, margin: 0, valign: "top", lineSpacingMultiple: 1.2 });
  vrule(s, 6.85, 5.65, 6.75);
  s.addText([
    { text: "Ospedale Bellaria and Roveri  ", options: { bold: true, color: ACCENT } },
    { text: "show the sharpest jump (+7pp) — but with a real confound: 54% of residents there are over 65, against a 25% city average. This could be age, not deprivation.", options: { color: INK } },
  ], { x: 7.15, y: 5.65, w: 5.5, h: 1.1, fontFace: SERIF, fontSize: 12.5,
    isTextBox: true, margin: 0, valign: "top", lineSpacingMultiple: 1.2 });
  footer(s, 15);
}

// ═══════════════════════════════════════════════════════════════════════
// S14 — ACT IV: PARTY DEFINITIONS
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  header(s, "IV", "The electoral extension");
  title(s, "How parties are classified");

  const cats = [
    ["Radical right.", "Lega + Fratelli d'Italia (plus the historical MSI/AN lineage and minor far-right lists).", "e.g. 2024 European vote: Lega-Salvini Premier, Fratelli d'Italia."],
    ["Broad right.", "Radical right plus Forza Italia / Popolo della Libertà lineage — the full centre-right coalition.", "e.g. 2024 European vote: + Forza Italia-Noi Moderati."],
    ["Left / PD.", "The PDS → DS → PD lineage (1995/'99 municipal races: the “Due Torri” list).", "e.g. 2024 European vote: Partito Democratico."],
  ];
  let y = 2.05;
  cats.forEach(([h, b, ex], i) => {
    s.addText([
      { text: h + "  ", options: { bold: true, color: HEAD } },
      { text: b, options: { color: INK } },
    ], { x: MX, y, w: CW, h: 0.65, fontFace: SERIF, fontSize: 14.5,
      isTextBox: true, margin: 0, valign: "top", lineSpacingMultiple: 1.2 });
    s.addText(ex, { x: MX, y: y + 0.6, w: CW, h: 0.3, fontFace: SERIF,
      fontSize: 12, italic: true, color: MUTED, isTextBox: true, margin: 0 });
    y += 1.1;
    if (i < cats.length - 1) hrule(s, y - 0.2, MX, PW - MX, "E5E5E5", 0.5);
  });
  hrule(s, y + 0.05);
  s.addText("Explicit, election-by-election mappings — not keyword matching. Checked individually across all 21 Bologna elections in the panel.", {
    x: MX, y: y + 0.2, w: CW, h: 0.35, fontFace: SERIF, fontSize: 12,
    italic: true, color: MUTED, isTextBox: true, margin: 0 });
  footer(s, 16);
}

// ═══════════════════════════════════════════════════════════════════════
// S15 — ACT IV: HISTORICAL PANEL 1994-2024
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  header(s, "IV", "The historical panel");
  title(s, "21 elections, 1994–2024");

  s.addImage({ path: path.join(FIG_EN, "fig_gradient_1994_2024_en.png"),
    x: 0.7, y: 1.9, w: 11.93, h: 4.77 });
  footer(s, 17);
}

// ═══════════════════════════════════════════════════════════════════════
// S16 — ACT IV: PRE/POST 2021 TEST
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  header(s, "IV", "A formal test");
  title(s, "The radical-right gradient nearly triples after 2021", { size: 22 });
  s.addText("0.060 → 0.171 pp/min  (pre-2021 gradient → total post-2021 gradient, i.e. pre + Δ)", {
    x: MX, y: 1.95, w: CW, h: 0.3, fontFace: SERIF, fontSize: 12,
    italic: true, color: MUTED, isTextBox: true, margin: 0 });

  const stats2 = [["0.060", "pp/min", "gradient before 2021", HEAD, MUTED],
                  ["0.111", "pp/min  (p = 0.004)", "change after 2021 — radical right", ACCENT, ACCENT],
                  ["0.066", "pp/min  (p = 0.12)", "change after 2021 — broad right: weak / null", HEAD, MUTED]];
  const colW = 3.95;
  let x = MX;
  stats2.forEach(([n, u, l, numColor, lColor], i) => {
    s.addText([
      { text: "+", options: { bold: false } },
      { text: n, options: { bold: true } },
    ], { x, y: 2.4, w: colW - 0.3, h: 0.8, fontFace: SERIF,
      fontSize: 32, color: numColor, isTextBox: true, margin: 0 });
    s.addText(u, { x, y: 3.15, w: colW - 0.3, h: 0.35, fontFace: SERIF,
      fontSize: 12, color: MUTED, isTextBox: true, margin: 0 });
    s.addText(l, { x, y: 3.55, w: colW - 0.4, h: 0.85, fontFace: SERIF,
      fontSize: 12.5, color: lColor, isTextBox: true, margin: 0,
      valign: "top", lineSpacingMultiple: 1.15 });
    if (i < 2) vrule(s, x + colW - 0.15, 2.45, 4.25);
    x += colW;
  });

  hrule(s, 4.75);
  s.addText("Interpretation.  Low-accessibility areas are not swinging right as a block — within the right, the vote radicalizes selectively where walking is hardest.", {
    x: MX, y: 4.92, w: CW, h: 0.55, fontFace: SERIF, fontSize: 13,
    italic: true, color: INK, isTextBox: true, margin: 0, valign: "top" });
  s.addText([
    { text: "Robustness.  ", options: { bold: true, color: OK } },
    { text: "Every specification controls for distance from the centre, population density, slope, and income — the gradient is not center-periphery in disguise.", options: { color: INK } },
  ], { x: MX, y: 5.6, w: CW, h: 0.5, fontFace: SERIF, fontSize: 13,
    isTextBox: true, margin: 0, valign: "top", lineSpacingMultiple: 1.15 });
  footer(s, 18);
}

// ═══════════════════════════════════════════════════════════════════════
// S16b — ACT IV: FULL REGRESSION TABLE (pre/post 2021)
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  header(s, "IV", "The full regression table");
  title(s, "The pre/post-2021 test, all four outcomes", { size: 23 });

  regTable(s, {
    y: 2.15,
    colW: [3.3, 2.66, 2.66, 1.5, 1.81],
    headers: ["Outcome", "β pre-2021", "Δ post-2021", "p(Δ)", "N"],
    sections: [[
      { label: "Radical right", cells: ["0.060\n(0.026)", "0.111***\n(0.038)", "0.004", "8,303"] },
      { label: "Broad right", cells: ["0.149\n(0.062)", "0.066\n(0.042)", "0.119", "8,303"] },
      { label: "Left / PD", cells: ["-0.159\n(0.072)", "0.053\n(0.050)", "0.291", "8,303"] },
      { label: "Turnout", cells: ["0.039\n(0.061)", "-0.050\n(0.038)", "0.193", "5,674"] },
    ]],
  });

  s.addText("Pooled section-level panel, 1999–2024 (turnout: 2008–2025, 13 elections; the others: 19). β pre-2021 and Δ post-2021 are in percentage points of vote share per minute of tmin_walk (pp/min). SEs in parentheses. Significance: *** p<0.01.", {
    x: MX, y: 4.35, w: CW, h: 0.75, fontFace: SERIF, fontSize: 11.5,
    italic: true, color: MUTED, isTextBox: true, margin: 0, valign: "top",
    lineSpacingMultiple: 1.15 });

  hrule(s, 5.35);
  s.addText([
    { text: "Only the radical-right gradient moves significantly after 2021.  ", options: { bold: true, color: HEAD } },
    { text: "Broad right, left/PD, and turnout all show a change indistinguishable from zero — the shift is specific to the radical-right vote, not a generic post-2021 trend.", options: { color: INK } },
  ], { x: MX, y: 5.55, w: CW, h: 0.8, fontFace: SERIF, fontSize: 13,
    isTextBox: true, margin: 0, valign: "top", lineSpacingMultiple: 1.2 });
  footer(s, 19);
}

// ═══════════════════════════════════════════════════════════════════════
// S17 — ACT V: PROPOSAL FOR A SHARPER SHOCK
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  header(s, "V", "Proposal for the next round");
  title(s, "A sharper test than the diffuse 2021 date", { size: 23 });

  s.addText([
    { text: "Colantone's challenge.  ", options: { bold: true, color: HEAD } },
    { text: "“A plan on paper doesn't change anything the next day.” The 2021 adoption is a diffuse moment, not a discrete, mappable event.", options: { italic: true, color: INK } },
  ], { x: MX, y: 2.0, w: CW, h: 0.8, fontFace: SERIF, fontSize: 14,
    isTextBox: true, margin: 0, valign: "top", lineSpacingMultiple: 1.2 });
  hrule(s, 2.95);

  s.addText("Candidates for a sharper event (not yet tested)", {
    x: MX, y: 3.1, w: 11, h: 0.35, fontFace: SANS, fontSize: 11.5,
    bold: true, color: MUTED, charSpacing: 1, isTextBox: true, margin: 0 });

  const cands = [
    ["30 km/h speed limit", "January 2024", "a citywide low-speed rule with a precise date, and exposure that can be mapped street by street"],
    ["Tram line construction", "Works under way since 2022", "measurable, localized disruption, even before the line opens"],
    ["Targeted pedestrianizations", "Various dates", "individual interventions (school squares, extended low-traffic zones) with a precise physical footprint"],
  ];
  let y = 3.55;
  cands.forEach(([h, d, b]) => {
    s.addText(h, { x: MX, y, w: 3.1, h: 0.4, fontFace: SERIF,
      fontSize: 14, bold: true, color: HEAD, isTextBox: true, margin: 0 });
    s.addText(d, { x: MX, y: y + 0.35, w: 3.1, h: 0.3, fontFace: SERIF,
      fontSize: 11, italic: true, color: ACCENT, isTextBox: true, margin: 0 });
    s.addText(b, { x: 4.1, y, w: 8.5, h: 0.6, fontFace: SERIF,
      fontSize: 12.5, color: INK, isTextBox: true, margin: 0, valign: "top" });
    y += 0.85;
  });

  hrule(s, 6.35);
  s.addText("If exposure can be mapped street by street, this test is feasible within Bologna alone — no control city needed.", {
    x: MX, y: 6.5, w: CW, h: 0.35, fontFace: SERIF, fontSize: 12.5,
    italic: true, color: OK, isTextBox: true, margin: 0 });
  footer(s, 20);
}

// ═══════════════════════════════════════════════════════════════════════
// S18 — NEXT STEPS & TIMELINE
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  header(s, null, "Next steps");
  title(s, "Timeline and open items");

  const todos = [
    ["Done this round", OK, [
      "Age structure and foreign-resident share tested as general predictors — both null",
      "IDISE, age, and vote profile of the six deprived areas",
      "Fixed the cell-to-section join (area-weighted, 302 → 437 sections)",
      "Bologna's own historical panel and pre/post-2021 test re-verified",
    ], MX],
    ["Proposed, to discuss", ACCENT, [
      "A sharper, mappable shock (30 km/h limit, tram, pedestrianizations)",
      "Comparison cities (Modena, Milan) as a later robustness layer, once this narrative is agreed",
    ], 7.0],
  ];
  todos.forEach(([h, color, items, x]) => {
    s.addText(h, { x, y: 2.0, w: 5.6, h: 0.35, fontFace: SANS,
      fontSize: 12.5, bold: true, color, charSpacing: 1,
      isTextBox: true, margin: 0 });
    hrule(s, 2.4, x, x + 5.6, RULE, 0.75);
    const tItems = items.map((t, i) => ({ text: t, options: {
      bullet: { code: "2013", indent: 14 }, breakLine: i < items.length - 1,
      color: INK, fontSize: 12.5, paraSpaceAfter: 12 } }));
    s.addText(tItems, { x, y: 2.55, w: 5.6, h: 3.4, fontFace: SERIF,
      isTextBox: true, margin: 0, valign: "top", lineSpacingMultiple: 1.15 });
  });
  vrule(s, 6.65, 2.0, 5.9);

  hrule(s, 6.15);
  s.addText([
    { text: "Thesis submission:  ", options: { bold: true, color: HEAD } },
    { text: "March 2027.     ", options: { color: INK } },
    { text: "Next meeting:  ", options: { bold: true, color: HEAD } },
    { text: "September 2026, once Colantone is back from leave.", options: { color: INK } },
  ], { x: MX, y: 6.3, w: CW, h: 0.5, fontFace: SERIF, fontSize: 14,
    isTextBox: true, margin: 0, valign: "top" });
  footer(s, 21);
}

// ═══════════════════════════════════════════════════════════════════════
// S19 — CLOSING
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  hrule(s, 3.1, 1.4, PW - 1.4, RULE, 1);
  s.addText("Thank you", { x: 0, y: 3.3, w: PW, h: 1.0, fontFace: SERIF,
    fontSize: 40, bold: true, color: HEAD, align: "center", isTextBox: true,
    margin: 0 });
  s.addText("Lorenzo Garofalo", { x: 0, y: 4.35, w: PW, h: 0.4,
    fontFace: SERIF, fontSize: 15, color: INK, align: "center",
    isTextBox: true, margin: 0 });
  s.addText("lglorenzogarofalo@gmail.com", { x: 0, y: 4.75, w: PW, h: 0.35,
    fontFace: SANS, fontSize: 12, color: MUTED, align: "center",
    isTextBox: true, margin: 0 });
  hrule(s, 5.3, 1.4, PW - 1.4, RULE, 1);
}

const OUT = "/Users/lorenzogarofalo/Desktop/tesi15m_bologna/docs/thesis_narrative_presentation.pptx";
pres.writeFile({ fileName: OUT }).then(() => console.log("saved " + OUT));
