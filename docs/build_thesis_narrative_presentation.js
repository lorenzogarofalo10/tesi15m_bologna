const pptxgen = require("pptxgenjs");
const path = require("path");

const FIG = "/Users/lorenzogarofalo/Desktop/tesi15m_bologna/figures";
const FIG_EN = "/Users/lorenzogarofalo/Desktop/tesi15m_bologna/figures/en_deck";

// ── palette ──────────────────────────────────────────────────────────────
const NAVY = "1B2A4A";
const NAVY_DARK = "141F38";
const SLATE = "5B7A99";
const CARD = "EEF1F6";
const RED = "B03A2E";
const RED_TINT = "FBEEEC";
const TEAL = "2F7A68";
const WHITE = "FFFFFF";
const MUTED = "6B7A90";
const OCHRE = "8B5E3C";
const TITLE_FONT = "Cambria";
const BODY_FONT = "Calibri";

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.3 x 7.5 in
const PW = 13.33, PH = 7.5;

function footer(slide, n) {
  slide.addText("Measuring the 15-Minute City in Bologna", {
    x: 0.5, y: PH - 0.42, w: 7, h: 0.3, fontFace: BODY_FONT, fontSize: 9,
    color: MUTED, isTextBox: true, margin: 0,
  });
  slide.addText(String(n), {
    x: PW - 1.0, y: PH - 0.42, w: 0.5, h: 0.3, fontFace: BODY_FONT,
    fontSize: 9, color: MUTED, align: "right", isTextBox: true, margin: 0,
  });
}

function actBadge(slide, x, y, label, color) {
  slide.addShape("ellipse", { x, y, w: 0.55, h: 0.55, fill: { color },
    line: { type: "none" } });
  slide.addText(label, { x, y, w: 0.55, h: 0.55, fontFace: TITLE_FONT,
    fontSize: 18, bold: true, color: WHITE, align: "center", valign: "middle",
    isTextBox: true, margin: 0 });
}

function smallDot(slide, x, y, color) {
  slide.addShape("ellipse", { x, y, w: 0.2, h: 0.2, fill: { color },
    line: { type: "none" } });
}

function kicker(slide, txt, color, x = 0.6) {
  slide.addText(txt.toUpperCase(), {
    x, y: 0.55, w: 11.3 - (x - 0.6), h: 0.35, fontFace: BODY_FONT, fontSize: 12,
    bold: true, color, charSpacing: 2, isTextBox: true, margin: 0,
    valign: "middle",
  });
}

function title(slide, txt, opts = {}) {
  slide.addText(txt, {
    x: 0.6, y: opts.y || 0.75, w: opts.w || 11.9, h: opts.h || 0.9,
    fontFace: TITLE_FONT, fontSize: opts.size || 29, bold: true, color: NAVY,
    isTextBox: true, margin: 0,
  });
}

// ═══════════════════════════════════════════════════════════════════════
// S1 — TITLE
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: NAVY };
  s.addShape("ellipse", { x: 10.6, y: -1.8, w: 5.5, h: 5.5,
    fill: { color: NAVY_DARK }, line: { type: "none" } });
  s.addShape("ellipse", { x: -2.2, y: 5.2, w: 4.5, h: 4.5,
    fill: { color: NAVY_DARK }, line: { type: "none" } });
  s.addText("MSc THESIS  ·  ECONOMICS & PUBLIC POLICY", {
    x: 0.9, y: 2.15, w: 11, h: 0.4, fontFace: BODY_FONT, fontSize: 13,
    bold: true, color: "9BB0CE", charSpacing: 2, isTextBox: true, margin: 0,
  });
  s.addText("Measuring the 15-Minute City in Bologna", {
    x: 0.9, y: 2.65, w: 11.3, h: 1.3, fontFace: TITLE_FONT, fontSize: 40,
    bold: true, color: WHITE, isTextBox: true, margin: 0,
  });
  s.addText("From walking accessibility to the ballot box: the thesis story in five acts", {
    x: 0.9, y: 3.85, w: 10.8, h: 0.6, fontFace: BODY_FONT, fontSize: 18,
    italic: true, color: "CADCFC", isTextBox: true, margin: 0,
  });
  s.addText("Lorenzo Garofalo   ·   Advisor: Prof. Italo Colantone   ·   September 2026", {
    x: 0.9, y: 6.55, w: 10, h: 0.4, fontFace: BODY_FONT, fontSize: 13,
    color: "9BB0CE", isTextBox: true, margin: 0,
  });
}

// ═══════════════════════════════════════════════════════════════════════
// S2 — RESEARCH QUESTIONS
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  kicker(s, "Where the thesis starts", SLATE);
  title(s, "Two questions");

  const cardY = 2.1, cardH = 3.6, cardW = 5.55;
  s.addShape("roundRect", { x: 0.6, y: cardY, w: cardW, h: cardH,
    rectRadius: 0.1, fill: { color: CARD }, line: { type: "none" } });
  s.addText("RQ1", { x: 0.95, y: cardY + 0.3, w: 2, h: 0.5, fontFace: TITLE_FONT,
    fontSize: 20, bold: true, color: RED, isTextBox: true, margin: 0 });
  s.addText("Is Bologna an unequally accessible city?", {
    x: 0.95, y: cardY + 0.85, w: cardW - 0.7, h: 1.1, fontFace: TITLE_FONT,
    fontSize: 18, bold: true, color: NAVY, isTextBox: true, margin: 0 });
  s.addText("I measure walking time to essential services on a hexagonal grid, and test whether accessibility depends on income.", {
    x: 0.95, y: cardY + 2.0, w: cardW - 0.7, h: 1.4, fontFace: BODY_FONT,
    fontSize: 13, color: MUTED, isTextBox: true, margin: 0 });

  const x2 = 7.15;
  s.addShape("roundRect", { x: x2, y: cardY, w: cardW, h: cardH,
    rectRadius: 0.1, fill: { color: CARD }, line: { type: "none" } });
  s.addText("RQ2", { x: x2 + 0.35, y: cardY + 0.3, w: 2, h: 0.5,
    fontFace: TITLE_FONT, fontSize: 20, bold: true, color: NAVY,
    isTextBox: true, margin: 0 });
  s.addText("Does walking accessibility predict how people vote?", {
    x: x2 + 0.35, y: cardY + 0.85, w: cardW - 0.7, h: 1.1,
    fontFace: TITLE_FONT, fontSize: 18, bold: true, color: NAVY,
    isTextBox: true, margin: 0 });
  s.addText("An extension proposed after our first meeting: has the geography of accessibility become politically salient since Bologna adopted the 15-minute city (2021)?", {
    x: x2 + 0.35, y: cardY + 2.0, w: cardW - 0.7, h: 1.4, fontFace: BODY_FONT,
    fontSize: 13, color: MUTED, isTextBox: true, margin: 0 });

  s.addText("RQ2 is framed openly as correlational — this design does not support a strong causal claim.", {
    x: 0.6, y: 6.05, w: 12, h: 0.4, fontFace: BODY_FONT, fontSize: 12,
    italic: true, color: MUTED, isTextBox: true, margin: 0 });
  footer(s, 2);
}

// ═══════════════════════════════════════════════════════════════════════
// S3 — ROADMAP, FIVE ACTS
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  kicker(s, "How the thesis unfolds", SLATE);
  title(s, "The story in five acts");

  const acts = [
    ["I", RED, "Is there variation in accessibility?", "A stylized fact: 10 essential categories, then 16"],
    ["II", SLATE, "What explains it?", "Income, prices, age, and immigrant composition — four candidate predictors"],
    ["III", TEAL, "Who is left out?", "Zooming in on the deprived tail: six areas, profiled and mapped to votes"],
    ["IV", NAVY, "Has it become political?", "The electoral extension: 21 elections, one formal test"],
    ["V", OCHRE, "A sharper test", "Proposal: looking for a measurable, dated shock"],
  ];
  let y = 2.05;
  const rowH = 0.92;
  acts.forEach(([num, color, head, sub]) => {
    actBadge(s, 0.7, y + 0.05, num, color);
    s.addText(head, { x: 1.55, y: y, w: 7.0, h: 0.45, fontFace: TITLE_FONT,
      fontSize: 17, bold: true, color: NAVY, isTextBox: true, margin: 0 });
    s.addText(sub, { x: 1.55, y: y + 0.42, w: 7.0, h: 0.4, fontFace: BODY_FONT,
      fontSize: 12.5, color: MUTED, isTextBox: true, margin: 0 });
    y += rowH;
  });
  s.addShape("roundRect", { x: 9.0, y: 2.1, w: 3.75, h: 1.95, rectRadius: 0.1,
    fill: { color: CARD }, line: { type: "none" } });
  s.addText("Agreed with Colantone: each act is a block of analysis — either ready, or explicitly flagged here as proposed and not yet run.", {
    x: 9.3, y: 2.1, w: 3.15, h: 1.95, fontFace: BODY_FONT, fontSize: 13,
    italic: true, color: MUTED, isTextBox: true, margin: 0, valign: "middle" });
  footer(s, 3);
}

// ═══════════════════════════════════════════════════════════════════════
// S4 — ACT I: METHOD
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  actBadge(s, 0.6, 0.45, "I", RED);
  kicker(s, "Act I — Method", RED, 1.35);
  title(s, "How accessibility is measured", { y: 1.15 });

  const items = [
    ["A hexagonal H3 grid", "Roughly 150m per side (resolution 9). A literature standard, introduced by Uber, now widely used in spatial economics for its efficiency and uniformity."],
    ["Residential cells", "A cell counts as \"home\" if OpenStreetMap tags at least one building or land parcel inside it as residential."],
    ["Ten essential categories", "Groceries, healthcare, education, civic services, daily services, transport, parks and green space, sport, dining, culture — following Moreno et al. (2021)."],
    ["tmin_walk", "Walking minutes — real street-network routing, not straight-line distance — to reach ALL ten categories from the cell's centre. The binding constraint is the slowest category to reach."],
  ];
  let y = 2.15;
  items.forEach(([h, b]) => {
    smallDot(s, 0.65, y + 0.06, RED);
    s.addText(h, { x: 1.0, y: y - 0.08, w: 11.6, h: 0.35, fontFace: BODY_FONT,
      fontSize: 15, bold: true, color: NAVY, isTextBox: true, margin: 0 });
    s.addText(b, { x: 1.0, y: y + 0.27, w: 11.6, h: 0.55, fontFace: BODY_FONT,
      fontSize: 12.5, color: MUTED, isTextBox: true, margin: 0 });
    y += 1.05;
  });
  footer(s, 4);
}

// ═══════════════════════════════════════════════════════════════════════
// S5 — ACT I: TWO DIFFERENT GEOGRAPHIES (map)
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  actBadge(s, 0.6, 0.45, "I", RED);
  kicker(s, "Act I — The visual evidence", RED, 1.35);
  title(s, "Two different geographies", { y: 1.15 });
  s.addText("Walking time to the ten essential categories (left) does not trace the income map (right).", {
    x: 0.6, y: 1.85, w: 12.1, h: 0.4, fontFace: BODY_FONT, fontSize: 13,
    italic: true, color: MUTED, isTextBox: true, margin: 0 });

  s.addImage({ path: path.join(FIG, "fig_income_access_map.png"),
    x: 1.665, y: 2.35, w: 10.0, h: 4.59 });
  footer(s, 5);
}

// ═══════════════════════════════════════════════════════════════════════
// S6 — ACT I: RESULT (headline stat, simplified)
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  actBadge(s, 0.6, 0.45, "I", RED);
  kicker(s, "Act I — Result", RED, 1.35);
  title(s, "91.5% of the city is within reach", { y: 1.15, size: 28 });

  s.addShape("roundRect", { x: 0.6, y: 2.3, w: 12.1, h: 3.9, rectRadius: 0.1,
    fill: { color: CARD }, line: { type: "none" } });
  s.addText("91.5%", { x: 1.1, y: 2.85, w: 6.5, h: 1.5, fontFace: TITLE_FONT,
    fontSize: 68, bold: true, color: NAVY, isTextBox: true, margin: 0 });
  s.addText("of residents live within a 15-minute walk of all ten essential services", {
    x: 1.15, y: 4.35, w: 6.0, h: 0.9, fontFace: BODY_FONT, fontSize: 16,
    color: MUTED, isTextBox: true, margin: 0, valign: "top" });
  s.addShape("line", { x: 8.05, y: 2.65, w: 0, h: 3.2,
    line: { color: "D7DCE5", width: 1 } });
  s.addText("The remaining 8.5% is not spread evenly across the city — Act III returns to exactly where they live.", {
    x: 8.45, y: 2.85, w: 3.9, h: 2.6, fontFace: BODY_FONT, fontSize: 14,
    italic: true, color: SLATE, isTextBox: true, margin: 0, valign: "top" });
  footer(s, 6);
}

// ═══════════════════════════════════════════════════════════════════════
// S7 — ACT I: EXTENDING TO 16 CATEGORIES (category chart)
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  actBadge(s, 0.6, 0.45, "I", RED);
  kicker(s, "Act I — Why the extended basket misleads", RED, 1.35);
  title(s, "Only Entertainment moves", { y: 1.15, size: 27 });

  s.addImage({ path: path.join(FIG, "fig_category_income_gradient.png"),
    x: 0.6, y: 2.05, w: 6.55, h: 4.8 });

  s.addText([
    { text: "An income gradient appears — ", options: { color: NAVY, fontSize: 15 } },
    { text: "but it is carried by a single category: Entertainment (17 venues across the whole city).", options: { color: RED, fontSize: 15, bold: true } },
  ], { x: 7.45, y: 2.15, w: 5.3, h: 1.15, fontFace: BODY_FONT, isTextBox: true,
    margin: 0, valign: "top" });
  s.addText("Apply any minimum-POI rule ex ante (≥25 / 50 / 100 / 200 venues per category), and the gradient disappears under both the max and the count operator — all p > 0.4.", {
    x: 7.45, y: 3.4, w: 5.3, h: 1.35, fontFace: BODY_FONT, fontSize: 13,
    color: MUTED, isTextBox: true, margin: 0, valign: "top" });
  s.addShape("roundRect", { x: 7.45, y: 5.0, w: 5.3, h: 1.85, rectRadius: 0.1,
    fill: { color: NAVY }, line: { type: "none" } });
  s.addText("Methodological takeaway: max-based accessibility indices, standard in this literature, manufacture spurious inequality whenever a single category is thin.", {
    x: 7.7, y: 5.16, w: 4.8, h: 1.55, fontFace: BODY_FONT, fontSize: 12.5,
    italic: true, color: "CADCFC", isTextBox: true, margin: 0, valign: "middle" });
  footer(s, 7);
}

// ═══════════════════════════════════════════════════════════════════════
// S8 — ACT II: INCOME ACROSS SPECIFICATIONS (spec chart)
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  actBadge(s, 0.6, 0.45, "II", SLATE);
  kicker(s, "Act II — Testing income, five ways", SLATE, 1.35);
  title(s, "A null result across every specification", { y: 1.15, size: 26 });

  s.addImage({ path: path.join(FIG, "fig_specification_chart.png"),
    x: 2.445, y: 2.1, w: 8.44, h: 4.75 });
  footer(s, 8);
}

// ═══════════════════════════════════════════════════════════════════════
// S9 — ACT II: HOUSING PRICES
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  actBadge(s, 0.6, 0.45, "II", SLATE);
  kicker(s, "Act II — And what about prices?", SLATE, 1.35);
  title(s, "Housing prices don't capitalize on accessibility either", { y: 1.15, size: 24 });

  s.addShape("roundRect", { x: 3.17, y: 2.2, w: 7.0, h: 2.5, rectRadius: 0.1,
    fill: { color: CARD }, line: { type: "none" } });
  s.addText("HOUSING PRICES (real OMI data)", { x: 3.6, y: 2.45, w: 6.15, h: 0.4,
    fontFace: BODY_FONT, fontSize: 13, bold: true, color: SLATE,
    charSpacing: 1, isTextBox: true, margin: 0 });
  s.addText("β = €0.0068", { x: 3.6, y: 2.9, w: 6.15, h: 0.85, fontFace: TITLE_FONT,
    fontSize: 34, bold: true, color: NAVY, isTextBox: true, margin: 0 });
  s.addText("per m² per minute  ·  p = 0.47  ·  N = 29 zones", { x: 3.6, y: 3.8,
    w: 6.15, h: 0.4, fontFace: BODY_FONT, fontSize: 13, color: MUTED,
    isTextBox: true, margin: 0 });
  s.addText("no detectable capitalization", { x: 3.6, y: 4.25, w: 6.15, h: 0.4,
    fontFace: BODY_FONT, fontSize: 15, bold: true, color: TEAL,
    isTextBox: true, margin: 0 });

  s.addText([
    { text: "A reassuring reading: ", options: { bold: true, color: NAVY } },
    { text: "neither income nor prices behave like the kind of variation where money buys better access to services — not directly, and not through prices capitalizing on accessibility.", options: { color: MUTED } },
  ], { x: 0.6, y: 5.35, w: 12.1, h: 0.7, fontFace: BODY_FONT, fontSize: 13,
    isTextBox: true, margin: 0, valign: "top" });
  footer(s, 9);
}

// ═══════════════════════════════════════════════════════════════════════
// S10 — ACT II: DEMOGRAPHIC COMPOSITION (age + foreign-resident share)
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  actBadge(s, 0.6, 0.45, "II", SLATE);
  kicker(s, "Act II — Colantone's suggestion, tested", SLATE, 1.35);
  title(s, "Two more nulls: age and foreign-resident share", { y: 1.15, size: 24 });

  const cy = 2.15, ch = 3.15, cw = 5.55;
  [["AGE STRUCTURE", "p = 0.59 – 0.93", "share over-65 and under-15, all specifications (HC3)", "no signal, either direction", 0.6],
   ["FOREIGN-RESIDENT SHARE", "β = −8.25", "p = 0.0095 (HC3)  →  p = 0.16 once clustered by area", "same pattern as income: vanishes under the correct SEs", 7.15],
  ].forEach(([label, stat, sub, sub2, x]) => {
    s.addShape("roundRect", { x, y: cy, w: cw, h: ch, rectRadius: 0.1,
      fill: { color: CARD }, line: { type: "none" } });
    s.addText(label, { x: x + 0.35, y: cy + 0.3, w: cw - 0.7, h: 0.5,
      fontFace: BODY_FONT, fontSize: 13, bold: true, color: SLATE,
      charSpacing: 1, isTextBox: true, margin: 0 });
    s.addText(stat, { x: x + 0.35, y: cy + 0.85, w: cw - 0.7, h: 0.85,
      fontFace: TITLE_FONT, fontSize: 30, bold: true, color: NAVY,
      isTextBox: true, margin: 0 });
    s.addText(sub, { x: x + 0.35, y: cy + 1.75, w: cw - 0.7, h: 0.55,
      fontFace: BODY_FONT, fontSize: 13, color: MUTED, isTextBox: true,
      margin: 0, valign: "top" });
    s.addText(sub2, { x: x + 0.35, y: cy + 2.35, w: cw - 0.7, h: 0.6,
      fontFace: BODY_FONT, fontSize: 13, bold: true, color: TEAL,
      isTextBox: true, margin: 0, valign: "top" });
  });

  s.addText([
    { text: "Four different lenses — income, prices, age structure, immigrant composition — ", options: { bold: true, color: NAVY } },
    { text: "and none of them tracks who is well served and who isn't. That is the actual stylized fact Act II establishes.", options: { color: MUTED } },
  ], { x: 0.6, y: 5.55, w: 12.1, h: 0.7, fontFace: BODY_FONT, fontSize: 13,
    isTextBox: true, margin: 0, valign: "top" });
  s.addText("Foreign-resident share: MEF-quality data at the same 89-area resolution as income (Comune di Bologna, 2024) — not the coarser 18-zone series flagged at the last meeting.", {
    x: 0.6, y: 6.25, w: 12.1, h: 0.4, fontFace: BODY_FONT, fontSize: 11.5,
    italic: true, color: SLATE, isTextBox: true, margin: 0 });
  footer(s, 10);
}

// ═══════════════════════════════════════════════════════════════════════
// S11 — ACT III: THE PROOF (CDF chart)
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  actBadge(s, 0.6, 0.45, "III", TEAL);
  kicker(s, "Act III — The proof, not just the label", TEAL, 1.35);
  title(s, "Quintiles 2–5 overlap. The poorest doesn't.", { y: 1.15, size: 26 });

  s.addImage({ path: path.join(FIG, "fig_cdf_income_quintile.png"),
    x: 3.1, y: 2.1, w: 7.125, h: 4.75 });
  footer(s, 11);
}

// ═══════════════════════════════════════════════════════════════════════
// S11 — ACT III: THE DEPRIVED TAIL (map)
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  actBadge(s, 0.6, 0.45, "III", TEAL);
  kicker(s, "Act III — Who is left out", TEAL, 1.35);
  title(s, "Not a gradient: a tail", { y: 1.15 });

  s.addImage({ path: path.join(FIG, "fig_q1_tail_map.png"), x: 7.35, y: 1.95,
    w: 5.4, h: 4.52 });

  const stats = [["111", "cells in the poorest income quintile beyond 15 minutes"],
                 ["≈7,345", "residents affected"],
                 ["6", "nameable, mappable areas"]];
  let y = 2.15;
  stats.forEach(([n, l]) => {
    s.addText(n, { x: 0.6, y, w: 2.3, h: 0.75, fontFace: TITLE_FONT,
      fontSize: 34, bold: true, color: TEAL, isTextBox: true, margin: 0 });
    s.addText(l, { x: 3.0, y: y + 0.08, w: 3.9, h: 0.7, fontFace: BODY_FONT,
      fontSize: 13, color: MUTED, isTextBox: true, margin: 0, valign: "middle" });
    y += 0.95;
  });
  s.addText("Quintiles 2-5 are statistically indistinguishable (90-94% within 15 minutes). The poorest quintile: 74.9%. The gap is not spread out — it is concentrated.", {
    x: 0.6, y: 5.2, w: 6.3, h: 1.1, fontFace: BODY_FONT, fontSize: 13,
    color: NAVY, isTextBox: true, margin: 0, valign: "top" });
  s.addText("Villaggio della Barca · Rigosa · Ospedale Bellaria · Mulino del Gomito · Savena Abbandonato · Roveri", {
    x: 0.6, y: 6.35, w: 6.3, h: 0.5, fontFace: BODY_FONT, fontSize: 12,
    italic: true, color: TEAL, bold: true, isTextBox: true, margin: 0 });
  footer(s, 12);
}

// ═══════════════════════════════════════════════════════════════════════
// S12 — ACT III: MULTIDIMENSIONAL PROFILE (new analysis)
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  actBadge(s, 0.6, 0.4, "III", TEAL);
  kicker(s, "Act III — New analysis (requested at the meeting)", TEAL, 1.35);
  title(s, "The six areas are not alike", { y: 1.1, size: 26 });

  const head = ["Area", "Pop.", "Income €k", "65+", "IDISE", "Radical right", "PD"];
  const rows = [
    ["Villaggio della Barca", "6,355", "20.1", "24.5%", "102", "23.3%", "42.1%"],
    ["Rigosa", "1,365", "19.7", "25.4%", "102", "24.6%", "39.2%"],
    ["Ospedale Bellaria", "713", "17.8", "54.2%", "n/a*", "29.7%", "33.4%"],
    ["Mulino del Gomito", "559", "15.2", "15.8%", "105", "27.2%", "31.5%"],
    ["Savena Abbandonato", "1,060", "21.1", "16.9%", "n/a*", "25.3%", "36.3%"],
    ["Roveri", "343", "14.3", "11.2%", "n/a*", "29.5%", "34.2%"],
    ["CITY AVERAGE", "370,598", "23.6", "24.6%", "100", "23.1%", "36.8%"],
  ];
  const tblRows = [head.map(h => ({ text: h, options: { bold: true,
    color: WHITE, fill: { color: NAVY }, fontSize: 11.5 } }))];
  rows.forEach((r, i) => {
    const isCity = i === rows.length - 1;
    tblRows.push(r.map((c, j) => ({ text: c, options: {
      fontSize: 11.5, color: isCity ? NAVY : (j === 0 ? NAVY : MUTED),
      bold: isCity || j === 0,
      fill: { color: isCity ? CARD : (i % 2 === 0 ? WHITE : "F7F9FC") },
      align: j === 0 ? "left" : "center",
    } })));
  });
  s.addTable(tblRows, {
    x: 0.6, y: 2.05, w: 12.1, h: 3.1,
    colW: [3.0, 1.5, 1.6, 1.2, 1.2, 1.75, 1.75],
    border: { type: "solid", color: "E3E7EE", pt: 0.5 },
    autoPage: false,
  });

  s.addText("* n/a: IDISE not published by ISTAT below a minimum census-population threshold — these are very small areas by resident count.", {
    x: 0.6, y: 5.3, w: 12.1, h: 0.3, fontFace: BODY_FONT, fontSize: 10,
    italic: true, color: MUTED, isTextBox: true, margin: 0 });

  s.addShape("roundRect", { x: 0.6, y: 5.75, w: 5.85, h: 1.15, rectRadius: 0.1,
    fill: { color: CARD }, line: { type: "none" } });
  s.addText([
    { text: "Villaggio della Barca ", options: { bold: true, color: NAVY } },
    { text: "— the largest area, 6,355 residents — shows no rightward shift: 23.3% matches the city average, and PD support runs above it.", options: { color: MUTED } },
  ], { x: 0.85, y: 5.88, w: 5.35, h: 0.9, fontFace: BODY_FONT, fontSize: 12,
    isTextBox: true, margin: 0, valign: "top" });

  s.addShape("roundRect", { x: 6.65, y: 5.75, w: 6.05, h: 1.15, rectRadius: 0.1,
    fill: { color: RED_TINT }, line: { type: "none" } });
  s.addText([
    { text: "Ospedale Bellaria and Roveri ", options: { bold: true, color: RED } },
    { text: "show the sharpest jump (+7pp) — but with a real confound: 54% of residents there are over 65, against a 25% city average. This could be age, not deprivation.", options: { color: MUTED } },
  ], { x: 6.9, y: 5.88, w: 5.55, h: 0.9, fontFace: BODY_FONT, fontSize: 12,
    isTextBox: true, margin: 0, valign: "top" });
  footer(s, 13);
}

// ═══════════════════════════════════════════════════════════════════════
// S9 — ACT IV: PARTY DEFINITIONS (icon badges, no edge bars)
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  actBadge(s, 0.6, 0.45, "IV", NAVY);
  kicker(s, "Act IV — The electoral extension", NAVY, 1.35);
  title(s, "How parties are classified", { y: 1.15 });

  const cats = [
    ["R", RED, "Radical right", "Lega + Fratelli d'Italia (plus the historical MSI/AN lineage and minor far-right lists)", "e.g. 2024 European vote: Lega-Salvini Premier, Fratelli d'Italia"],
    ["B", "C97B6E", "Broad right", "Radical right plus Forza Italia / Popolo della Libertà lineage — the full centre-right coalition", "e.g. 2024 European vote: + Forza Italia-Noi Moderati"],
    ["L", "2C4A72", "Left / PD", "The PDS → DS → PD lineage (1995/'99 municipal races: the \"Due Torri\" list)", "e.g. 2024 European vote: Partito Democratico"],
  ];
  let y = 2.2;
  cats.forEach(([letter, color, h, b, ex]) => {
    s.addShape("roundRect", { x: 0.6, y, w: 12.1, h: 1.25, rectRadius: 0.1,
      fill: { color: CARD }, line: { type: "none" } });
    s.addShape("ellipse", { x: 0.95, y: y + 0.34, w: 0.56, h: 0.56,
      fill: { color }, line: { type: "none" } });
    s.addText(letter, { x: 0.95, y: y + 0.34, w: 0.56, h: 0.56,
      fontFace: TITLE_FONT, fontSize: 18, bold: true, color: WHITE,
      align: "center", valign: "middle", isTextBox: true, margin: 0 });
    s.addText(h, { x: 1.75, y: y + 0.15, w: 3.6, h: 0.4, fontFace: TITLE_FONT,
      fontSize: 16, bold: true, color: NAVY, isTextBox: true, margin: 0 });
    s.addText(b, { x: 1.75, y: y + 0.55, w: 10.7, h: 0.35, fontFace: BODY_FONT,
      fontSize: 12.5, color: MUTED, isTextBox: true, margin: 0 });
    s.addText(ex, { x: 1.75, y: y + 0.88, w: 10.7, h: 0.3, fontFace: BODY_FONT,
      fontSize: 11, italic: true, color: SLATE, isTextBox: true, margin: 0 });
    y += 1.5;
  });
  s.addText("Explicit, election-by-election mappings — not keyword matching. Checked individually across all 21 Bologna elections in the panel.", {
    x: 0.6, y: 6.62, w: 12.1, h: 0.3, fontFace: BODY_FONT, fontSize: 11,
    italic: true, color: MUTED, isTextBox: true, margin: 0 });
  footer(s, 14);
}

// ═══════════════════════════════════════════════════════════════════════
// S10 — ACT IV: HISTORICAL PANEL 1994-2024
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  actBadge(s, 0.6, 0.45, "IV", NAVY);
  kicker(s, "Act IV — The historical panel", NAVY, 1.35);
  title(s, "21 elections, 1994–2024", { y: 1.15 });

  s.addImage({ path: path.join(FIG_EN, "fig_gradient_1994_2024_en.png"), x: 0.6,
    y: 2.0, w: 12.1, h: 4.84 });
  footer(s, 15);
}

// ═══════════════════════════════════════════════════════════════════════
// S11 — ACT IV: PRE/POST 2021 TEST — light academic layout
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  actBadge(s, 0.6, 0.45, "IV", NAVY);
  kicker(s, "Act IV — A formal test", NAVY, 1.35);
  title(s, "The radical-right gradient nearly doubles after 2021", { y: 1.15, size: 24 });

  const stats2 = [["+0.060", "pp/min", "gradient before 2021", CARD, NAVY, MUTED],
                  ["+0.111", "pp/min  (p = 0.004)", "change after 2021 — radical right", RED_TINT, RED, RED],
                  ["+0.066", "pp/min  (p = 0.12)", "change after 2021 — broad right: weak / null", CARD, NAVY, MUTED]];
  let x = 0.6;
  stats2.forEach(([n, u, l, bg, numColor, lColor]) => {
    s.addShape("roundRect", { x, y: 2.15, w: 3.95, h: 2.85, rectRadius: 0.1,
      fill: { color: bg }, line: { type: "none" } });
    s.addText(n, { x: x + 0.3, y: 2.5, w: 3.35, h: 0.95, fontFace: TITLE_FONT,
      fontSize: 38, bold: true, color: numColor, isTextBox: true, margin: 0 });
    s.addText(u, { x: x + 0.3, y: 3.4, w: 3.35, h: 0.4, fontFace: BODY_FONT,
      fontSize: 12, color: MUTED, isTextBox: true, margin: 0 });
    s.addText(l, { x: x + 0.3, y: 3.9, w: 3.4, h: 0.9, fontFace: BODY_FONT,
      fontSize: 13, color: lColor, isTextBox: true, margin: 0, valign: "top" });
    x += 4.15;
  });
  s.addText("Interpretation: low-accessibility areas are not swinging right as a block — within the right, the vote radicalizes selectively where walking is hardest.", {
    x: 0.6, y: 5.35, w: 12.1, h: 0.55, fontFace: BODY_FONT, fontSize: 13,
    italic: true, color: MUTED, isTextBox: true, margin: 0, valign: "top" });

  smallDot(s, 0.6, 6.14, TEAL);
  s.addText([
    { text: "Robustness: ", options: { bold: true, color: TEAL } },
    { text: "every specification controls for distance from the centre, population density, slope, and income — the gradient is not center-periphery in disguise.", options: { color: MUTED } },
  ], { x: 0.9, y: 6.05, w: 11.8, h: 0.4, fontFace: BODY_FONT, fontSize: 12,
    isTextBox: true, margin: 0, valign: "top" });
  footer(s, 16);
}

// ═══════════════════════════════════════════════════════════════════════
// S12 — ACT V: PROPOSAL FOR A SHARPER SHOCK
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  actBadge(s, 0.6, 0.45, "V", OCHRE);
  kicker(s, "Act V — Proposal for the next round", OCHRE, 1.35);
  title(s, "A sharper test than the diffuse 2021 date", { y: 1.15, size: 24 });

  s.addShape("roundRect", { x: 0.6, y: 2.15, w: 12.1, h: 1.15, rectRadius: 0.1,
    fill: { color: CARD }, line: { type: "none" } });
  s.addText([
    { text: "Colantone's challenge: ", options: { bold: true, color: NAVY } },
    { text: "“a plan on paper doesn't change anything the next day.” The 2021 adoption is a diffuse moment, not a discrete, mappable event.", options: { color: MUTED, italic: true } },
  ], { x: 0.9, y: 2.32, w: 11.5, h: 0.85, fontFace: BODY_FONT, fontSize: 14,
    isTextBox: true, margin: 0, valign: "top" });

  s.addText("CANDIDATES FOR A SHARPER EVENT (not yet tested)", {
    x: 0.6, y: 3.6, w: 11, h: 0.35, fontFace: BODY_FONT, fontSize: 12,
    bold: true, color: OCHRE, charSpacing: 1, isTextBox: true, margin: 0 });

  const cands = [
    ["30 km/h speed limit", "January 2024", "a citywide low-speed rule with a precise date, and exposure that can be mapped street by street"],
    ["Tram line construction", "Works under way since 2022", "measurable, localized disruption, even before the line opens"],
    ["Targeted pedestrianizations", "Various dates", "individual interventions (school squares, extended low-traffic zones) with a precise physical footprint"],
  ];
  let y = 3.95;
  cands.forEach(([h, d, b]) => {
    s.addText(h, { x: 0.9, y, w: 3.1, h: 0.4, fontFace: TITLE_FONT,
      fontSize: 14.5, bold: true, color: NAVY, isTextBox: true, margin: 0 });
    s.addText(d, { x: 0.9, y: y + 0.35, w: 3.1, h: 0.3, fontFace: BODY_FONT,
      fontSize: 11, color: OCHRE, bold: true, isTextBox: true, margin: 0 });
    s.addText(b, { x: 4.2, y, w: 8.4, h: 0.55, fontFace: BODY_FONT,
      fontSize: 12.5, color: MUTED, isTextBox: true, margin: 0, valign: "top" });
    y += 0.82;
  });

  s.addText("If exposure can be mapped street by street, this test is feasible within Bologna alone — no control city needed.", {
    x: 0.6, y: 6.68, w: 12.1, h: 0.3, fontFace: BODY_FONT, fontSize: 11.5,
    italic: true, color: TEAL, isTextBox: true, margin: 0 });
  footer(s, 17);
}

// ═══════════════════════════════════════════════════════════════════════
// S13 — NEXT STEPS & TIMELINE
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  kicker(s, "Next steps", SLATE);
  title(s, "Timeline and open items");

  const todos = [
    ["Done this round", TEAL, [
      "Age structure and foreign-resident share tested as general predictors — both null",
      "IDISE, age, and vote profile of the six deprived areas",
      "Fixed the cell-to-section join (area-weighted, 302 → 437 sections)",
      "Bologna's own historical panel and pre/post-2021 test re-verified",
    ]],
    ["Proposed, to discuss", OCHRE, [
      "A sharper, mappable shock (30 km/h limit, tram, pedestrianizations)",
      "Comparison cities (Modena, Milan) as a later robustness layer, once this narrative is agreed",
    ]],
  ];
  let x = 0.6;
  todos.forEach(([h, color, items]) => {
    s.addShape("roundRect", { x, y: 2.15, w: 5.95, h: 3.5, rectRadius: 0.1,
      fill: { color: CARD }, line: { type: "none" } });
    s.addShape("ellipse", { x: x + 0.3, y: 2.45, w: 0.16, h: 0.16,
      fill: { color }, line: { type: "none" } });
    s.addText(h, { x: x + 0.6, y: 2.35, w: 5.0, h: 0.4, fontFace: TITLE_FONT,
      fontSize: 16, bold: true, color: NAVY, isTextBox: true, margin: 0 });
    const tItems = items.map((t, i) => ({ text: t, options: {
      bullet: { code: "2022" }, breakLine: i < items.length - 1,
      color: MUTED, fontSize: 13, paraSpaceAfter: 10 } }));
    s.addText(tItems, { x: x + 0.55, y: 2.9, w: 5.1, h: 2.6,
      fontFace: BODY_FONT, isTextBox: true, margin: 0, valign: "top" });
    x += 6.25;
  });

  s.addShape("roundRect", { x: 0.6, y: 5.9, w: 12.1, h: 1.0, rectRadius: 0.1,
    fill: { color: NAVY }, line: { type: "none" } });
  s.addText([
    { text: "Thesis submission: ", options: { bold: true, color: WHITE } },
    { text: "March 2027.   ", options: { color: "CADCFC" } },
    { text: "Next meeting: ", options: { bold: true, color: WHITE } },
    { text: "September 2026, once Colantone is back from leave.", options: { color: "CADCFC" } },
  ], { x: 0.9, y: 5.9, w: 11.5, h: 1.0, fontFace: BODY_FONT, fontSize: 14,
    isTextBox: true, margin: 0, valign: "middle" });
  footer(s, 18);
}

// ═══════════════════════════════════════════════════════════════════════
// S14 — CLOSING
// ═══════════════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: NAVY };
  s.addShape("ellipse", { x: -2.5, y: -2.2, w: 5.5, h: 5.5,
    fill: { color: NAVY_DARK }, line: { type: "none" } });
  s.addShape("ellipse", { x: 10.8, y: 4.8, w: 4.8, h: 4.8,
    fill: { color: NAVY_DARK }, line: { type: "none" } });
  s.addText("Thank you", { x: 0.9, y: 2.9, w: 8, h: 1.2, fontFace: TITLE_FONT,
    fontSize: 46, bold: true, color: WHITE, isTextBox: true, margin: 0 });
  s.addText("Lorenzo Garofalo", { x: 0.9, y: 4.1, w: 8, h: 0.5,
    fontFace: BODY_FONT, fontSize: 16, color: "CADCFC", isTextBox: true,
    margin: 0 });
  s.addText("lglorenzogarofalo@gmail.com", { x: 0.9, y: 4.55, w: 8, h: 0.4,
    fontFace: BODY_FONT, fontSize: 13, color: "9BB0CE", isTextBox: true,
    margin: 0 });
}

const OUT = "/Users/lorenzogarofalo/Desktop/tesi15m_bologna/docs/thesis_narrative_presentation.pptx";
pres.writeFile({ fileName: OUT }).then(() => console.log("saved " + OUT));
