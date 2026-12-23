---
title: Construction non résidentielle
toc: false
---

```js
import {kpiCard, cardGrid, legendStatic, multiLine, filterYears, withCsvExport, cadreGraphique,
        nf0, nf1, TIP, Plot, picto, largeurEcran} from "./components/hm.js";
import {periodFilter} from "./components/period.js";
import {courbePleine} from "./components/courbe-pleine.js";
import {donnees} from "./components/theme.js";
const L = await FileAttachment("./data/locaux.json").json();
const cad = await FileAttachment("./data/synthese_cadrans.json").json();
const U = cad.pages?.locaux ?? {};
```

<!--
  TITRE ET CHAPEAU STATIQUES — rendus au build, seul texte de la page que lisent Google et
  les aperçus de partage. AUCUN chiffre ici (voir CLAUDE.md, « Texte statique »). Format des
  pages de marché (Ancien, 2026-12-14) : titre et sous-titre GÉNÉRÉS
  (synthese_cadrans.titres_pages), deux écrans titrés par leur conclusion
  (redaction_locaux), le reste replié sous « Aller plus loin ».
-->

```js
// Le pictogramme du marché (charte d'illustration, journal 05) : décoratif.
display(picto("locaux", {taille: 64, classe: "hm-picto hm-picto-tete"}));
```

# Construction non résidentielle

<div class="hm-page-une" hidden></div>

```js
if (U.titre) display(html`<p class="hm-une">${U.titre}</p>`);
if (U.sous_titre) display(html`<p class="hm-sous-une">${U.sous_titre}</p>`);
document.querySelector(".hm-chapeau-chiffre [data-double]")?.remove();
```

<p class="hm-lead-court">L'autre moitié de la construction neuve : entrepôts, bâtiments
industriels et agricoles, commerces et hôtels, bureaux, écoles et hôpitaux. Leur cycle suit
l'investissement des entreprises et la commande publique plutôt que le crédit des ménages.
Tout est compté en mètres carrés de surface de plancher, publiés chaque mois par le SDES
(<abbr title="Fichier du SDES qui recense les permis de construire et les mises en chantier">SIT@DEL</abbr>).</p>

```js
// La période vit dans SA cellule : dans la cellule qui la définit, `rangeL` est encore le
// générateur et non sa valeur.
const rangeL = Generators.input(periodFilter({min: L.period.min, max: L.period.max,
  presets: [["5 ans", 5], ["10 ans", 10], [`Depuis ${L.period.min}`, null]],
  defaut: [L.period.max - 9, L.period.max], memoire: false}));
```

```js
// Les quatre destinations partitionnent le total ; les sous-destinations sont un zoom
// À L'INTÉRIEUR de la leur. Les deux listes sont lues du JSON, jamais recopiées.
const DEST = L.available ? L.tableau.filter((t) => t.niveau === "Destination") : [];
const SOUS = L.available ? L.tableau.filter((t) => t.niveau === "Sous-destination") : [];
const MESURES = new Map([["Surfaces commencées", "SurfaceChantiers"], ["Surfaces autorisées", "SurfacePermis"]]);
const LIB = {SurfaceChantiers: "commencées", SurfacePermis: "autorisées"};

// Séries cumulées 12 mois d'un ensemble de types, en millions de m², format long.
function roll12(types, mesure) {
  const P = L.par_type, rows = [];
  for (const s of P.series.filter((s) => s.mesure === mesure && types.includes(s.type))) {
    s.roll12.forEach((v, i) => { if (v != null) rows.push({date: P.dates[i], series: s.type, value: v / 1e6}); });
  }
  return filterYears(rows, rangeL);
}

// Tableau par destination : les deux mesures côte à côte, parce que l'écart entre ce qui
// est autorisé et ce qui démarre est souvent la première chose à lire. Les variations
// arrivent MISES EN FORME par l'export (commun.pct : espace avant « % », jamais « -0,0 ») —
// ne pas les reformater ici.
//
// Les cellules d'une mesure sont rendues en TABLEAU de <td>, une par appel à html : un seul
// gabarit html qui contient trois <td> a trois racines, et html les emballe dans un <span>.
// Posé dans un <tr>, ce <span> affichait les trois valeurs dans une seule case et les deux
// mesures l'une sous l'autre (vu en ligne le 2026-10-03, présent depuis la création).
function tableau(lignes, avecPart) {
  const cellules = (m) => (m ? [m.val12_txt, m.yoy_txt, m.ecart_ref_txt] : ["—", "—", "—"])
    .map((v) => html`<td>${v}</td>`);
  return html`<div style="overflow-x:auto"><table class="hm-table">
    <thead><tr><th></th>
      <th>Commencées, 12 mois</th><th>vs 12 mois précédents</th><th>vs ${L.ref_label}</th>
      <th>Autorisées, 12 mois</th><th>vs 12 mois précédents</th><th>vs ${L.ref_label}</th>
      ${avecPart ? html`<th>Part des m² commencés</th>` : ""}</tr></thead>
    <tbody>${lignes.map((t) => html`<tr>
      <td>${t.color ? html`<span class="hm-swatch" style=${{background: t.color, width: "10px", height: "10px", marginRight: "0.45rem"}}></span>` : ""}${t.niveau === "Ensemble" ? html`<b>${t.type}</b>` : t.type}</td>
      ${cellules(t.SurfaceChantiers)}${cellules(t.SurfacePermis)}
      ${avecPart ? html`<td>${t.SurfaceChantiers && t.SurfaceChantiers.part != null ? nf1.format(t.SurfaceChantiers.part) + " %" : "—"}</td>` : ""}
    </tr>`)}</tbody>
  </table></div>`;
}
```

<div id="hm-period-slot"></div>

```js
// La courbe de tête, comme sur Ancien et Neuf : les locaux à l'encre, les logements en gris fin,
// la moyenne 2010-19. Pas de zone de prévision : le site ne prévoit pas ce marché.
if (L.available) {
  const serie = (nom) => L.construction.rows.SurfaceChantiers.filter((r) => r.series === nom && r.value != null).map((r) => [r.date, r.value]);
  const locaux = serie("Locaux non résidentiels"), logements = serie("Logements");
  const m2 = (v) => `${nf1.format(v)}\u00a0M\u00a0m²`;
  display(withCsvExport(html`<div class="hm-tete-courbe">${courbePleine({historique: locaux, prevision: []}, width, {periode: rangeL,
    sansPrevision: true, hauteur: width < 640 ? 340 : 400, fmt: m2, fmtAxe: (v) => `${nf0.format(v)}\u00a0M`, pas: 5,
    double: {premiere: "de locaux", seconde: "de logements", nomA: "Locaux non résidentiels", nomB: "Logements", deQuoi: "des locaux", rows: logements},
    titre: "Surfaces commencées en France, total des douze derniers mois",
    aria: "Surfaces commencées sur douze mois : locaux non résidentiels et logements"})}</div>`,
    L.construction.rows.SurfaceChantiers, "construction-neuve-m2-logements-locaux-commencees"));
  display(html`<p class="hm-caption">Source : SIT@DEL (SDES), séries CVS-CJO ; locaux en date de prise en compte.</p>`);
}
```

```js
// Écran 1 : d'où vient le mouvement, par destination (m² commencés).
if (L.available) display(html`<section class="hm-ecran">
  <div><h2 class="hm-ecran-titre">${L.titres.destinations}</h2>
    <p>Les quatre destinations du code de l'urbanisme s'additionnent exactement au total :
    agriculture, commerce et services, équipements publics, et l'industrie, les entrepôts et
    les bureaux.</p>
    <a class="hm-lien-fort" href="#aller-plus-loin">Le détail chiffré, commencé et autorisé →</a></div>
  <figure>${multiLine({rows: roll12(DEST.map((t) => t.type), "SurfaceChantiers"), meta: DEST.map((t) => ({name: t.type, color: t.color})),
    yLabel: "Millions de m²", valueFmt: (v) => nf1.format(v), tipUnit: " M m²", width: largeurEcran(width),
    filename: "locaux-par-destination-commencees", titre: "Surfaces commencées, par destination",
    sousTitre: "Cumul sur 12 mois, en millions de m²",
    source: "SIT@DEL (SDES), CVS-CJO, date de prise en compte"})}</figure>
</section>`);
```

```js
// Écran 2 : entrepôts, industrie, bureaux, hôtels face à leur normale.
if (L.available) display(html`<section class="hm-ecran">
  <div><h2 class="hm-ecran-titre">${L.titres.sous_destinations}</h2>
    <p>Quatre marchés de nature différente, la logistique, la production, le tertiaire de
    bureau et l'hôtellerie, qu'un total confond. Chacun est corrigé des variations
    saisonnières pour lui-même : ils se comparent, ils ne s'additionnent pas.</p></div>
  <figure>${multiLine({rows: roll12(SOUS.map((t) => t.type), "SurfaceChantiers"), meta: SOUS.map((t) => ({name: t.type, color: t.color})),
    yLabel: "Millions de m²", valueFmt: (v) => nf1.format(v), tipUnit: " M m²", width: largeurEcran(width),
    filename: "locaux-sous-destinations-commencees", titre: "Surfaces commencées : hôtels, industrie, entrepôts, bureaux",
    sousTitre: "Cumul sur 12 mois, en millions de m²",
    source: "SIT@DEL (SDES), CVS-CJO, date de prise en compte"})}</figure>
</section>`);
```

## Aller plus loin

<div class="hm-replis">

<details>
<summary>Les chiffres clés, et le détail commencé ou autorisé par destination</summary>

```js
if (L.available) display(cardGrid(L.kpis, kpiCard));
```

```js
const mesureD = view(Inputs.radio(MESURES, {value: "SurfacePermis", label: "Mesure"}));
```

```js
if (L.available) display(multiLine({
  rows: roll12(DEST.map((t) => t.type), mesureD), meta: DEST.map((t) => ({name: t.type, color: t.color})),
  yLabel: "Millions de m²", valueFmt: (v) => nf1.format(v), tipUnit: " M m²",
  width, filename: "locaux-par-destination-" + LIB[mesureD],
  titre: `Surfaces de locaux ${LIB[mesureD]}, par destination`,
  sousTitre: "Cumul sur 12 mois, en millions de m² · France",
  source: "SIT@DEL (SDES), séries CVS-CJO, date de prise en compte"}));
```

```js
if (L.available) display(tableau([...DEST, ...L.tableau.filter((t) => t.niveau === "Ensemble")], true));
```

```js
if (L.available) display(multiLine({
  rows: roll12(SOUS.map((t) => t.type), mesureD), meta: SOUS.map((t) => ({name: t.type, color: t.color})),
  yLabel: "Millions de m²", valueFmt: (v) => nf1.format(v), tipUnit: " M m²",
  width, filename: "locaux-sous-destinations-" + LIB[mesureD],
  titre: `Surfaces ${LIB[mesureD]} : hôtels, industrie, entrepôts, bureaux`,
  sousTitre: "Cumul sur 12 mois, en millions de m² ; chaque série corrigée des variations saisonnières pour elle-même · France",
  source: "SIT@DEL (SDES), séries CVS-CJO, date de prise en compte"}));
```

```js
if (L.available) display(tableau(SOUS, false));
```

<div class="hm-caption">Un écart durable entre autorisations et chantiers peut signaler des projets qui tardent à démarrer ; mais les chantiers de locaux remontent avec retard, et une partie des déclarations d'ouverture ne remonte jamais : l'écart se lit dans la durée, pas sur un trimestre.</div>

</details>

<details>
<summary>Par région</summary>

<div class="hm-caption">Le SDES ne publie le détail géographique qu'en données brutes, non corrigées des variations saisonnières : les totaux ne se recoupent donc pas au dixième près avec les séries nationales. Chaque région est exactement la somme de ses départements ; les 101 départements sont sur <a href="./carte">la carte</a>.</div>

```js
// Barres empilées par destination, régions triées par volume : l'empilement est exact
// (les destinations partitionnent le total), et le tri ne classe rien — il range.
const R = L.available ? L.regions : null;
function regionsBarres() {
  const noms = R.destinations.map((d) => d.type);
  const rows = R.lignes.flatMap((l) => noms.map((n, i) => ({region: l.nom, type: n, value: (l.dest[i] ?? 0) / 1e6})));
  const plot = Plot.plot({
    width, height: 30 + 24 * R.lignes.length, marginLeft: 200, marginRight: 30,
    x: {label: `Millions de m² commencés sur 12 mois, jusqu'à ${R.periode}`, grid: true},
    y: {label: null, domain: R.lignes.map((l) => l.nom)},
    color: {domain: noms, range: R.destinations.map((d) => d.color)},
    marks: [
      // 1 px rogné de chaque côté : 2 px de blanc entre deux destinations, au lieu d'aplats
      // qui se touchent et se lisent comme une seule barre bigarrée.
      Plot.barX(rows, {y: "region", x: "value", fill: "type", order: noms, insetLeft: 1, insetRight: 1,
        title: (d) => `${d.region}\n${d.type} : ${nf1.format(d.value)} M m²`, tip: {...TIP}}),
      Plot.ruleX([0]),
    ]});
  return cadreGraphique({titre: "Surfaces de locaux commencées, par région et destination",
    sousTitre: "Cumul sur 12 mois, en millions de m² ; données brutes", dernier: R.periode,
    legende: legendStatic(R.destinations.map((d) => ({name: d.type, color: d.color}))),
    source: "SIT@DEL (SDES), données régionales brutes",
    children: withCsvExport(plot, rows, "locaux-par-region-destination")});
}
function regionsTableau() {
  return html`<div style="overflow-x:auto"><table class="hm-table">
    <thead><tr><th>Région</th><th>Commencées, 12 mois</th><th>vs 12 mois précédents</th>
      <th>vs ${L.ref_label}</th><th>Pour 1 000 habitants</th><th>Part de la France</th>
      <th>Autorisées, 12 mois</th><th>vs ${L.ref_label}</th></tr></thead>
    <tbody>${R.lignes.map((l) => html`<tr><td>${l.nom}</td>
      <td>${l.SurfaceChantiers.val12_txt}</td><td>${l.SurfaceChantiers.yoy_txt}</td>
      <td>${l.SurfaceChantiers.ecart_ref_txt}</td><td>${l.hab_txt}</td>
      <td>${l.part == null ? "—" : nf1.format(l.part) + " %"}</td>
      <td>${l.SurfacePermis.val12_txt}</td><td>${l.SurfacePermis.ecart_ref_txt}</td></tr>`)}</tbody>
  </table></div>`;
}
```

```js
if (R) display(regionsBarres());
```

```js
if (R) display(regionsTableau());
```

```js
if (R) display(html`<div class="hm-caption">Données brutes par région, cumul des douze mois
  jusqu'à ${R.periode} ; niveau comparé à la moyenne ${L.ref_label}, habitants du dernier
  recensement (Mayotte n'y figure pas). Dans une petite région, un seul grand chantier
  suffit à faire varier fortement la tendance : c'est le niveau, sur plusieurs années,
  qui se lit le mieux.</div>`);
```

</details>

<details>
<summary>Ce que ces chiffres ne disent pas</summary>

<div class="hm-caption">
<p><b>Le moment exact des chantiers.</b> Les surfaces de locaux sont datées du jour où l'administration enregistre l'événement, pas du jour où il a lieu. Une autorisation remonte vite ; une déclaration d'ouverture de chantier, qui dépend du maître d'ouvrage, remonte en général dans les dix-huit mois. Les m² commencés d'un mois sont donc des chantiers ouverts au fil de l'année écoulée : un signal en retard, que les m² autorisés précèdent. En contrepartie, la série n'est pas révisée — ce qui est publié reste.</p>
<p><b>Un taux de transformation.</b> La page du neuf rapporte les logements commencés aux logements autorisés. Pour les locaux, ce rapport existe, mais ces données ne permettent pas de dire ce qu'il mesure : une autorisation qui ne se retrouve pas en chantier peut être un projet abandonné, ou une ouverture de chantier jamais déclarée. Un ratio dont on ne sait pas ce qu'il mesure n'est pas publié.</p>
<p><b>Une prévision.</b> Aucun modèle n'a été mesuré sur ces séries. La règle du site vaut ici comme ailleurs : pas de prévision publiée tant qu'un modèle n'a pas battu, sur des données qu'il n'a jamais vues, la simple prolongation du dernier niveau connu.</p>
<p><b>L'entretien et la rénovation.</b> Seules figurent les surfaces de plancher créées par des travaux soumis à autorisation d'urbanisme. L'entretien, la rénovation ou le réaménagement de locaux existants n'y apparaissent pas.</p>
<p><b>Le détail local, à la même précision.</b> Les régions et les départements ne sont publiés qu'en données brutes, et un département compte assez peu de grands chantiers pour qu'un seul fasse varier son chiffre d'une année sur l'autre. Leur détail se lit en niveau et sur plusieurs années, pas comme une tendance.</p>
</div>

</details>

</div>

<div class="hm-meta">Les m² de logements : <a href="./neuf">le logement neuf</a> · votre département : <a href="./carte">la carte</a> · sources et méthode : <a href="/a-propos">À propos</a>.</div>
