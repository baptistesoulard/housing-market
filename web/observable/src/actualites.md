---
title: Aides & dispositifs
toc: true
---

```js
import {kpiCard, cardGrid, withCsvExport, cadreGraphique, enParagraphes, TIP} from "./components/hm.js";
import {series, delta, ui} from "./components/theme.js";
import {periodFilter} from "./components/period.js";
const A = await FileAttachment("./data/actualites.json").json();
```

```js
// La frise reste montée ici pour être présente sur TOUS les onglets, comme la barre
// latérale Streamlit — mais cette page ne la consomme pas : son échéancier porte sur des
// mesures à venir, au-delà du domaine du curseur (borné par les données observées).
const periodeActus = periodFilter({min: A.period.min, max: A.period.max,
                                   note: "Sans effet sur cet onglet."});
```

<!--
  TITRE ET CHAPEAU STATIQUES — rendus au build, pas construits dans le navigateur.
  Tout le reste de la page est monté en JS à partir du JSON : un robot d'indexation, comme
  tout aperçu de partage, n'en voit rien. Ces deux blocs sont donc le SEUL texte de la page
  que lisent Google et LinkedIn. Le titre valait auparavant `${A.title}`, c'est-à-dire un titre
  VIDE dans le HTML livré. Ne pas les reconvertir en interpolation.
  Voir CLAUDE.md, « Texte statique : aucun chiffre, aucun état ».
-->

# Aides & dispositifs — logement et rénovation

Les dispositifs publics pèsent sur le marché immobilier autant que les taux : MaPrimeRénov',
le prêt à taux zéro, le diagnostic de performance énergétique ou les certificats d'économies
d'énergie déplacent la demande, parfois d'un trimestre à l'autre. Cette page tient la veille
des mesures françaises et européennes en cours, avec pour chacune son statut, son échéancier
et ses montants.

Contrairement au reste du site, elle est une grille de lecture qualitative et non une sortie
de modèle : l'effet attendu de chaque mesure sur le neuf, l'ancien et la rénovation est une
appréciation d'auteur, révisable, et signalée comme telle.


<details class="hm-howto">
  <summary>Comment lire cette page</summary>
  <div class="hm-caption">${enParagraphes(A.how_to_read)}</div>
</details>
<div class="hm-meta">Veille tenue à la main — dernière relecture le ${A.maj_fr ?? A.maj}.</div>

${cardGrid(A.kpis, kpiCard)}

<div id="hm-period-slot"></div>

## Filtres

```js
const catSel = view(Inputs.checkbox(Object.keys(A.category_labels), {value: Object.keys(A.category_labels), format: (k) => A.category_labels[k], label: "Périmètre"}));
const statSel = view(Inputs.checkbox(Object.keys(A.statut_labels), {value: Object.keys(A.statut_labels), format: (k) => A.statut_labels[k], label: "Statut"}));
const pilSel = view(Inputs.checkbox(Object.keys(A.pilier_labels), {value: Object.keys(A.pilier_labels), format: (k) => A.pilier_labels[k], label: "Agit sur"}));
```

```js
const items = A.items.filter((it) =>
  catSel.includes(it.categorie) && statSel.includes(it.statut) &&
  (pilSel.length === 0 || pilSel.some((p) => it.impacts[p] !== 0) || Object.values(it.impacts).every((v) => v === 0)));
```

## Matrice d'impact par pilier

<div class="hm-caption">Lecture qualitative de la direction attendue : ▲▲ soutien fort · ▲ soutien · = neutre ou mitigé · ▼ frein.</div>

```js
function impactColor(v) { return v > 0 ? delta.positive : v < 0 ? delta.negative : delta.neutral; }
function impactMatrix(items) {
  const pil = Object.keys(A.pilier_labels);
  return html`<table class="hm-table">
    <thead><tr><th>Dispositif</th>${pil.map((p) => html`<th>${A.pilier_labels[p]}</th>`)}</tr></thead>
    <tbody>${items.map((it) => html`<tr>
      <td><span class="hm-tag" title=${A.category_labels[it.categorie]}>${it.categorie === "EU" ? "UE" : "FR"}</span> ${it.court}</td>
      ${pil.map((p) => html`<td style=${{color: impactColor(it.impacts[p]), fontWeight: 600, whiteSpace: "nowrap"}}>${A.impact_labels[it.impacts[p]]}</td>`)}
    </tr>`)}</tbody></table>`;
}
```

```js
display(items.length ? impactMatrix(items) : html`<div class="hm-caption">Aucune mesure ne correspond aux filtres.</div>`);
```

## Échéancier des mesures

```js
function timeline(items) {
  const rows = [];
  for (const it of items) for (const j of it.jalons)
    rows.push({date: new Date(j.date), dispositif: it.court, jalon: j.label, type: j.type, categorie: it.categorie});
  if (!rows.length) return html`<div class="hm-caption">Aucun jalon à afficher.</div>`;
  const order = [...new Set(items.map((it) => it.court))];
  const symMap = {effet: "circle", jalon: "diamond", echeance: "times"};
  const plot = Plot.plot({
    width, height: Math.max(240, 54 + 30 * order.length), marginLeft: 170, marginTop: 30,
    x: {label: null}, y: {domain: order, label: null},
    color: {domain: ["FR", "EU"], range: [series.ink, series.blue], legend: true, label: "Périmètre"},
    symbol: {domain: ["effet", "jalon", "echeance"], range: ["circle", "diamond", "times"],
             legend: true, label: "Type", tickFormat: (t) => A.jalon_types[t].label},
    marks: [
      Plot.ruleX([new Date(A.maj)], {stroke: ui.greyLine, strokeDasharray: "4,4"}),
      Plot.dot(rows, {x: "date", y: "dispositif", fill: "categorie", symbol: "type", r: 6, stroke: "white",
        channels: {jalon: "jalon"}, tip: {...TIP, format: {x: (d) => d.toLocaleDateString("fr-FR"), fill: false, symbol: false, y: true, jalon: true}}}),
    ],
  });
  return cadreGraphique({titre: "Échéancier des aides et dispositifs suivis",
    sousTitre: `Entrées en vigueur, jalons et échéances ; ligne pointillée = dernière relecture de la veille, le ${A.maj_fr ?? A.maj}`,
    source: "textes officiels (lois de finances, Journal officiel, Union européenne) ; veille du site",
    children: withCsvExport(plot, rows, "actualites-echeancier")});
}
display(timeline(items));
```

## Le détail des mesures

```js
function measureCard(it) {
  const pil = ["neuf", "ancien", "renovation"];
  return html`<details class="hm-measure">
    <summary><span class="hm-tag" title=${A.category_labels[it.categorie]}>${it.categorie === "EU" ? "UE" : "FR"}</span> <b>${it.titre}</b> — ${A.statut_labels[it.statut]}</summary>
    <div class="hm-measure-body">
      <div style="white-space:pre-line;margin-bottom:0.6rem">${it.resume}</div>
      <div class="hm-meta">
        ${it.montant ? html`<span><b>Chiffre clé :</b> ${it.montant} &nbsp;·&nbsp; </span>` : ""}
        <span><b>Horizon :</b> ${it.horizon}</span>
        ${it.echeance ? html`<span> &nbsp;·&nbsp; <b>Échéance :</b> ${it.echeance.date} — ${it.echeance.label}</span>` : ""}
      </div>
      <div class="hm-impacts">${pil.map((p) => html`<div><div class="hm-card-sub">${A.pilier_labels[p]}</div><div style=${{color: impactColor(it.impacts[p]), fontWeight: 700}}>${A.impact_labels[it.impacts[p]]}</div></div>`)}</div>
      <div style="margin-top:0.5rem"><b>Impact potentiel</b> — ${it.impact_detail}</div>
      <div class="hm-meta" style="margin-top:0.4rem">Sources : ${it.sources.map((s, i) => html`${i ? " · " : ""}<a href=${s.url} target="_blank" rel="noopener">${s.label}</a>`)}</div>
    </div>
  </details>`;
}
display(html`<div>${items.map(measureCard)}</div>`);
```

<style>
.hm-measure { border: 1px solid var(--hm-border); border-radius: 8px; margin: 0.5rem 0; padding: 0.2rem 0.9rem; }
.hm-measure summary { cursor: pointer; padding: 0.55rem 0; font-size: 1rem; }
.hm-measure-body { padding: 0.2rem 0 0.7rem; }
.hm-impacts { display: grid; grid-template-columns: repeat(3, 1fr); gap: 0.6rem; margin: 0.6rem 0; }
</style>
