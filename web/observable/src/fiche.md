---
title: Fiche du mois
toc: false
---

```js
import {Plot, nf0, pastilleEtat, fmtMonthFR} from "./components/hm.js";
import {donnees, ui} from "./components/theme.js";
```

```js
// Tout vient de deux JSON déjà publiés : synthese.json (chiffres, résumé, trajectoire de
// la prévision) et changements.json (le journal). Aucun calcul ici, aucune phrase
// inventée : la fiche RANGE sur une page ce que le site dit déjà (maquette du 2026-12-07).
const S = await FileAttachment("./data/synthese.json").json();
const J = await FileAttachment("./data/changements.json").json();
const T = S.trajectoire;
const cartes = S.blocks.flatMap((b) => b.cards);
const carte = (debut) => cartes.find((c) => c.title.startsWith(debut));
const TUILES = [
  ["Ventes de logements anciens", "Ventes de logements anciens, 12 mois"],
  ["Mises en chantier", "Mises en chantier, 12 mois"],
  ["Permis de construire", "Permis de construire, 12 mois"],
  ["Taux de crédit", "Taux du crédit immobilier"],
].map(([debut, libelle]) => ({libelle, c: carte(debut)})).filter((t) => t.c);
const publie = new Date(S.generated_at);
const jourFr = (d) => d.toLocaleDateString("fr-FR", {day: "numeric", month: "long", year: "numeric", timeZone: "Europe/Paris"});
const moisFr = (d) => d.toLocaleDateString("fr-FR", {month: "long", year: "numeric", timeZone: "Europe/Paris"});
// Ce qui a changé : les entrées du journal des quatre dernières semaines.
const depuis = new Date(publie.getTime() - 28 * 864e5).toISOString().slice(0, 10);
// Le journal est daté du plus récent au plus ancien : pour chaque sujet, seule la dernière
// ligne compte (trois révisions successives de la prévision se lisaient comme des
// contradictions). La comparaison avec la publication précédente et son « moteur » sont
// retirés : ils portent sur une semaine, pas sur le mois de la fiche.
const parSujet = new Map();
for (const item of J.entrees.filter((e) => e.date >= depuis).flatMap((e) => e.items)) {
  const sujet = item.split(" : ")[0];
  if (!parSujet.has(sujet)) parSujet.set(sujet,
    item.replace(/ \(contre [^)]*\)/, "").replace(/ ; principal moteur.*\.$/, "."));
}
const recents = [...parSujet.values()];
const k = (v) => nf0.format(Math.round(v / 1000) * 1000);
const k10 = (v) => nf0.format(Math.round(v / 10000) * 10000);   // bornes d'une fourchette
```

# Fiche du mois

<!--
  CHAPEAU STATIQUE, rendu au build — voir CLAUDE.md, « Texte statique : aucun chiffre, aucun état ».
-->

<div class="hm-lead hm-fiche-ecran">

Le marché du logement en une page, à imprimer ou à enregistrer en PDF pour un comité de
direction : les chiffres clés du dernier mois publié, la prévision des ventes de
logements anciens et sa fourchette, ce qui a changé depuis un mois. Tout y vient des
pages du site, qui en donnent le détail et la méthode.

</div>

<div class="hm-actions hm-fiche-ecran">
  <button type="button" class="hm-btn hm-btn--primary" onclick="window.print()">Imprimer ou enregistrer en PDF</button>
</div>

```js
const jauge = (t) => html`<div class="hm-fiche-tuile">
  <div class="l">${t.libelle}</div>
  <div class="v">${t.c.value}</div>
  <div class="s">${pastilleEtat(t.c.pastille)} ${t.c.sub.split(" · ").find((x) => /\d/.test(x)) ?? t.c.sub.split(" · ")[0]}</div>
</div>`;
function courbe(w) {
  const reel = S.chart.rows.filter((r) => r.key === "transactions" && r.level_k != null && r.date >= "2023-01-01")
    .map((r) => ({date: new Date(r.date), v: r.level_k * 1000}));
  const der = reel[reel.length - 1];
  const prev = [{date: der.date, v: der.v, lo: der.v, hi: der.v},
    ...T.trajet.map((p) => ({date: new Date(p.date), v: p.predicted, lo: p.lo, hi: p.hi}))];
  return Plot.plot({width: w, height: 190, marginLeft: 44, marginTop: 12, marginBottom: 24,
    style: {fontSize: "14px"},
    x: {label: null, tickFormat: (d) => String(d.getUTCFullYear()), ticks: 4},
    y: {label: null, ticks: 4, tickFormat: (v) => `${nf0.format(v / 1000)} k`},
    marks: [
      Plot.gridY({ticks: 4, stroke: ui.border, strokeOpacity: 1}),
      Plot.areaY(prev, {x: "date", y1: "lo", y2: "hi", fill: donnees.fourchette, fillOpacity: 0.15}),
      Plot.lineY(reel, {x: "date", y: "v", stroke: donnees.realise, strokeWidth: 2}),
      Plot.lineY(prev, {x: "date", y: "v", stroke: donnees.prevision, strokeWidth: 2, strokeDasharray: "5,4"}),
    ]});
}
// Le chiffre tel que l'accueil l'écrit (arrondi par l'export, jamais ici).
const signe = T ? T.chiffre : null;
display(html`<article class="hm-fiche">
  <header class="hm-fiche-tete">
    <div><div class="sur">Baromètre du Logement · fiche du mois</div>
      <h2>Le logement en France — ${moisFr(publie)}</h2></div>
    <div class="date">Publiée le ${jourFr(publie)}<br>${window.location.host}</div>
  </header>
  <section class="hm-fiche-tuiles">${TUILES.map(jauge)}</section>
  ${T ? html`<section class="hm-fiche-prevision">
    <div>
      <h3>La prévision</h3>
      <p class="chiffre"><span class="n">${signe}</span> <span>de ventes anciennes d'ici ${T.target_month}</span></p>
      <p>De ${k(T.from_value)} à ${k(T.predicted)} ventes sur douze mois. Fourchette probable :
        de ${k10(T.lo)} à ${k10(T.hi)} (8 cas sur 10).</p>
      ${T.deux_lectures ? html`<p>${T.deux_lectures}</p>` : ""}
      ${T.reliability ? html`<p class="meta">Fiabilité : bon sens annoncé
        ${nf0.format(T.reliability.direction * 100)} % du temps à cette échéance, sur
        ${nf0.format(T.reliability.n)} prévisions rétro-simulées depuis 2009.</p>` : ""}
    </div>
    <figure>
      <figcaption>Ventes de logements anciens, cumul sur douze mois</figcaption>
      ${courbe(330)}
      <div class="meta">Trait plein : réalisé · pointillé : prévision · bande : fourchette</div>
    </figure>
  </section>` : ""}
  <section>
    <h3>Ce qui a changé ce mois-ci</h3>
    ${recents.length ? html`<ul>${recents.map((i) => html`<li>${i}</li>`)}</ul>`
      : html`<p>Aucune nouvelle donnée ni révision de la prévision depuis un mois.</p>`}
  </section>
  <section class="hm-fiche-retenir">
    <strong>Où en est le marché</strong>
    <p>${S.resume}</p>
  </section>
  <footer class="hm-fiche-pied">
    <span>Sources : INSEE, SDES, IGEDD, DGFiP, Banque de France, BCE, OCDE. Dernier mois
      publié par les sources : ${S.dernier_mois}. Méthode, erreurs passées du modèle et
      données : ${window.location.host}</span>
    <span>Pas un conseil en investissement</span>
  </footer>
</article>`);
```

<style>
.hm-fiche-ecran button.hm-btn { font: inherit; font-weight: 700; cursor: pointer; }
.hm-fiche { max-width: 794px; box-sizing: border-box; border: 1px solid var(--hm-border); border-radius: 4px;
  padding: 40px 44px 32px; display: flex; flex-direction: column; gap: 20px; background: #fff; color: var(--hm-ink); }
.hm-fiche h2 { margin: 0; font-size: var(--fs-section); line-height: 1.15; }
.hm-fiche h3 { margin: 0 0 0.4rem; font-size: var(--fs-texte); }
.hm-fiche p { margin: 0 0 0.45rem; max-width: none; }
.hm-fiche .meta, .hm-fiche figcaption { color: var(--hm-muted); font-size: var(--fs-note); }
.hm-fiche figcaption { font-weight: 700; color: var(--hm-ink); }
.hm-fiche-tete { display: flex; justify-content: space-between; align-items: flex-end; gap: 16px;
  border-bottom: 3px solid var(--hm-ink); padding-bottom: 10px; }
.hm-fiche-tete .sur { font-size: var(--fs-note); font-weight: 700; letter-spacing: .08em; text-transform: uppercase; color: var(--hm-accent-text); }
.hm-fiche-tete .date { font-size: var(--fs-note); color: var(--hm-muted); text-align: right; }
.hm-fiche-tuiles { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; }
.hm-fiche-tuile { background: var(--hm-surface, #F6F7F9); border-radius: 4px; padding: 10px 12px; }
.hm-fiche-tuile .l { font-size: var(--fs-note); color: var(--hm-muted); }
.hm-fiche-tuile .v { font-size: var(--fs-chiffre); font-weight: 700; }
.hm-fiche-tuile .s { font-size: var(--fs-note); }
.hm-fiche-prevision { display: flex; gap: 22px; }
.hm-fiche-prevision > * { flex: 1 1 0; min-width: 0; margin: 0; }
.hm-fiche-prevision .chiffre { display: flex; align-items: baseline; gap: 10px; font-weight: 600; }
.hm-fiche-prevision .chiffre .n { flex: none; white-space: nowrap; font-size: var(--fs-titre); font-weight: 700; line-height: 1; color: var(--hm-accent-text); }
.hm-fiche ul { margin: 0; padding-left: 1.2rem; max-width: none; }
.hm-fiche-retenir { background: var(--hm-surface, #F6F7F9); border-radius: 4px; padding: 12px 16px; }
.hm-fiche-pied { border-top: 1px solid var(--hm-rule, #B7BFCB); padding-top: 8px; font-size: var(--fs-note);
  color: var(--hm-muted); display: flex; justify-content: space-between; gap: 16px; }
@media (max-width: 640px) {
  .hm-fiche { padding: 20px 16px; }
  .hm-fiche-tuiles { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .hm-fiche-prevision, .hm-fiche-tete, .hm-fiche-pied { flex-direction: column; align-items: flex-start; }
  .hm-fiche-tete .date { text-align: left; }
}
@page { size: A4; margin: 12mm; }
@media print {
  #observablehq-sidebar, #observablehq-sidebar-toggle, #observablehq-header, #observablehq-footer,
  #observablehq-toc, .hm-fiche-ecran, h1, .hm-skip { display: none !important; }
  #observablehq-center { margin: 0 !important; padding: 0 !important; }
  .hm-fiche { border: 0; padding: 0; max-width: none; font-size: 12pt; }
  .hm-fiche-tuiles { grid-template-columns: repeat(4, minmax(0, 1fr)); }
  .hm-fiche-prevision { flex-direction: row; }
}
</style>
