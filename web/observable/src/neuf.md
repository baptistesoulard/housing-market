---
title: Logement neuf
toc: false
---

```js
import {kpiCard, cardGrid, legend, legendStatic, marketChart, multiLine,
        filterYears, sumByType, withCsvExport, cadreGraphique, dernierPoint,
        nf0, nf1, fmtMonthFR, TIP, Plot, picto} from "./components/hm.js";
import {periodFilter} from "./components/period.js";
import {series, ui, donnees} from "./components/theme.js";
import {courbeComparee, finsChantiers, legendeComparee, rythmeMensuel, mille} from "./components/comparaisons.js";
const neuf = await FileAttachment("./data/neuf.json").json();
const cad = await FileAttachment("./data/synthese_cadrans.json").json();
const U = cad.pages?.neuf ?? {};
const SF = neuf.surfaces ?? null;
const DCc = SF?.decomposition?.chantiers ?? null;
const TR = neuf.transformation ?? null;
const e = neuf.ecln;
// Prévision des ventes (forecast_neuf.py) : absente tant que le modèle n'est pas estimable.
const PV = await FileAttachment("./data/neuf_prevision.json").json().catch(() => null);
const PC = await FileAttachment("./data/neuf_chantiers_prevision.json").json().catch(() => null);
const CH = (await FileAttachment("./data/comparaisons.json").json()).chantiers;
```

<!--
  TITRE ET CHAPEAU STATIQUES — rendus au build, pas construits dans le navigateur.
  Format des pages de marché (Ancien, validé le 2026-12-14, étendu au neuf à la demande de
  Baptiste) : titre et sous-titre GÉNÉRÉS (synthese_cadrans.titres_pages), un écran par
  conclusion (titres de redaction_neuf), le reste replié sous « Aller plus loin ».
  Voir CLAUDE.md, « Texte statique : aucun chiffre, aucun état ».
-->

```js
// Le pictogramme du marché (charte d'illustration, journal 05) : décoratif.
display(picto("neuf", {taille: 64, classe: "hm-picto hm-picto-tete"}));
```

# Logement neuf

<div class="hm-page-une" hidden></div>

```js
// Les titres GÉNÉRÉS (synthese_cadrans.json, `pages.neuf`) ; le paragraphe écrit au build
// pour les robots (scripts/chapeaux.mjs) n'est montré qu'une fois.
if (U.titre) display(html`<p class="hm-une">${U.titre}</p>`);
if (U.sous_titre) display(html`<p class="hm-sous-une">${U.sous_titre}</p>`);
document.querySelector(".hm-chapeau-chiffre [data-double]")?.remove();
```

<p class="hm-lead-court">Un logement neuf passe par trois étapes : l'autorisation (le permis
de construire), l'ouverture du chantier et, pour les programmes des promoteurs, la vente,
souvent sur plan. Cette page les suit à l'échelle nationale, en logements et en mètres
carrés, l'unité de qui fournit les chantiers, avec les données publiques du
<abbr title="Service des données et études statistiques du ministère chargé du logement">SDES</abbr>.</p>

```js
const rangeN = Generators.input(periodFilter({min: neuf.period.min, max: neuf.period.max,
  presets: [["5 ans", 5], ["10 ans", 10], [`Depuis ${neuf.period.min}`, null]]}));
```

<div id="hm-period-slot"></div>

```js
// Le volume : permis et chantiers en cumul sur 12 mois, normale 2010-19 en bande grise.
display(marketChart({rows: filterYears(neuf.main_series.rows, rangeN), meta: neuf.main_series.meta, view: "roll12",
  bande: {de: "2010-01-01", a: "2020-01-01", label: "normale 2010-19"}, yLabel: "Milliers de logements",
  // La prévision des chantiers, comme celle des ventes sur la page Ancien (2026-12-22) ; les permis
  // n'en ont pas : le site ne les prévoit pas.
  prevision: CH?.prevision.map((p) => ({...p, predicted: p.v})), previsionSerie: "Mises en chantier",
  width, filename: "marche-neuf", height: 400,
  titre: "Logements autorisés et commencés sur douze mois",
  sousTitre: `En milliers, corrigés des variations saisonnières${CH ? ` · prévision des chantiers en brique jusqu'à ${CH.fin.label}, avec sa fourchette` : ""}`,
  legende: legendStatic(neuf.main_series.meta), source: neuf.main_series.source + ", séries CVS-CJO"}));
if (CH) display(html`<p class="hm-lien-sous"><a class="hm-lien-fort" href="#prevision-chantiers">Ce qui fait bouger la prévision →</a></p>`);
```

```js
// Les ventes sous les chantiers, sur leur propre échelle : cumul de quatre trimestres. Deux séries de
// natures différentes (particuliers, brut, nouvelle construction, depuis 1995 ; tous acquéreurs, CVS,
// depuis 2018) : la figure le dit, aucune n'est raccordée à l'autre.
const VL = PV?.ventes_longues ?? null;
if (VL) {
  const rowsV = [
    ...filterYears(VL.particuliers, rangeN).map((d) => ({date: d.date, series: "Particuliers (nouvelle construction)", value: d.value})),
    ...filterYears(VL.tous, rangeN).map((d) => ({date: d.date, series: "Tous acquéreurs (depuis 2018)", value: d.value})),
  ];
  display(multiLine({rows: rowsV,
    meta: [{name: "Particuliers (nouvelle construction)", color: series.ink},
           {name: "Tous acquéreurs (depuis 2018)", color: series.blue}],
    yLabel: "Ventes sur quatre trimestres", valueFmt: (v) => nf0.format(v), width, height: 300,
    filename: "neuf-ventes-longues", zero: true,
    titre: "Ventes de logements neufs sur quatre trimestres",
    sousTitre: "Réservations des promoteurs, en logements · particuliers depuis 1995, tous acquéreurs depuis 2018 · France",
    source: "SDES, ECLN (particuliers : données brutes ; tous acquéreurs : CVS-CJO)"}));
}
```

```js
// En m² : la conclusion de la décomposition, et la surface commencée de chaque segment.
const nomSegment = (l) => l.split(",")[0];
if (DCc && neuf.segments_m2?.length) display(html`<section class="hm-ecran">
  <div><h2 class="hm-ecran-titre">${DCc.titre}</h2>
    <p>${DCc.phrase}</p>
    <a class="hm-lien-fort" href="#aller-plus-loin">Le calcul : volume, mélange, taille →</a></div>
  <div class="hm-prix-lignes">${neuf.segments_m2.map((k) => html`<div class="hm-prix-ligne"><span>${nomSegment(k.label)}</span>
    <span><b>${k.value}</b> <small>${k.delta.replace("-", "−")}</small></span></div>`)}
    <p class="hm-lead-court">m² commencés sur douze mois, et leur évolution sur un an.</p></div>
</section>`);
```

```js
// Du permis au chantier : le taux de transformation, face à sa moyenne.
if (TR) display(html`<section class="hm-ecran">
  <div><h2 class="hm-ecran-titre">${TR.titre}</h2>
    <p>Les mises en chantier des douze derniers mois rapportées aux permis de la même période.
    C'est un indicateur de régime, pas une prévision : mesurée, l'avance des permis sur les
    chantiers ne tient pas dans cette série.</p>
    <a class="hm-lien-fort" href="#aller-plus-loin">Pourquoi les permis ne prévoient pas les chantiers →</a></div>
  <figure>${courbeTransformation(Math.min(width, 620))}</figure>
</section>`);
```

<div id="prevision-chantiers"></div>

```js
// La prévision des mises en chantier : portée par les ventes (qui les précèdent) et par les taux.
// Une seule phrase d'erreur ici ; les tableaux de fiabilité sont sous « Aller plus loin ».
const phraseErreur = (P) => { const f = P.fiabilite.find((x) => x.plage.startsWith("7")); return f ? html`<p><strong>À cette
  échéance, l'erreur moyenne est de ${nf1.format(f.erreur)}&nbsp;%</strong>, contre ${nf1.format(f.erreur_naive)}&nbsp;% en
  reconduisant le dernier chiffre.</p>` : ""; };
const FFB = CH?.reperes[0] ?? null;
if (PC && CH) display(html`<section class="hm-ecran">
  <div><h2 class="hm-ecran-titre">${PC.titre}</h2>
    <p>${PC.moteur}${PC.dernier_mois ? ` ${PC.dernier_mois}` : ""}</p>
    ${PC.oat_recente ? html`<p>${PC.oat_recente}</p>` : ""}
    ${phraseErreur(PC)}
    ${FFB ? html`<p>La <a href=${FFB.url}>${FFB.court}</a> attend ${mille(FFB.lo)} pour l'année ${FFB.annee}.
      <a href="./previsions-comparees">Pourquoi cet écart</a></p>` : ""}
    <a class="hm-lien-fort" href="#aller-plus-loin">Jusqu'où s'y fier, comment elle est construite →</a></div>
  <figure>${resize((w) => courbeComparee(CH, w, {depuis: "2019-01-01", height: 330, repereDessous: true, fins: finsChantiers(CH),
      fichier: "neuf-prevision-chantiers", aria: "Logements commencés sur douze mois, prévision du Baromètre et chiffre de la FFB"}))}
    ${legendeComparee({reperes: Boolean(FFB)})}
    <figcaption>Logements commencés, cumul de douze mois · ${PC.source}</figcaption></figure>
</section>`);
```

```js
// Le rythme MENSUEL derrière le cumul (demande de Baptiste, 2026-12-22) : un plateau sur douze
// mois peut cacher des mois qui ralentissent déjà.
if (CH?.mensuel?.length) display(html`<section class="hm-ecran" id="rythme-mensuel">
  <div><h2 class="hm-ecran-titre">${CH.phrase_mensuel.split(". ")[0].replace(/\.$/, "")}.</h2>
    <p>${CH.phrase_mensuel.split(". ").slice(1).join(". ")} La prévision porte sur le cumul&nbsp;; le
    rythme de chaque trimestre s'en déduit, il est donc moins sûr que le cumul lui-même.</p></div>
  <figure>${resize((w) => rythmeMensuel(CH, w))}
    <figcaption>Logements commencés par mois, moyenne du trimestre · SIT@DEL (SDES), CVS-CJO ; calcul du site</figcaption></figure>
</section>`);
```

```js
// La commercialisation (ECLN) : le délai d'écoulement du stock, face à sa moyenne.
if (e) display(html`<section class="hm-ecran">
  <div><h2 class="hm-ecran-titre">${e.titre}</h2>
    <p>Le temps qu'il faudrait pour vendre le stock des promoteurs au rythme actuel des
    réservations. Un stock qui ne part plus retarde le lancement des programmes suivants.</p>
    <a class="hm-lien-fort" href="#aller-plus-loin">Stock, réservations et prix →</a></div>
  <figure>${eclnDelai(Math.min(width, 620))}</figure>
</section>`);
```

```js
// La prévision des ventes : cumul de quatre trimestres, fourchette à 80 %.
// Titre, moteur et chiffres GÉNÉRÉS (neuf_prevision.json) ; le texte autour ne dit aucun chiffre.
if (PV) display(html`<section class="hm-ecran" id="prevision-ventes">
  <div><h2 class="hm-ecran-titre">${PV.titre}</h2>
    <p>${PV.moteur}</p>
    ${PV.oat_recente ? html`<p>${PV.oat_recente}</p>` : ""}
    ${phraseErreur(PV)}
    <a class="hm-lien-fort" href="#aller-plus-loin">Jusqu'où s'y fier, comment elle est construite →</a></div>
  <figure>${courbePrevisionVentes(Math.min(width, 620))}</figure>
</section>`);
```

```js
const courbeTransformation = (w) => cadreGraphique({
  titre: "Chantiers rapportés aux permis, sur douze mois",
  sousTitre: "Mises en chantier sur 12 mois ÷ logements autorisés sur 12 mois, en % · France",
  dernier: dernierPoint(TR.rows, {value: "taux"}), source: "SIT@DEL (SDES) ; calcul du site",
  children: withCsvExport(Plot.plot({
  width: w, height: 300, marginLeft: 52, marginRight: 118, marginBottom: 34,
  x: {type: "utc", label: null},
  y: {label: "Chantiers ÷ permis (%)", grid: true, zero: false,
      tickFormat: (v) => nf0.format(v) + " %"},
  marks: [
    Plot.ruleY([TR.moyenne], {stroke: ui.subtle, strokeDasharray: "4 3"}),
    // Étiquette dans la marge de droite, à hauteur du trait : la courbe croise la moyenne
    // presque partout, aucun emplacement dans le cadre ne reste libre (vérifié sur capture).
    Plot.text([{x: new Date(TR.rows[TR.rows.length - 1].date), y: TR.moyenne}],
              {x: "x", y: "y", text: () => `moyenne ${TR.ref_label}\n${nf1.format(TR.moyenne)} %`,
               dx: 12, textAnchor: "start", lineAnchor: "middle", fill: ui.subtle, fontSize: 13}),
    Plot.lineY(TR.rows, {x: (d) => new Date(d.date), y: "taux",
                         stroke: series.violet, strokeWidth: 2}),
    Plot.dot([TR.rows[TR.rows.length - 1]], {x: (d) => new Date(d.date), y: "taux",
                                             fill: series.violet, r: 4.5,
                                             stroke: "white", strokeWidth: 2}),
    Plot.crosshairX(TR.rows, {x: (d) => new Date(d.date), y: "taux", color: ui.subtle}),
    Plot.tip(TR.rows, Plot.pointerX({
      x: (d) => new Date(d.date), y: "taux", ...TIP,
      title: (d) => `${fmtMonthFR(new Date(d.date))}\nchantiers = ${nf1.format(d.taux)} % des permis (cumuls 12 mois)`,
    })),
  ],
}), TR.rows, "neuf-taux-transformation")});
```


```js
// Courbe de la prévision : réalisé en encre, prévision en brique pointillée, fourchette pâle,
// reconduction du dernier chiffre en gris (code des données, charte du 2026-12-07).
function courbePrevision(P, w, o) {
  const hist = P.historique.filter((d) => d.date >= o.depuis)
    .map((d) => ({x: new Date(d.date), v: d.value}));
  const der = P.dernier, d0 = new Date(der.date);
  const prev = P.prevision.map((d) => ({x: new Date(d.date), pred: d.pred, lo: d.lo, hi: d.hi}));
  const raccord = [{x: d0, pred: der.valeur, lo: der.valeur, hi: der.valeur}, ...prev];
  const fin = prev[prev.length - 1];
  return cadreGraphique({
    titre: o.titre, sousTitre: o.sousTitre,
    legende: legendStatic([
      {name: "Réalisé", color: donnees.realise},
      {name: "Prévision", color: donnees.prevision, dash: true},
      {name: "Fourchette à 80 %", color: donnees.fourchette, shape: "bar"},
      {name: "Reconduction du dernier chiffre", color: donnees.comparaison}]),
    source: P.source,
    children: withCsvExport(Plot.plot({
      width: w, height: 320, marginLeft: 52, marginRight: 20, marginBottom: 34,
      x: {type: "utc", label: null},
      y: {label: o.yLabel, grid: true, zero: false,
          domain: [Math.floor(Math.min(...prev.map((d) => d.lo), ...hist.map((d) => d.v)) / 10000) * 10000,
                   Math.ceil(Math.max(...prev.map((d) => d.hi), ...hist.map((d) => d.v)) / 10000) * 10000],
          tickFormat: (v) => nf0.format(v / 1000) + " k"},
      marks: [
        Plot.areaY(raccord, {x: "x", y1: "lo", y2: "hi", fill: donnees.fourchette, fillOpacity: 0.15}),
        Plot.ruleY([der.valeur], {x1: d0, x2: fin.x, stroke: donnees.comparaison, strokeWidth: 1.5}),
        Plot.lineY(hist, {x: "x", y: "v", stroke: donnees.realise, strokeWidth: 2}),
        Plot.lineY(raccord, {x: "x", y: "pred", stroke: donnees.prevision, strokeWidth: 2,
                             strokeDasharray: "5 4"}),
        Plot.dot([fin], {x: "x", y: "pred", fill: donnees.prevision, r: 4.5, stroke: "white", strokeWidth: 2}),
        Plot.text([fin], {x: "x", y: "pred", dy: fin.pred >= der.valeur ? -14 : 24, dx: -6, textAnchor: "end",
                          text: () => `${P.fin_label} : ${nf0.format(Math.round(fin.pred / 1000))} k`,
                          fill: donnees.prevision, fontWeight: 600, fontSize: 13}),
        Plot.tip(prev, Plot.pointerX({x: "x", y: "pred", ...TIP,
          title: (d) => `${fmtMonthFR(d.x)}\nprévu : ${nf0.format(Math.round(d.pred / 1000) * 1000)}\nfourchette : ${nf0.format(Math.round(d.lo / 1000) * 1000)} à ${nf0.format(Math.round(d.hi / 1000) * 1000)}`})),
      ],
    }), P.prevision.map((d) => ({date: d.date, prevu: Math.round(d.pred), bas: Math.round(d.lo), haut: Math.round(d.hi)})), o.fichier)});
}
const courbePrevisionVentes = (w) => courbePrevision(PV, w, {
  titre: "Ventes de logements neufs sur quatre trimestres, et prévision",
  sousTitre: "Réservations aux particuliers, nouvelle construction, cumul de quatre trimestres · France",
  yLabel: "Ventes sur quatre trimestres", fichier: "neuf-prevision-ventes", depuis: "2021-10-01"});
```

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
function eclnDelai(w) {
  const rows = filterYears(e.delai_rows, rangeN).map((d) => ({...d, _x: new Date(d.date)}));
  const plot = Plot.plot({...(w ? {width: w} : {}), height: 320, marginLeft: 48, marginRight: 60, y: {label: "Mois", grid: true, zero: true}, x: {label: null},
    marks: [
      Plot.areaY(rows, {x: "_x", y: "delai_mois", fill: series.ink, fillOpacity: 0.12}),
      Plot.lineY(rows, {x: "_x", y: "delai_mois", stroke: series.ink, strokeWidth: 2}),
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


## Aller plus loin

<div class="hm-replis">

<details>
<summary>Les courbes en cumul sur 6 ou 3 mois, ou mois par mois, par type de logement</summary>

```js
const typesN = view(Inputs.checkbox(new Map(neuf.by_type.types.map((t) => [t.label ?? t.name, t.name])),
  {value: neuf.by_type.types.map((t) => t.name), label: "Types de logement"}));
const viewN = view(Inputs.radio(
  new Map([["Cumul sur 6 mois", "roll6"], ["Cumul sur 3 mois", "roll3"], ["Chiffres mensuels", "raw"]]),
  {value: "roll6", label: "Afficher"}));
const maN = view(Inputs.checkbox(["Moyenne mobile 12 mois", "Moyenne mobile 6 mois"],
  {label: "Lisser (chiffres mensuels)"}));
const VUE_LIBELLE = {roll6: "Cumul sur 6 mois glissants", roll3: "Cumul sur 3 mois glissants", raw: "Logements par mois"};
// Le détail en couleur : chantiers en bleu, permis en or (la tête de page garde l'encre).
const metaCouleur = neuf.main_series.meta.map((m) => ({...m, color: m.key === "mises" ? series.blue : series.gold}));
```

```js
// Aucun type coché = tous les types. La somme des types retenus est exacte.
const pickedN = neuf.by_type.types.filter((t) => typesN.includes(t.name)).map((t) => t.code);
const codesN = pickedN.length ? pickedN : neuf.by_type.types.map((t) => t.code);
const allTypesN = codesN.length === neuf.by_type.types.length;
const seriesRowsN = allTypesN ? neuf.main_series.rows : sumByType(neuf.by_type, codesN, neuf.main_series.meta);
const segLabelN = allTypesN ? "tous types" :
  neuf.by_type.types.filter((t) => codesN.includes(t.code)).map((t) => (t.label ?? t.name).toLowerCase()).join(" + ");
const kpisN = allTypesN ? neuf.kpis : [...neuf.kpis_by_type[codesN.slice().sort().join("+")], ...neuf.kpis.slice(2)];
```

${marketChart({rows: filterYears(seriesRowsN, rangeN), meta: metaCouleur, view: viewN, zero: false, showMA12: maN.includes("Moyenne mobile 12 mois"), showMA6: maN.includes("Moyenne mobile 6 mois"), yLabel: "Milliers de logements", width, filename: "marche-neuf-" + viewN,
  titre: "Logements autorisés et commencés en France", sousTitre: `${VUE_LIBELLE[viewN]}, en milliers · ${segLabelN}`,
  legende: legendStatic(metaCouleur), source: neuf.main_series.source + ", séries CVS-CJO"})}

${cardGrid(kpisN, kpiCard)}

</details>

<details>
<summary>Maisons individuelles, collectif et résidences gérées</summary>

<div class="hm-caption">Une maison individuelle, surtout « pure » (construite seule, hors lotissement), demande bien plus de travaux de second œuvre par logement qu'un appartement. Les résidences gérées (étudiants, seniors, tourisme) sont un segment à part du collectif : leur surface par logement est deux fois moindre.</div>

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

</details>

<details>
<summary>Logements et m², et le calcul volume, mélange, taille</summary>

<div class="hm-caption">Un fabricant de matériaux vend au mètre carré, pas au logement. Les deux unités ne bougent pas ensemble : quand la construction glisse de la maison vers l'immeuble et les résidences, le nombre de logements résiste mieux que la surface. Tous types de logement, quelle que soit la sélection plus haut.</div>

```js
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
function sfIndices(w = width) {
  const I = SF.indices;
  const rows = I[sfMetric].flatMap((s) => s.values.map((v, i) => ({date: I.dates[i], series: s.name, value: v})));
  // En couleur dans le détail : la surface en bleu, les logements en or.
  const meta = SF.meta[sfMetric].map((m, i) => ({...m, color: i === 0 ? series.gold : series.blue}));
  return multiLine({rows: filterYears(rows, rangeN), meta, yLabel: "Indice, base 100",
    valueFmt: (v) => nf0.format(v), width: w, filename: "neuf-logements-vs-m2-" + sfMetric,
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


</details>

<details>
<summary>La commercialisation : stock, réservations par acquéreur et prix</summary>

${e ? cardGrid(e.kpis, (k) => kpiCard({label: k.label, value: k.value, subs: k.subs})) : ""}

<div class="hm-panels">
  ${e ? eclnStock() : ""}
  ${e ? eclnCat() : ""}
</div>

${e ? eclnPrix() : ""}

${e ? html`<div class="hm-meta">Dernier trimestre disponible : ${e.last_quarter} · Source : SDES — ECLN (CVS-CJO).</div>` : ""}

</details>

<details>
<summary>Jusqu'où se fier à ces deux prévisions</summary>

```js
// L'erreur de la rétro-simulation face à la reconduction du dernier chiffre, chantiers et ventes
// dans un seul tableau (maquette du 2026-12-22).
const plages = (PC ?? PV)?.fiabilite.map((f) => f.plage) ?? [];
const caseF = (P, plage, cle, nf) => { const f = P?.fiabilite.find((x) => x.plage === plage); return html`<td>${f ? html`${nf.format(f[cle])}&nbsp;%` : "—"}</td>`; };
const evite = (P, nom) => P?.sous_periodes?.length === 2 ? html`<li>${nom}&nbsp;: ${nf0.format(P.sous_periodes[0].evite)}&nbsp;% de l'erreur
  de la reconduction évitée ${P.sous_periodes[0].periode}, ${nf0.format(P.sous_periodes[1].evite)}&nbsp;% ${P.sous_periodes[1].periode}.</li>` : "";
if (PC || PV) display(html`<div class="hm-prevision-fiabilite">
  <p>Rétro-simulation sur ${nf0.format((PC ?? PV).millesimes)} trimestres depuis ${(PC ?? PV).depuis.slice(0, 4)}&nbsp;: erreur
  moyenne sur le cumul de quatre trimestres, face à la simple reconduction du dernier chiffre.</p>
  <div class="hm-scroller"><table class="hm-table">
    <thead><tr><th>Horizon</th><th>Chantiers, prévision</th><th>Chantiers, reconduction</th><th>Chantiers, bon sens annoncé</th>
      <th>Ventes, prévision</th><th>Ventes, reconduction</th><th>Ventes, bon sens annoncé</th></tr></thead>
    <tbody>${plages.map((p) => html`<tr><td>${p}</td>${caseF(PC, p, "erreur", nf1)}${caseF(PC, p, "erreur_naive", nf1)}${caseF(PC, p, "sens", nf0)}
      ${caseF(PV, p, "erreur", nf1)}${caseF(PV, p, "erreur_naive", nf1)}${caseF(PV, p, "sens", nf0)}</tr>`)}</tbody></table></div>
  <div class="hm-note"><p><strong>À lire avant de s'en servir.</strong> La mesure ne contient qu'un seul grand cycle de
  taux, celui de 2022-2023. Sur 7 à 12 mois&nbsp;:</p><ul>${evite(PC, "chantiers")}${evite(PV, "ventes")}</ul>
  <p>Ces prévisions ne voient ni une réforme des aides ni un choc qui ne passerait pas par le crédit.</p></div>
</div>`);
```

</details>

<details>
<summary>Comment ces prévisions sont construites</summary>

<div class="hm-caption">Ce n'est pas le modèle de l'ancien. La régression du niveau des ventes sur le taux de crédit, la confiance ou le chômage, décalés, qui fonctionne pour l'ancien, se trompe davantage que la simple reconduction du dernier chiffre sur le neuf : elle a été mesurée puis écartée.</div>

```js
if (PV) display(html`<div class="hm-howto">
  <p><b>Ce qui est retenu.</b> Deux prévisions moyennées à parts égales. La première estime, pour
  chaque horizon d'un à quatre trimestres, la croissance des ventes sur quatre trimestres à
  partir de deux variations : l'élan des deux derniers trimestres et l'évolution de l'OAT 10 ans
  sur un an. La seconde est un Holt-Winters, qui prolonge la tendance (amortie) et la
  saisonnalité des réservations trimestrielles. Le résultat est une croissance : elle
  s'applique au dernier chiffre de la série publiée ci-dessus.</p>
  <p><b>Les données.</b> L'enquête ECLN du SDES, dont la série brute remonte à 1995 pour la
  nouvelle construction, soit l'essentiel des réservations. La série corrigée des variations
  saisonnières de cette page ne commence qu'en 2017, trop courte pour estimer quoi que ce soit.
  Les réservations publiées sont celles aux particuliers.</p>
  ${PC ? html`<p><b>Les chantiers</b> suivent la même méthode, avec une variable de plus : la
  croissance des ventes sur deux trimestres, puisque les ventes précèdent les chantiers de un à
  deux trimestres. La série prévue est celle de cette page (SIT@DEL, corrigée des variations
  saisonnières), sans changement d'échelle.</p>` : ""}
  <p><b>La fourchette</b> est le dixième et le neuvième décile des erreurs passées de la
  rétro-simulation, horizon par horizon. Elle repose sur ${nf0.format(PV.millesimes)} trimestres :
  elle est approximative, surtout aux horizons longs.</p>
  <p><b>Rétro-simulation, pas archive en direct.</b> Les erreurs affichées sont celles de
  prévisions recalculées après coup en ne voyant que les données de leur date. Les prévisions
  publiées d'ici là sont enregistrées chaque semaine, jamais réécrites, et serviront à juger le
  modèle en conditions réelles.</p>
</div>`);
```
</details>

<details>
<summary>Pourquoi les permis ne prévoient pas les chantiers</summary>

<div class="hm-formula">
  <b>Chantiers rapportés aux permis</b> =
  mises en chantier sur 12 mois ÷ logements autorisés sur 12 mois
</div>

<div class="hm-caption">Une autorisation précède forcément un chantier, donc elle devrait donner de l'avance. Mesurée sur cette série, l'intuition ne tient pas : publier la mesure vaut mieux que publier un modèle qui perd contre une prévision naïve.</div>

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
    Plot.lineY(TR.lag_profile, {x: "lag", y: "r2", stroke: series.ink, strokeWidth: 2}),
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
  de conversion projet par projet, mais un indicateur de régime. Décaler les permis de quelques
  mois n'y change rien : testé de 0 à 18 mois, le rapport est le plus stable, et le lien le
  plus fort, sans décalage. Ses grands écarts
  sont ceux du cycle, pas un taux d'abandon. Il peut dépasser 100 %
  quand un stock d'autorisations anciennes se débloque, et une autorisation abandonnée
  n'est jamais retirée de la série. Il se lit en tendance et par rapport à sa moyenne, pas
  comme une probabilité.</p>
  <p><b>Ce qui prévoit les chantiers à la place.</b> Les ventes de logements neufs, qui les
  précèdent de un à deux trimestres, et le mouvement des taux, plus haut sur la page. La page
  <a href="/previsions">Prévision &amp; Scénarios</a> couvre le marché de l'ancien.</p>
</details>`);
```


</details>

</div>

<div class="hm-meta">Le logement ancien : <a href="./ancien">sa page</a> · les m² de bureaux, d'entrepôts et de commerces : <a href="./non-residentiel">la construction non résidentielle</a> · votre département : <a href="./carte">la carte</a> · Source : SDES — SIT@DEL2 (CVS-CJO).</div>
