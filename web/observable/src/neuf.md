---
title: Logement neuf
toc: true
---

```js
import {kpiCard, cardGrid, legend, marketChart, multiLine,
        filterYears, sumByType, withCsvExport, cadreGraphique, enParagraphes, dernierPoint,
        nf0, nf1, fmtMonthFR, TIP, Plot} from "./components/hm.js";
import {periodFilter} from "./components/period.js";
import {series, ui} from "./components/theme.js";
const neuf = await FileAttachment("./data/neuf.json").json();
```

<!--
  TITRE ET CHAPEAU STATIQUES — rendus au build, pas construits dans le navigateur.
  Tout le reste de la page est monté en JS à partir du JSON : un robot d'indexation, comme
  tout aperçu de partage, n'en voit rien. Ces deux blocs sont donc le SEUL texte de la page
  que lisent Google et LinkedIn. Le titre valait auparavant `${neuf.title}`, c'est-à-dire un titre
  VIDE dans le HTML livré. Ne pas les reconvertir en interpolation.
  Voir CLAUDE.md, « Texte statique : aucun chiffre, aucun état ».
-->

# Logement neuf — de l'autorisation à la vente

Un logement neuf passe par trois étapes, que cette page suit à l'échelle nationale :
l'autorisation (le permis de construire), l'ouverture du chantier, et, pour les programmes
des promoteurs, la vente — souvent sur plan, avant la fin des travaux. Les permis et les
mises en chantier sont publiés par le SDES (<abbr title="Fichier du SDES qui recense les permis de construire et mises en chantier — voir « Le vocabulaire » sur la page À propos">SIT@DEL</abbr>), avec la répartition entre
maisons individuelles et logements collectifs ; la vente, par l'enquête sur la
commercialisation des logements neufs (<abbr title="Enquête trimestrielle du SDES sur la commercialisation des logements neufs">ECLN</abbr>) : logements mis en vente, réservés, encore
à vendre, et leur prix au m².

Un permis n'est pas encore un chantier : une partie des projets autorisés n'est jamais
commencée, et le délai entre les deux varie. Mesuré sur cette série, le rythme des permis
n'annonce d'ailleurs pas de façon fiable celui des chantiers des mois suivants. La page
rapporte donc les chantiers aux permis de la même période, plutôt que de publier une
prévision du neuf.


<details class="hm-howto">
  <summary>Comment lire cette page</summary>
  <div class="hm-caption">${enParagraphes(neuf.how_to_read)}</div>
</details>

```js
// --- Contrôles de la page (parité avec la barre latérale + le panneau
// « paramètres supplémentaires » de l'app Streamlit). --------------------------------
// La période vient de la frise GLOBALE de la barre latérale (components/period.js) :
// même contrôle et même valeur sur tous les onglets, comme le curseur d'années de la
// barre latérale Streamlit.
const rangeN = Generators.input(periodFilter({min: neuf.period.min, max: neuf.period.max}));
const typesN = view(Inputs.checkbox(new Map(neuf.by_type.types.map((t) => [t.label ?? t.name, t.name])),
  {value: neuf.by_type.types.map((t) => t.name), label: "Types de logement"}));
```

```js
// Aucun type coché = tous les types, comme le multiselect vide d'app.py.
const pickedN = neuf.by_type.types.filter((t) => typesN.includes(t.name)).map((t) => t.code);
const codesN = pickedN.length ? pickedN : neuf.by_type.types.map((t) => t.code);
const allTypesN = codesN.length === neuf.by_type.types.length;
// Tous types : on réutilise la série et les KPI déjà prêts. Sinon on somme les types
// retenus (exact) et on lit les KPI pré-calculés côté Python pour ce sous-ensemble.
const seriesRowsN = allTypesN
  ? neuf.main_series.rows
  : sumByType(neuf.by_type, codesN, neuf.main_series.meta);
const kpisN = allTypesN
  ? neuf.kpis
  : [...neuf.kpis_by_type[codesN.slice().sort().join("+")], ...neuf.kpis.slice(2)];
const segLabelN = allTypesN ? "tous types" :
  neuf.by_type.types.filter((t) => codesN.includes(t.code)).map((t) => (t.label ?? t.name).toLowerCase()).join(" + ");
```

<div id="hm-period-slot"></div>

## Chiffres clés

### Surface commencée, par type de logement

<div class="hm-caption">Ce que voient les matériaux : la surface de plancher mise en chantier sur douze mois, segment par segment, avec son rythme récent et son écart à la normale 2010-19. Les résidences gérées (étudiants, seniors, tourisme) sont séparées du collectif classique. Ces cartes ne suivent pas les cases cochées en haut de page.</div>

${neuf.segments_m2?.length ? cardGrid(neuf.segments_m2, kpiCard) : ""}

### Logements autorisés, commencés et réservés

<div class="hm-caption">Chiffres nationaux au dernier mois publié, quelle que soit la période affichée ; les permis et les chantiers portent sur les types de logement cochés en haut de page (${segLabelN}).</div>

<div class="hm-shortcuts hm-shortcuts--twin"><a class="hm-shortcut" href="./ancien#chiffres-cles">la même vue pour l'ancien</a><a class="hm-shortcut" href="./carte">logements commencés dans votre département</a></div>

${cardGrid(kpisN, kpiCard)}

## Courbes d'évolution du marché


<div class="hm-shortcuts hm-shortcuts--twin"><a class="hm-shortcut" href="./ancien#courbes-d-evolution-du-marche">la même vue pour l'ancien</a></div>

```js
const viewN = view(Inputs.radio(
  new Map([["Cumul sur 12 mois", "roll12"], ["Cumul sur 6 mois", "roll6"],
           ["Cumul sur 3 mois", "roll3"], ["Chiffres mensuels", "raw"]]),
  {value: "roll12", label: "Afficher"}));
const maN = view(Inputs.checkbox(["Moyenne mobile 12 mois", "Moyenne mobile 6 mois"],
  {label: "Lisser (chiffres mensuels)"}));
// Ce que montre la courbe, selon la vue choisie : le sous-titre du graphique.
const VUE_LIBELLE = {roll12: "Cumul sur 12 mois glissants", roll6: "Cumul sur 6 mois glissants",
                     roll3: "Cumul sur 3 mois glissants", raw: "Logements par mois"};
```

```js
// État réactif : séries visibles (clic-légende comme Plotly). Partagé avec le graphique.
const visN = Mutable(new Set(neuf.main_series.meta.map((m) => m.name)));
function toggleN(name) { const s = new Set(visN.value); s.has(name) ? s.delete(name) : s.add(name); visN.value = s; }
```

<div class="hm-caption">Cliquez une série de la légende pour la masquer / l'afficher.</div>

${marketChart({rows: filterYears(seriesRowsN, rangeN), meta: neuf.main_series.meta, view: viewN, bande: {de: "2010-01-01", a: "2020-01-01", label: "normale 2010-19"}, showMA12: maN.includes("Moyenne mobile 12 mois"), showMA6: maN.includes("Moyenne mobile 6 mois"), active: visN, yLabel: "Milliers de logements", width, filename: "marche-neuf",
  titre: "Logements autorisés et commencés en France", sousTitre: `${VUE_LIBELLE[viewN]}, en milliers · ${segLabelN}`,
  legende: legend(neuf.main_series.meta, visN, toggleN), source: neuf.main_series.source + ", séries CVS-CJO"})}

## Maisons individuelles, collectif et résidences

<div class="hm-caption">Une maison individuelle — surtout « pure », c'est-à-dire construite seule, hors
lotissement — demande bien plus de travaux de second œuvre par logement qu'un appartement : pour un fabricant
de matériaux, c'est le segment qui pèse le plus à l'unité.</div>
<div class="hm-caption">Chaque carte se lit sur ses deux lignes, qui peuvent se contredire : une forte hausse sur douze mois décrit
parfois un simple rebond depuis un plancher historique, et le segment le moins dégradé peut être celui dont le
rythme se retourne le premier. C'est l'écart entre les deux lectures qui éclaire un arbitrage entre gammes de
produits, pas le taux annuel seul.</div>

```js
// Un indicateur à la fois (2026-12-11) : les deux ensemble demandaient six courbes et un
// pointillé pour les distinguer, or le pointillé est réservé à la prévision (charte).
const ivMetric = view(Inputs.radio(
  new Map([["Mises en chantier", "MisesEnChantier"], ["Permis de construire", "Permis"]]),
  {value: "MisesEnChantier", label: "Indicateur"}));
```

```js
// Légende cliquable, dans SA PROPRE cellule : elle ne dépend pas de `ivMetric`, donc
// cocher/décocher un indicateur ne recrée pas ce Mutable et ne réinitialise donc pas ce
// que l'utilisateur a déjà masqué. On retient les séries explicitement MASQUÉES plutôt
// que les visibles, comme la courbe d'ouverture de page.
const ivHidden = Mutable(new Set());
function toggleIv(name) { const s = new Set(ivHidden.value); s.has(name) ? s.delete(name) : s.add(name); ivHidden.value = s; }
```

```js
const IV_METRIC_LABELS = {MisesEnChantier: "Mises en chantier", Permis: "Permis de construire"};
const ivLines = neuf.indiv_collectif[ivMetric].lines;
const ivMeta = [...new Map(ivLines.map((d) => [d.series, {name: d.series, color: d.color}])).values()];
// `ivHidden` référencé nu (pas `.value`) : cellule EN AVAL de celle qui le définit, donc
// on récupère la valeur courante déballée — même mécanique que `visN`/`visR` ailleurs.
const ivActive = new Set(ivMeta.map((m) => m.name).filter((n) => !ivHidden.has(n)));
function ivSection() {
  return html`<div>
    ${cardGrid(neuf.indiv_collectif[ivMetric].kpis, (k) => kpiCard({label: k.label, value: k.val12, delta: k.roll12_yoy ? k.roll12_yoy + " sur 12 mois" : null, subs: [`${k.last3_seq} sur 3 mois vs les 3 précédents`, k.niveau]}))}
    ${multiLine({rows: filterYears(ivLines, rangeN), meta: ivMeta, active: ivActive, yLabel: "Milliers de logements", valueFmt: (v) => nf1.format(v), tipUnit: " k", width, filename: "neuf-segments-" + ivMetric,
      titre: `${IV_METRIC_LABELS[ivMetric]} : maison individuelle pure, collectif et résidences`,
      sousTitre: "Cumul sur 12 mois, en milliers de logements · France", legende: legend(ivMeta, ivActive, toggleIv),
      source: "SIT@DEL (SDES), séries CVS-CJO"})}
  </div>`;
}
```

${ivSection()}

## En m² : ce que voient les matériaux

<!--
  Le compte de logements est l'unité du promoteur ; un fabricant de matériaux vend au m².
  Le texte statique ne porte AUCUN chiffre (voir CLAUDE.md) : il dit ce que la section
  mesure, les phrases chiffrées sont construites plus bas à partir de neuf.surfaces.
-->

<div class="hm-caption">Un fabricant de matériaux vend au mètre carré — de dalle, de toiture, de façade, de cloison — et non au logement. Les deux unités ne bougent pas ensemble : quand la construction glisse de la maison individuelle vers l'immeuble collectif et les résidences gérées, le nombre de logements résiste mieux que la surface bâtie. Cette section mesure l'écart et dit d'où il vient. Elle porte sur tous les types de logement, quelle que soit la sélection plus haut, puisque c'est justement leur mélange qu'elle mesure.</div>

<div class="hm-shortcuts"><a class="hm-shortcut" href="./non-residentiel">les m² de bureaux, d'entrepôts et de commerces</a></div>

```js
const SF = neuf.surfaces ?? null;
const sfMetric = view(Inputs.radio(
  new Map([["Mises en chantier", "chantiers"], ["Permis de construire", "permis"]]),
  {value: "chantiers", label: "Indicateur"}));
```

```js
if (SF) display(cardGrid(SF.kpis, kpiCard));
```

```js
// Logements et m² sur la même échelle : base 100 = moyenne 2015 des cumuls 12 mois.
// L'écart entre les deux courbes EST l'information — il n'existerait pas si la surface
// suivait le nombre de logements.
function sfIndices() {
  const I = SF.indices;
  const rows = I[sfMetric].flatMap((s) => s.values.map((v, i) => ({date: I.dates[i], series: s.name, value: v})));
  return multiLine({rows: filterYears(rows, rangeN), meta: SF.meta[sfMetric], yLabel: "Indice, base 100",
    valueFmt: (v) => nf0.format(v), width, filename: "neuf-logements-vs-m2-" + sfMetric,
    titre: `Logements ${sfMetric === "chantiers" ? "commencés" : "autorisés"} et surface de plancher`,
    sousTitre: "Cumuls sur 12 mois, base 100 = moyenne 2015 · France", source: "SIT@DEL (SDES), séries CVS-CJO"});
}
```

${SF ? sfIndices() : html`<div class="hm-caption">Surfaces indisponibles.</div>`}

```js
// Volume, mix, taille : trois barres qui s'additionnent au recul total des m².
const DC = SF ? SF.decomposition[sfMetric] : null;
function sfDecomposition() {
  // Sur téléphone, les libellés longs réclamaient une marge de 300 px dans un écran de
  // 360 : la largeur des barres devenait négative et le graphique disparaissait. Les
  // libellés courts gardent le sens ; le détail reste dans le tableau dessous.
  const court = width < 600;
  const effets = [
    // Libellés NEUTRES : le sens de chaque effet est porté par la barre et son chiffre,
    // pas par le mot — « la part des grands logements recule » serait faux le jour où
    // le mix repartirait dans l'autre sens.
    {effet: court ? "Volume" : "Volume — nombre de logements", v: DC.valeurs.volume, txt: DC.volume},
    {effet: court ? "Mix" : "Mix — répartition entre les types", v: DC.valeurs.mix, txt: DC.mix},
    {effet: court ? "Taille" : "Taille — surface de chaque type", v: DC.valeurs.taille, txt: DC.taille},
    {effet: court ? "Total" : "Total — surface de plancher", v: DC.valeurs.total, txt: DC.total},
  ];
  // L'étiquette se pose AU BOUT de la barre, côté extérieur, dans la couleur du texte :
  // à l'intérieur, en blanc, elle disparaissait sur les petites barres. Le domaine garde
  // une marge de chaque côté pour qu'elle ne morde ni sur les libellés ni sur le cadre.
  const bornes = [Math.min(0, ...effets.map((d) => d.v)) * 1.3, Math.max(0, ...effets.map((d) => d.v)) * 1.3 + 0.5];
  const plot = Plot.plot({
    width, height: 210, marginLeft: court ? 64 : 300, marginRight: 40,
    x: {label: `Écart à la moyenne ${DC.ref_label}, en points de %`, grid: true, domain: bornes},
    y: {label: null, domain: effets.map((d) => d.effet)},
    marks: [
      Plot.barX(effets, {y: "effet", x: "v", fill: (d) => d.effet.startsWith("Total") ? series.ink : series.violet, fillOpacity: 0.85}),
      Plot.ruleX([0]),
      // Deux marques : l'ancrage et le décalage de Plot.text sont des constantes.
      Plot.text(effets.filter((d) => d.v < 0), {y: "effet", x: "v", text: "txt", fontWeight: 700, textAnchor: "end", dx: -6}),
      Plot.text(effets.filter((d) => d.v >= 0), {y: "effet", x: "v", text: "txt", fontWeight: 700, textAnchor: "start", dx: 6}),
    ]});
  // Titre NEUTRE : « d'où vient le recul » ne serait plus vrai le jour où les m² repartent.
  return cadreGraphique({titre: "Ce qui fait bouger la surface de plancher : volume, mix, taille",
    sousTitre: `${sfMetric === "chantiers" ? "Surface commencée" : "Surface autorisée"}, 12 derniers mois contre la moyenne ${DC.ref_label}, en points de %`,
    dernier: SF.last_month, source: "SIT@DEL (SDES) ; calcul du site",
    children: withCsvExport(plot, effets.map(({effet, v}) => ({effet, points: v})), "neuf-decomposition-m2-" + sfMetric)});
}
function sfTypes() {
  // Dans un défileur : à cinq colonnes, le tableau débordait de l'écran du téléphone.
  return html`<div class="hm-scroller"><table class="hm-table">
    <thead><tr><th>Type de logement</th><th>Part des logements, ${DC.ref_label}</th><th>Part, 12 derniers mois</th><th>m² par logement, ${DC.ref_label}</th><th>m² par logement, 12 derniers mois</th></tr></thead>
    <tbody>${DC.types.map((t) => html`<tr><td>${t.label ?? t.type}</td><td>${nf1.format(t.part_ref)} %</td><td>${nf1.format(t.part_recent)} %</td><td>${nf0.format(t.m2_ref)} m²</td><td>${nf0.format(t.m2_recent)} m²</td></tr>`)}</tbody>
  </table></div>`;
}
```

```js
if (DC) display(sfDecomposition());
```

```js
// La phrase chiffrée est rédigée par l'export (page_marches._surfaces), dans le sens de
// la donnée : « recule de 30,7 % », jamais « recule de -30,7 % ».
if (DC) display(html`<div class="hm-caption">${DC.phrase} Un parc qui rétrécit touche
  toutes les lignes de produits ; un mélange qui bascule déplace la demande de l'une à
  l'autre.</div>`);
```

```js
if (DC) display(sfTypes());
```

<details class="hm-howto">
  <summary>Le calcul, et ce qu'il ne dit pas</summary>
  <p><b>La surface</b> est la surface de plancher déclarée dans les autorisations d'urbanisme (SIT@DEL, séries corrigées des variations saisonnières). Le total est la somme des quatre types de logement : le SDES corrige la surface totale indépendamment de ses composantes, si bien que le chiffre national qu'il affiche peut s'en écarter légèrement.</p>
  <p><b>La décomposition</b> compare les douze derniers mois à la moyenne annuelle de la période de référence. Avec N le nombre de logements, w la part de chaque type et s sa surface moyenne, la surface vaut N × Σ w·s. Le volume mesure la variation de N ; le mix, celle de Σ w·s quand seules les parts changent, surfaces figées à la période de référence ; la taille, ce qui reste quand les surfaces par type changent à leur tour. Les trois se convertissent en points enchaînés, qui s'additionnent au recul total.</p>
  <p><b>Ce qu'elle ne dit pas.</b> Le m² de plancher n'est pas un tonnage : un m² de collectif mobilise davantage de béton de structure, un m² de maison davantage de toiture et d'enveloppe. La décomposition dit quel type de logement porte la baisse ; c'est à chaque ligne de produits de traduire ce déplacement dans sa propre unité.</p>
</details>

```js
// ============================ Section ECLN ============================
const e = neuf.ecln;
```

## Commercialisation des logements neufs (ECLN)

<div class="hm-caption">Ce que les promoteurs mettent en vente, ce que les acquéreurs réservent et ce qui reste à vendre, chaque trimestre et pour la France entière (enquête ECLN du SDES, corrigée des variations saisonnières). Le délai d'écoulement est le temps qu'il faudrait pour vendre ce stock au rythme actuel des réservations : il monte quand le stock ne part plus — et un stock qui ne part plus retarde le lancement des programmes suivants.</div>

${e ? cardGrid(e.kpis, (k) => kpiCard({label: k.label, value: k.value})) : html`<div class="hm-caption">Données ECLN indisponibles.</div>`}

${e ? html`<div class="hm-meta">Dernier trimestre disponible : ${e.last_quarter} · Source : SDES — ECLN (CVS-CJO).</div>` : ""}

```js
// Charts ECLN (rendus seulement si les données existent).
function eclnStock() {
  const rows = [
    ...filterYears(e.stock_rows, rangeN).map((d) => ({date: d.date, series: "Encours à la vente", value: d.encours})),
    ...filterYears(e.stock_rows, rangeN).map((d) => ({date: d.date, series: "Mises en vente", value: d.mises_en_vente})),
  ];
  return multiLine({rows, meta: [{name: "Encours à la vente", color: series.violet}, {name: "Mises en vente", color: series.blue}],
    yLabel: "Nombre de logements", valueFmt: (v) => nf0.format(v), filename: "neuf-ecln-encours-mises-en-vente",
    titre: "Stock et mises en vente de logements neufs", sousTitre: "Encours = stock en fin de trimestre ; mises en vente = flux du trimestre · France",
    source: "SDES, ECLN (CVS-CJO)"});
}
function eclnDelai() {
  const rows = filterYears(e.delai_rows, rangeN).map((d) => ({...d, _x: new Date(d.date)}));
  const plot = Plot.plot({height: 340, marginLeft: 48, marginRight: 60, y: {label: "Mois", grid: true, zero: true}, x: {label: null},
    marks: [
      Plot.areaY(rows, {x: "_x", y: "delai_mois", fill: series.ink, fillOpacity: 0.12}),
      Plot.lineY(rows, {x: "_x", y: "delai_mois", stroke: series.ink, strokeWidth: 2.4}),
      Plot.ruleY([24], {stroke: "grey", strokeDasharray: "4,4"}),
      Plot.text([{x: rows.at(-1)._x, y: 24}], {x: "x", y: "y", text: () => "≈ 2 ans", dy: -8, fill: "grey"}),
      Plot.tip(rows, Plot.pointerX({x: "_x", y: "delai_mois", ...TIP, title: (d) => `${fmtMonthFR(d._x)}\n${nf0.format(d.delai_mois)} mois`})),
    ]});
  return cadreGraphique({titre: "Délai d'écoulement du stock de logements neufs",
    sousTitre: "Mois nécessaires pour vendre le stock au rythme actuel · France",
    dernier: dernierPoint(rows, {value: "delai_mois"}), source: "SDES, ECLN (CVS-CJO)",
    children: withCsvExport(plot, rows.map(({_x, ...r}) => r), "neuf-ecln-delai-ecoulement")});
}
function eclnCat() {
  const rows = [];
  const map = {particuliers: "Particuliers", sociaux: "Bailleurs sociaux", institutionnels: "Investisseurs institutionnels"};
  for (const d of filterYears(e.cat_rows, rangeN)) for (const k of Object.keys(map)) rows.push({date: d.date, cat: map[k], value: d[k]});
  const plotRows = rows.map((r) => ({...r, date: new Date(r.date)}));
  const plot = Plot.plot({height: 340, marginLeft: 54, x: {label: null}, y: {label: "Réservations", grid: true},
    color: {domain: ["Particuliers", "Bailleurs sociaux", "Investisseurs institutionnels"], range: [series.ink, series.blue, series.gold], legend: true},
    marks: [Plot.rectY(plotRows, {x: "date", y: "value", fill: "cat", interval: "3 months", tip: {...TIP}}), Plot.ruleY([0])]});
  return cadreGraphique({titre: "Réservations de logements neufs par type d'acquéreur",
    sousTitre: "Logements réservés par trimestre · France", dernier: rows, source: "SDES, ECLN (CVS-CJO)",
    children: withCsvExport(plot, rows, "neuf-ecln-reservations-par-categorie")});
}
function eclnPrix() {
  const rows = filterYears(e.prixm2_rows, rangeN).map((d) => ({date: d.date, series: "Prix au m²", value: d.prix}));
  return multiLine({rows, meta: [{name: "Prix au m²", color: series.green}], yLabel: "€/m²", valueFmt: (v) => nf0.format(v), tipUnit: " €/m²", filename: "neuf-ecln-prix-m2",
    titre: "Prix des appartements neufs", sousTitre: "Prix moyen au m², en euros · France", source: "SDES, ECLN (CVS-CJO)"});
}
```

<div class="hm-panels">
  ${e ? eclnStock() : ""}
  ${e ? eclnDelai() : ""}
</div>

<div class="hm-panels">
  ${e ? eclnCat() : ""}
  ${e ? eclnPrix() : ""}
</div>

## Du permis au chantier : ce que les autorisations disent vraiment

<!--
  Cette section publie un RÉSULTAT NÉGATIF autant qu'un indicateur, et c'est délibéré. Le
  plan initial prévoyait ici un modèle de prévision « permis → mises en chantier » pour le
  professionnel du bâtiment, sur l'intuition qu'un permis précède mécaniquement un chantier.
  Mesuré, c'est faux dans cette série : voir le profil de décalage plus bas et CLAUDE.md.
  Ce qui subsiste — le taux de transformation — est descriptif, ne prévoit rien, et n'a
  donc besoin d'aucune validation hors échantillon.
-->

Un logement autorisé n'est pas un logement construit. L'écart entre les deux se mesure, il
bouge beaucoup, et il dit ce que les promoteurs font réellement de leurs autorisations —
une information plus directe, pour qui fournit le chantier, qu'une prévision.

```js
const TR = neuf.transformation ?? null;
```

```js
if (TR) display(cardGrid([
  {label: "Chantiers rapportés aux permis", value: nf1.format(TR.actuel) + " %",
   subs: [`moyenne ${TR.ref_label} : ${nf1.format(TR.moyenne)} %`]},
  {label: "Logements autorisés", value: nf0.format(TR.dernier_permis),
   subs: ["sur les 12 derniers mois"]},
  {label: "Logements mis en chantier", value: nf0.format(TR.dernier_chantier),
   subs: ["sur les 12 derniers mois"]},
], kpiCard));
```

<div class="hm-formula">
  <b>Chantiers rapportés aux permis</b> =
  mises en chantier sur 12 mois ÷ logements autorisés sur 12 mois
</div>

```js
if (TR) display(cadreGraphique({
  titre: "Chantiers rapportés aux permis, sur douze mois",
  sousTitre: "Mises en chantier sur 12 mois ÷ logements autorisés sur 12 mois, en % · France",
  dernier: dernierPoint(TR.rows, {value: "taux"}), source: "SIT@DEL (SDES) ; calcul du site",
  children: withCsvExport(Plot.plot({
  width, height: 300, marginLeft: 52, marginBottom: 34,
  x: {type: "utc", label: null},
  y: {label: "Chantiers ÷ permis (%)", grid: true, zero: false,
      tickFormat: (v) => nf0.format(v) + " %"},
  marks: [
    Plot.ruleY([TR.moyenne], {stroke: ui.subtle, strokeDasharray: "4 3"}),
    Plot.text([{x: new Date(TR.rows[0].date), y: TR.moyenne}],
              {x: "x", y: "y", text: () => `moyenne ${TR.ref_label} ${nf1.format(TR.moyenne)} %`,
               dy: -8, dx: 4, textAnchor: "start", fill: ui.subtle, fontSize: 14}),
    Plot.lineY(TR.rows, {x: (d) => new Date(d.date), y: "taux",
                         stroke: series.violet, strokeWidth: 2.2}),
    Plot.dot([TR.rows[TR.rows.length - 1]], {x: (d) => new Date(d.date), y: "taux",
                                             fill: series.violet, r: 4.5,
                                             stroke: "white", strokeWidth: 2}),
    Plot.crosshairX(TR.rows, {x: (d) => new Date(d.date), y: "taux", color: ui.subtle}),
    Plot.tip(TR.rows, Plot.pointerX({
      x: (d) => new Date(d.date), y: "taux", ...TIP,
      title: (d) => `${fmtMonthFR(new Date(d.date))}\nchantiers = ${nf1.format(d.taux)} % des permis (cumuls 12 mois)`,
    })),
  ],
}), TR.rows, "neuf-taux-transformation")}));
```

```js
if (TR) display(html`<div class="hm-caption">Sur les douze derniers mois, les chantiers
  valent <b>${nf1.format(TR.actuel)} %</b> des permis de la même période, contre
  ${nf1.format(TR.moyenne)} % en moyenne sur ${TR.ref_label}. Le creux de
  ${nf1.format(TR.min.valeur)} % date de ${fmtMonthFR(new Date(TR.min.date))}, le pic de
  ${nf1.format(TR.max.valeur)} % de ${fmtMonthFR(new Date(TR.max.date))}. C'est un rapport
  de deux flux, pas la part des permis menés à terme : il monte quand les chantiers
  rattrapent des permis plus anciens, et baisse quand des projets autorisés sont
  différés.</div>`);
```

### Pourquoi cette page ne publie pas de prévision du neuf

<div class="hm-caption">
Le plan de ce site prévoyait ici un modèle « permis → mises en chantier », sur une intuition
qui paraît solide : une autorisation précède forcément un chantier, donc elle devrait donner
de l'avance. Mesurée, l'intuition ne tient pas. Publier la mesure vaut mieux que publier le
modèle.
</div>

```js
// La preuve tient dans une seule courbe. Si les permis précédaient les chantiers, le R²
// culminerait à un décalage POSITIF — trois mois, six mois — et redescendrait de part et
// d'autre. Il est maximal à zéro et décroît de façon monotone : les deux séries bougent
// ENSEMBLE, sans avance exploitable.
if (TR && TR.lag_profile.length) display(cadreGraphique({
  titre: "Lien entre permis et mises en chantier, selon le décalage appliqué aux permis",
  sousTitre: "Part des variations des mises en chantier expliquée par les permis décalés de 0 à N mois (R²) · France",
  dernier: dernierPoint(TR.rows, {value: "taux"}), source: "SIT@DEL (SDES) ; calcul du site",
  children: withCsvExport(Plot.plot({
  width, height: 260, marginLeft: 56, marginBottom: 40, marginTop: 34,
  x: {label: "Décalage appliqué aux permis (mois)", tickFormat: "d", grid: false},
  // Domaine avec marge au-dessus du maximum (k=0) : sans elle, le point le plus haut
  // touche le bord du cadre et son étiquette "maximum à 0 mois" (dy:-14) chevauche le
  // libellé de l'axe Y, rendu par Plot juste au-dessus du cadre au même endroit.
  y: {label: "R² du lien permis → chantiers", grid: true, zero: true, domain: [0, TR.lag_profile[0].r2 * 1.2]},
  marks: [
    Plot.lineY(TR.lag_profile, {x: "lag", y: "r2", stroke: series.ink, strokeWidth: 2.2}),
    Plot.dot(TR.lag_profile.slice(0, 1), {x: "lag", y: "r2", fill: series.ink, r: 5.5}),
    Plot.text(TR.lag_profile.slice(0, 1), {x: "lag", y: "r2", dy: -14, dx: 6,
              text: () => "maximum à 0 mois", fill: series.ink, fontWeight: 600,
              textAnchor: "start"}),
    Plot.tip(TR.lag_profile, Plot.pointerX({
      x: "lag", y: "r2", ...TIP,
      title: (d) => `Permis décalés de ${d.lag} mois\nR² = ${nf1.format(d.r2 * 100)} %`,
    })),
  ],
}), TR.lag_profile, "neuf-profil-decalage")}));
```

```js
if (TR) display(html`<details class="hm-howto">
  <summary>Le détail de la mesure, et les limites de cette page</summary>
  <p><b>Ce qui a été testé.</b> Une régression par horizon, mises en chantier sur 12 mois à
  <i>t + h</i> expliquées par les autorisations sur 12 mois et par l'écart cumulé
  autorisations − chantiers, estimée sur la seule fenêtre d'entraînement puis appliquée en
  aveugle sur ${nf0.format(TR.gate.millesimes)} millésimes, de 2010 à aujourd'hui.</p>
  <p><b>Résultat.</b> ${nf1.format(TR.gate.mape)} % d'erreur moyenne contre
  ${nf1.format(TR.gate.naive_mape)} % pour une prévision qui se contente de prolonger le
  dernier niveau connu — soit <b>${nf0.format(Math.abs(TR.gate.skill) * 100)} % d'erreur en
  PLUS</b>, et le sens du marché annoncé juste
  ${nf0.format(TR.gate.direction * 100)} % du temps, c'est-à-dire à pile ou face. Le modèle
  se dégrade à mesure que l'horizon s'allonge. Aucune des quatre plages d'horizon
  (1-3, 4-6, 7-12 et 13-18 mois) ne franchit le seuil d'entrée du site : 5 % d'erreur évitée
  sur des données jamais vues. Mesure du ${TR.gate.mesure_le}.</p>
  <p><b>Pourquoi, probablement.</b> Les deux séries sont corrigées des variations
  saisonnières et remontent par la même voie administrative : le délai de déclaration pèse
  vraisemblablement plus que le délai physique de chantier. Le décalage réel entre
  l'autorisation et la première pelletée existe, mais il est propre à chaque projet, et la
  moyenne nationale mensuelle l'efface.</p>
  <p><b>Limites du taux de transformation lui-même.</b> Il rapporte deux flux mesurés sur
  la même fenêtre de douze mois, alors que les chantiers d'un mois donné proviennent
  d'autorisations réparties sur plusieurs mois antérieurs : le ratio n'est donc pas un taux
  de conversion projet par projet, mais un indicateur de régime. Il peut dépasser 100 %
  quand un stock d'autorisations anciennes se débloque, et une autorisation abandonnée
  n'est jamais retirée de la série. Il se lit en tendance et par rapport à sa moyenne, pas
  comme une probabilité.</p>
  <p><b>Ce que cette page ne fera pas.</b> Publier une prévision du neuf tant qu'un modèle
  n'aura pas battu cette référence naïve hors échantillon. La page
  <a href="/previsions">Prévision &amp; Scénarios</a> couvre le marché de l'ancien, où le
  modèle passe ce test à partir de six mois.</p>
</details>`);
```

<div class="hm-meta">Source : SDES — SIT@DEL2 (CVS-CJO), France entière</div>

<!-- Marqueur de mise en page « titre à gauche, texte à droite » : voir observablehq.config.js -->
<div class="hm-edito" hidden></div>
