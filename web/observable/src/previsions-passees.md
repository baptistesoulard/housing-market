---
title: Le modèle face au réel
toc: false
---

```js
import {cardGrid, kpiCard, multiLine, withCsvExport, cadreGraphique, enParagraphes, legendStatic, dernierPoint, nf0, nf1, fmtMonthFR, jourFR, Plot, TIP} from "./components/hm.js";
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
// borne haute est sans effet, sinon la prévision en cours disparaîtrait. Les écrans par
// horizon et par épisode n'ont pas d'axe du temps.
const periodeArchive = Generators.input(periodFilter({min: A.period.min, max: A.period.max,
  presets: [["10 ans", 10], [`Depuis ${A.period.min}`, null]],
  defaut: [A.period.max - 9, A.period.max], memoire: false}));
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
  SURTITRE ET CHAPEAU STATIQUES, rendus au build. Le titre de la page est GÉNÉRÉ juste
  dessous (format des pages de marché, 2026-12-14) : il dit le score, le statique dit ce
  que la page fait. Voir CLAUDE.md, « Texte statique : aucun chiffre, aucun état ».
-->

```js
// Le pictogramme de la page (charte d'illustration, journal 05) : décoratif.
import {picto, largeurEcran} from "./components/hm.js";
display(picto("passees", {taille: 64, classe: "hm-picto hm-picto-tete hm-picto-page"}));
```

# Le modèle face au réel

<div class="hm-page-une" hidden></div>

```js
// LE TITRE, depuis l'archive : l'erreur à six mois face à la naïve, puis le bon sens du
// marché à douze mois, dit en fréquence (« 3 fois sur 4 »).
function frequence(p) {
  for (const n of [2, 3, 4, 5, 10]) {
    const k = Math.round(p * n);
    if (k > 0 && k < n && Math.abs(k / n - p) <= 0.02) return `${k} fois sur ${n}`;
  }
  return `${nf0.format(p * 100)} % du temps`;
}
const H6 = RETRO.horizons.find((h) => h.horizon === 6);
const H12 = RETRO.horizons.find((h) => h.horizon === 12);
const pctT = (v) => `${v.toLocaleString("fr-FR", {minimumFractionDigits: 1, maximumFractionDigits: 1})} %`;
if (H6) display(html`<p class="hm-une">À six mois, le modèle se trompe de ${pctT(H6.mape)}
  en moyenne ; une prévision naïve, de ${pctT(H6.naive_mape)}.</p>`);
if (H12) display(html`<p class="hm-sous-une">À douze mois, il annonce le bon sens du marché
  ${frequence(H12.direction)}. Ces scores viennent de ${nf0.format(RETRO.n_vintages)}
  prévisions rejouées depuis 2009 ; l'archive publiée en direct est jugée plus bas.</p>`);
```

<p class="hm-lead-court">Une prévision qui n'est jamais vérifiée n'est qu'une opinion. Chaque
prévision de ventes publiée par ce site est enregistrée le jour de sa publication, avant que la
suite ne soit connue, puis confrontée aux chiffres réellement observés. Cette page publie
l'erreur du modèle horizon par horizon et épisode par épisode, face à une prévision naïve qui
recopie le dernier chiffre connu, y compris là où il a eu tort.</p>

<div id="hm-period-slot"></div>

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
      Plot.line(c.rows, {x: "date", y: "value", stroke: c.color, strokeWidth: 2}),
      Plot.dot([c.rows[0]], {x: "date", y: "value", r: 4, fill: c.color,
                             stroke: "white", strokeWidth: 2}),
    ]),
    spotChoix.length ? Plot.tip(spotChoix.flatMap((c) => c.rows), Plot.pointer({
      x: "date", y: "value", ...TIP, title: (r) => `Millésime ${r.nom}\n${fmtMonthFR(r.date)} : ${nf0.format(r.value)}`,
    })) : null,
    // Le réalisé passe DERNIER : il doit rester lisible par-dessus le nuage.
    Plot.line(reel, {x: "date", y: "value", stroke: donnees.realise, strokeWidth: 2}),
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
const spotInput = Inputs.select(choix.map((c) => c.key), {
  label: "Mois de la prévision (Ctrl/Cmd + clic pour en choisir plusieurs)",
  multiple: true, size: 5,
  format: (k) => {
    const c = choix.find((x) => x.key === k);
    return moisFR(c.vintage) + (c.kind === "archive" ? " (publiée en direct)" : "");
  },
});
// Repliée : plus de deux cents mois ne se lisent pas, ils se cherchent.
display(html`<details class="hm-howto"><summary>Mettre en avant une ou plusieurs prévisions passées</summary>${spotInput}</details>`);
```

```js
const spot = Generators.input(spotInput);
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

<div class="hm-caption">Chaque trait gris est une prévision à 18 mois produite à partir des seules
données connues à sa date ; le trait foncé est ce qui s'est passé. Le faisceau s'écarte du réel
au moment où les indicateurs doivent être prolongés : c'est là que vit l'incertitude.</div>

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
// L'ÉCRAN DES HORIZONS. Le titre suit `crossover_horizon` : à 1, le modèle bat la naïve
// dès le premier mois et la zone « fait moins bien » n'a rien à montrer.
const XO = A.crossover_horizon;
function courbeHorizon(w) {
  const plot = Plot.plot({
    width: w, height: 320, marginLeft: 44, marginRight: 70, marginBottom: 42,
    x: {label: "Mois après le dernier chiffre publié", ticks: [1, 3, 6, 9, 12, 15, 18], grid: false},
    y: {label: "Erreur moyenne (%)", grid: true, domain: [0, yMaxErr]},
    color: {domain: ["Notre modèle", A.naive_label], range: [donnees.prevision, donnees.comparaison]},
    marks: [
      // La zone où le modèle PERD, s'il y en a une : la masquer derrière un score moyen
      // reviendrait à vendre le modèle au-delà de son domaine.
      XO > 1 ? Plot.rect([{x1: 0.6, x2: XO - 0.4}], {
        x1: "x1", x2: "x2", y1: 0, y2: yMaxErr, fill: ui.border, fillOpacity: 0.55}) : null,
      XO > 1 ? Plot.text([{x: (0.6 + XO - 0.4) / 2, y: yMaxErr * 0.94}], {
        x: "x", y: "y", text: () => "le modèle\nfait moins bien", fill: ui.subtle,
        fontSize: 14, lineHeight: 1.2, textAnchor: "middle"}) : null,
      Plot.line(parHorizon, {x: "horizon", y: "valeur", stroke: "serie", strokeWidth: 2}),
      Plot.dot(parHorizon, {x: "horizon", y: "valeur", fill: "serie", r: 3}),
      // Étiquettes en bout de ligne : l'identité ne repose jamais sur la seule couleur.
      Plot.text(finLignes, {x: "horizon", y: "valeur", text: (r) => ` ${nf1.format(r.valeur)} %`,
                            fill: "serie", textAnchor: "start", dx: 6, fontWeight: 400}),
      Plot.crosshairX(parHorizon, {x: "horizon", y: "valeur", color: ui.subtle}),
      Plot.tip(parHorizon, Plot.pointerX({
        x: "horizon", y: "valeur", ...TIP,
        title: (r) => `${r.horizon} mois\n${r.serie} : ${nf1.format(r.valeur)} % d'erreur`,
      })),
    ],
  });
  plot.setAttribute("role", "img");
  plot.setAttribute("aria-label", "Erreur moyenne du modèle et d'une prévision naïve selon l'horizon");
  return withCsvExport(plot, parHorizon, "previsions-passees-erreur-par-horizon");
}
const titreHorizon = !XO ? "Le modèle ne bat la prévision naïve à aucun horizon."
  : XO <= 1 ? "Le modèle bat la prévision naïve à tous les horizons, du premier au dix-huitième mois."
  : `Le modèle bat la prévision naïve à partir de ${XO} mois.`;
display(html`<section class="hm-ecran">
  <div><h2 class="hm-ecran-titre">${titreHorizon}</h2>
    <p>La référence est la prévision la plus paresseuse qui soit : « le marché restera là où
    il est aujourd'hui ». Un modèle qui ne la bat pas ne mérite pas d'être publié. L'écart se
    creuse avec la distance : à court terme, un cumul de douze mois bouge peu.${INFO ? html` Au-delà
    de ${INFO} mois, la projection ne bouge plus : c'est un niveau qu'il faut lire, pas un
    chemin mois par mois.` : ""}</p>
    <a class="hm-lien-fort" href="#aller-plus-loin">Les mêmes chiffres en tableau →</a></div>
  <figure>${courbeHorizon(largeurEcran(width))}
    <figcaption>${legendStatic([{name: "Notre modèle", color: donnees.prevision}, {name: A.naive_label, color: donnees.comparaison}])}
      Écart au réalisé, en %, sur tous les millésimes rétro-simulés depuis 2009</figcaption></figure>
</section>`);
```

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
// L'ÉCRAN DES ÉPISODES : le pendant des horizons, « dans quelles conditions ». Le titre
// nomme les épisodes perdants depuis le tableau, jamais en texte statique : ils changent
// avec les données.
function courbeEpisodes(w) {
  // Les années seules en libellé (le nom de l'épisode est dans la vignette) : en colonne,
  // les noms complets étaient coupés.
  const lib = (e) => e.label.split(" · ")[0];
  const plot = Plot.plot({
    width: w, height: 42 + EP.length * 38, marginLeft: 64, marginRight: 64, marginTop: 10,
    x: {label: "Erreur moyenne (%)", grid: true, ticks: 4, domain: [0, Math.max(...EP.map((e) => e.naive_mape)) * 1.1]},
    y: {label: null, domain: EP.map(lib)},
    marks: [
      Plot.ruleY(EP, {y: lib, x1: "mape", x2: "naive_mape", stroke: ui.border, strokeWidth: 2}),
      Plot.dot(EP, {y: lib, x: "naive_mape", fill: donnees.comparaison, r: 5.5}),
      Plot.dot(EP, {y: lib, x: "mape", fill: donnees.prevision, r: 5.5}),
      // L'erreur ÉVITÉE est positive quand le modèle fait mieux (« +42 % ») ; jamais de
      // zéro signé : « égalité ».
      Plot.text(EP, {y: lib, x: (e) => Math.max(e.mape, e.naive_mape), dx: 12, textAnchor: "start",
                     text: (e) => (Math.abs(e.skill) < 0.01 ? "égalité"
                       : e.skill > 0 ? `+${nf0.format(e.skill * 100)} %` : "perd"),
                     fill: (e) => (Math.abs(e.skill) < 0.01 ? ui.subtle
                       : e.skill > 0 ? delta.positive : delta.negative), fontWeight: 600}),
      Plot.tip(EP, Plot.pointer({
        y: lib, x: "mape", ...TIP,
        title: (e) => `${e.label}\n${e.vintages} millésimes\nModèle : ${nf1.format(e.mape)} %\nNaïve : ${nf1.format(e.naive_mape)} %\nBon sens : ${nf0.format(e.direction * 100)} %`,
      })),
    ],
  });
  plot.setAttribute("role", "img");
  plot.setAttribute("aria-label", "Erreur du modèle et d'une prévision naïve selon l'épisode de marché");
  return plot;
}
const nomEp = (e) => e.label.split(" · ")[0];
const titreEpisodes = EP_PERDANTS.length
  ? `Le modèle fait moins bien que la naïve en ${EP_PERDANTS.map(nomEp).join(", ").replace(/, ([^,]*)$/, " et $1")}.`
  : "Le modèle fait au moins aussi bien que la naïve dans chaque épisode.";
if (EP.length) display(html`<section class="hm-ecran">
  <div><h2 class="hm-ecran-titre">${titreEpisodes}</h2>
    <p>Ce modèle est piloté par les taux : il excelle quand ce sont eux qui font le marché, et
    décroche quand c'est autre chose (rationnement bancaire, confiance, fermeture des études
    notariales, rebond plus fort que ce que les taux expliquent). Publier la ventilation, c'est
    publier son domaine de validité plutôt que sa meilleure année.${
      EP_EN_COURS && EP_PERDANTS.includes(EP_EN_COURS)
        ? html` L'épisode en cours en fait partie : le modèle y annonce le bon sens
          ${nf0.format(EP_EN_COURS.direction * 100)} % du temps, sur ${EP_EN_COURS.vintages} millésimes seulement.`
        : ""}</p>
    <a class="hm-lien-fort" href="#aller-plus-loin">Le détail par épisode →</a></div>
  <figure>${courbeEpisodes(largeurEcran(width))}
    <figcaption>${legendStatic([{name: "Notre modèle", color: donnees.prevision}, {name: A.naive_label, color: donnees.comparaison}])}
      À droite, l'erreur évitée · millésimes rétro-simulés</figcaption></figure>
</section>`);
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
```

```js
// L'ÉCRAN DE L'ARCHIVE EN DIRECT : le bilan des mois déjà jugés, première passe de chaque
// millésime seulement (page_archive._premiere_passe), ou la date de la première échéance.
const premierEcheance = A.current ? fmtMonthFR(new Date(A.current.points[0].date)) : null;
const titreDirect = LIVE_BILAN
  ? `En direct, sur ${nf0.format(LIVE_BILAN.n)} mois déjà jugés, le modèle s'est trompé de ${pctT(LIVE_BILAN.mape)}, la naïve de ${pctT(LIVE_BILAN.naive)}.`
  : premierEcheance ? `La première prévision publiée sera jugeable en ${premierEcheance}.`
  : "Aucune prévision publiée n'est encore jugeable.";
const ligneChiffre = (label, valeur, note) => html`<div class="hm-prix-ligne"><span>${label}</span>
  <span><b>${valeur}</b> <small>${note}</small></span></div>`;
display(html`<section class="hm-ecran">
  <div><h2 class="hm-ecran-titre">${titreDirect}</h2>
    <p>L'archive ne peut enregistrer que l'avenir : elle a commencé le jour de sa mise en
    service, et chaque semaine ajoute au plus une prévision, seulement si le modèle a changé
    d'avis. Les rétro-simulations montrent ce que la méthode aurait dit ; elles ne remplacent
    pas une promesse tenue.${LIVE_BILAN && LIVE_BILAN.mape > LIVE_BILAN.naive ? html` Les
    prévisions publiées avant le 12 décembre 2026 partaient du modèle complet dès le premier
    mois ; depuis, elles partent d'un modèle sans intentions d'achat, plus juste à court terme
    sur les rétro-simulations.` : ""}</p></div>
  <figure><div class="hm-prix-lignes">
    ${ligneChiffre("Prévisions publiées", nf0.format(LIVE.n_vintages), LIVE.n_vintages ? `depuis ${moisFR(LIVE.first_vintage)}` : "aucune pour l'instant")}
    ${ligneChiffre("Mois déjà jugés", nf0.format(LIVE.n_evaluated), LIVE_BILAN ? `horizons de 1 à ${LIVE_BILAN.hMax} mois` : "confrontés au réalisé")}
    ${ligneChiffre("Millésimes rétro-simulés", nf0.format(RETRO.n_vintages), `${nf0.format(RETRO.n_evaluated)} mois jugés`)}
  </div>
  <figcaption>${A.current ? html`Prévision en cours, enregistrée le ${jourFR(A.current.run_date)} sur
    les données arrêtées à ${A.current.vintage_label} : de ${nf0.format(A.current.points[0].predicted)}
    ventes en ${fmtMonthFR(new Date(A.current.points[0].date))} à
    ${nf0.format(A.current.points.at(-1).predicted)} en ${fmtMonthFR(new Date(A.current.points.at(-1).date))}.`
    : "Aucune prévision en direct enregistrée pour l'instant."}</figcaption></figure>
</section>`);
```

<h2 class="hm-ecran-titre" id="d-autres-modeles-juges-de-la-meme-facon">D'autres modèles, jugés de la même façon</h2>

```js
// LA CONCLUSION D'ABORD : ce qui est publié, et pourquoi (phrase générée par
// page_archive._statut). L'archive EN DIRECT de Holt-Winters a aussi sa phrase générée.
if (A.comparaison) display(html`<p class="hm-enbref">${A.comparaison.statut}</p>`);
if (A.holt_winters_direct) display(html`<p class="hm-caption">${A.holt_winters_direct.phrase}</p>`);
```

Les mêmes millésimes ont été rejoués avec d'autres méthodes : la référence naïve, un lissage
exponentiel saisonnier, un modèle de fondation pour séries temporelles, et la moyenne du modèle
publié et de ce dernier. Même troncature des données, même réalisé, mêmes plages d'horizon. Ce
sont des rétro-simulations, pas des prévisions publiées à leur date.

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
if (CMP) display(html`<div class="hm-meta">Mesuré le ${jourFR(CMP.mesure_le)} sur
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

## Aller plus loin

<div class="hm-replis">

<details>
<summary>Ce que chaque méthode annonçait, à la date de votre choix</summary>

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
      Plot.line(reelFenetre, {x: "date", y: "value", stroke: donnees.realise, strokeWidth: 2}),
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

</details>

<details>
<summary>L'erreur par horizon, en tableau</summary>

```js
// Le tableau est monté en JS pour la même raison que la légende, aggravée d'un cas propre
// aux tables : un `<observablehq-loading>` posé dans un `<tbody>` écrit en HTML brut est
// éjecté hors de la table par l'analyseur HTML, et les lignes atterrissent avant elle.
//
// Il existe parce qu'un graphique n'est pas lisible par tout le monde : les mêmes chiffres
// doivent être disponibles sous une forme qu'un lecteur d'écran parcourt.
display(html`  <div class="hm-scroller">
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
  </div>`);
```

</details>

<details>
<summary>L'erreur par épisode de marché, en tableau</summary>

```js
if (EP.length) display(html`  <div class="hm-scroller">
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
  </div>`);
```

</details>

<details>
<summary>Comment lire cette page, et pourquoi deux natures de prévisions</summary>

<div class="hm-caption">${enParagraphes(A.how_to_read)}</div>

</details>

<details>
<summary>Les mots de cette page</summary>

**Horizon.** Le nombre de mois qui séparent le dernier chiffre publié du mois prévu. Toutes
les distances de cette page se comptent ainsi.

**Prévision naïve.** La prévision la plus simple possible, qui recopie le dernier chiffre
connu : « le marché restera où il est ». C'est la référence que le modèle doit battre.

**Erreur évitée.** La part de l'erreur de la prévision naïve que le modèle évite. Positive,
le modèle fait mieux ; « perd » quand il fait moins bien.

**Rétro-simulation, millésime.** On rejoue le modèle comme si l'on était à une date
passée, en ne lui donnant que les données connues ce jour-là ; chaque date de départ est un
millésime.

</details>

</div>

<div class="hm-meta">La prévision en cours : <a href="/previsions">sa page</a> · comment elle est fabriquée et les variantes essayées : <a href="/methode-prevision">la méthode</a> · les sources : <a href="/a-propos">À propos</a>.</div>
