---
title: Prix de l'immobilier par département
toc: false
---

<!--
  REPRISE APRÈS RETRAIT (2026-08-21) — voir docs/journal/07-pages-departementales.md.

  L'ancienne version chargeait par fetch() vers une adresse construite au runtime avec
  observable.params.code, et s'affichait PAR INTERMITTENCE une fois déployée — même
  code, même URL, un rendu correct puis, sans aucun changement, plus rien que des
  indicateurs de chargement.

  Un data loader paramétré (src/departement/[code].json.js, avec
  FileAttachment("./[code].json") côté page) était la piste documentée ici pour la
  reprise. ESSAYÉE, et ÉCARTÉE : le build produit bien 101 fichiers distincts, mais
  chaque page enregistre côté client la MÊME référence littérale « [code].json » — le
  framework ne substitue pas les paramètres de route avant d'analyser les appels
  FileAttachment (voir findFiles dans son code source, qui ne reçoit pas `params`).
  Vérifié en inspectant le HTML construit : les 101 pages pointaient vers le même
  fichier générique de 2 octets ("{}"), jamais vers leurs propres données.

  Cette version revient donc à fetch(), mais vers l'adresse stable que
  scripts/postbuild.mjs copie au build (comme l'ancienne version) — PAS vers une URL
  construite à partir d'un gabarit — et reprend la structure de cellules que la
  dernière investigation avait vue s'exécuter correctement en production : un bloc
  d'imports seul, un bloc par await. Le doute qui reste, honnêtement : l'ancienne
  investigation n'a jamais isolé la cause exacte de l'intermittence (observée sur le
  site DÉPLOYÉ, non reproduite en local) ; ce correctif change la source des données,
  pas la mécanique fetch() elle-même. À surveiller après mise en ligne.

  Le titre « Prix de l'immobilier par département » reste volontairement STATIQUE et
  générique : un titre interpolé rendrait un <h1> vide tant que le JS n'a pas tourné —
  le défaut déjà corrigé ailleurs sur le site (voir « chapeau statique » dans
  CLAUDE.md). scripts/postbuild.mjs le réécrit ensuite avec le nom du département, un
  par un, à partir des mêmes données (voir depMeta dans site.config.js). Ne pas
  modifier ce texte sans répercuter le changement dans H1_GENERIQUE côté postbuild.

  Chaque branche « rien à afficher » passe par if (condition) display(...), jamais par
  un display(condition ? html vide : X) : un gabarit vide affiche littéralement "null"
  (voir l'invariant du même nom dans CLAUDE.md).

  FORMAT (maquette du 2026-12-22, journal 05) : celui des pages nationales. Le titre, le
  sous-titre et les quatre cases sont écrits dans le HTML au build (scripts/postbuild.mjs), par
  le même module que les écrans (components/redaction-departement.js). L'activité d'abord, le
  prix ensuite, le détail replié ; le prix reste dans le <title>, la description et le surtitre,
  parce que c'est ce que cherchent les visiteurs venus de Google.
-->

# Prix de l'immobilier par département

<div class="hm-page-une" hidden></div>
<section class="hm-dep-entete"></section>

<p class="hm-lead-court">Les logements et les locaux qui se construisent dans le département, les
ventes et les prix des logements anciens, comparés à leur niveau habituel et au reste du pays. Tout
vient de fichiers publics : les permis de construire et les mises en chantier du ministère du
Logement (<abbr title="Fichier du SDES qui recense les permis de construire et les mises en chantier">SIT@DEL</abbr>),
les ventes enregistrées par le fisc (<abbr title="Demandes de Valeurs Foncières : fichier de la DGFiP recensant les ventes immobilières réellement enregistrées">DVF</abbr>)
et le recensement de l'INSEE.</p>

```js
import {multiLine, cardGrid, kpiCard, withCsvExport, legendStatic, formatMesure, cadreGraphique,
        periodeFR, nf0, nf1, fmtMonthFR, Plot, TIP, largeurEcran, picto} from "../components/hm.js";
import {ecransFiche, cumulVentes, normaleLocaux, NORMALE} from "../components/redaction-departement.js";
import {series, donnees, ui} from "../components/theme.js";
```

```js
// Bloc SEUL, par await : structure vue s'exécuter correctement en production avant le
// retrait du 2026-08-21 (voir le commentaire de tête). L'annuaire (non paramétré) passe
// par FileAttachment, qui fonctionne pour un fichier dont le nom ne dépend pas de la
// route — vérifié : les huit autres pages du site l'utilisent déjà sans souci.
const annuaire = await FileAttachment("../data/departements.json").json();
```

```js
// Le département courant, lui, DOIT passer par fetch() : voir le commentaire de tête
// pour pourquoi FileAttachment ne convient pas ici. L'adresse est stable, copiée au
// build par scripts/postbuild.mjs — pas hachée, donc prévisible depuis le paramètre de
// route sans dépendre d'un manifeste.
const dep = await fetch(`/data/departements/${observable.params.code}.json`).then((r) => r.json());
```

```js
const euro = (v) => v == null ? "—" : nf0.format(v) + " €";
const pct = (v) => v == null ? "—" : (v >= 0 ? "+" : "−") + nf1.format(Math.abs(v)) + " %";
// Les dates de l'agrégat sont des débuts de trimestre : « 2025-10-01 » se lit
// « 4e trimestre 2025 » (« T4 2025 » est une notation de tableur).
const trimestre = (iso) => periodeFR(`${iso}T00:00:00Z`, "trimestre");
const couvert = dep.couvert === true;
```

```js
// Le sélecteur est sur CHAQUE page départementale : c'est le chemin naturel du visiteur
// qui arrive par un moteur de recherche sur un département voisin du sien.
const choix = view(Inputs.select(
  annuaire.departements.map((d) => d.code),
  {label: "Département", value: dep.code,
   format: (c) => `${c} — ${annuaire.departements.find((x) => x.code === c).nom}`}));
```

```js
if (choix !== dep.code) display(html`<a class="hm-cta" href="/departement/${choix}">
  Voir ${annuaire.departements.find((d) => d.code === choix).nom} →</a>`);
```

<section class="hm-dep-cases"></section>

```js
// Les titres et les textes des écrans : GÉNÉRÉS, une branche par situation.
const E = ecransFiche(dep, annuaire);
// « au-dessus » ne se coupe pas en bout de ligne (les polices du site n'ont pas le tiret insécable).
const insecable = (t) => t.split(/(au-dessus)/).map((m) => m === "au-dessus" ? html`<span style="white-space:nowrap">${m}</span>` : m);
const MARCHES = {ancien: "Logement ancien", neuf: "Logement neuf", locaux: "Non résidentiel"};
const ecran = (marche, e, lien, figure) => html`<section class="hm-ecran hm-ecran--bordure">
  <div><p class="hm-marche">${picto(marche, {taille: 44})}<span>${MARCHES[marche]}</span></p><h2 class="hm-ecran-titre">${insecable(e.titre)}</h2><p>${e.texte}</p>
    <a class="hm-lien-fort" href=${lien.vers}>${lien.nom} →</a></div>
  <figure>${figure}</figure></section>`;
const W = largeurEcran(width);

// Une barre par année civile, puis les douze derniers mois en encre ; la moyenne 2010-19 en pointillé.
function barresAnnees({annees, valeurs, dernier, normale, permis = null, titre, sousTitre, date, source, unite, fmt, fichier}) {
  // Les années sans rien avant le début de la source (Mayotte) ne sont pas des années à zéro.
  const debut = Math.max(0, valeurs.findIndex((v) => v > 0));
  annees = annees.slice(debut); valeurs = valeurs.slice(debut);
  // Les permis, sur les mêmes années puis les douze derniers mois : une courbe grise fine.
  const autorises = permis ? [...annees.map((a, i) => ({a: String(a), v: permis.annuel.slice(debut)[i]})), {a: "12 mois", v: permis.dernier}] : [];
  const DER = "12 mois", rows = [...annees.map((a, i) => ({a: String(a), v: valeurs[i]})), {a: DER, v: dernier}];
  const plot = Plot.plot({width: W, height: 300, marginLeft: 52, marginTop: 24,
    x: {type: "band", label: null, domain: rows.map((d) => d.a), tickSize: 0,
      tickFormat: (a) => a === DER ? a : +a % 5 === 0 && annees.at(-1) - a > 1 ? a : ""},
    y: {label: null, grid: true, tickFormat: fmt, ticks: 5},
    marks: [
      Plot.barY(rows, {x: "a", y: "v", fill: (d) => d.a === DER ? donnees.realise : donnees.comparaison, fillOpacity: (d) => d.a === DER ? 1 : 0.55,
        insetLeft: 0.5, insetRight: 0.5, tip: {...TIP}, title: (d) => `${d.a === DER ? `Douze mois jusqu'à ${date}` : d.a}\n${fmt(d.v)} ${unite}`}),
      permis ? Plot.lineY(autorises, {x: "a", y: "v", stroke: ui.muted, strokeWidth: 1.8}) : null,
      permis ? Plot.dot(autorises.slice(-1), {x: "a", y: "v", r: 3.5, fill: ui.muted}) : null,
      normale ? Plot.ruleY([normale], {stroke: ui.ink, strokeDasharray: "2,3"}) : null,
      Plot.text(rows.slice(-1), {x: "a", y: "v", text: (d) => fmt(d.v), dy: -8, dx: 14, textAnchor: "end", fontWeight: 600, fill: donnees.realise, stroke: "var(--hm-bg)", strokeWidth: 4}),
      Plot.ruleY([0]),
    ]});
  return cadreGraphique({titre, sousTitre, dernier: date, source,
    legende: permis ? legendStatic([{name: "Commencés (barres)", color: donnees.realise, shape: "bar"}, {name: `Autorisés (permis) : ${fmt(permis.dernier)}`, color: ui.muted}]) : undefined,
    children: withCsvExport(plot, rows.map((d, i) => ({periode: d.a, valeur: d.v, ...(permis ? {autorises: autorises[i].v} : {})})), fichier)});
}
```

```js
if (E.logements) display(ecran("neuf", E.logements, {vers: "/carte?mesure=log_evol", nom: "Tous les départements sur la carte"}, barresAnnees({
  annees: dep.logements.annuel.annees, valeurs: dep.logements.annuel.ind.map((v, i) => v + dep.logements.annuel.coll[i]),
  dernier: dep.logements.com[0], normale: dep.logements.com[2], permis: {annuel: dep.logements.annuel.aut, dernier: dep.logements.aut[0]}, date: fmtMonthFR(new Date(dep.logements.date)),
  titre: `Logements commencés : ${dep.nom}`, sousTitre: `Par an, puis sur les douze derniers mois · en pointillé, la moyenne ${NORMALE} · données brutes`,
  source: "SIT@DEL (SDES), date réelle estimée", unite: "logements commencés", fmt: (v) => nf0.format(v),
  fichier: `departement-${dep.code}-logements-commences`})));
```

```js
// Quatre départements ne sont pas couverts par DVF : les écrans des ventes et du prix laissent
// la place à l'explication, pas à des graphiques vides qui passeraient pour une panne du site.
if (!couvert) display(html`<div class="hm-absence">
  <div class="hm-absence-titre">Aucune donnée de prix pour ${dep.nom}</div>
  <p>${dep.absence}</p>
  <p>Les autres pages du site restent valables : elles portent sur la France entière,
  <a href="/ancien">y compris les prix nationaux</a> et
  <a href="/macro">les conditions de financement</a>, qui ne dépendent pas de DVF.</p>
</div>`);
```

```js
// Un trimestre incomplet dans les quatre derniers : pas de cumul annuel, et la page le dit.
if (couvert && !E.ventes) display(html`<div class="hm-note"><p>Les ventes sur un an ne sont pas
  données pour ${dep.nom} : l'un des quatre derniers trimestres est incomplet dans le fichier du
  fisc. Les trimestres connus sont plus bas, sous « Les ventes, trimestre par trimestre ».</p></div>`);
```

```js
if (E.ventes) {
  const pts = cumulVentes(dep.ensemble).map((d) => ({date: new Date(d.date), v: d.v}));
  const plot = Plot.plot({width: W, height: 300, marginLeft: 52, marginRight: 58, marginTop: 24, x: {type: "utc", label: null},
    y: {label: null, grid: true, nice: true, ticks: 5, tickFormat: (v) => nf0.format(v)},
    marks: [Plot.lineY(pts, {x: "date", y: "v", stroke: donnees.realise, strokeWidth: 2}),
      Plot.text(pts.slice(-1), {x: "date", y: "v", text: (d) => nf0.format(d.v), dx: 7, textAnchor: "start", fontWeight: 600, fill: donnees.realise}),
      Plot.tip(pts.filter((d) => d.v != null), Plot.pointerX({x: "date", y: "v", ...TIP,
        title: (d) => `Quatre trimestres jusqu'au ${periodeFR(d.date, "trimestre")}\n${nf0.format(d.v)} ventes`}))]});
  display(ecran("ancien", E.ventes, {vers: "/previsions", nom: "La prévision nationale des ventes"}, cadreGraphique({
    titre: `Ventes de logements anciens : ${dep.nom}`,
    sousTitre: "Sur quatre trimestres · l'axe ne part pas de zéro · courbe interrompue là où la source est incomplète",
    dernier: trimestre(dep.dernier.Ensemble.date), source: "DVF (DGFiP) ; calcul du site",
    children: withCsvExport(plot, pts.map((d) => ({date: d.date.toISOString().slice(0, 10), ventes_4_trimestres: d.v})), `departement-${dep.code}-ventes-annuelles`)})));
}
```

```js
if (E.locaux) display(ecran("locaux", E.locaux, {vers: "/non-residentiel", nom: "Le non résidentiel en France"}, barresAnnees({
  annees: dep.locaux.annuel.annees, valeurs: dep.locaux.annuel.com.map((v) => v / 1000),
  dernier: dep.locaux.com[0] / 1000, normale: normaleLocaux(dep) == null ? null : normaleLocaux(dep) / 1000, date: fmtMonthFR(new Date(dep.locaux.date)),
  titre: `Locaux non résidentiels commencés : ${dep.nom}`, sousTitre: `En milliers de m² par an, puis sur les douze derniers mois${normaleLocaux(dep) == null ? "" : ` · en pointillé, la moyenne ${NORMALE}`}`,
  source: "SIT@DEL (SDES), date de prise en compte", unite: "milliers de m² commencés", fmt: (v) => nf0.format(v),
  fichier: `departement-${dep.code}-locaux-commences`})));
```

```js
// Le prix au m², face au département médian (écran du prix).
function courbePrix(w) { return multiLine({
  rows: [
    ...avecTrous(dep.ensemble.dates.map((d, i) => ({date: d, value: dep.ensemble.prix_m2[i], series: dep.nom}))),
    ...annuaire.national.dates.map((d, i) => ({date: d, value: annuaire.national.prix_m2[i],
                                               series: "Département médian (France)"}))
  ],
  meta: [{name: dep.nom, color: donnees.realise},
         {name: "Département médian (France)", color: donnees.comparaison, dash: true}],
  yLabel: "Prix médian au m² (€)", valueFmt: (v) => euro(v), width: w,
  filename: "departement-" + dep.code + "-prix-m2",
  titre: `Prix médian au m² des logements anciens : ${dep.nom} et département médian`,
  sousTitre: "Par trimestre, en euros ; maisons et appartements confondus",
  source: "DVF (DGFiP) ; calcul du site"
}); }
```

```js
// Un trimestre incomplet n'est pas dans les données : une ligne vide y interrompt la courbe,
// au lieu d'un trait droit qui inventerait les trimestres manquants.
function avecTrous(rows) {
  const out = [];
  for (const r of rows) {
    const p = out[out.length - 1];
    if (p) {
      const t = new Date(p.date);
      t.setUTCMonth(t.getUTCMonth() + 3);
      if (t < new Date(r.date)) out.push({...p, date: p.date instanceof Date ? t : t.toISOString().slice(0, 10), value: null});
    }
    out.push(r);
  }
  return out;
}
```

```js
if (E.prix) display(ecran("ancien", E.prix, {vers: "/ancien", nom: "Les prix en France"}, courbePrix(W)));
```

## Aller plus loin

<div class="hm-replis">

<details>
<summary>Le département en un paragraphe</summary>

<p class="hm-chapeau-dep"></p>

</details>

<details data-dvf>
<summary>Combien de m² votre capacité d'emprunt achète-t-elle ici ?</summary>

```js
// LE chiffre de la page. Il croise la capacité d'emprunt nationale (calculée sur le taux
// de crédit réel, même formule que le reste du site) et le prix local. La comparaison à
// 2015 lui donne son sens : un prix seul ne dit pas si le logement s'éloigne, « votre
// mensualité achetait X m², elle en achète Y » le dit.
if (couvert && dep.capacite) display(html`<div class="hm-capacite">
  <div class="hm-capacite-chiffre">${nf1.format(dep.capacite.m2_aujourdhui)} m²</div>
  <div class="hm-capacite-legende">
    pour <b>${nf0.format(annuaire.mensualite_ref)} € par mois</b> sur
    ${annuaire.duree_ref_ans} ans, au taux de crédit actuel
    ${dep.capacite.m2_2015 != null ? html`<br>
      contre <b>${nf1.format(dep.capacite.m2_2015)} m²</b> en 2015${dep.capacite.mensualite_2015 != null ? html` pour
      ${nf0.format(dep.capacite.mensualite_2015)} € par mois, la même part du revenu` : ""},
      soit ${pct((dep.capacite.m2_aujourdhui / dep.capacite.m2_2015 - 1) * 100)}` : ""}
  </div>
</div>`);
```

<div class="hm-caption">
Cette mensualité est une <b>unité de mesure</b>, pas une simulation de prêt : elle sert à
comparer les départements entre eux à conditions égales. Votre capacité réelle dépend de
votre apport, de votre taux et de votre assurance. La mensualité de 2015 est la même part
du revenu qu'aujourd'hui : elle suit le revenu disponible par ménage, une moyenne
nationale tirée des comptes de l'INSEE, faute de série de revenus par département publiée
chaque trimestre.
</div>

</details>

<details data-dvf>
<summary>Maisons et appartements : le prix de chacun</summary>

```js
// Maisons et appartements séparés : dans un département rural la médiane « ensemble » est
// celle des maisons, dans une métropole celle des appartements. Les confondre masque le
// seul écart que le lecteur regarde vraiment.
const parType = !couvert ? [] : ["maison", "appartement"]
  .filter((k) => dep[k])
  .flatMap((k) => avecTrous(dep[k].dates.map((d, i) => ({
    date: d, value: dep[k].prix_m2[i], series: k === "maison" ? "Maisons" : "Appartements"}))));
```

```js
if (parType.length) display(multiLine({
  rows: parType,
  meta: [{name: "Maisons", color: series.green}, {name: "Appartements", color: series.ink}],
  yLabel: "Prix médian au m² (€)", valueFmt: (v) => euro(v), width,
  filename: "departement-" + dep.code + "-prix-m2-par-type",
  titre: `Prix médian au m² des maisons et des appartements : ${dep.nom}`,
  sousTitre: "Logements anciens, par trimestre, en euros",
  source: "DVF (DGFiP) ; calcul du site"
}));
```

<div class="hm-caption">
La courbe de référence est le <b>département médian</b>, pas le prix moyen français : la
moitié des départements sont au-dessus, la moitié en dessous. Une moyenne nationale serait
écrasée par l'Île-de-France et ne dirait rien d'utile ici. Là où la courbe s'interrompt, la
source n'a livré qu'une partie des ventes du trimestre : il n'est pas affiché.
</div>

</details>

<details data-dvf>
<summary>Les ventes, trimestre par trimestre, face à la France</summary>

```js
// DEUX AXES, et c'est la seule façon honnête de superposer ces deux séries : un
// département compte quelques milliers de ventes par trimestre quand la France en compte
// cent cinquante mille. Ramenées au même axe, la courbe départementale serait écrasée sur
// zéro. Le second axe autorise la comparaison des FORMES — la seule question qui vaille
// ici : est-ce que ce marché suit le pays, ou fait-il autre chose ?
//
// La série nationale vient de l'annuaire, déjà chargé pour le sélecteur : elle est
// calculée sur les MÊMES données DVF, avec le MÊME filtre et la même maille trimestrielle
// (voir `q.dvf_national_median`). Comparer un département à une France construite
// autrement n'aurait rien voulu dire.
const ventesDep = couvert
  ? avecTrous(dep.ensemble.dates.map((d, i) => ({date: new Date(d), value: dep.ensemble.ventes[i]})))
  : [];
const ventesNat = (annuaire.national?.dates ?? [])
  .map((d, i) => ({date: new Date(d), value: annuaire.national.ventes[i]}));

// Facteur d'échelle : on aligne les MAXIMA, si bien que les deux courbes occupent la même
// hauteur et que seule leur forme se compare. L'axe de droite annule ce facteur pour
// réafficher les vrais effectifs nationaux — le lecteur n'a jamais à faire la conversion.
const kNat = (ventesDep.length && ventesNat.length)
  ? Math.max(...ventesDep.map((r) => r.value)) / Math.max(...ventesNat.map((r) => r.value))
  : 1;
```

```js
if (couvert) display(ventesNat.length
  ? cadreGraphique({
    titre: `Ventes de logements anciens : ${dep.nom} et France entière`,
    sousTitre: "Ventes par trimestre ; deux axes, seules les formes se comparent",
    dernier: ventesDep,
    legende: legendStatic([
      {name: `${dep.nom} — ventes par trimestre (axe de gauche)`, color: donnees.realise},
      {name: "France entière — même méthode (axe de droite)", color: donnees.comparaison, dash: true}]),
    source: "DVF (DGFiP) ; calcul du site",
    children: withCsvExport(Plot.plot({
      width, height: 340, marginLeft: 62, marginRight: 78, marginBottom: 34,
      x: {type: "utc", label: null},
      y: {label: "Ventes retenues dans le département", grid: true, zero: true,
          tickFormat: (v) => nf0.format(v)},
      marks: [
        // Un axisY explicite supprime l'axe implicite : celui de gauche se pose donc à la main.
        Plot.axisY({anchor: "left", label: "Ventes retenues dans le département",
                    tickFormat: (v) => nf0.format(v)}),
        Plot.gridY(),
        Plot.axisY({anchor: "right", label: "France entière", labelAnchor: "top",
                    tickFormat: (v) => nf0.format(Math.round(v / kNat / 1000)) + " k",
                    stroke: donnees.comparaison, color: ui.subtle}),
        Plot.lineY(ventesNat, {x: "date", y: (d) => (d.value == null ? null : d.value * kNat), stroke: donnees.comparaison,
                               strokeWidth: 2, strokeDasharray: "5 3"}),
        Plot.lineY(ventesDep, {x: "date", y: "value", stroke: donnees.realise, strokeWidth: 2}),
        Plot.dot(ventesDep.slice(-1), {x: "date", y: "value", fill: donnees.realise, r: 4,
                                       stroke: "white", strokeWidth: 2}),
        Plot.crosshairX(ventesDep, {x: "date", y: "value", color: ui.subtle}),
        Plot.tip(ventesDep, Plot.pointerX({
          x: "date", y: "value", ...TIP,
          title: (d) => {
            const n = ventesNat.find((r) => +r.date === +d.date);
            return [
              fmtMonthFR(d.date),
              `${dep.nom} : ${nf0.format(d.value)} ventes`,
              n?.value != null ? `France entière : ${nf0.format(n.value)} ventes` : null,
            ].filter(Boolean).join("\n");
          },
        })),
      ],
    }), ventesDep.map((r) => ({date: r.date.toISOString().slice(0, 10), departement: r.value,
                                  france: ventesNat.find((n) => +n.date === +r.date)?.value ?? null})),
       "departement-" + dep.code + "-ventes")})
  : multiLine({
      rows: dep.ensemble.dates.map((d, i) => ({date: d, value: dep.ensemble.ventes[i],
                                               series: "Ventes par trimestre"})),
      meta: [{name: "Ventes par trimestre", color: series.blue}],
      yLabel: "Nombre de ventes retenues", valueFmt: (v) => nf0.format(v), width,
      filename: "departement-" + dep.code + "-ventes",
      titre: `Ventes de logements anciens : ${dep.nom}`, sousTitre: "Ventes par trimestre",
      source: "DVF (DGFiP) ; calcul du site"
    }));
```

<div class="hm-caption">
Le nombre de ventes dit ce que le prix tait. Un marché où les prix tiennent mais où les
volumes s'effondrent est un marché <b>bloqué</b> : vendeurs et acheteurs n'y sont plus
d'accord, et le prix affiché est celui des rares transactions qui aboutissent.
La courbe nationale, en pointillé, sert de repère : les deux axes ont des échelles
différentes — un département pèse quelques milliers de ventes par trimestre, la France
plus de cent cinquante mille — et seules les <b>formes</b> se comparent. Un décrochage
local quand le pays tient, ou l'inverse, est ce qu'il faut y chercher.
</div>

</details>

<details>
<summary>Logements : maisons, collectif et permis, année par année</summary>

<div class="hm-caption">Les logements autorisés et mis en chantier dans le département, maisons individuelles et
immeubles séparés, publiés par le SDES à partir des permis de construire (<abbr title="Fichier du SDES qui recense les permis de construire et les mises en chantier">SIT@DEL</abbr>) :
la déclinaison locale de la page <a href="/neuf">Logement neuf</a>. Les séries
départementales sont publiées brutes — sans correction saisonnière —, d'où une lecture sur
douze mois cumulés, comparée aux douze mois d'avant et au niveau moyen de 2010-2019.</div>

```js
// Le bloc vient des mêmes fonctions que la carte (mesures.logements_indicateurs) : le
// chiffre « pour 1 000 habitants » et son rang sont ceux de la couleur du département
// là-bas. Absent pour Mayotte, que le fichier départemental du SDES ne couvre pas.
const LG = dep.logements ?? null;
const LGF = annuaire.logements_france ?? null;
const variationLg = formatMesure("pct_signe");
const ecartLg = (a, b) => (a == null || !b) ? null : (a / b - 1) * 100;
const nfLg = new Intl.NumberFormat("fr-FR", {minimumFractionDigits: 1, maximumFractionDigits: 1});
```

```js
if (LG) display(cardGrid([
  {label: `Logements mis en chantier · 12 mois jusqu'à ${fmtMonthFR(new Date(LG.date))}`,
   value: nf0.format(LG.com[0]),
   delta: ecartLg(LG.com[0], LG.com[2]) == null ? null
     : `${variationLg(ecartLg(LG.com[0], LG.com[2]))} vs moyenne ${LGF?.ref_label ?? "2010-19"}`,
   subs: [ecartLg(LG.com[0], LG.com[1]) == null ? null
            : `${variationLg(ecartLg(LG.com[0], LG.com[1]))} vs les 12 mois précédents`,
          LG.hab != null ? `${nfLg.format(LG.hab)} pour 1 000 habitants${LGF?.hab != null ? ` · France : ${nfLg.format(LGF.hab)}` : ""}` : null,
          LG.p_hab != null ? position(LG.p_hab) : null]},
  {label: "Logements autorisés · 12 mois", value: nf0.format(LG.aut[0]),
   delta: ecartLg(LG.aut[0], LG.aut[2]) == null ? null
     : `${variationLg(ecartLg(LG.aut[0], LG.aut[2]))} vs moyenne ${LGF?.ref_label ?? "2010-19"}`,
   subs: [ecartLg(LG.aut[0], LG.aut[1]) == null ? null
            : `${variationLg(ecartLg(LG.aut[0], LG.aut[1]))} vs les 12 mois précédents`,
          "les permis délivrés : ce qui pourra se construire dans les mois qui viennent"]},
  {label: "Dont maisons individuelles · 12 mois", value: nf0.format(LG.ind),
   subs: [LG.com[0] ? `${nf0.format(100 * LG.ind / LG.com[0])} % des logements commencés${LGF?.ind != null ? ` · France : ${nf0.format(LGF.ind)} %` : ""}` : null,
          LG.m2 != null ? `${nf0.format(Math.round(LG.m2 / 1000) * 1000)} m² de plancher commencés, tous logements` : null]},
], kpiCard));
```

```js
// Années civiles complètes : logements commencés empilés (maisons, immeubles), les
// logements autorisés en pointillé. L'écart entre les deux se lit sur la durée.
function logementsAnnees() {
  const A = LG.annuel, noms = ["Maisons individuelles", "Collectif et résidences"];
  const couleurs = [series.green, series.blue];
  const rows = A.annees.flatMap((a, i) => [
    {annee: String(a), type: noms[0], value: A.ind[i]},
    {annee: String(a), type: noms[1], value: A.coll[i]}]);
  const aut = A.annees.map((a, i) => ({annee: String(a), value: A.aut[i]}));
  const plot = Plot.plot({
    width, height: 320, marginLeft: 56,
    x: {label: null, type: "band", tickFormat: (a) => (+a % 5 === 0 ? a : "")},
    y: {label: "Logements par an", grid: true, tickFormat: (v) => nf0.format(v)},
    color: {domain: noms, range: couleurs},
    marks: [
      Plot.barY(rows, {x: "annee", y: "value", fill: "type", order: noms, insetTop: 1, insetBottom: 1,
        title: (d) => `${d.annee} — ${d.type} : ${nf0.format(d.value)} logements commencés`, tip: {...TIP}}),
      Plot.lineY(aut, {x: "annee", y: "value", stroke: ui.subtle, strokeDasharray: "5 3", strokeWidth: 1.8}),
      Plot.dot(aut, {x: "annee", y: "value", fill: ui.subtle, r: 2.5}),
      Plot.ruleY([0]),
    ]});
  return cadreGraphique({titre: `Logements commencés et autorisés chaque année : ${dep.nom}`,
    sousTitre: "Années civiles complètes ; barres = commencés, pointillé = autorisés ; données brutes",
    dernier: String(A.annees[A.annees.length - 1]),
    legende: legendStatic([...noms.map((n, j) => ({name: n, color: couleurs[j]})),
      {name: "Logements autorisés (total)", color: ui.subtle, dash: true}]),
    source: "SIT@DEL (SDES), date réelle estimée",
    children: withCsvExport(plot,
    A.annees.map((a, i) => ({annee: a, commences_individuel: A.ind[i], commences_collectif: A.coll[i],
      autorises: A.aut[i]})), "departement-" + dep.code + "-logements")});
}
```

```js
if (LG && LG.annuel.annees.length) display(logementsAnnees());
```

```js
if (LG) display(html`<div class="hm-caption">Logements en date réelle estimée, données brutes
  par département (SDES, SIT@DEL) ; « collectif » comprend les résidences avec services
  (étudiants, seniors). Le département est situé parmi les autres sur la
  <a href="/carte">carte des départements</a>, et le pays sur la page
  <a href="/neuf">Logement neuf</a>.</div>`);
```

```js
if (!LG) display(html`<div class="hm-caption">Le SDES ne publie pas de série départementale
  des logements autorisés et commencés pour ${dep.nom}.</div>`);
```

</details>

<details>
<summary>Locaux : commerces, entrepôts, équipements publics</summary>

<div class="hm-caption">Entrepôts, usines, bâtiments agricoles, commerces, bureaux, écoles et hôpitaux : les
surfaces de locaux autorisées et mises en chantier dans le département, publiées par le
SDES à partir des autorisations d'urbanisme (<abbr title="Fichier du SDES qui recense les permis de construire et les mises en chantier">SIT@DEL</abbr>).
Ce sont des données brutes, datées du jour où l'administration enregistre la déclaration,
et un département compte assez peu de grands chantiers pour qu'un seul — une plateforme
logistique, une usine — fasse varier son chiffre du simple au double d'une année sur
l'autre. Le niveau se lit donc sur plusieurs années, et par rapport au pays.</div>

```js
// Le bloc vient du même calcul que la carte (mesures.locaux_indicateurs) : le chiffre
// « pour 1 000 habitants » et son rang sont ceux de la couleur du département là-bas.
// Il couvre les 101 départements, y compris les quatre hors DVF.
const LO = dep.locaux ?? null;
const LF = annuaire.locaux_france ?? null;
const variation = formatMesure("pct_signe");
// Même règle que commun.surface côté export : le million TOUJOURS à une décimale
// (« 1,0 M m² », pas « 1 M m² », que nf1 écrirait en perdant le zéro).
const nfM = new Intl.NumberFormat("fr-FR", {minimumFractionDigits: 1, maximumFractionDigits: 1});
const surface = (v) => v == null ? "—" : v >= 1e6 ? nfM.format(v / 1e6) + " M m²"
  : nf0.format(Math.round(v / 1000) * 1000) + " m²";
const ecart = (a, b) => (a == null || !b) ? null : (a / b - 1) * 100;
```

```js
if (LO) display(cardGrid([
  {label: `Locaux mis en chantier · 12 mois jusqu'à ${fmtMonthFR(new Date(LO.date))}`,
   value: surface(LO.com[0]),
   delta: normaleLocaux(dep) == null ? null
     : `${variation(ecart(LO.com[0], LO.com[2]))} vs moyenne ${LF?.ref_label ?? "2010-19"}`,
   subs: [ecart(LO.com[0], LO.com[1]) == null ? null
            : `${variation(ecart(LO.com[0], LO.com[1]))} vs les 12 mois précédents`,
          LO.hab != null ? `${nf0.format(LO.hab)} m² pour 1 000 habitants${LF?.hab != null ? ` · France : ${nf0.format(LF.hab)} m²` : ""}` : null,
          LO.p_hab != null ? position(LO.p_hab) : null]},
  {label: "Locaux autorisés · 12 mois", value: surface(LO.aut[0]),
   delta: normaleLocaux(dep) == null || !LO.aut[2] ? null
     : `${variation(ecart(LO.aut[0], LO.aut[2]))} vs moyenne ${LF?.ref_label ?? "2010-19"}`,
   subs: [ecart(LO.aut[0], LO.aut[1]) == null ? null
            : `${variation(ecart(LO.aut[0], LO.aut[1]))} vs les 12 mois précédents`,
          "le signal le plus frais : une autorisation remonte vite, une ouverture de chantier avec retard"]},
  {label: "Dont entrepôts mis en chantier · 12 mois", value: surface(LO.ent),
   subs: [LO.com[0] ? `${nf0.format(100 * LO.ent / LO.com[0])} % des surfaces de locaux commencées` : null]},
], kpiCard));
```

```js
// Années civiles complètes, m² commencés empilés par destination (elles partitionnent le
// total), les m² autorisés en pointillé : l'écart entre les deux se lit sur la durée.
function locauxAnnees() {
  const A = LO.annuel, cles = Object.keys(LF.destinations), noms = Object.values(LF.destinations);
  const couleurs = [series.green, series.ink, series.violet, series.blue];
  const rows = A.annees.flatMap((a, i) => cles.map((k, j) => ({annee: String(a), type: noms[j], value: (A.dest[j][i] ?? 0) / 1000})));
  const aut = A.annees.map((a, i) => ({annee: String(a), value: A.aut[i] / 1000}));
  const plot = Plot.plot({
    width, height: 320, marginLeft: 56,
    x: {label: null, type: "band"}, y: {label: "Milliers de m²", grid: true},
    color: {domain: noms, range: couleurs},
    marks: [
      Plot.barY(rows, {x: "annee", y: "value", fill: "type", order: noms, insetTop: 1, insetBottom: 1,
        title: (d) => `${d.annee} — ${d.type} : ${nf0.format(d.value)} milliers de m² commencés`, tip: {...TIP}}),
      Plot.lineY(aut, {x: "annee", y: "value", stroke: ui.subtle, strokeDasharray: "5 3", strokeWidth: 1.8}),
      Plot.dot(aut, {x: "annee", y: "value", fill: ui.subtle, r: 3}),
      Plot.ruleY([0]),
    ]});
  return cadreGraphique({titre: `Surfaces de locaux commencées et autorisées chaque année : ${dep.nom}`,
    sousTitre: "Années civiles complètes, en milliers de m² ; barres = commencées, par destination ; pointillé = autorisées ; données brutes",
    dernier: String(A.annees[A.annees.length - 1]),
    legende: legendStatic([...noms.map((n, j) => ({name: n, color: couleurs[j]})),
      {name: "Surfaces autorisées (total)", color: ui.subtle, dash: true}]),
    source: "SIT@DEL (SDES), date de prise en compte",
    children: withCsvExport(plot,
    A.annees.map((a, i) => ({annee: a, autorisees: A.aut[i], commencees: A.com[i],
      ...Object.fromEntries(cles.map((k, j) => [k.toLowerCase(), A.dest[j][i]]))})),
    "departement-" + dep.code + "-locaux")});
}
```

```js
if (LO && LF && LO.annuel.annees.length) display(locauxAnnees());
```

```js
if (LO) display(html`<div class="hm-caption">Surfaces de plancher en m², données brutes par
  département (SDES, SIT@DEL) ; le département est situé parmi les autres sur la
  <a href="/carte">carte des départements</a>, et le pays sur la page
  <a href="/non-residentiel">Non résidentiel</a>.</div>`);
```

```js
if (!LO) display(html`<div class="hm-caption">Les surfaces de locaux ne sont pas disponibles
  pour ce département.</div>`);
```

</details>

<details>
<summary>Qui habite ici, et qui arrive</summary>

<div class="hm-caption">Le prix d'un logement dépend de qui l'occupe et de qui voudrait l'occuper. Les repères
ci-dessous décrivent le département tel que le <abbr title="Recensement de la population : enquête annuelle de l'INSEE, dont chaque millésime agrège cinq années de collecte">recensement</abbr>
le voit : l'âge de ses propriétaires — un parc détenu par des ménages âgés se transmettra
dans les quinze ans qui viennent —, la forme de son parc, la vacance, et les mouvements de
population, qui disent si l'on vient s'y installer ou si l'on en part. Chaque repère est
situé parmi les départements couverts : c'est la position qui parle, plus que la valeur.
Ils décrivent, ils ne prévoient pas.</div>

```js
// Le profil est DESCRIPTIF, et c'est mesuré : la porte qui aurait autorisé un classement
// « France héritée / France désirée » a été manquée (les deux axes changent de signe d'un
// cycle à l'autre — voir la section des hypothèses écartées de la page de prévision).
// D'où sept repères, chacun avec son percentile et la valeur France, et aucun score.
// La valeur France vient de l'annuaire (`profil_france`, une fois pour tout le site) :
// ratio du pays (somme sur somme) pour les parts, département médian pour le solde
// migratoire et le niveau de vie — le libellé le dit à chaque fois.
const nf2 = new Intl.NumberFormat("fr-FR", {minimumFractionDigits: 2, maximumFractionDigits: 2});
const PROFIL_META = {
  part_rp_65: {label: "Résidences principales détenues par un ménage de 65 ans ou plus",
               fmt: (v) => nf1.format(v) + " %", fr: "France"},
  part_maisons: {label: "Part de maisons parmi les résidences principales",
                 fmt: (v) => nf1.format(v) + " %", fr: "France"},
  taux_vacance: {label: "Logements vacants", fmt: (v) => nf1.format(v) + " %", fr: "France"},
  part_65: {label: "Habitants de 65 ans et plus", fmt: (v) => nf1.format(v) + " %", fr: "France"},
  solde_migratoire: {label: "Solde migratoire apparent, par an",
                     fmt: (v) => (v >= 0 ? "+" : "−") + nf2.format(Math.abs(v)) + " %",
                     fr: "département médian",
                     note: "arrivées moins départs, rapportés à la population, sur la période entre deux recensements"},
  taux_arrivee: {label: "Habitants arrivés d'un autre département dans l'année",
                 fmt: (v) => nf1.format(v) + " %", fr: "France"},
  niveau_vie: {label: "Niveau de vie médian", fmt: (v) => nf0.format(v) + " € par an",
               fr: "département médian"},
};
// Le percentile est la part des AUTRES départements strictement en dessous (percent_rank :
// le département ne se compte pas lui-même — « 100 % des 100 départements » serait faux
// d'une unité). La phrase change de sens à la médiane pour que le nombre cité soit
// toujours la majorité — « plus bas que dans 98 % des autres » se lit, « plus élevé que
// dans 2 % » se relit deux fois. L'effectif couvert est dit une fois, en légende.
const position = (p) => p >= 50
  ? `plus élevé que dans ${p} % des autres départements couverts`
  : `plus bas que dans ${100 - p} % des autres départements couverts`;
```

```js
if (dep.profil) display(cardGrid(dep.profil.items.filter((it) => PROFIL_META[it.key]).map((it) => {
  const m = PROFIL_META[it.key];
  return {label: m.label, value: m.fmt(it.v),
          subs: [position(it.p),
                 annuaire.profil_france?.[it.key] != null
                   ? `${m.fr} : ${m.fmt(annuaire.profil_france[it.key])}` : null,
                 m.note].filter(Boolean)};
}), kpiCard));
```

```js
if (dep.profil) display(html`<div class="hm-caption">
  Recensement de la population, millésime ${dep.profil.millesime} — chaque millésime agrège
  cinq années de collecte, ce n'est pas la photo d'une année ; état civil et Filosofi
  (INSEE). ${Math.max(...dep.profil.items.map((it) => it.n))} départements couverts, le
  niveau de vie sur ${dep.profil.items.find((it) => it.key === "niveau_vie")?.n ?? "—"}. Le solde migratoire est dit « apparent » parce qu'il est déduit : variation de
  population moins solde naturel. Mesurés sur douze ans de prix, ces repères ont changé
  de sens d'un cycle à l'autre — c'est pourquoi ils décrivent et ne classent pas :
  <a href="/methode-prevision#ce-qu-on-a-essaye-et-qui-ne-marche-pas">ce qu'on a essayé, et qui
  ne marche pas</a>.</div>`);
```

```js
if (!dep.profil) display(html`<div class="hm-caption">Le recensement de la population ne
  couvre pas ${dep.nom} dans les jeux de données utilisés ici (« France hors Mayotte ») :
  aucun profil n'est publié pour ce département.</div>`);
```

</details>

<details>
<summary>Et à l'échelle de la France ?</summary>

Le site ne fait pas de prévision par département. Il en publie une pour la France entière,
dont chaque erreur passée est archivée : c'est le contexte national dans lequel lire les
chiffres de cette page, pas une projection de ce département.

```js
// La phrase vient de l'annuaire (departements.json), écrite par page_departements.py
// depuis le même verdict que la Synthèse et l'accueil.
display(html`<div class="hm-note">
  ${annuaire.verdict_national ? html`<p style="margin:0 0 0.5rem"><strong>À l'échelle nationale</strong> —
    ${annuaire.verdict_national}</p>` : html`<span></span>`}
  <p style="margin:0">La <a href="/synthese">synthèse du marché</a>, la
  <a href="/previsions">prévision et ses scénarios</a>, et
  <a href="/previsions-passees">le modèle face au réel</a>.</p>
</div>`);
```

</details>

<details>
<summary>Ce que ces chiffres comptent, et ce qu'ils ne comptent pas</summary>

<div class="hm-caption">

**D'où viennent les données.** DVF (Demandes de valeurs foncières), publié par la
DGFiP sous licence ouverte : ce sont les ventes réellement enregistrées, pas des
annonces ni des estimations.

**Ce qui est retenu.** Uniquement les mutations qualifiées de « vente » portant
sur **un seul logement** (maison ou appartement). Sont écartées : les ventes en
l'état futur d'achèvement, dont le prix n'est pas comparable à celui d'un bien
existant ; les échanges et adjudications ; les ventes portant sur plusieurs logements,
qu'aucune clé ne permet de répartir.

**Les dépendances sont conservées.** Une maison vendue avec son garage est une
vente normale, et c'est le bien que l'on compare. Le prix au m² inclut donc ces
annexes et **surestime légèrement** le logement seul. Les exclure aurait coûté les
deux tiers des ventes et déformé l'échantillon.

**Médiane, pas moyenne.** La moitié des ventes sont au-dessus, la moitié en
dessous. Une moyenne serait tirée vers le haut par quelques ventes exceptionnelles.
Les prix au m² les plus extrêmes (1 % de chaque côté, par département et par année)
sont écartés.

**Un département n'est pas un marché.** C'est la limite principale de cette
page. Entre une métropole et sa campagne, l'écart de prix peut dépasser celui entre
deux départements. La médiane départementale situe un ordre de grandeur, elle ne dit
rien du prix d'un bien précis.

**Fenêtre de publication.** DVF ne republie que les cinq dernières années ;
l'historique plus ancien a été reconstitué depuis des millésimes archivés, avec une
méthode dont l'écart mesuré sur la médiane est inférieur à 0,2 %.

</div>

```js
if (couvert) display(html`<div class="hm-caption">
  Données jusqu'au ${trimestre(dep.dernier.Ensemble.date)} · source : ${dep.source} ·
  <a href="/a-propos">méthode et limites</a></div>`);
```

</details>

<details class="hm-voisins">
<summary>Les départements de la même région</summary>
</details>

</div>

```js
// Sans DVF, ces trois replis n'auraient rien à montrer.
if (!couvert) for (const d of document.querySelectorAll("details[data-dvf]")) d.remove();
```
