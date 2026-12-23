---
title: Logement ancien
toc: false
---

```js
import {marketChart, multiLine, monthlyByYear, filterYears, withCsvExport,
        cadreGraphique, legendStatic, MONTHS_FULL, nf0, nf1, fmtMonthFR, periodeFR, TIP, picto, largeurEcran} from "./components/hm.js";
import {courbePleine} from "./components/courbe-pleine.js";
import {periodFilter} from "./components/period.js";
import {series, donnees, ui} from "./components/theme.js";
const anc = await FileAttachment("./data/ancien.json").json();
const comp = await FileAttachment("./data/comparaisons.json").json();
// La même prévision que l'accueil, jusqu'à la fin de l'année qui suit le mois du titre (2026-12-22).
const bout = comp.ancien?.bout;
const trajet = bout ? comp.ancien.prevision.filter((p) => p.date <= bout.date).map((p) => ({...p, predicted: p.v}))
  : anc.prevision?.trajet;
const horizon = bout ? `jusqu'à ${bout.label}` : `jusqu'en ${anc.prevision?.target_month}`;
const px = anc.prix;
const U = anc.une ?? {};
```

<!--
  TITRE ET CHAPEAU STATIQUES — rendus au build, pas construits dans le navigateur.
  Maquette « Quatre pages plus directes », validée le 2026-12-14 (journal 05) : trois écrans,
  chacun titré par sa CONCLUSION, une phrase générée (redaction_ancien.py) : le volume, avec
  sa normale et sa prévision ; l'accessibilité, en deux courbes ; les prix. Le reste (vues
  en cumul 6 et 3 mois, même mois d'une année à l'autre, indices, indice d'accessibilité et
  repère OCDE, prix du neuf) est replié sous « Aller plus loin ». Le titre de niveau 1,
  statique, se lit en surtitre. Voir CLAUDE.md, « Texte statique : aucun chiffre, aucun état ».
-->

```js
// Le pictogramme du marché (charte d'illustration, journal 05) : décoratif.
display(picto("ancien", {taille: 64, classe: "hm-picto hm-picto-tete"}));
```

# Logement ancien

<div class="hm-page-une" hidden></div>

```js
// Les titres GÉNÉRÉS de la page (ancien.json, `une`). Le premier a été écrit dans le HTML
// au build (scripts/chapeaux.mjs) pour les robots : on ne le montre qu'une fois.
if (U.titre) display(html`<p class="hm-une">${U.titre}</p>`);
if (U.sous_titre) display(html`<p class="hm-sous-une">${U.sous_titre}</p>`);
document.querySelector(".hm-chapeau-chiffre [data-double]")?.remove();
```

```js
// La frise de période : partagée par tous les onglets, elle vaut pour tous les graphiques
// de la page (les titres, eux, lisent le dernier mois publié).
const rangeA = Generators.input(periodFilter({min: anc.period.min, max: anc.period.max,
  defaut: [anc.period.max - 9, anc.period.max], memoire: false,
  presets: [["5 ans", 5], ["10 ans", 10], [`Depuis ${anc.period.min}`, null]]}));
```

<div id="hm-period-slot"></div>

```js
// La courbe de l'accueil en tête de page : dix ans, la prévision et sa fourchette, les autres
// prévisionnistes en lien. Le scénario de crédit n'y est qu'un rond creux, à côté.
const A = comp.ancien;
if (A) display(html`<div class="hm-hero hm-tete-marche"><div class="hm-reponse hm-reponse--ancien"><div class="hm-tete-courbe">${resize((w) => courbePleine(A, w, {periode: rangeA,
  hauteur: w < 640 ? 340 : 400, titre: "Ventes de logements anciens en France, total des douze derniers mois",
  fin: {date: A.bout.date, libelle: A.bout.label}, autres: A.reperes,
  aussi: A.bout.v_oat == null ? null : {v: A.bout.v_oat, qui: "si taux", long: "Baromètre, si le crédit suit les taux"},
  aria: `Ventes de logements anciens sur douze mois, prévision jusqu'à ${A.bout.label}`}))}</div></div></div>`);
if (anc.prevision) display(html`<p class="hm-lien-sous"><a class="hm-lien-fort" href=".${anc.prevision.chemin}">Ce qui fait bouger la prévision →</a></p>`);
```

<p class="hm-lead-court">L'essentiel des transactions immobilières en France porte sur des
logements anciens. Cette page en suit le volume, mesuré par l'<abbr title="Inspection Générale de l'Environnement et du Développement Durable, qui publie le suivi mensuel des ventes de logements anciens">IGEDD</abbr>
en cumul sur douze mois, puis ce qu'un ménage peut acheter avec une mensualité qui suit son
revenu, et enfin les prix publiés par les Notaires et l'INSEE.</p>


```js
// L'accessibilité en deux courbes : les prix et ce qu'un ménage peut emprunter avec la
// même part de son revenu (prêt sur 25 ans), base 100 = 2015. L'accolade dit le RAPPORT
// des deux (l'indice d'accessibilité), celui que porte le titre — pas l'écart en points.
function courbePrixCapacite(w) {
  const rows = filterYears(px.capacity["25"], [Math.min(rangeA[0], 2015), rangeA[1]]).map((d) => ({...d, _x: new Date(d.date)}));
  if (!rows.length) return html`<span></span>`;
  const der = rows.at(-1);
  const ecart = Math.round(der.access - 100);
  const lab = ecart === 0 ? "=" : `${ecart < 0 ? "−" : "+"}${Math.abs(ecart)} %`;
  const mil = (der.prix + der.capidx) / 2, bx = 11;
  const plot = Plot.plot({width: w, height: 300, marginLeft: 34, marginRight: 112, marginTop: 16, marginBottom: 26,
    x: {label: null}, y: {label: null, grid: true},
    marks: [
      Plot.ruleY([100], {stroke: "#B9B3A6", strokeDasharray: "1.5,4"}),
      Plot.lineY(rows, {x: "_x", y: "prix", stroke: donnees.realise, strokeWidth: 2}),
      Plot.lineY(rows, {x: "_x", y: "capidx", stroke: series.blue, strokeWidth: 1.5}),
      Plot.dot([der], {x: "_x", y: "prix", fill: donnees.realise, r: 3.5}),
      Plot.dot([der], {x: "_x", y: "capidx", fill: series.blue, r: 3.5}),
      // Accolade fine à droite des deux points finaux ; les trois libellés forment une colonne
      // (prix, écart, capacité) : le chiffre du titre n'est plus posé sur les courbes.
      Plot.ruleX([der], {x: "_x", y1: "prix", y2: "capidx", dx: bx, stroke: "#9AA3B2"}),
      Plot.text([der], {x: "_x", y: () => mil, text: (d) => `prix ${nf0.format(d.prix)}`, dx: bx + 7, dy: -17,
        textAnchor: "start", fill: donnees.realise}),
      Plot.text([der], {x: "_x", y: () => mil, text: () => lab, dx: bx + 7, textAnchor: "start", fill: "#6B7280", fontSize: 13}),
      Plot.text([der], {x: "_x", y: () => mil, text: (d) => `capacité ${nf0.format(d.capidx)}`, dx: bx + 7, dy: 17,
        textAnchor: "start", fill: series.blue}),
      Plot.tip(rows, Plot.pointerX({x: "_x", y: "prix", ...TIP,
        title: (d) => `${periodeFR(d.date, "trimestre")}\nprix : ${nf0.format(d.prix)}\ncapacité d'emprunt : ${nf0.format(d.capidx)}`})),
    ]});
  plot.setAttribute("role", "img");
  plot.setAttribute("aria-label", "Prix des logements anciens et capacité d'emprunt d'un ménage, base 100 en 2015");
  return withCsvExport(plot, rows.map(({_x, ...d}) => d), "ancien-prix-et-capacite");
}
if (px.available && U.accessibilite) display(html`<section class="hm-ecran">
  <div><h2 class="hm-ecran-titre">${U.accessibilite.titre}</h2>
    <p>${U.accessibilite.texte}</p>
    <a class="hm-lien-fort" href="#aller-plus-loin">L'indice d'accessibilité et le repère OCDE →</a></div>
  <figure>${courbePrixCapacite(largeurEcran(width))}
    <figcaption>Base 100 = 2015 · prêt sur 25 ans, mensualité qui suit le revenu · Notaires-INSEE, Banque de France, INSEE</figcaption></figure>
</section>`);
```

```js
// Les prix : le dernier trimestre face au même trimestre un an plus tôt.
if (px.available && U.prix) display(html`<section class="hm-ecran">
  <div><h2 class="hm-ecran-titre">${U.prix.titre}</h2><p>${U.prix.texte}</p></div>
  <div class="hm-prix-lignes">${px.kpis.map((k) => html`<div class="hm-prix-ligne"><span>${k.label}</span>
    <span><b>${k.yoy.replace("-", "−")}</b> <small>${U.prix.comparaison}</small></span></div>`)}</div>
</section>`);
```

## Aller plus loin

<div class="hm-replis">


<details>
<summary>Les ventes sur douze mois, avec la normale</summary>

```js
// Le volume : cumul sur 12 mois, normale 2010-19 en bande grise, prévision du site. Le
// réalisé à l'encre (code des données), quelle que soit la couleur de série du JSON.
const metaEncre = anc.main_series.meta.map((m) => ({...m, color: donnees.realise}));
display(marketChart({rows: filterYears(anc.main_series.rows, rangeA), meta: metaEncre, view: "roll12",
  bande: {de: "2010-01-01", a: "2020-01-01", label: "normale 2010-19"}, prevision: trajet,
  yLabel: "Milliers de ventes", width, filename: "marche-ancien", height: 400,
  titre: "Ventes de logements anciens sur douze mois",
  sousTitre: `En milliers${trajet ? ` · prévision du site en brique ${horizon}, avec sa fourchette` : ""}`,
  source: anc.main_series.source}));
```

</details>

<details>
<summary>Les ventes en cumul sur 6 ou 3 mois, ou mois par mois</summary>

```js
const viewA = view(Inputs.radio(
  new Map([["Cumul sur 6 mois", "roll6"], ["Cumul sur 3 mois", "roll3"], ["Chiffres mensuels", "raw"]]),
  {value: "roll6", label: "Afficher"}));
const maA = view(Inputs.checkbox(["Moyenne mobile 12 mois", "Moyenne mobile 6 mois"],
  {label: "Lisser (chiffres mensuels)"}));
// Le détail en couleur (bleu de la charte) : la tête de page garde l'encre du réalisé.
const metaBleu = anc.main_series.meta.map((m) => ({...m, color: series.blue}));
const VUE_LIBELLE = {roll6: "Cumul sur 6 mois glissants", roll3: "Cumul sur 3 mois glissants", raw: "Ventes mensuelles"};
```

${marketChart({rows: filterYears(anc.main_series.rows, rangeA), meta: metaBleu, view: viewA, zero: false, showMA12: maA.includes("Moyenne mobile 12 mois"), showMA6: maA.includes("Moyenne mobile 6 mois"), yLabel: "Milliers de ventes", width, filename: "marche-ancien-" + viewA,
  titre: "Ventes de logements anciens en France", sousTitre: `${VUE_LIBELLE[viewA]}, en milliers de ventes`, source: anc.main_series.source})}

</details>

<details>
<summary>Le même mois, d'une année à l'autre</summary>

<div class="hm-caption">Les ventes de l'ancien sont publiées brutes et très saisonnières — près de 40 % d'écart entre les mois creux et les mois pleins : comparer un même mois neutralise cet effet. Par défaut, les trois derniers mois publiés.</div>

```js
const lmA = anc.monthly.last_month_num;
const defMonthsA = [0, 1, 2].map((k) => MONTHS_FULL[((lmA - k - 1) + 12) % 12]);
const monthsA = view(Inputs.checkbox(MONTHS_FULL, {value: defMonthsA, label: "Mois à comparer"}));
```

```js
const monthNumsA = monthsA.map((m) => MONTHS_FULL.indexOf(m) + 1).filter((n) => n > 0);
display(monthNumsA.length
  ? monthlyByYear({rows: filterYears(anc.monthly.rows, rangeA), valueKey: "tx", monthNums: monthNumsA, width, filename: "ancien-comparaison-mensuelle",
      titre: "Ventes de logements anciens, même mois d'une année à l'autre", sousTitre: "Ventes mensuelles brutes, en milliers · France", source: "IGEDD"})
  : html`<div class="hm-caption">Sélectionnez au moins un mois.</div>`);
```

</details>

<details>
<summary>Les indices de prix et leur évolution sur un an</summary>

<div class="hm-panels">
  ${px.available ? resize((w) => multiLine({width: w, rows: filterYears(px.price_levels, rangeA), meta: px.series_meta, yLabel: "Indice, base 100", valueFmt: (v) => nf0.format(v), filename: "ancien-prix-indices",
    titre: "Prix des logements anciens", sousTitre: "Indices Notaires-INSEE, base 100 = moyenne 2015 · France métropolitaine", source: "Notaires-INSEE"})) : ""}
  ${px.available ? resize((w) => multiLine({width: w, rows: filterYears(px.price_yoy, rangeA), meta: px.series_meta, yLabel: "%", yPct: true, lastLabels: false, valueFmt: (v) => nf1.format(v) + " %", tipUnit: " %", filename: "ancien-prix-evolution-annuelle",
    titre: "Évolution annuelle des prix des logements anciens", sousTitre: "Variation sur un an, en % · France métropolitaine", source: "Notaires-INSEE"})) : ""}
</div>

</details>

<details>
<summary>Capacité d'emprunt, revenu et indice d'accessibilité, avec le repère OCDE</summary>

<div class="hm-caption">La capacité d'emprunt d'un ménage dont la mensualité suit le revenu disponible par ménage (INSEE), et l'indice d'accessibilité, qui rapporte cette capacité aux prix. La courbe du revenu montre ce que les revenus ont apporté, l'écart entre elle et la capacité ce que les taux ont pris ou rendu. L'INSEE ne publie pas d'indice d'accessibilité ; le repère tracé à côté est celui de l'OCDE (revenu ÷ prix, sans le crédit) : l'écart entre les deux courbes est, pour l'essentiel, l'effet des taux.</div>

```js
const term = px.available ? view(Inputs.radio(new Map([["25 ans", "25"], ["20 ans", "20"]]),
  {value: "25", label: "Durée du prêt"})) : "25";
```

```js
// Séries dérivées pour capacité / accessibilité selon la durée choisie.
function capacityRows() {
  const rows = filterYears(px.capacity[term], rangeA);
  return [
    ...rows.map((d) => ({date: d.date, series: "Capacité d'emprunt", value: d.capidx})),
    ...rows.filter((d) => d.revidx != null).map((d) => ({date: d.date, series: "Revenu par ménage", value: d.revidx})),
    ...rows.map((d) => ({date: d.date, series: "Prix (Ensemble)", value: d.prix})),
  ];
}
function accessRows() { return filterYears(px.capacity[term], rangeA).map((d) => ({date: d.date, value: d.access})); }
function ocdeRows() {
  const debut = accessRows()[0]?.date;
  return filterYears(px.ocde_revenu_prix ?? [], rangeA).filter((d) => !debut || d.date >= debut);
}
```

<div class="hm-panels">
  ${px.available ? resize((w) => multiLine({width: w, rows: capacityRows(), meta: [{name: "Capacité d'emprunt", color: series.blue}, {name: "Revenu par ménage", color: series.green}, {name: "Prix (Ensemble)", color: series.ink}], yLabel: "Indice, base 100", baseline: 100, valueFmt: (v) => nf0.format(v), filename: "ancien-capacite-emprunt-vs-prix",
    titre: "Capacité d'emprunt et prix des logements anciens", sousTitre: `Base 100 = 2015 · mensualité qui suit le revenu, prêt sur ${term} ans`, source: "Notaires-INSEE, Banque de France (taux du crédit habitat), INSEE (revenu disponible des ménages) ; calcul du site"})) : ""}
  ${px.available ? resize((w) => accessChart(w)) : ""}
</div>

```js
function accessChart(w) {
  const rows = accessRows().map((d) => ({...d, _x: new Date(d.date)}));
  const ocde = ocdeRows().map((d) => ({...d, _x: new Date(d.date)}));
  const plot = Plot.plot({width: w, height: 360, marginLeft: 54, marginRight: 60, x: {label: null}, y: {label: "Indice (base 100)", grid: true},
    marks: [
      Plot.areaY(rows, {x: "_x", y: "value", fill: series.ink, fillOpacity: 0.1}),
      Plot.lineY(ocde, {x: "_x", y: "value", stroke: series.blue, strokeWidth: 1.6, strokeDasharray: "5,3"}),
      Plot.lineY(rows, {x: "_x", y: "value", stroke: series.ink, strokeWidth: 2}),
      Plot.ruleY([100], {stroke: "grey", strokeDasharray: "4,4"}),
      Plot.text([{x: rows.at(-1)._x, y: 100}], {x: "x", y: "y", text: () => "niveau 2015", dy: -8, fill: "grey"}),
      Plot.text([rows.at(-1)], {x: "_x", y: "value", text: (d) => nf0.format(d.value), dx: 8, fill: series.ink, fontWeight: 400, textAnchor: "start"}),
      ocde.length ? Plot.text([ocde.at(-1)], {x: "_x", y: "value", text: (d) => nf0.format(d.value), dx: 8, fill: series.blue, textAnchor: "start"}) : null,
      Plot.tip(rows, Plot.pointerX({x: "_x", y: "value", ...TIP, title: (d) => `${fmtMonthFR(d._x)}\nIndice du site : ${nf0.format(d.value)}`})),
    ]});
  const legende = legendStatic([{name: "Indice du site : capacité d'emprunt ÷ prix", color: series.ink},
    ...(ocde.length ? [{name: "Repère OCDE : revenu ÷ prix, sans le crédit", color: series.blue, dash: "5,3"}] : [])]);
  const csv = rows.map((d) => ({date: d.date, indice_site: d.value,
    repere_ocde: ocde.find((o) => o.date === d.date)?.value ?? null}));
  return cadreGraphique({titre: "Indice d'accessibilité du logement ancien",
    sousTitre: `Base 100 = 2015 ; sous 100, moins accessible qu'en 2015 pour la même part du revenu · prêt sur ${term} ans`,
    dernier: rows, source: "Notaires-INSEE, Banque de France (taux du crédit habitat), INSEE (revenu disponible des ménages), OCDE (rapport prix/revenu, inversé) ; calcul du site",
    legende, children: withCsvExport(plot, csv, "ancien-indice-accessibilite")});
}
```

</details>

</div>

<div class="hm-meta">Le logement neuf : <a href="./neuf">sa page</a> · votre département : <a href="./carte">la carte</a> · sources et méthode : <a href="/a-propos">À propos</a>.</div>
