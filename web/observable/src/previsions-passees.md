---
title: Le modèle face au réel
toc: true
---

```js
import {cardGrid, kpiCard, multiLine, withCsvExport, cadreGraphique, enParagraphes, legendStatic, dernierPoint, nf0, nf1, fmtMonthFR, Plot, TIP} from "./components/hm.js";
import {series, donnees, delta, ui} from "./components/theme.js";
import {periodFilter} from "./components/period.js";
const A = await FileAttachment("./data/archive.json").json();
// Pour dire jusqu'où la projection BOUGE encore (`informative_months`) : cette page juge
// l'erreur jusqu'à 18 mois, la page Prévision dit qu'au-delà d'un certain mois la courbe
// se fige. Les deux messages doivent être le même, sur les deux pages.
const PREV = await FileAttachment("./data/previsions.json").json();
const INFO = PREV.available ? PREV.projection.informative_months : null;
```

```js
// Sur cette page, la frise borne le DÉBUT du grand graphique (réel et faisceaux) ; la
// borne haute est sans effet, sinon la prévision en cours disparaîtrait. Les tableaux
// par horizon et par épisode n'ont pas d'axe du temps.
const periodeArchive = Generators.input(periodFilter({min: A.period.min, max: A.period.max,
  note: "Borne le début du graphique « Toutes nos prévisions » ; sans effet sur les autres."}));
```

```js
const RETRO = A.kinds.retro;
const LIVE = A.kinds.archive;
const d = (s) => new Date(s);
const moisFR = (s) => fmtMonthFR(d(s));

// Les faisceaux, en format long : une ligne par (millésime, mois visé). Les 210
// trajectoires ne sont PAS 210 séries à distinguer — c'est un nuage. Elles partagent donc
// une seule teinte discrète, et les couleurs sont réservées à ce qu'on doit lire : le
// réalisé, la prévision en cours, et le millésime éventuellement mis en avant.
const anDebut = Math.min(periodeArchive[0], periodeArchive[1]);
const apresDebut = (r) => r.date.getUTCFullYear() >= anDebut;
const faisceaux = RETRO.fans.flatMap((f) =>
  f.points.map(([date, value]) => ({vintage: f.vintage, date: d(date), value}))).filter(apresDebut);
const reel = A.realized.map((r) => ({date: d(r.date), value: r.value})).filter(apresDebut);
const encours = (A.current?.points ?? []).map((p) => ({...p, date: d(p.date)}));
```

<!--
  TITRE ET CHAPEAU STATIQUES — rendus au build, pas construits dans le navigateur.
  Tout le reste de la page est monté en JS à partir du JSON : un robot d'indexation, comme
  tout aperçu de partage, n'en voit rien. Ces deux blocs sont donc le SEUL texte de la page
  que lisent Google et LinkedIn. Le titre valait auparavant `${A.title}`, c'est-à-dire un titre
  VIDE dans le HTML livré. Ne pas les reconvertir en interpolation.
  Voir CLAUDE.md, « Texte statique : aucun chiffre, aucun état ».
-->

# Le modèle face au réel — ce que nous annoncions

Une prévision qui n'est jamais vérifiée n'est qu'une opinion. Chaque prévision de
ventes publiée par ce site est enregistrée le jour de sa publication, avant que la
suite ne soit connue, puis confrontée aux chiffres réellement observés — y compris quand
elle a eu tort.

Cette page publie l'erreur du modèle horizon par horizon et la compare à une référence
naïve, qui se contente de prolonger le dernier niveau observé. Le modèle ne bat pas cette
référence à tous les horizons, et c'est précisément ce que cette page sert à montrer.


<div class="hm-takeaways">
  <strong>Ce que dit cette page</strong>
  <ul>
    <li>Le modèle annonce le <strong>bon sens du marché</strong> — hausse ou baisse — dans <strong>${nf0.format((RETRO.horizons.find((h) => h.horizon === 12)?.direction ?? 0) * 100)} %</strong> des cas douze mois après le dernier chiffre publié, et <strong>${nf0.format((RETRO.horizons.find((h) => h.horizon === 6)?.direction ?? 0) * 100)} %</strong> six mois après. C'est la mesure qui compte pour décider ; l'erreur en pourcentage vient après.</li>
    <li>Six mois après le dernier chiffre publié, il se trompe de <strong>${nf1.format(RETRO.horizons.find((h) => h.horizon === 6)?.mape ?? 0)} %</strong> en moyenne, contre <strong>${nf1.format(RETRO.horizons.find((h) => h.horizon === 6)?.naive_mape ?? 0)} %</strong> pour une prévision naïve, qui recopie le dernier chiffre connu.</li>
    <li>En deçà de <strong>${A.crossover_horizon} mois</strong>, il fait <strong>moins bien</strong> que cette prévision naïve : à court terme, un cumul de douze mois bouge trop peu pour qu'un modèle apporte quoi que ce soit.</li>
    <li>À partir de ${A.crossover_horizon} mois, il la bat, et jusqu'au bout des dix-huit mois.${INFO ? html` Au-delà de ${INFO} mois, sa projection ne bouge plus : c'est alors un niveau qu'il faut lire, pas un chemin mois par mois.` : ""} Ce score moyen cache l'essentiel : piloté par les taux, le modèle excelle quand ce sont les taux qui font le marché et décroche quand c'est autre chose — voir la ventilation par épisode plus bas.</li>
  </ul>
</div>

<details class="hm-howto">
  <summary>Comment lire cette page — et pourquoi deux natures de prévisions</summary>
  <div class="hm-caption">${enParagraphes(A.how_to_read)}</div>
</details>

<details class="hm-howto">
  <summary>Les mots de cette page</summary>
  <div class="hm-caption">

**Horizon.** Le nombre de mois qui séparent le dernier chiffre publié du mois prévu. Toutes
les distances de cette page se comptent ainsi.

**Prévision naïve.** La prévision la plus simple possible, qui recopie le dernier chiffre
connu : « le marché restera où il est ». C'est la référence que le modèle doit battre.

**Erreur évitée.** La part de l'erreur de la prévision naïve que le modèle évite. Positive,
le modèle fait mieux ; « perd » quand il fait moins bien.

**Rétro-simulation, millésime.** On rejoue le modèle comme si l'on était à une date
passée, en ne lui donnant que les données connues ce jour-là ; chaque date de départ est un
millésime.

  </div>
</details>

<div id="hm-period-slot"></div>

## Toutes nos prévisions, face au réel

```js
// Un millésime peut être mis en avant : « que disions-nous en juin 2024 ? » est la
// question que se pose un lecteur devant un faisceau, et elle n'a pas de réponse tant
// qu'on ne peut pas isoler une trajectoire.
// Les millésimes publiés en direct (`archive`) y figurent aussi : sans eux, la liste
// s'arrêtait au dernier millésime rétro-simulé. Un même mois peut exister dans les deux
// natures, d'où une clé qui porte la nature.
const choix = [
  ...RETRO.fans.map((f) => ({key: `retro:${f.vintage}`, vintage: f.vintage, kind: "retro", points: f.points})),
  ...LIVE.fans.map((f) => ({key: `archive:${f.vintage}`, vintage: f.vintage, kind: "archive", points: f.points})),
];
// Plusieurs millésimes à la fois, sans limite. La charte plafonne à trois séries
// distinguées par la couleur (`series`, ordre fixe) : les trois premiers choisis prennent
// bleu, violet, or ; les suivants partagent un trait unique (`ui.subtle`), plus sombre que
// le nuage, et se lisent au survol (vignette au nom du millésime).
// Ctrl/Cmd + clic pour en ajouter ; aucun = tout le faisceau.
const COULEURS_SPOT = [series.blue, series.violet, series.gold];
const spot = view(Inputs.select(choix.map((c) => c.key), {
  label: "Mettre en avant des millésimes (Ctrl/Cmd + clic)",
  multiple: true, size: 8,
  format: (k) => {
    const c = choix.find((x) => x.key === k);
    return moisFR(c.vintage) + (c.kind === "archive" ? " (publiée en direct)" : "");
  },
}));
```

```js
const libelleSpot = (c) => `${moisFR(c.vintage)}${c.kind === "archive" ? " (publiée en direct)" : ""}`;
const spotChoix = spot.map((k, i) => {
  const c = choix.find((x) => x.key === k);
  return {...c, color: COULEURS_SPOT[i] ?? ui.subtle, nom: libelleSpot(c),
          rows: c.points.map(([date, value]) => ({date: d(date), value, nom: libelleSpot(c)}))
                        .filter(apresDebut)};
}).filter((c) => c.rows.length);
const spotColores = spotChoix.filter((c) => c.color !== ui.subtle);
const spotAutres = spotChoix.filter((c) => c.color === ui.subtle);
const dernierReel = reel[reel.length - 1];

const legende = [
  {name: "Ventes réelles (cumul 12 mois)", color: donnees.realise},
  {name: "Prévisions rétro-simulées, un trait par millésime", color: ui.greyLine},
  {name: `Prévision en cours (millésime ${A.current ? A.current.vintage_label : "—"})`,
   color: donnees.prevision, dash: true},
].concat(spotColores.map((c) => ({name: `Millésime ${c.nom}`, color: c.color})))
 .concat(spotAutres.length
   ? [{name: `${spotAutres.length} autre${spotAutres.length > 1 ? "s" : ""} millésime${spotAutres.length > 1 ? "s" : ""} (au survol)`, color: ui.subtle}]
   : []);
```

```js
const faisceauExport = [
  ...reel.map((r) => ({type: "realise", date: r.date, value: r.value})),
  ...faisceaux.map((r) => ({type: "retro", vintage: r.vintage, date: r.date, value: r.value})),
  ...encours.map((r) => ({type: "en_cours", date: r.date, lo: r.lo, hi: r.hi, predicted: r.predicted})),
];
const SOURCE_ARCHIVE = "IGEDD (ventes réalisées) ; archive des prévisions du site";
display(cadreGraphique({
  titre: "Toutes nos prévisions rétro-simulées, face aux ventes réelles",
  sousTitre: "Ventes de logements anciens, cumul sur 12 mois · France", dernier: reel,
  legende: legendStatic(legende), source: SOURCE_ARCHIVE,
  children: withCsvExport(Plot.plot({
  width, height: 420, marginLeft: 62, marginRight: 16,
  x: {label: null},
  y: {label: "Ventes sur 12 mois", grid: true, zero: false,
      tickFormat: (v) => nf0.format(v / 1000) + " k"},
  marks: [
    // Le nuage des trajectoires : trait fin, teinte neutre, très transparent. Il doit se
    // lire comme une texture — la dispersion est l'information, pas chaque trait.
    // 210 trajectoires, pas 48 : l'opacité et l'épaisseur sont descendues d'autant, sans
    // quoi le nuage vire au aplat gris et la dispersion — la seule information qu'il
    // porte — disparaît. Aucune trajectoire n'est retirée : le nuage doit rester complet,
    // c'est ce qui rend l'export CSV honnête.
    Plot.line(faisceaux, {x: "date", y: "value", z: "vintage",
                          stroke: ui.greyLine, strokeWidth: 0.7, strokeOpacity: 0.22}),
    // La bande de la prévision en cours, sous les traits : c'est elle que les millésimes
    // à venir viendront juger.
    encours.length ? Plot.areaY(encours, {x: "date", y1: "lo", y2: "hi",
                                          fill: donnees.fourchette, fillOpacity: 0.1}) : null,
    encours.length ? Plot.line(encours, {x: "date", y: "predicted", stroke: donnees.prevision,
                                         strokeWidth: 2, strokeDasharray: "5 3"}) : null,
    ...spotChoix.flatMap((c) => [
      Plot.line(c.rows, {x: "date", y: "value", stroke: c.color, strokeWidth: 2.5}),
      Plot.dot([c.rows[0]], {x: "date", y: "value", r: 4, fill: c.color,
                             stroke: "white", strokeWidth: 2}),
    ]),
    spotChoix.length ? Plot.tip(spotChoix.flatMap((c) => c.rows), Plot.pointer({
      x: "date", y: "value", ...TIP, title: (r) => `Millésime ${r.nom}\n${fmtMonthFR(r.date)} : ${nf0.format(r.value)}`,
    })) : null,
    // Le réalisé passe DERNIER : il doit rester lisible par-dessus le nuage.
    Plot.line(reel, {x: "date", y: "value", stroke: donnees.realise, strokeWidth: 2.5}),
    Plot.dot([dernierReel], {x: "date", y: "value", r: 4.5, fill: donnees.realise,
                             stroke: "white", strokeWidth: 2}),
    Plot.crosshairX(reel, {x: "date", y: "value", color: ui.subtle}),
    Plot.tip(reel, Plot.pointerX({
      x: "date", y: "value", ...TIP,
      title: (r) => `${fmtMonthFR(r.date)}\nVentes réelles : ${nf0.format(r.value)}`,
    })),
  ],
}), faisceauExport, "previsions-passees-faisceau")}));
```

<div class="hm-caption">Chaque trait gris est une prévision à 18 mois produite à partir des seules
données connues à sa date. La courbe rouge est ce qui s'est passé. Le faisceau s'écarte du réel
au moment où les prédicteurs doivent être prolongés — c'est là que l'incertitude vit.</div>

## À partir de quand le modèle sert-il à quelque chose ?

<div class="hm-caption">Comparé à la prévision la plus paresseuse qui soit : « le marché restera
là où il est aujourd'hui ». Un modèle qui ne bat pas celle-là ne mérite pas d'être publié.</div>

```js
const parHorizon = RETRO.horizons.flatMap((h) => [
  {horizon: h.horizon, serie: "Notre modèle", valeur: h.mape},
  {horizon: h.horizon, serie: A.naive_label, valeur: h.naive_mape},
]);
const yMaxErr = Math.max(...parHorizon.map((r) => r.valeur)) * 1.12;
const finLignes = ["Notre modèle", A.naive_label].map((s) => {
  const pts = parHorizon.filter((r) => r.serie === s);
  return pts[pts.length - 1];
});
```

```js
display(cadreGraphique({
  titre: "Erreur moyenne des prévisions selon leur horizon",
  sousTitre: "Écart au réalisé, en %, sur tous les millésimes rétro-simulés depuis 2009 · ventes de logements anciens",
  legende: legendStatic([{name: "Notre modèle", color: donnees.prevision}, {name: A.naive_label, color: donnees.comparaison}]),
  source: SOURCE_ARCHIVE,
  children: withCsvExport(Plot.plot({
  width, height: 360, marginLeft: 52, marginRight: 118, marginBottom: 42,
  x: {label: "Horizon de la prévision (mois)", ticks: [1, 3, 6, 9, 12, 15, 18], grid: false},
  y: {label: "Erreur moyenne (%)", grid: true, domain: [0, yMaxErr]},
  color: {domain: ["Notre modèle", A.naive_label], range: [donnees.prevision, donnees.comparaison]},
  marks: [
    // La zone où le modèle PERD. La montrer est le propos de ce graphique : la masquer
    // derrière un score moyen unique reviendrait à vendre le modèle au-delà de son domaine.
    A.crossover_horizon ? Plot.rect([{x1: 0.6, x2: A.crossover_horizon - 0.4}], {
      x1: "x1", x2: "x2", y1: 0, y2: yMaxErr, fill: ui.border, fillOpacity: 0.55}) : null,
    A.crossover_horizon ? Plot.text([{x: (0.6 + A.crossover_horizon - 0.4) / 2, y: yMaxErr * 0.94}], {
      x: "x", y: "y", text: () => "le modèle\nfait moins bien", fill: ui.subtle,
      fontSize: 14, lineHeight: 1.2, textAnchor: "middle"}) : null,
    Plot.line(parHorizon, {x: "horizon", y: "valeur", stroke: "serie", strokeWidth: 2}),
    Plot.dot(parHorizon, {x: "horizon", y: "valeur", fill: "serie", r: 3}),
    // Étiquettes en bout de ligne : l'identité ne repose jamais sur la seule couleur.
    Plot.text(finLignes, {x: "horizon", y: "valeur", text: (r) => ` ${nf1.format(r.valeur)} %`,
                          fill: "serie", textAnchor: "start", dx: 6, fontWeight: 600}),
    Plot.crosshairX(parHorizon, {x: "horizon", y: "valeur", color: ui.subtle}),
    Plot.tip(parHorizon, Plot.pointerX({
      x: "horizon", y: "valeur", ...TIP,
      title: (r) => `${r.horizon} mois\n${r.serie} : ${nf1.format(r.valeur)} % d'erreur`,
    })),
  ],
}), parHorizon, "previsions-passees-erreur-par-horizon")}));
```

```js
// Le tableau est monté en JS pour la même raison que la légende, aggravée d'un cas propre
// aux tables : un `<observablehq-loading>` posé dans un `<tbody>` écrit en HTML brut est
// éjecté hors de la table par l'analyseur HTML, et les lignes atterrissent avant elle.
//
// Il existe parce qu'un graphique n'est pas lisible par tout le monde : les mêmes chiffres
// doivent être disponibles sous une forme qu'un lecteur d'écran parcourt.
display(html`<details class="hm-howto">
  <summary>Les mêmes chiffres en tableau</summary>
  <div class="hm-scroller">
    <table class="hm-sources">
      <caption class="hm-caption">Erreur moyenne par horizon sur les millésimes rétro-simulés.</caption>
      <thead><tr>
        <th scope="col">Horizon</th><th scope="col">Mois évalués</th>
        <th scope="col">Erreur du modèle</th><th scope="col">Erreur d'une prévision naïve</th>
        <th scope="col">Erreur évitée</th>
      </tr></thead>
      <tbody>${RETRO.horizons.map((h) => html`<tr>
        <th scope="row">${h.horizon} mois</th>
        <td>${h.n}</td>
        <td>${nf1.format(h.mape)} %</td>
        <td>${nf1.format(h.naive_mape)} %</td>
        <td>${h.skill == null ? "—" : h.skill > 0 ? "+" + nf0.format(h.skill * 100) + " %" : "aucune"}</td>
      </tr>`)}</tbody>
    </table>
  </div>
</details>`);
```

## Où le modèle gagne, où il perd

<div class="hm-caption">
Un score moyen unique répond à la mauvaise question. Ce modèle est piloté par les taux :
il excelle quand ce sont les taux qui font le marché, et décroche quand c'est autre chose.
Publier la ventilation, c'est publier son domaine de validité plutôt que sa meilleure
année.
</div>

```js
// Cette ventilation est le pendant du graphique par horizon : l'un dit "à quelle distance
// le modèle sert", l'autre "dans quelles conditions". C'est le second qui explique le
// premier. Les épisodes perdants ne sont JAMAIS nommés en texte statique : ils changent
// avec les données (le texte figé citait 2008, 2012-15 et le Covid, alors que 2009 gagnait,
// que 2012-15 était à égalité et que 2025-26, l'épisode en cours, perdait). La phrase qui
// les nomme est construite ci-dessous depuis le tableau.
const EP = A.episodes ?? [];
const EP_PERDANTS = EP.filter((e) => e.skill != null && e.skill <= -0.01);
const EP_EN_COURS = EP.length ? EP[EP.length - 1] : null;
```

```js
if (EP.length) display(cadreGraphique({
  titre: "Erreur du modèle selon l'épisode de marché",
  sousTitre: "Écart moyen au réalisé, en %, contre une prévision naïve ; à droite, l'erreur évitée · millésimes rétro-simulés",
  source: SOURCE_ARCHIVE,
  children: Plot.plot({
  width, height: 42 + EP.length * 38, marginLeft: 220, marginRight: 60, marginTop: 26,
  x: {label: "Erreur moyenne (%)", grid: true, domain: [0, Math.max(...EP.map((e) => e.naive_mape)) * 1.1]},
  y: {label: null, domain: EP.map((e) => e.label)},
  color: {domain: ["Notre modèle", A.naive_label], range: [donnees.prevision, donnees.comparaison], legend: true},
  marks: [
    Plot.ruleY(EP, {y: "label", x1: "mape", x2: "naive_mape", stroke: ui.border, strokeWidth: 2}),
    Plot.dot(EP, {y: "label", x: "naive_mape", fill: donnees.comparaison, r: 5.5}),
    Plot.dot(EP, {y: "label", x: "mape", fill: donnees.prevision, r: 5.5}),
    Plot.text(EP, {y: "label", x: "naive_mape", dx: 14, textAnchor: "start",
                   // Même convention que partout ailleurs : l'erreur ÉVITÉE est positive
                   // quand le modèle fait mieux (« +42 % »). Elle s'écrivait « −42 % » ici, et
                   // « −0 % » pour un épisode à égalité — un zéro signé que le site s'interdit.
                   text: (e) => (Math.abs(e.skill) < 0.01 ? "égalité"
                     : e.skill > 0 ? `+${nf0.format(e.skill * 100)} %` : "perd"),
                   fill: (e) => (Math.abs(e.skill) < 0.01 ? ui.subtle
                     : e.skill > 0 ? delta.positive : delta.negative), fontWeight: 600}),
    Plot.tip(EP, Plot.pointer({
      y: "label", x: "mape", ...TIP,
      title: (e) => `${e.label}
${e.vintages} millésimes
Modèle : ${nf1.format(e.mape)} %
Naïve : ${nf1.format(e.naive_mape)} %
Bon sens : ${nf0.format(e.direction * 100)} %`,
    })),
  ],
})}));
```

<div class="hm-caption">
Point rouge = notre erreur, point bleu = celle d'une prévision naïve. À droite, la part
d'erreur évitée — « perd » quand le modèle fait moins bien, « égalité » quand les deux se
valent. Là où le modèle perd, le marché a bougé pour une autre raison que le coût du
crédit : rationnement bancaire, confiance, fermeture des études notariales, ou un rebond
plus fort que ce que les taux expliquent.
</div>

```js
if (EP.length) display(html`<p class="hm-caption">${
  EP_PERDANTS.length
    ? `Épisodes où le modèle fait moins bien que la prévision naïve : ${EP_PERDANTS.map((e) => e.label).join(" ; ")}.`
    : "Le modèle fait au moins aussi bien que la prévision naïve dans chaque épisode."
}${
  EP_EN_COURS && EP_PERDANTS.includes(EP_EN_COURS)
    ? ` L'épisode en cours en fait partie : le modèle y annonce le bon sens ${nf0.format(EP_EN_COURS.direction * 100)} % du temps, sur ${EP_EN_COURS.vintages} millésimes seulement.`
    : ""
}</p>`);
```

```js
if (EP.length) display(html`<details class="hm-howto">
  <summary>Les mêmes chiffres en tableau</summary>
  <div class="hm-scroller">
    <table class="hm-sources">
      <caption class="hm-caption">Erreur par épisode de marché, sur les millésimes rétro-simulés.</caption>
      <thead><tr>
        <th scope="col">Épisode</th><th scope="col">Millésimes</th>
        <th scope="col">Erreur du modèle</th><th scope="col">Erreur d'une prévision naïve</th>
        <th scope="col">Erreur évitée</th><th scope="col">Sens annoncé juste</th>
      </tr></thead>
      <tbody>${EP.map((e) => html`<tr>
        <th scope="row">${e.label}</th>
        <td>${e.vintages}</td>
        <td>${nf1.format(e.mape)} %</td>
        <td>${nf1.format(e.naive_mape)} %</td>
        <td>${e.skill == null || e.skill <= 0 ? "aucune" : "+" + nf0.format(e.skill * 100) + " %"}</td>
        <td>${nf0.format(e.direction * 100)} %</td>
      </tr>`)}</tbody>
    </table>
  </div>
</details>`);
```

## L'archive en direct

```js
const premierEcheance = A.current
  ? fmtMonthFR(new Date(A.current.points[0].date))
  : null;
display(cardGrid([
  {label: "Prévisions publiées et enregistrées", value: nf0.format(LIVE.n_vintages),
   subs: [LIVE.n_vintages ? `depuis ${moisFR(LIVE.first_vintage)}` : "aucune pour l'instant"]},
  // « 0 mois échu » se lit comme une page inachevée, alors que c'est une promesse datée :
  // la première prévision publiée sera jugeable à un mois précis, connu d'avance. Un
  // compte à rebours dit la même vérité en la rendant vérifiable.
  {label: LIVE.n_evaluated ? "Mois déjà échus, jugeables" : "Première échéance jugeable",
   value: LIVE.n_evaluated ? nf0.format(LIVE.n_evaluated) : (premierEcheance ?? "—"),
   subs: [LIVE.n_evaluated ? "confrontés au réalisé"
                           : "d'ici là, seules les rétro-simulations ont un verdict"]},
  {label: "Millésimes rétro-simulés", value: nf0.format(RETRO.n_vintages),
   subs: [`${nf0.format(RETRO.n_evaluated)} mois confrontés au réalisé`]},
], kpiCard));
```

```js
// LE BILAN EN DIRECT, dès le premier mois jugé (revue du 2026-12-06) : la page comptait
// les mois échus sans dire comment le modèle s'en était tiré. Moyenne pondérée par le
// nombre de mois jugés à chaque horizon, première passe de chaque millésime seulement.
const LIVE_BILAN = (() => {
  const h = (LIVE.horizons ?? []).filter((x) => x.n > 0);
  const n = h.reduce((a, x) => a + x.n, 0);
  if (!n) return null;
  const moy = (k) => h.reduce((a, x) => a + x[k] * x.n, 0) / n;
  return {n, mape: moy("mape"), naive: moy("naive_mape"), hMax: Math.max(...h.map((x) => x.horizon))};
})();
if (LIVE_BILAN) display(html`<p class="hm-caption"><strong>Bilan en direct à ce jour.</strong>
  Sur les ${nf0.format(LIVE_BILAN.n)} mois déjà jugés (horizons de 1 à ${LIVE_BILAN.hMax} mois),
  le modèle s'est trompé de ${nf1.format(LIVE_BILAN.mape)} % en moyenne, la prévision naïve de
  ${nf1.format(LIVE_BILAN.naive)} %. ${LIVE_BILAN.mape > LIVE_BILAN.naive
    ? "À ces horizons courts, la naïve a fait mieux jusqu'ici. Les prévisions publiées avant le 12 décembre 2026 partaient du modèle complet dès le premier mois ; depuis, elles partent d'un modèle sans intentions d'achat, plus juste à court terme sur les rétro-simulations (voir la page Méthode)."
    : "Le modèle fait mieux que la naïve sur ces premiers mois."}</p>`);
```

<div class="hm-note">
  <p><strong>Pourquoi si peu de prévisions « publiées » pour l'instant.</strong> L'archive
  ne peut enregistrer que l'avenir : elle a commencé le jour de sa mise en service, et
  chaque semaine ajoute au plus une prévision — seulement si le modèle a changé d'avis.
  Les millésimes rétro-simulés comblent le vide en montrant ce que la méthode aurait dit,
  mais ils ne remplacent pas une promesse tenue. Cette colonne se remplira toute seule.</p>
</div>

```js
display(A.current ? html`<div class="hm-meta">Prévision en cours, enregistrée le
  ${A.current.run_date} sur les données arrêtées à ${A.current.vintage_label} : de
  <strong>${nf0.format(A.current.points[0].predicted)}</strong> ventes en
  ${fmtMonthFR(new Date(A.current.points[0].date))} à
  <strong>${nf0.format(A.current.points[A.current.points.length - 1].predicted)}</strong> en
  ${fmtMonthFR(new Date(A.current.points[A.current.points.length - 1].date))}.</div>`
  : html`<div class="hm-meta">Aucune prévision en direct enregistrée pour l'instant.</div>`);
```

## D'autres modèles, jugés de la même façon

<div class="hm-caption">
Un modèle ne se juge pas seul. Les mêmes millésimes ont été rejoués avec d'autres méthodes
de prévision : la référence naïve, un lissage exponentiel saisonnier, un modèle de
fondation pour séries temporelles, et la moyenne du modèle publié et de ce dernier. Même
troncature des données, même réalisé, mêmes plages d'horizon. Ce sont des rétro-simulations,
pas des prévisions publiées à leur date.
</div>

```js
// LA CONCLUSION D'ABORD : elle fermait la section, après un tableau de cinq méthodes et
// deux graphiques. Un lecteur qui s'arrêtait au tableau repartait sans savoir ce qui est
// publié, ni pourquoi.
if (A.comparaison) display(html`<p class="hm-enbref">${A.comparaison.statut}</p>`);
// L'archive EN DIRECT de Holt-Winters (ouverte le 2026-12-06) : sa phrase est générée.
if (A.holt_winters_direct) display(html`<p class="hm-caption">${A.holt_winters_direct.phrase}</p>`);
```

```js
// La comparaison est un INSTANTANÉ DATÉ (data/comparaison_modeles.csv, produit par
// bench/tsfm_benchmark.py) : le job du lundi ne fait pas tourner ces modèles. Le réalisé,
// lui, est rejoint à chaque export, comme pour l'archive. Sans instantané, la section se
// réduit à son chapeau.
const CMP = A.comparaison ?? null;
// Une décimale TOUJOURS : « 5 % » à côté de « 5,3 % » se lit comme un chiffre moins précis.
const pct1 = (v) => v.toLocaleString("fr-FR", {minimumFractionDigits: 1, maximumFractionDigits: 1}) + " %";
const CMP_COULEURS = {naive: ui.greyLine, modele: donnees.prevision, holt_winters: series.gold,
                      timestral: series.violet, combinaison: series.green};

// Les dix-huit mois de chaque méthode, millésime par millésime. L'export n'envoie que ce
// que l'archive n'a pas déjà (Holt-Winters et Timestral, en chaînes compactes) : le modèle
// publié vient des faisceaux, la naïve du réalisé au millésime (la série courante, donc
// révisée — l'écart avec la naïve stockée dans l'archive est de l'ordre de l'arrondi), la
// combinaison de la moyenne fixée d'avance.
const reelParMois = new Map(A.realized.map((r) => [r.date, r.value]));
const fansParMillesime = new Map(RETRO.fans.map((f) => [f.vintage, f.points]));
const CMP_TRAJ = CMP ? CMP.trajectoires.map((t) => {
  const pts = fansParMillesime.get(t.vintage) ?? [];
  const hw = t.holt_winters.split(",").map(Number);
  const ts = t.timestral.split(",").map(Number);
  const naive = reelParMois.get(t.vintage);
  return {vintage: t.vintage, mois: pts.map((q) => q[0]), valeurs: {
    naive: pts.map(() => naive), modele: pts.map((q) => q[1]), holt_winters: hw,
    timestral: ts, combinaison: pts.map((q, i) => Math.round((q[1] + ts[i]) / 2))}};
}).filter((t) => t.mois.length === 18 && t.valeurs.naive[0] != null) : [];
```

```js
if (CMP) display(html`<div class="hm-meta">Mesuré le ${CMP.mesure_le} sur
  ${nf0.format(CMP.n_vintages)} millésimes, de ${moisFR(CMP.first_vintage)} à
  ${moisFR(CMP.last_vintage)}. Erreur moyenne en %, par plage d'horizon comptée depuis le
  dernier mois de données publié ; entre parenthèses, l'erreur évitée par rapport à la
  prévision naïve.</div>`);
```

```js
// Le meilleur score de chaque plage est mis en gras : c'est la lecture que le tableau
// sert, et sans repère le lecteur compare cinq nombres de tête, ligne après ligne.
if (CMP) {
  const meilleur = CMP.methodes[0].blocs.map((_, i) =>
    Math.min(...CMP.methodes.map((m) => m.blocs[i].mape)));
  display(html`<div class="hm-scroller"><table class="hm-table">
    <thead><tr><th>Méthode</th>${CMP.methodes[0].blocs.map((b) =>
      html`<th>${b.bloc} mois</th>`)}<th>Sens annoncé juste</th></tr></thead>
    <tbody>${CMP.methodes.map((m) => html`<tr>
      <td><span class="hm-swatch" style=${{background: CMP_COULEURS[m.cle]}}></span>
        <b>${m.label}</b><br><span class="hm-caption">${m.description}</span></td>
      ${m.blocs.map((b, i) => html`<td style=${{fontWeight: b.mape === meilleur[i] ? 700 : 400}}>
        ${pct1(b.mape)}${m.cle === "naive" ? "" : html`<br><span class="hm-caption">(${
          b.skill_pct >= 0 ? "+" : "−"}${nf0.format(Math.abs(b.skill_pct))} %)</span>`}</td>`)}
      <td>${m.direction == null ? "—" : nf0.format(m.direction * 100) + " %"}</td>
    </tr>`)}</tbody>
  </table></div>`);
}
```

```js
// Un graphique à six courbes ne se lit pas : on choisit ce qu'on compare, le réalisé
// reste toujours affiché. Par défaut, le modèle publié et la combinaison — la question
// que pose cette section. Le même choix pilote les deux graphiques qui suivent.
const CMP_CHOIX = CMP ? Inputs.checkbox(
  CMP.methodes.map((m) => m.label),
  {label: "Afficher", value: CMP.methodes.filter((m) => ["modele", "combinaison"].includes(m.cle))
                                        .map((m) => m.label)}) : null;
const cmpActifs = CMP_CHOIX ? view(CMP_CHOIX) : null;
```

```js
// LE DÉPART AU CHOIX — repris de la démonstration de Timestral (Mistral, 2026-10-15) : on
// choisit une date et on voit ce que chaque méthode annonçait pour les dix-huit mois
// suivants, avec les seules données connues alors. Par défaut, juin 2022, à l'entrée du
// choc de taux : l'épisode où les méthodes divergent le plus.
const CMP_DEPART = CMP_TRAJ.length ? Inputs.select(CMP_TRAJ.map((t) => t.vintage), {
  label: "Prévision partie de", format: moisFR,
  value: CMP_TRAJ.some((t) => t.vintage === "2022-06-01") ? "2022-06-01"
                                                          : CMP_TRAJ[CMP_TRAJ.length - 1].vintage,
}) : null;
const cmpDepart = CMP_DEPART ? view(CMP_DEPART) : null;
```

```js
if (CMP_TRAJ.length) {
  const t = CMP_TRAJ.find((x) => x.vintage === cmpDepart);
  const debut = new Date(t.vintage); debut.setUTCFullYear(debut.getUTCFullYear() - 2);
  const fin = new Date(t.mois[17]);
  const reelFenetre = A.realized.filter((r) => d(r.date) >= debut && d(r.date) <= fin)
                                .map((r) => ({date: d(r.date), value: r.value}));
  const actives = CMP.methodes.filter((m) => cmpActifs.includes(m.label));
  const lignes = actives.flatMap((m) => [{date: d(t.vintage), value: reelParMois.get(t.vintage),
                                          serie: m.label, cle: m.cle}]
    .concat(t.mois.map((mo, i) => ({date: d(mo), value: t.valeurs[m.cle][i], serie: m.label,
                                    cle: m.cle}))));
  display(cadreGraphique({
    titre: `Ce que chaque méthode annonçait en ${moisFR(t.vintage)}`,
    sousTitre: "Dix-huit mois de prévision à partir des seules données connues à cette date, face aux ventes réelles (cumul 12 mois)",
    dernier: reelFenetre, source: "IGEDD (ventes réalisées) ; méthodes rétro-simulées par le site",
    legende: legendStatic([
      {name: "Ventes réelles (cumul 12 mois)", color: donnees.realise},
      ...actives.map((m) => ({name: m.label, color: CMP_COULEURS[m.cle], dash: true}))]),
    children: withCsvExport(Plot.plot({
    width, height: 360, marginLeft: 62, marginRight: 16,
    x: {label: null},
    y: {label: "Ventes sur 12 mois", grid: true, zero: false,
        tickFormat: (v) => nf0.format(v / 1000) + " k"},
    marks: [
      Plot.ruleX([d(t.vintage)], {stroke: ui.subtle, strokeDasharray: "3 3"}),
      Plot.text([{x: d(t.vintage)}], {x: "x", frameAnchor: "top", dy: 4, dx: 4,
        text: () => "départ de la prévision →", fill: ui.subtle, textAnchor: "start", fontSize: 14}),
      Plot.line(lignes, {x: "date", y: "value", z: "serie",
                         stroke: (r) => CMP_COULEURS[r.cle], strokeWidth: 2,
                         strokeDasharray: "5 3"}),
      Plot.line(reelFenetre, {x: "date", y: "value", stroke: donnees.realise, strokeWidth: 2.5}),
      Plot.tip(lignes, Plot.pointer({x: "date", y: "value", ...TIP,
        title: (r) => `${moisFR(r.date.toISOString().slice(0, 10))}\n${r.serie} : ${nf0.format(r.value)}`})),
    ],
  }), lignes.map(({date, value, serie}) => ({date, value, serie})), "previsions-passees-depart-" + t.vintage)}));
}
```

```js
// LA VUE D'ENSEMBLE : chaque méthode à un horizon fixe, sur toute la période. Reconstruite
// à partir des trajectoires (le point de rang `horizon_courbe` de chaque millésime) plutôt
// qu'exportée une seconde fois.
if (CMP_TRAJ.length) {
  const h = CMP.horizon_courbe - 1;
  const REEL_CMP = "Ventes réelles (cumul 12 mois)";
  const meta = [{name: REEL_CMP, color: donnees.realise}].concat(
    CMP.methodes.map((m) => ({name: m.label, color: CMP_COULEURS[m.cle], dash: m.cle === "naive"})));
  display(multiLine({
    rows: CMP_TRAJ.flatMap((t) => {
      const date = t.mois[h], reel = reelParMois.get(date);
      return (reel == null ? [] : [{date, value: reel, series: REEL_CMP}]).concat(
        CMP.methodes.map((m) => ({date, value: t.valeurs[m.cle][h], series: m.label})));
    }),
    meta, active: new Set([REEL_CMP, ...cmpActifs]),
    yLabel: "Ventes sur 12 mois", valueFmt: (v) => nf0.format(v), lastLabels: false,
    zero: false, yTickFormat: (v) => nf0.format(v / 1000) + " k",
    width, filename: "previsions-passees-comparaison-modeles",
    // Légende explicite : avec `active`, multiLine n'en pose aucune d'elle-même.
    titre: `Chaque méthode à ${CMP.horizon_courbe} mois, sur toute la période`,
    // Le dernier mois RÉALISÉ : les points des méthodes visent des mois futurs.
    dernier: `${dernierPoint(A.realized)} (réalisé)`,
    sousTitre: `Chaque point : ce que la méthode annonçait ${CMP.horizon_courbe} mois plus tôt pour ce mois-là ; ventes sur 12 mois`,
    legende: legendStatic(meta.filter((m) => m.name === REEL_CMP || cmpActifs.includes(m.name))),
    source: "IGEDD (ventes réalisées) ; méthodes rétro-simulées par le site"
  }));
}
```

```js
if (CMP) display(html`<p class="hm-caption">Le détail du protocole et toutes les variantes
  essayées sont sur <a href="/methode-prevision">la méthode de la prévision</a>.</p>`);
```

<div class="hm-shortcuts">
  <span class="lead">Voir aussi :</span>
  <a class="hm-shortcut" href="/previsions">La prévision en cours</a>
  <a class="hm-shortcut" href="/methode-prevision">La méthode de la prévision</a>
  <a class="hm-shortcut" href="/a-propos">Les sources</a>
</div>

<!-- Marqueur de mise en page « titre à gauche, texte à droite » : voir observablehq.config.js -->
<div class="hm-edito" hidden></div>
