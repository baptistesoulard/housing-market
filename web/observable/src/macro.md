---
title: Crédit et conjoncture
toc: false
---

```js
import {legend, multiLine, filterYears, withCsvExport, cadreGraphique, kpiCard, cardGrid, nf0, nf1, fmtMonthFR, TIP, Plot, picto, largeurEcran} from "./components/hm.js";
import {periodFilter} from "./components/period.js";
import {series, donnees, ui} from "./components/theme.js";
const macro = await FileAttachment("./data/macro.json").json();
const cad = await FileAttachment("./data/synthese_cadrans.json").json();
const U = cad.pages?.credit ?? {};
const T = macro.titres ?? {};
// Les taux de crédit attendus par d'autres prévisionnistes (page_contexte._autres_taux).
const AT = macro.autres_taux ?? null;
```

<!--
  TITRE ET CHAPEAU STATIQUES — rendus au build, pas construits dans le navigateur.
  Format des pages de marché (Ancien, 2026-12-14) : titre et sous-titre GÉNÉRÉS
  (synthese_cadrans.titres_pages), écrans titrés par leur conclusion (redaction_credit), le
  reste replié. Voir CLAUDE.md, « Texte statique : aucun chiffre, aucun état ».
-->

```js
// Le pictogramme du marché (charte d'illustration, journal 05) : décoratif.
display(picto("credit", {taille: 64, classe: "hm-picto hm-picto-tete"}));
```

# Crédit et conjoncture

<div class="hm-page-une" hidden></div>

```js
if (U.titre) display(html`<p class="hm-une">${U.titre}</p>`);
if (U.sous_titre) display(html`<p class="hm-sous-une">${U.sous_titre}${AT ? html` <strong>${AT.phrase}</strong>` : ""}</p>`);
document.querySelector(".hm-chapeau-chiffre [data-double]")?.remove();
```

<p class="hm-lead-court">Ce qui finance le marché du logement et ce qui décide les ménages :
le taux du crédit immobilier et l'<abbr title="Obligation d'État française à 10 ans, référence du coût du crédit à long terme">OAT</abbr>
à dix ans qu'il suit avec retard, le volume de crédits accordés, les intentions d'achat et
le chômage. Trois de ces séries alimentent la prévision des ventes du site : le crédit, les
intentions d'achat et le chômage.</p>

```js
const rangeM = Generators.input(periodFilter({min: macro.period.min, max: macro.period.max,
  presets: [["5 ans", 5], ["10 ans", 10], [`Depuis ${macro.period.min}`, null]],
  defaut: [macro.period.max - 9, macro.period.max], memoire: false}));
```

<div id="hm-period-slot"></div>

```js
const CC = macro.cartes;
// Le crédit observé, l'OAT qu'il suit, et le chemin que le modèle de taux tire des OAT déjà
// publiées : réalisé en encre, OAT en gris (comparaison), projection en brique pointillée.
function creditProjete() {
  const C = CC.courbe;
  const pts = (l) => filterYears(l, rangeM).map((d) => ({date: new Date(d.date), v: d.v}));
  const obs = pts(C.credit), oat = pts(C.oat);
  if (!obs.length) return "";
  const proj = [obs.at(-1), ...C.projete.map((d) => ({date: new Date(d.date), v: d.v}))];
  // Les autres prévisionnistes, en gris : un carré à leur mois, un trait sur leur période.
  const autres = (AT?.lignes ?? []).map((a) => ({...a, x1: new Date(a.debut), x2: new Date(a.fin),
    x: new Date((+new Date(a.debut) + +new Date(a.fin)) / 2), v: a.valeur}));
  const longs = autres.filter((a) => a.x2 - a.x1 > 200 * 864e5), points = autres.filter((a) => !longs.includes(a));
  const bord = autres.length ? new Date(Math.max(...autres.map((a) => +a.x2))) : null;
  // Au bord droit, une étiquette par ligne : écartées à la main quand les taux se touchent.
  const ecartes = [];
  for (const a of [...autres].sort((p, q) => q.v - p.v)) ecartes.push({...a, y: Math.min(a.v, (ecartes.at(-1)?.y ?? 99) - 0.32)});
  const large = width > 700, tauxFR = (v) => v.toLocaleString("fr-FR", {minimumFractionDigits: 2, maximumFractionDigits: 2});
  const plot = Plot.plot({width, height: 380, marginLeft: 48, marginRight: large && bord ? 170 : bord ? 14 : 60, x: {label: null},
    y: {label: "%", grid: true},
    marks: [
      Plot.lineY(oat, {x: "date", y: "v", stroke: donnees.comparaison, strokeWidth: 1.8}),
      Plot.lineY(obs, {x: "date", y: "v", stroke: donnees.realise, strokeWidth: 2}),
      Plot.lineY(proj, {x: "date", y: "v", stroke: donnees.prevision, strokeWidth: 2, strokeDasharray: "6,4"}),
      Plot.ruleY(longs, {y: "v", x1: "x1", x2: "x2", stroke: donnees.comparaison, strokeWidth: 3}),
      Plot.dot(points, {x: "x", y: "v", symbol: "square", r: 4.5, fill: donnees.comparaison}),
      Plot.dot(proj.length > 1 ? proj.slice(-1) : [], {x: "date", y: "v", r: 4.5, fill: "var(--hm-bg)", stroke: donnees.prevision, strokeWidth: 2}),
      Plot.text(proj.length > 1 ? proj.slice(-1) : [], {x: "date", y: "v", text: (d) => (large ? "Baromètre " : "") + tauxFR(d.v) + "\u00a0%", dx: -9, dy: -9, textAnchor: "end", fill: donnees.prevision, fontWeight: 600, stroke: "var(--hm-bg)", strokeWidth: 4}),
      Plot.text(oat.slice(-1), {x: "date", y: "v", text: () => "OAT", dx: -6, dy: -12, textAnchor: "end", fill: donnees.comparaison, stroke: "var(--hm-bg)", strokeWidth: 4}),
      ...(large ? [Plot.text(ecartes, {x: () => bord, y: "y", text: (d) => `${d.court} ${d.environ ? "≈ " : ""}${tauxFR(d.v).replace(/,00$/, "")}\u00a0%`, dx: 10, textAnchor: "start", fill: ui.subtle, href: "url", target: "_blank", textDecoration: "underline"})] : []),
      Plot.tip([...obs.map((d) => ({...d, s: "Crédit habitat"})), ...oat.map((d) => ({...d, s: "OAT 10 ans"})), ...proj.slice(1).map((d) => ({...d, s: "Crédit projeté"}))],
        Plot.pointer({x: "date", y: "v", ...TIP, title: (d) => `${d.s}\n${fmtMonthFR(d.date)}\n${d.v.toLocaleString("fr-FR", {minimumFractionDigits: 2, maximumFractionDigits: 2})} %`})),
    ]});
  return cadreGraphique({titre: `Le crédit suit l'OAT avec environ ${CC.lag} mois de retard`,
    sousTitre: "Taux en % · crédit habitat en encre, OAT 10 ans en gris, projection du modèle de taux en brique pointillée" + (autres.length ? ", autres prévisions en gris (carrés, trait)" : ""),
    dernier: fmtMonthFR(obs.at(-1).date), source: "Banque de France, BCE ; projection : modèle de taux du site (page Méthode de la prévision)",
    children: withCsvExport(plot, [...C.credit.map((d) => ({...d, serie: "credit"})), ...C.oat.map((d) => ({...d, serie: "oat"})), ...C.projete.map((d) => ({...d, serie: "credit_projete"}))], "macro-credit-oat-projection")});
}
if (CC) display(creditProjete());
```

```js
// Les autres prévisionnistes face à la projection du site : qui, combien, pour quand, et QUEL taux,
// parce qu'ils ne mesurent pas la même chose. Titre et note GÉNÉRÉS (redaction_credit).
if (AT && CC?.courbe.projete.length) {
  const t2 = (v) => v.toLocaleString("fr-FR", {minimumFractionDigits: 2, maximumFractionDigits: 2});
  const ici = CC.cartes.find((c) => c.projection);
  const lignes = [{nous: true, qui: "Le Baromètre", v: ici.value, quand: ici.label.replace(/^Crédit projeté, (au plus tôt )?/, "$1en "),
      quoi: `Toutes durées, crédits signés (BCE) : ${CC.cartes[0].value} en ${AT.mois}`, note: "calcul du site sur les OAT déjà publiées"},
    ...AT.lignes.map((a) => ({qui: html`<a href=${a.url}>${a.court}</a>`, v: `${a.environ ? "≈ " : ""}${t2(a.valeur).replace(/,00$/, "")} %`, quand: a.quand,
      quoi: a.mesure + (a.observe ? ` : ${t2(a.observe)} % en ${a.observe_mois}` : ""), note: `publié le ${a.publie_le}, ${a.note}`}))];
  const ins = (s) => s.replace(/ (?=[%:;])/g, "\u00a0");
  display(html`<section id="autres-previsions"><h2 class="hm-ecran-titre">${AT.titre}</h2>
    <table class="hm-taux"><thead><tr><th>Qui</th><th>Taux prévu</th><th>Pour quand</th><th>Quel taux</th><th>Source</th></tr></thead>
      <tbody>${lignes.map((l) => html`<tr class=${l.nous ? "nous" : ""}><th scope="row">${l.qui}</th><td class="v">${ins(l.v)}</td>
        <td>${l.quand}</td><td>${ins(l.quoi)}</td><td>${l.note}</td></tr>`)}</tbody></table>
    ${AT.note ? html`<div class="hm-note"><p>${AT.note}</p></div>` : ""}</section>`);
}
```

<style>
#autres-previsions { margin: 2.4rem 0 2rem; }
.hm-taux { width: 100%; max-width: none; border-collapse: collapse; margin: 0.6rem 0 1.2rem; font-size: var(--fs-texte); }
.hm-taux th, .hm-taux td { text-align: left; vertical-align: top; padding: 0.7rem 1rem 0.7rem 0; border-bottom: 1px solid var(--hm-border); }
.hm-taux thead th { color: var(--hm-muted); font-size: var(--fs-note); font-weight: 600; }
.hm-taux .v { font-family: var(--hm-font-serif); font-size: 1.4rem; line-height: 1.2; white-space: nowrap; }
.hm-taux .nous th, .hm-taux .nous .v { color: var(--hm-accent-text); }
@media (max-width: 700px) {
  .hm-taux thead { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
  .hm-taux tr { display: grid; grid-template-columns: 1fr auto; padding: 0.7rem 0; border-bottom: 1px solid var(--hm-border); }
  .hm-taux th, .hm-taux td { border: 0; padding: 0; }
  .hm-taux td:not(.v) { grid-column: 1 / -1; }
  .hm-taux td:nth-child(n+4) { font-size: var(--fs-note); color: var(--hm-muted); }
}
</style>

```js
// Sections conditionnelles (crédits / BLS / rénovation) rendues via display().
const cr = macro.credit, bls = macro.bls, reno = macro.renovation;

const SOURCE_CREDITS = "BCE, statistiques MIR (achat de logement, France) ; renégociations isolées par la décomposition BPCE, publiée depuis 2019";
function creditMonthly(w) {
  if (!cr.has_split)
    return multiLine({width: w, rows: filterYears(cr.cum, rangeM).map((d) => ({date: d.date, series: "Total", value: d.total})),
      meta: [{name: "Total", color: series.blue}], yLabel: "Md€", valueFmt: (v) => nf0.format(v), filename: "macro-credits-production-mensuelle",
      titre: "Production mensuelle de crédits à l'habitat", sousTitre: "Y compris renégociations, en milliards d'euros par mois", source: SOURCE_CREDITS});
  const rows = [];
  for (const d of filterYears(cr.monthly, rangeM)) {
    rows.push({date: d.date, cat: "Crédits nouveaux (hors renégo.)", value: d.pure});
    rows.push({date: d.date, cat: "Renégociations", value: d.renego});
  }
  const plotRows = rows.map((r) => ({...r, date: new Date(r.date)}));
  const plot = Plot.plot({width: w, height: 340, marginLeft: 48, x: {label: null}, y: {label: "Md€", grid: true},
    color: {domain: ["Crédits nouveaux (hors renégo.)", "Renégociations"], range: [series.blue, series.gold], legend: true},
    marks: [Plot.rectY(plotRows, {x: "date", y: "value", fill: "cat", interval: "month", tip: {...TIP}}), Plot.ruleY([0])]});
  return cadreGraphique({titre: "Production mensuelle de crédits à l'habitat",
    sousTitre: "Crédits nouveaux et renégociations, en milliards d'euros par mois", dernier: rows, source: SOURCE_CREDITS,
    children: withCsvExport(plot, rows, "macro-credits-production-mensuelle")});
}
function creditCum(w) {
  const rows = [...filterYears(cr.cum, rangeM).map((d) => ({date: d.date, series: "Total (y.c. renégo.)", value: d.total}))];
  const meta = [{name: "Total (y.c. renégo.)", color: series.green}];
  if (cr.has_split) {
    rows.push(...filterYears(cr.cum, rangeM).filter((d) => d.pure != null).map((d) => ({date: d.date, series: "Hors renégociations", value: d.pure})));
    meta.push({name: "Hors renégociations", color: series.blue});
  }
  return multiLine({rows, meta, yLabel: "Md€", valueFmt: (v) => nf0.format(v), ...(w ? {width: w} : {}), filename: "macro-credits-production-cumulee",
    titre: "Production de crédits à l'habitat sur 12 mois", sousTitre: "Cumul sur 12 mois glissants, en milliards d'euros", source: SOURCE_CREDITS});
}

// Un titre suivi de rien se lit comme une panne du site, alors que c'est une série
// absente de l'export. Ces trois sections restent conditionnelles, mais le disent.
const indisponible = (quoi) => html`<div class="hm-caption">${quoi} : série absente de cet
  export. La page « À propos » liste les séries publiées et leur dernier point.</div>`;
```

```js
// Écran 1 : le volume de crédits nouveaux (hors renégociations), sur douze mois.
if (cr && T.volume) display(html`<section class="hm-ecran">
  <div><h2 class="hm-ecran-titre">${T.volume}</h2>
    <p>La production de crédits à l'habitat, renégociations mises à part : elles ne
    déclenchent ni vente ni chantier. Le volume suit le nombre de ventes et leur prix.</p>
    <a class="hm-lien-fort" href="#aller-plus-loin">Mois par mois, et la demande vue par les banques →</a></div>
  <figure>${creditCum(largeurEcran(width))}</figure>
</section>`);
```

```js
// Écran 2 : les intentions d'achat, une des trois entrées de la prévision.
if (macro.intentions.length && T.intentions) display(html`<section class="hm-ecran">
  <div><h2 class="hm-ecran-titre">${T.intentions}</h2>
    <p>La part des ménages qui disent vouloir acheter un logement dans l'année, en écart à sa
    moyenne de long terme. C'est l'une des trois entrées de la prévision des ventes, avec le
    crédit et le chômage.</p>
    <a class="hm-lien-fort" href="/methode-prevision">Comment la prévision s'en sert →</a></div>
  <figure>${multiLine({rows: filterYears(macro.intentions, rangeM).map((d) => ({...d, series: "Intentions d'achat"})), meta: [{name: "Intentions d'achat", color: series.blue}], yLabel: "Écarts-types", yPct: true, lastLabels: false, valueFmt: (v) => nf1.format(v), width: largeurEcran(width), filename: "macro-intentions-achat",
    titre: "Intentions d'achat de logement dans l'année", sousTitre: "Solde centré-réduit, en écarts-types (0 = moyenne de long terme)", source: "INSEE, enquête de conjoncture auprès des ménages"})}</figure>
</section>`);
```

## Aller plus loin

<div class="hm-replis">

<details>
<summary>Les chiffres clés du crédit et de l'OAT</summary>

```js
if (CC) display(cardGrid(CC.cartes, (c) => kpiCard(c)));
```

<div class="hm-caption">Les banques fixent leur barème d'après le coût de leur propre financement, dont l'OAT à dix ans est le repère : quand elle monte, le crédit suit, avec retard. La projection n'est pas une prévision de plus : c'est ce que le modèle de taux du site déduit des OAT déjà publiées. Sa méthode et ses erreurs sont sur la page <a href="/methode-prevision">Méthode de la prévision</a>.</div>

</details>

<details>
<summary>Les taux de marché et le chômage</summary>

```js
// Légende cliquable pour les 3 taux.
const visR = Mutable(new Set(macro.rates.meta.map((m) => m.name)));
function toggleR(name) { const s = new Set(visR.value); s.has(name) ? s.delete(name) : s.add(name); visR.value = s; }
```

<div class="hm-panels">
  ${resize((w) => multiLine({width: w, rows: filterYears(macro.rates.rows, rangeM), meta: macro.rates.meta, active: visR, yLabel: "%", valueFmt: (v) => nf1.format(v) + " %", tipUnit: " %", filename: "macro-taux-interet",
    titre: "Taux du crédit habitat et taux de marché", sousTitre: "Crédit habitat toutes durées, Euribor 3 mois, OAT 10 ans, en %", legende: legend(macro.rates.meta, visR, toggleR),
    source: "Banque de France, BCE"}))}
  ${resize((w) => multiLine({width: w, rows: filterYears(macro.chomage, rangeM).map((d) => ({...d, series: "Taux de chômage BIT"})), meta: [{name: "Taux de chômage BIT", color: series.violet}], yLabel: "%", valueFmt: (v) => nf1.format(v) + " %", tipUnit: " %", filename: "macro-chomage-bit",
    titre: "Taux de chômage au sens du BIT", sousTitre: "En % de la population active · France hors Mayotte", source: "INSEE"}))}
</div>

</details>

<details>
<summary>Les crédits mois par mois, et la demande vue par les banques</summary>

```js
display(cr ? creditMonthly(Math.min(width, 900)) : indisponible("Production de crédits à l'habitat"));
```

<div class="hm-caption">La demande de crédits (enquête BLS) est un solde net, en % des banques interrogées : au-dessus de zéro, plus de banques voient la demande monter que baisser. L'échantillon français est petit, si bien qu'un trimestre peut basculer fortement sans que le marché ait changé d'autant.</div>

```js
if (!bls) display(indisponible("Demande de crédits (BLS)"));
if (bls) display(multiLine({rows: filterYears(bls.rows, rangeM), meta: bls.meta.map((m, i) => ({...m, color: i === 0 ? series.gold : series.blue})), yLabel: "Solde net (%)", yPct: true, valueFmt: (v) => nf0.format(v) + " %", tipUnit: " %", width, filename: "macro-demande-credits-bls",
  titre: "Demande de crédits à l'habitat vue par les banques", sousTitre: "Solde d'opinion net, en % ; au-dessus de 0, demande en hausse · France",
  source: "BCE, Banque de France, enquête sur la distribution du crédit (Bank Lending Survey)"}));
```

</details>

<details>
<summary>Rénovation, second œuvre et confiance des ménages</summary>

```js
if (!reno.length) display(indisponible("Activité du second œuvre"));
if (reno.length) display(multiLine({rows: reno.flatMap((r) => filterYears(r.rows, rangeM).map((d) => ({...d, series: r.title}))),
  meta: reno.map((r, i) => ({name: r.title, color: i === 0 ? series.blue : series.green})), yLabel: "Solde d'opinion", yPct: true, valueFmt: (v) => nf0.format(v), width, filename: "macro-renovation-second-oeuvre",
  titre: "Activité des entreprises du second œuvre", sousTitre: "Solde d'opinion ; sous 0, plus d'entreprises signalent une baisse qu'une hausse · France",
  source: "INSEE, enquête mensuelle de conjoncture dans l'industrie du bâtiment (second œuvre)"}));
if (reno.length > 1) display(html`<div class="hm-caption">Chaque point est daté du mois de l'enquête&nbsp;: la courbe
  « prévue » s'arrête donc au même mois que l'autre, mais dit ce que les entreprises attendent pour les trois
  mois suivants. Le site ne publie pas de prévision de la rénovation au-delà&nbsp;; celle de la FFB est dans
  <a href="./previsions-comparees">Prévisions comparées</a>.</div>`);
```

${multiLine({rows: filterYears(macro.confidence, rangeM).map((d) => ({...d, series: "Indice de Confiance"})), meta: [{name: "Indice de Confiance", color: series.blue}], yLabel: "Indice, base 100", baseline: 100, valueFmt: (v) => nf0.format(v), width, filename: "macro-confiance-menages",
  titre: "Confiance des ménages", sousTitre: "Indicateur synthétique CVS, base 100 = moyenne de longue période · France ; hors prévision du site", source: "INSEE, enquête de conjoncture auprès des ménages"})}

</details>

</div>

<div class="hm-meta">La prévision des ventes : <a href="/previsions">Prévision et scénarios</a> · comment elle utilise ces séries : <a href="/methode-prevision">Méthode</a> · sources : <a href="/a-propos">À propos</a>.</div>
