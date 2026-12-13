---
title: Méthode de la prévision
toc: true
---

```js
import {multiLine, cardGrid, kpiCard, legendStatic, withCsvExport, filterYears, cadreGraphique, dernierPoint, nf0, nf1, fmtMonthFR, Plot, TIP} from "./components/hm.js";
import {series, donnees, ui, delta} from "./components/theme.js";
import {periodFilter} from "./components/period.js";
import {computeScenario} from "./components/api.js";
```

```js
// Le modèle est réajusté chaque semaine par web_export.py (via api.engine, sans Flask —
// voir docs/journal/03-api-http.md) et publié ici comme les cinq premières pages : plus de
// serveur à joindre pour un visiteur. Ce qui restait interactif sans recalcul serveur l'est
// resté : la courbe de sensibilité est pré-calculée pour les 3 prédicteurs (le curseur ne
// fait plus qu'y lire un point), et le panneau de scénarios applique en JS la même formule
// fermée que `forecast.scenario` (voir computeScenario, components/api.js) — huit
// multiplications, pas de quoi justifier un aller-retour réseau.
const data = await FileAttachment("./data/previsions.json").json();
const R = data.available ? data.rate : null;
const T = data.available ? data.transactions : null;
const P = data.available ? data.projection : null;
const V = data.available ? data.verdict : null;
const B = data.available ? data.benchmark : null;
const BB = data.available ? (data.benchmark_bpce ?? null) : null;
const RG = data.available ? (data.regime ?? null) : null;
const B2 = data.available ? data.benchmark_taux : null;
const pct = (v) => nf1.format(v * 100) + " %";
// La comparaison des modèles vit dans archive.json (page « Le modèle face au réel ») ;
// cette page n'en lit que la phrase de statut. Elle était sur la page Prévision, trop
// technique pour une page grand public.
const CMP = (await FileAttachment("./data/archive.json").json()).comparaison ?? null;
const moisIso = (iso) => fmtMonthFR(new Date(String(iso).slice(0, 10) + "T00:00:00Z"));
const plusMois = (iso, n) => {
  const t = new Date(String(iso).slice(0, 10) + "T00:00:00Z");
  t.setUTCMonth(t.getUTCMonth() + n);
  return t;
};
const dernierMois = data.available ? data.health.transactions_last_month : null;
// « 75 % » se dit « 3 fois sur 4 » quand la fraction simple tombe juste (à 2 points près).
function frequence(p) {
  for (const d of [2, 3, 4, 5, 10]) {
    const n = Math.round(p * d);
    if (n > 0 && n < d && Math.abs(n / d - p) <= 0.02) return `${n} fois sur ${d}`;
  }
  return `${nf0.format(p * 100)} % du temps`;
}
// Le régime de taux courant, comparé à la moyenne SUR LA MÊME BASE : le bon sens à
// l'horizon du verdict, et l'erreur évitée tous horizons. Partagé par la phrase-clé de la
// section 4 et par l'encadré du régime, pour qu'ils ne puissent pas se contredire.
function lectureRegime() {
  if (!RG || !V) return null;
  const dir = RG.direction_horizon ?? RG.direction;
  const dirTous = RG.direction_horizon_tous ?? V.reliability?.direction ?? null;
  const ecarts = [dirTous == null ? 0 : (dir - dirTous) * 100,
                  RG.skill_pct_tous == null ? 0 : RG.skill_pct - RG.skill_pct_tous];
  return ecarts.every((e) => e >= 1) ? "plus favorable que d'habitude"
    : ecarts.every((e) => e <= -1) ? "moins favorable que d'habitude"
    : "proche de la moyenne";
}
```

```js
// La frise de période, comme sur les autres onglets. Elle ne rogne que l'AFFICHAGE de
// l'historique : rien n'est recalculé, le modèle reste ajusté sur toute la profondeur
// disponible — un modèle réestimé au gré d'un curseur ne serait plus celui que l'archive
// des prévisions passées a jugé.
const periode = Generators.input(periodFilter({
  min: data.period.min, max: data.period.max,
  note: "Rogne l'historique affiché. Les projections, postérieures au dernier mois publié, restent visibles.",
}));
```

```js
// Deux façons de rogner, et la distinction n'est pas cosmétique. `histo` applique la frise
// entière aux séries observées. `depuis` n'applique QUE la borne basse, et sert aux séries
// PROJETÉES : elles sont postérieures au dernier mois publié, donc au maximum de la frise,
// et la borne haute les ferait disparaître dès qu'on touche au curseur — c'est-à-dire
// masquer la prévision sur une page de prévision.
const histo = (rows, field = "date") => filterYears(rows, periode, field);
const depuis = (rows, field = "date") => {
  const lo = Math.min(periode[0], periode[1]);
  return rows.filter((r) => +String(r[field]).slice(0, 4) >= lo);
};
```

# Méthode de la prévision

<!--
  CHAPEAU STATIQUE, rendu au build — voir CLAUDE.md, « Texte statique : aucun chiffre, aucun état ».
  Page créée le 2026-10-17 en scindant /previsions ; réordonnée le 2026-10-20 dans l'ordre
  du modèle lui-même (schéma, étage 1, étage 2, projection, fiabilité), avec ce que la page
  Prévision a cédé en devenant grand public : les bandes d'indicateurs, le régime de
  taux, le statut de la comparaison des modèles, le détail du repère FNAIM.
-->

Cette page explique comment est fabriquée la [prévision des ventes de logements
anciens](/previsions), et pourquoi elle se lit avec précaution à certains horizons.
Prévoir des transactions immobilières revient à prévoir une demande, et ce site le fait avec
les méthodes de la planification : un modèle à deux étages, mis à l'épreuve sur des données
qu'il n'a pas vues, publié avec ses limites.

L'illustration ci-dessous résume le modèle, étape par étape. Le premier étage relie le taux
du crédit immobilier aux taux d'emprunt de l'État, avec le délai que les banques mettent à le
répercuter ; le second relie les ventes de logements anciens à ce taux de crédit, à l'envie
d'acheter des ménages et au chômage, chacun avec son propre délai. Viennent ensuite la
fiabilité mesurée, puis le détail équation par équation pour qui veut vérifier. Les idées
essayées puis écartées sont publiées en fin de page.

<div class="hm-methode"></div>

```js
// LE MODÈLE EN COUCHES (maquette « Accueil et méthode, avant et après », validée le
// 2026-12-13). Remplace le schéma en boîtes : trois feuilles empilées en perspective, chacune
// porte les VRAIES courbes de son étage (crédit ; intentions d'achat et chômage ; ventes
// avec la projection et sa fourchette), et l'étape dépliée à gauche met sa feuille en avant.
// Même axe de temps sur les trois : la profondeur de la feuille porte la valeur. Les délais
// viennent des données (recherchés, pas fixés), comme dans l'ancien schéma.
const delai = (k) => (k ? `${k} mois` : "sans délai");
function feuilles() {
  if (!(R && T && P)) return null;
  const d = (x) => +new Date(String(x).slice(0, 10) + "T00:00:00Z");
  const t0 = d(T.series[0].date), t1 = d(P.series[P.series.length - 1].date);
  const ux = (x) => Math.max(0, Math.min(1, (d(x) - t0) / (t1 - t0)));
  const echelle = (vals) => {
    const lo = Math.min(...vals), hi = Math.max(...vals), m = (hi - lo) * 0.08 || 1;
    return (v) => (v - lo + m) / (hi - lo + 2 * m);
  };
  const ligne = (pts, uy) => pts.map(([x, v]) => `${ux(x).toFixed(4)},${uy(v).toFixed(4)}`).join(" ");
  const dans = (pts) => pts.filter(([x]) => d(x) >= t0);
  const credit = dans(R.series.filter((r) => r.observed != null).map((r) => [r.date, r.observed]));
  const yc = echelle(credit.map(([, v]) => v));
  // Les intentions d'achat sont très bruitées d'un mois à l'autre : moyenne sur six mois,
  // pour le dessin seulement (la légende le dit).
  const brut = donneesSerie("intentions");
  const lisse = brut.map(([x], i) => [x, brut.slice(Math.max(0, i - 5), i + 1).reduce((a, [, v]) => a + v, 0) / Math.min(i + 1, 6)]);
  const intent = dans(lisse);
  const chom = dans(donneesSerie("unemployment"));
  const yi = echelle(intent.map(([, v]) => v)), yu = echelle(chom.map(([, v]) => v));
  const ventes = T.series.filter((r) => r.observed != null).map((r) => [r.date, r.observed]);
  const prev = [[T.series[T.series.length - 1].date, T.series[T.series.length - 1].observed],
    ...P.series.map((r) => [r.date, r.predicted])];
  const yv = echelle([...ventes.map(([, v]) => v), ...P.series.map((r) => r.lo), ...P.series.map((r) => r.hi)]);
  const bande = [...P.series.map((r) => `${ux(r.date).toFixed(4)},${yv(r.hi).toFixed(4)}`),
    ...[...P.series].reverse().map((r) => `${ux(r.date).toFixed(4)},${yv(r.lo).toFixed(4)}`)].join(" ");
  return [
    {nom: "Taux du crédit immobilier", lignes: [{p: ligne(credit, yc), c: "ink"}]},
    {nom: "Intentions d'achat et chômage", lignes: [{p: ligne(intent, yi), c: "bleu"}, {p: ligne(chom, yu), c: "gris"}]},
    {nom: "Ventes de logements anciens", lignes: [{p: ligne(ventes, yv), c: "ink"}], prev: ligne(prev, yv), bande},
  ];
}
function donneesSerie(cle) {
  return (data.lag_sensitivity?.[cle]?.predictor_series ?? []).map((r) => [r.date, r.value]);
}
const FEUILLES = feuilles();
const ETAPES = FEUILLES ? [
  {titre: "Le crédit", sous: `OAT 10 ans, avance de ${delai(R.lag)}`, feuilles: [0],
   texte: `Le taux des emprunts de l'État à dix ans bouge d'abord ; le taux du crédit immobilier suit, avec le délai que les banques mettent à le répercuter (${delai(R.lag)}). C'est ce qui rend une partie du crédit connue à l'avance.`},
  {titre: "Les ventes", sous: "Crédit, intentions d'achat, chômage", feuilles: [1, 2],
   texte: `Les ventes de logements anciens sont reliées à trois indicateurs, chacun avec son délai : le taux du crédit (${delai(T.lags.kr)}), les intentions d'achat des ménages (${delai(T.lags.ki)}) et le chômage (${delai(T.lags.kc)}).`},
  {titre: "La projection", sous: "Recalée sur le dernier chiffre", feuilles: [2],
   texte: "Au-delà des derniers chiffres publiés, chaque indicateur est maintenu à sa dernière valeur. La projection part du dernier chiffre de ventes observé et glisse vers l'équation complète."},
  {titre: "Jusqu'où se fier", sous: "Rejoué sur le passé", feuilles: [2],
   texte: "Chaque prévision est rejouée comme si elle avait été faite à l'époque, puis comparée au réel et à une référence naïve : la section suivante donne ce que cela vaut."},
] : null;
```

```js
// Le dessin et l'accordéon vivent dans UN seul nœud : l'ouverture d'une étape met en avant
// ses feuilles sans état partagé entre cellules. Sans JavaScript, le texte des étapes reste
// lisible (details) et le dessin montre les trois feuilles à égalité.
function couches() {
  if (!FEUILLES) return html`<span></span>`;
  const W = 360, DX = 110, DY = 96, PAS = 150, X0 = 20, Y0 = 14;
  const matrice = (i) => `matrix(${W} 0 ${DX} ${-DY} ${X0} ${Y0 + i * PAS + DY})`;
  const sheet = (i) => `M${X0},${Y0 + i * PAS + DY} h${W} l${DX},${-DY} h${-W} z`;
  const couleur = {ink: donnees.realise, bleu: series.blue, gris: ui.greyLine};
  const dessin = svg`<svg viewBox="0 0 ${X0 + W + DX + 10} ${Y0 + 2 * PAS + DY + 34}" class="hm-couches-svg" role="img"
      aria-label="Trois feuilles empilées en perspective : le taux du crédit immobilier, les intentions d'achat et le chômage, puis les ventes de logements anciens avec leur prévision.">
    <g stroke="${ui.subtle}" stroke-dasharray="3 4" fill="none" opacity="0.7">
      <path d="M${X0},${Y0 + DY} V${Y0 + 2 * PAS + DY}"></path>
      <path d="M${X0 + W + DX},${Y0} V${Y0 + 2 * PAS}"></path>
      <path d="M${X0 + W},${Y0 + DY} V${Y0 + 2 * PAS + DY}"></path></g>
    ${FEUILLES.map((f, i) => svg`<g class="hm-feuille" data-i="${i}">
      <path d="${sheet(i)}" class="hm-feuille-fond"></path>
      <g transform="${matrice(i)}" fill="none" stroke-linejoin="round">
        ${f.bande ? svg`<polygon points="${f.bande}" fill="${donnees.prevision}" fill-opacity="0.16" stroke="none"></polygon>` : ""}
        ${f.lignes.map((l) => svg`<polyline points="${l.p}" stroke="${couleur[l.c]}" stroke-width="2" vector-effect="non-scaling-stroke"></polyline>`)}
        ${f.prev ? svg`<polyline points="${f.prev}" stroke="${donnees.prevision}" stroke-width="2.4" stroke-dasharray="5 4" vector-effect="non-scaling-stroke"></polyline>` : ""}
      </g>
      <text x="${X0}" y="${Y0 + i * PAS + DY + 18}" class="hm-feuille-nom">${f.nom}</text>
    </g>`)}
  </svg>`;
  const racine = html`<div class="hm-couches">
    <div class="hm-couches-etapes">${ETAPES.map((e, i) => html`<details data-i="${i}" open=${i === 1}>
      <summary><span class="hm-etape-titre">${i + 1}. ${e.titre}</span><span class="hm-etape-sous">${e.sous}</span></summary>
      <p>${e.texte}</p></details>`)}</div>
    <figure class="hm-couches-fig">${dessin}
      <figcaption class="hm-figure-source">Courbes réelles du modèle, même axe de temps sur les trois feuilles (intentions d'achat lissées sur six mois pour le dessin) · délais recherchés sur les données, réestimés chaque semaine</figcaption></figure>
  </div>`;
  const mettre = () => {
    const ouvert = racine.querySelector("details[open]");
    const actives = ouvert ? ETAPES[+ouvert.dataset.i].feuilles : [0, 1, 2];
    racine.querySelectorAll(".hm-feuille").forEach((g) => g.classList.toggle("hm-feuille--eteinte", !actives.includes(+g.dataset.i)));
  };
  racine.querySelectorAll("details").forEach((det) => det.addEventListener("toggle", () => {
    if (det.open) racine.querySelectorAll("details").forEach((o) => { if (o !== det) o.open = false; });
    mettre();
  }));
  mettre();
  return racine;
}
display(couches());
```

## Quelle fiabilité ?

<div class="hm-caption">Chaque prévision depuis 2009 est recalculée avec les seules données
connues à l'époque, puis comparée au réel et à une prévision naïve qui recopie le dernier
chiffre. Plus la barre est courte, mieux c'est.</div>

```js
// FIABILITÉ EN BARRES (maquette du 2026-12-13) : l'erreur moyenne du modèle et celle de la
// prévision naïve, plage d'horizon par plage, lues dans `horizon_blocks` — les mêmes chiffres
// que le tableau de la section « Ce qu'on a essayé ». Une barre par mesure, sur une échelle
// commune à toutes les plages, pour que la lecture soit directe.
if (data.horizon_blocks && data.horizon_blocks.length) {
  const max = Math.max(...data.horizon_blocks.flatMap((b) => [b.mape, b.naive_mape]));
  const rel = V?.reliability;
  display(html`<div class="hm-barres" role="group" aria-label="Erreur moyenne du modèle et de la prévision naïve, par plage d'horizon">
    ${data.horizon_blocks.map((b) => html`<div class="hm-barres-plage">
      <div class="hm-barres-nom">${b.bloc} mois devant</div>
      <div class="hm-barres-ligne"><span>Le modèle</span><span class="hm-barres-piste"><span class="hm-barreh hm-barreh--modele" style="width: ${b.mape / max * 100}%"></span></span><b>${nf1.format(b.mape)} %</b></div>
      <div class="hm-barres-ligne"><span>Prévision naïve</span><span class="hm-barres-piste"><span class="hm-barreh hm-barreh--naive" style="width: ${b.naive_mape / max * 100}%"></span></span><b>${nf1.format(b.naive_mape)} %</b></div>
    </div>`)}
  </div>`);
  if (rel) display(html`<p class="hm-caption">À l'échéance du verdict en cours (${V.target_month}),
    l'erreur moyenne est de ${nf1.format(rel.mape)} %, contre ${nf1.format(rel.naive_mape)} %
    pour la prévision naïve. <a href="/previsions-passees">Le modèle face au réel</a>.</p>`);
}
```

## D'où vient le chiffre du moment

```js
// La phrase vient de `verdict.deux_lectures`, générée côté export : ce que disent les
// indicateurs seuls, puis ce que suppose en plus la résorption de l'écart actuel.
if (V?.deux_lectures) display(html`<div class="hm-note"><p>${V.deux_lectures}</p></div>`);
```

## Le détail, équation par équation

<div class="hm-caption">Ce qui suit est le détail : mots utilisés, équations, délais retenus,
projection et contrôles. Le sommaire de droite en donne le plan ; les idées écartées sont en
fin de page.</div>

<details class="hm-howto">
  <summary>Les mots de cette page</summary>
  <div class="hm-caption">

**Horizon.** Le nombre de mois qui séparent le dernier chiffre publié du mois prévu. Les
ventes paraissent avec quelques mois de retard : un horizon de huit mois peut donc viser un
mois situé six mois devant vous.

**Prévision naïve.** La prévision la plus simple possible, qui recopie le dernier chiffre
connu : « le marché restera où il est ». C'est la référence que le modèle doit battre pour
mériter d'être publié.

**Erreur évitée.** La part de l'erreur de la prévision naïve que le modèle évite. Positive,
le modèle fait mieux ; négative, il fait moins bien.

**Bon sens.** La part des prévisions qui ont annoncé le bon sens du marché, hausse ou
baisse, par rapport au dernier chiffre connu.

**Rétro-simulation, millésime.** On rejoue le modèle comme si l'on était à une date
passée, en ne lui donnant que les données connues ce jour-là ; chaque date de départ est un
millésime. On compare ensuite à ce qui s'est réellement passé.

**Recalage.** La correction qui fait partir la projection du dernier chiffre observé
plutôt que du niveau que l'équation reconstruit.

**Fourchette probable.** La zone où sont tombées huit réalisations sur dix lors des
prévisions passées faites à la même distance.

  </div>
</details>

<details class="hm-howto">
  <summary>Le report à plat des indicateurs, et pourquoi ni le neuf ni la rénovation</summary>
  <div class="hm-caption">

**Le report à plat des indicateurs.** Chacun n'est publié que jusqu'à un certain mois ;
au-delà, la projection le maintient à sa dernière valeur connue. C'est l'hypothèse la plus
simple, et la seule qui n'invente rien — la substituer par les anticipations de marché a été
mesuré, puis écarté (voir la dernière section). Les trois ne s'épuisent pas ensemble : celui
qui a le plus long décalage nourrit encore la trajectoire bien après que les autres sont
figés, et la page publie pour chacun jusqu'à quel mois il reste une valeur réellement
observée.

**Pourquoi ni le neuf ni la rénovation.** Le lien entre les permis de construire et les
mises en chantier a été mesuré puis écarté faute d'avance réelle, et aucune série de volume
publiée ne permet aujourd'hui de modéliser la rénovation. Le marché de l'ancien décrit la
santé de la demande de logement en général : c'est à ce titre qu'il éclaire les autres, pas
comme un substitut.

**Les prévisions déjà publiées** sont archivées et confrontées au réel sur leur propre page,
horizon par horizon et épisode par épisode.

  </div>
</details>

```js
if (data.available) display(html`<div class="hm-caption">Dernier chiffre publié :
    ${moisIso(dernierMois)} · l'illustration hors échantillon de la section 2 est entraînée
    jusqu'en ${moisIso(data.health.forecast_split)}.</div>`);
else display(html`<div class="hm-api-offline">
  <div class="hm-api-offline-title">Modèle non calibré à la dernière publication</div>
  <p>${data.reason}</p>
  <p>En attendant, <a href="/synthese">la synthèse du marché</a> et les pages de détail
  restent complètes.</p>
</div>`);
```

<div id="hm-period-slot"></div>

## 1. Le taux de crédit : ce que l'OAT 10 ans détermine d'avance

```js
// EN BREF — chaque section de cette page ouvre sur la phrase à retenir ; le détail suit
// pour qui veut vérifier. La page faisait près de dix écrans sans un seul résumé.
if (R) {
  const derObs = R.series.filter((r) => r.observed != null).at(-1);
  const derProj = R.projected?.at(-1);
  display(html`<p class="hm-enbref">En bref : le taux du crédit suit les taux d'emprunt de
    l'État à 10 ans avec environ ${R.lag} mois de retard, et en répercute à peu près
    ${nf0.format(R.coefficients.oat * 100)} %.${derProj && derObs ? html` Les taux déjà publiés
    fixent donc le taux du crédit jusqu'en ${moisIso(derProj.date)} : environ
    ${nf1.format(derProj.rate)} %, contre ${nf1.format(derObs.observed)} % en
    ${moisIso(derObs.date)}.` : ""}</p>`);
}
```

Le crédit immobilier français est à taux fixe, et les banques publient des barèmes qu'elles
lissent : leur réaction aux taux de marché n'est pas immédiate. Le modèle **mesure ce délai**
au lieu de le supposer — et c'est ce qui lui donne son intérêt, puisque les taux de marché
déjà publiés déterminent alors le taux de crédit des mois à venir.

```js
// LÉGENDE STATIQUE. Le graphique porte trois courbes dont deux se ressemblent beaucoup, et
// les étiquettes de fin de ligne donnaient la valeur sans jamais dire l'identité : rien
// n'indiquait laquelle était l'observé. Statique et non cliquable, contrairement aux
// légendes de « Marché du neuf » : à trois séries dont une projection, masquer l'une ne
// sert à rien — la comparaison EST le propos de ce graphique.
const legendeTaux = R ? [
  {name: "Taux réellement pratiqué", color: donnees.realise},
  {name: `Sortie brute du modèle (OAT décalée de ${R.lag} mois)`,
   color: series.blue, dash: true},
  ...(R.projected.length
      ? [{name: "Ce que nous publions : brut recalé sur le dernier taux connu",
          color: donnees.prevision, dash: true}]
      : []),
  ...(B2 ? [{name: `Anticipation ${B2.source} (${B2.horizon})`, color: series.violet}] : []),
] : [];
```

```js
const tauxPlot = () => {
  // La courbe BRUTE est tracée d'un seul tenant, ajustement puis mois à venir. Elle
  // s'arrêtait auparavant au dernier mois observé et la projection repartait 0,5 pt plus
  // bas, sans que rien n'explique le saut : deux fragments du MÊME modèle, calculés sur des
  // bases différentes, que personne ne pouvait interpréter. Continue, elle rend l'écart
  // avec la courbe publiée lisible — cet écart EST le biais de niveau qu'on corrige.
  // `publie` est transporté jusqu'ici, sans quoi la vignette de survol ne peut pas montrer
  // la valeur verte : les mois projetés ne portaient que la sortie brute, et le lecteur
  // survolait la courbe publiée sans jamais pouvoir en lire le chiffre.
  const rows = histo(R.series).concat(
    depuis(R.projected).map((d) => ({date: d.date, observed: null,
                                     modelled: d.modelled, publie: d.rate})));
  const proj = depuis(R.projected).map((d) => ({date: d.date, value: d.rate}));
  return cadreGraphique({
    titre: "Taux du crédit habitat : observé, modélisé et publié",
    sousTitre: "Taux moyen toutes durées, en % · France",
    dernier: `${dernierPoint(histo(R.series), {value: "observed"})} (observé)`,
    legende: legendStatic(legendeTaux),
    source: "BCE (taux des nouveaux crédits à l'habitat, OAT 10 ans) ; modèle du site",
    children: withCsvExport(Plot.plot({
    height: 300, marginLeft: 54, marginRight: 78, marginBottom: 34,
    x: {type: "utc", label: null},
    y: {label: "Taux (%)", grid: true, zero: false, tickFormat: (v) => nf1.format(v) + " %"},
    marks: [
      Plot.lineY(rows, {x: (d) => new Date(d.date), y: "modelled", stroke: series.blue,
                        strokeWidth: 2.2, strokeDasharray: "6 4"}),
      Plot.lineY(rows, {x: (d) => new Date(d.date), y: "observed", stroke: donnees.realise,
                        strokeWidth: 2.4}),
      proj.length ? Plot.lineY(proj, {x: (d) => new Date(d.date), y: "value",
                                      stroke: donnees.prevision, strokeWidth: 2.4,
                                      strokeDasharray: "3 3"}) : null,
      proj.length ? Plot.dot(proj.slice(-1), {x: (d) => new Date(d.date), y: "value",
                                              fill: donnees.prevision, r: 4.5, stroke: "white",
                                              strokeWidth: 2}) : null,
      proj.length ? Plot.text(proj.slice(-1), {x: (d) => new Date(d.date), y: "value",
                    text: (d) => " " + nf1.format(d.value) + " %", fill: donnees.prevision,
                    textAnchor: "start", dx: 6, dy: -10, fontWeight: 700}) : null,
      // LE REPÈRE ANALYSTE, posé à sa date. Un point isolé et non un prolongement de
      // courbe : son horizon (fin 2027) est bien au-delà du dernier mois que nos taux de
      // marché publiés déterminent (janvier 2027), et tracer un trait entre les deux
      // suggérerait une trajectoire que ni eux ni nous ne publions. L'espace vide entre le
      // dernier point vert et ce repère EST l'information — il montre que les deux
      // prévisions ne portent pas sur le même moment.
      B2 && depuis([B2]).length ? Plot.dot([B2], {x: (d) => new Date(d.date), y: "valeur",
                    fill: series.violet, r: 5, stroke: "white", strokeWidth: 2}) : null,
      B2 && depuis([B2]).length ? Plot.text([B2], {x: (d) => new Date(d.date), y: "valeur",
                    text: (d) => nf1.format(d.valeur) + " %", fill: series.violet,
                    dy: -12, fontWeight: 700}) : null,
      // L'étiquette de fin du RÉEL doit viser le dernier mois RÉELLEMENT observé, pas la
      // dernière ligne : depuis que la courbe brute se prolonge, les derniers points ont
      // un `observed` nul et l'étiquette se serait affichée « NaN % » dans le vide.
      Plot.text(histo(R.series).slice(-1), {x: (d) => new Date(d.date), y: "observed",
                text: (d) => " " + nf1.format(d.observed) + " %", fill: donnees.realise,
                textAnchor: "start", dx: 6, dy: 12, fontWeight: 700}),
      Plot.crosshairX(rows, {x: (d) => new Date(d.date), y: "modelled", color: ui.subtle}),
      Plot.tip(rows, Plot.pointerX({
        x: (d) => new Date(d.date), y: "modelled", ...TIP,
        title: (d) => [
          fmtMonthFR(new Date(d.date)),
          d.observed == null
            ? "Taux pratiqué : pas encore publié"
            : `Taux pratiqué : ${nf1.format(d.observed)} %`,
          `Modèle brut (marché décalé de ${R.lag} mois) : ${nf1.format(d.modelled)} %`,
          // La valeur recalée n'existe que sur les mois projetés : sur l'historique c'est
          // le taux pratiqué lui-même qui sert d'ancrage, l'afficher n'aurait pas de sens.
          // L'écart corrigé est donc rappelé là, et là seulement, où il se lit.
          ...(d.publie == null ? [] : [
            `Ce que nous publions : ${nf1.format(d.publie)} %`,
            `Écart corrigé : ${nf1.format(d.modelled - d.publie)} pt`,
          ]),
        ].join("\n"),
      })),
      // Le repère analyste a SA propre vignette : il n'appartient à aucune des séries
      // mensuelles, donc le pointeur en X du graphique ne l'atteindrait jamais.
      B2 && depuis([B2]).length ? Plot.tip([B2], Plot.pointer({
        x: (d) => new Date(d.date), y: "valeur", ...TIP,
        title: (d) => [
          d.source,
          `Anticipation : ${nf1.format(d.valeur)} % à l'horizon ${d.horizon}`,
          `Relevé le ${d.releve_le}`,
          "Horizon plus lointain que le nôtre :",
          "les deux se complètent, elles ne portent pas sur le même mois.",
        ].join("\n"),
      })) : null,
    ].filter(Boolean),
  }), rows, "previsions-modele-taux")});
};
```

```js
if (R) display(html`<div class="hm-panels">
  <div>${tauxPlot()}</div>
  <div>
    ${cardGrid([
      // Cette carte est le RÉSULTAT de l'étage 1, pas un sous-produit : c'est le seul
      // chiffre prospectif du site qui ne repose sur aucune hypothèse. Les taux de marché
      // déjà parus déterminent le barème des banques `R.lag` mois plus tard, donc autant
      // de mois de taux de crédit sont écrits d'avance. À comparer aux ZÉRO mois assurés
      // de la projection de transactions. Elle passait après les deux cartes techniques.
      ...(R.projected && R.projected.length ? [{
        label: "Taux de crédit déjà déterminé",
        value: `${R.projected.length} mois`,
        subs: ["par des taux de marché déjà publiés — aucune hypothèse",
               `jusqu'à ${fmtMonthFR(new Date(R.projected[R.projected.length - 1].date))}`]
      }] : []),
      {label: "Délai de répercussion", value: `${R.lag} mois`,
       subs: ["entre le marché et le barème des banques"]},
      {label: "Part du mouvement répercutée",
       value: nf0.format(R.coefficients.marche * 100) + " %",
       subs: ["par point de taux de marché"]},
    ], kpiCard)}
    <div class="hm-caption" style="margin-top:0.6rem">
      <b>Un point de taux de marché en plus ⇒ environ
      +${nf1.format(R.coefficients.marche)} pt de taux de crédit, atteint en
      ${R.lag} mois.</b><br>
      <span style="color:${ui.subtle}">Source : BCE.</span>
    </div>
  </div>
</div>`);
```

```js
// COMMENT LIRE CE GRAPHIQUE. Il portait trois courbes sans dire ce que chacune est, et
// deux d'entre elles sortaient du MÊME modèle sur des bases différentes : la reconstitution
// brute s'arrêtait au dernier mois observé, la projection repartait 0,5 pt plus bas. Le
// lecteur voyait un saut inexpliqué. Les deux formant maintenant une lecture cohérente, il
// reste à dire laquelle sert à quoi — sans quoi l'écart entre elles reste énigmatique.
if (R && R.projected.length) display(html`<div class="hm-note">
  <p><strong>Comment lire ces trois courbes.</strong></p>
  <ul>
    <li><b style="color:${donnees.realise}">Le taux réellement pratiqué</b> — le taux moyen
    des nouveaux crédits à l'habitat en France, publié par la BCE. Il s'arrête à
    ${fmtMonthFR(new Date(R.series[R.series.length - 1].date))}, dernier mois publié.</li>
    <li><b style="color:${series.blue}">La sortie brute du modèle</b> — ce que la formule
    donne à partir des taux de marché d'il y a ${R.lag} mois. Elle continue au-delà du
    réel, puisque ces taux de marché-là sont déjà connus. Elle est plus nerveuse que le
    réel : les marchés bougent chaque jour, les barèmes bancaires par paliers.</li>
    <li><b style="color:${donnees.prevision}">Ce que nous publions</b> — la même sortie brute,
    recalée sur le dernier taux réellement pratiqué.</li>
  </ul>
  <p>L'écart entre la courbe bleue et la verte, aujourd'hui
  <b>${nf1.format(R.projected[0].modelled - R.projected[0].rate)} point</b>, n'est pas une
  erreur : c'est la part du mouvement des marchés que les banques ne répercutent pas. Le
  modèle sur-prédit systématiquement le niveau, donc seules ses <i>variations</i> sont
  fiables — et c'est le recalage qui les transforme en un taux publiable.</p>
</div>`);
```

```js
// LA FORMULE, EN CLAIR. Elle avait disparu en réécrivant la section : les cartes donnaient
// le délai et la sensibilité totale, mais plus l'équation ni les deux coefficients. Or
// c'est elle qui rend le modèle vérifiable — un lecteur doit pouvoir refaire le calcul.
// Même dispositif que le taux de transformation sur « Marché du neuf » (.hm-formula), pour
// que les deux pages présentent leurs calculs de la même façon.
//
// Le décalage est écrit DANS l'équation, sur chaque terme, et non relégué en légende :
// c'est le paramètre qui a le plus changé le modèle, et le lire hors de la formule
// laisserait croire à une relation contemporaine.
// Un seul format pour les coefficients : hm.js n'expose que nf0 et nf1, et un coefficient
// de 0,669 arrondi a une decimale deviendrait 0,7 -- l'equation ne serait plus verifiable.
const nfCoef = new Intl.NumberFormat("fr-FR", {minimumFractionDigits: 2, maximumFractionDigits: 3});

if (R) display(html`<div class="hm-formula">
  <b>Taux de crédit du mois <i>t</i></b> (toutes durées) =
  ${nfCoef.format(R.coefficients.intercept)}
  + ${nfCoef.format(R.coefficients.oat)} × OAT(<i>t</i> − ${R.lag} mois)
  <div class="hm-caption" style="margin-top:0.5rem">
    Un seul coefficient, et il se lit tel quel : un point d'OAT en plus finit par ajouter
    <b>${nf1.format(R.coefficients.oat)} point</b> au taux de crédit, au bout de
    ${R.lag} mois. L'Euribor 3 mois figurait ici jusqu'au 25 août 2026 ; mesuré, il
    n'apportait rien à l'ajustement et dégradait la prévision de 19 % sur des données
    jamais vues. Le crédit immobilier français est à taux fixe, adossé à du financement
    long : c'est l'OAT qui le tarife.
  </div>
</div>`);
```

```js
// Ce que le délai rend possible, et qui n'existait pas avant : des mois de taux de crédit
// déterminés SANS aucune hypothèse. À rapprocher de la projection des transactions, dont
// la fenêtre « sans hypothèse » vaut zéro mois sur dix-huit.
if (R && R.projected.length) display(html`<div class="hm-note">
  <p><strong>${R.projected.length} mois de taux de crédit sont déjà joués.</strong> Puisque
  les barèmes réagissent avec ${R.lag} mois de retard, les taux de marché déjà publiés
  déterminent le taux de crédit jusqu'en
  ${fmtMonthFR(new Date(R.projected[R.projected.length - 1].date))} :
  <strong>${nf1.format(R.projected[R.projected.length - 1].rate)} %</strong>, contre
  ${nf1.format(R.series[R.series.length - 1].observed)} % au dernier mois observé. Aucune
  hypothèse de marché n'entre dans ce chiffre — seulement des taux déjà publiés et le délai
  mesuré.</p>
  ${B2 ? html`<p class="hm-caption">Pour situer : ${B2.source} anticipe
  <b>${nf1.format(B2.valeur)} %</b> à l'horizon ${B2.horizon}. ${B2.note}
  (Relevé le ${B2.releve_le}.)</p>` : ""}
</div>`);
```

<details class="hm-howto">
  <summary>Pourquoi un délai, et ce qu'il ne dit pas</summary>

```js
if (R) display(html`<p>Sans délai, le modèle expliquait <b>83,8 %</b> de la variance du taux
  de crédit ; avec, <b>${pct(R.r2)}</b>. L'écart ne vient pas d'un paramètre de plus ajusté
  au passé : testé à l'aveugle — entraîné jusqu'en 2019, jugé sur le choc de taux de 2022
  qu'il n'avait pas vu — le délai réduit l'erreur de <b>42 %</b>. Et il est stable :
  recherché à chaque millésime annuel depuis 2012, il reste entre 5 et 7 mois sans jamais
  s'effondrer à zéro.</p>
  <p>Il change aussi la lecture de l'écart 2023-2025, quand le taux de crédit est resté sous
  ce que l'OAT laissait attendre. On l'attribuait entièrement à des banques retenant leurs
  barèmes ; une bonne part n'était que ce délai de répercussion. L'écart résiduel passe de
  0,77 à 0,59 point — le comportement des banques en explique donc le reste, pas le tout.</p>
  <p><b>Trois limites.</b> Le délai est une <i>moyenne</i> : la transmission a été plus
  rapide lors de la remontée de 2022 que pendant les années de taux bas. Le modèle
  sur-prédit le niveau, parce que les banques ne répercutent jamais la totalité d'un
  mouvement — c'est pourquoi tout ce qui en découle, projection comme scénarios, est ancré
  sur le dernier taux réellement observé et n'en utilise que les <i>variations</i>. Enfin ce
  modèle n'améliore <b>pas</b> la prévision des ventes : celle-ci utilise le taux de
  crédit observé, jamais le taux reconstitué.</p>`);
```

</details>

## 2. Les ventes : l'équation, et sa mise à l'épreuve

```js
const delaiTxt = (k) => (k ? `${k} mois de retard` : "sans délai");
if (T) display(html`<p class="hm-enbref">En bref : les ventes s'expliquent par le taux du
  crédit (${delaiTxt(T.lags.kr)}), l'envie d'acheter des ménages (${delaiTxt(T.lags.ki)}) et
  le chômage (${delaiTxt(T.lags.kc)}).${V && V.reliability ? html` Rejoué sur
  ${nf0.format(V.reliability.n)} prévisions passées, le modèle annonce le bon sens du marché
  ${frequence(V.reliability.direction)} à l'échéance de la page Prévision.` : ""}</p>`);
```

```js
// Le R² a QUITTÉ les cartes de tête, et ce n'est pas un détail de mise en page. Deux
// séries fortement tendancielles régressées en niveau produisent mécaniquement un R²
// élevé : celui-ci vaut 91 % avec une autocorrélation des résidus de 0,88 (Durbin-Watson
// 0,24). Il ne prouve rien, et l'afficher en premier invitait le lecteur à admirer le
// chiffre le moins informatif de la page. Il est descendu dans le repli technique, avec
// l'explication qui va avec.
//
// À la place : les deux mesures issues de l'archive, c'est-à-dire de prévisions
// réellement confrontées au réel, rejouées chaque mois depuis 2009.
//
// ATTENTION — ces cartes et le graphique plus bas mesurent DEUX EXERCICES DIFFÉRENTS, et
// rien ne le disait. Les cartes viennent de l'archive : le modèle est réajusté à chaque
// mois depuis 2009 et confronté à ce qui a suivi, d'où les ~200 prévisions déjà échues.
// Le graphique, lui, montre UN seul ajustement (arrêté au découpage) prolongé sur les
// années suivantes — quatre ans de courbe. Un lecteur qui voit « 204 » au-dessus d'un
// graphique qui couvre 2022-2026 cherche forcément 204 mois dedans, et ne les trouve pas.
//
// La FORMULE est rappelée sous les décalages : trois nombres « 10 / 2 / 0 » ne veulent
// rien dire sans elle, et le 0 du chômage mérite d'être lu — c'est lui qui fait qu'aucun
// mois projeté n'est jamais « sans hypothèse ».
const LAGS_CARD = (T) => ({
  label: "Décalages retenus (taux / intentions / chômage)",
  value: `${T.lags.kr} / ${T.lags.ki} / ${T.lags.kc} mois`,
  subs: [`ventes(mois M) expliquées par le taux de M−${T.lags.kr}, `
         + `les intentions d'achat de M−${T.lags.ki} et le chômage de `
         + (T.lags.kc ? `M−${T.lags.kc}` : "M (sans décalage)"),
         "chaque décalage est cherché, pas supposé — voir « Vérifier les décalages »"],
});

if (V && V.reliability) display(cardGrid([
  {label: `Sens du marché annoncé juste (${V.reliability.horizon} mois)`,
   value: nf0.format(V.reliability.direction * 100) + " %",
   subs: [`sur ${nf0.format(V.reliability.n)} prévisions à ${V.reliability.horizon} mois déjà échues`,
          "rejouées chaque mois depuis 2009 — pas sur le graphique ci-dessous"]},
  {label: `Erreur moyenne à ${V.reliability.horizon} mois`,
   value: nf1.format(V.reliability.mape) + " %",
   subs: [`une prévision naïve se trompe de ${nf1.format(V.reliability.naive_mape)} %`,
          "même source : l'archive des prévisions passées"]},
  LAGS_CARD(T)
], kpiCard));
else if (T) display(cardGrid([
  {label: "Erreur moyenne sur des données non vues", value: nf1.format(T.backtest.mape) + " %"},
  LAGS_CARD(T)
], kpiCard));
```

```js
// L'ÉQUATION DE L'ÉTAGE 2. L'étage 1 publie la sienne en clair depuis toujours ; celui-ci
// n'affichait que ses décalages, donc QUELLES variables entrent — jamais ce que le modèle
// en fait. Un lecteur ne pouvait pas refaire le calcul, ni voir combien coûte un point de
// taux. Même dispositif (.hm-formula) que l'étage 1 et que le taux de transformation de
// « Marché du neuf » : les calculs du site se présentent tous de la même façon.
if (T && T.coefficients) display(html`<div class="hm-formula">
  <b>Ventes de logements anciens sur 12 mois, au mois <i>t</i></b> =
  ${nf0.format(T.coefficients.intercept)}
  ${T.coefficients.rate < 0 ? "−" : "+"} ${nf0.format(Math.abs(T.coefficients.rate))}
    × taux de crédit(<i>t</i> − ${T.lags.kr} mois)
  ${T.coefficients.intentions < 0 ? "−" : "+"} ${nf0.format(Math.abs(T.coefficients.intentions))}
    × intentions d'achat(<i>t</i> − ${T.lags.ki} mois)
  ${T.coefficients.unemployment < 0 ? "−" : "+"} ${nf0.format(Math.abs(T.coefficients.unemployment))}
    × taux de chômage(<i>t</i>${T.lags.kc ? ` − ${T.lags.kc} mois` : ""})
  ${T.fit ? html`<div class="hm-caption" style="margin-top:0.5rem">
    Ajustée sur <b>${T.fit.n} mois</b>, de ${fmtMonthFR(new Date(T.fit.start))} à
    ${fmtMonthFR(new Date(T.fit.end))}. Chaque coefficient est donné avec son incertitude
    à un écart-type, corrigée de l'autocorrélation des résidus (Newey-West,
    ${T.fit.nw_lags} mois) : ${["rate", "intentions", "unemployment"].map((k, i) => html`${
      i ? ", " : ""}${["taux", "intentions", "chômage"][i]} ±
      ${nf0.format(T.fit.se_nw[k])}`)}.
  </div>` : ""}
  <div class="hm-caption" style="margin-top:0.5rem">
    Chaque coefficient se lit tel quel, en ventes annuelles : un point de taux de crédit en
    plus coûte <b>${nf0.format(Math.abs(T.coefficients.rate))}</b> ventes,
    un point de chômage en plus <b>${nf0.format(Math.abs(T.coefficients.unemployment))}</b>,
    et un point de solde d'opinion sur les intentions d'achat en rapporte
    <b>${nf0.format(Math.abs(T.coefficients.intentions))}</b>. Le chômage entre
    ${T.lags.kc ? `avec ${T.lags.kc} mois de décalage` : "sans décalage"} — c'est ce qui
    fait qu'aucun mois projeté n'est jamais entièrement « sans hypothèse ».
  </div>
  <div class="hm-caption" style="margin-top:0.5rem">
    <b>Cette équation décrit le passé, où les trois entrées sont observées.</b> Pour
    projeter, il faut leurs valeurs futures — qui n'existent pas. Chacune est alors
    maintenue à sa dernière valeur connue, et elles ne s'épuisent pas au même moment : le
    tableau de la section 3 donne, pour chaque entrée, jusqu'à quel mois projeté elle reste
    une valeur réellement observée. C'est là que se joue la portée réelle de la prévision,
    bien plus que dans les coefficients ci-dessus.
  </div>
</div>`);
```

<details class="hm-howto">
  <summary>Pourquoi le R² n'est pas en tête de page</summary>

```js
if (T) display(html`<p>Le R² de ce modèle vaut <b>${pct(T.r2)}</b>, et ce chiffre n'est
  pas une preuve. Les deux séries qu'il relie sont fortement tendancielles, et une
  régression de niveau entre deux tendances produit mécaniquement un R² élevé —
  l'autocorrélation des résidus au premier retard vaut 0,88, la statistique de
  Durbin-Watson 0,24 quand une régression saine donne 2. Les résidus ne sont pas du bruit,
  ce sont des vagues.</p>
  <p>La vraie mise à l'épreuve est ailleurs, et elle est publiée : chaque prévision est
  rejouée sur les données du moment, puis confrontée à ce qui s'est passé. C'est ce que
  mesurent les deux cartes ci-dessus, et c'est le sujet entier de la page
  <a href="/previsions-passees">Le modèle face au réel</a>.</p>`);
```

```js
// LES RÉSIDUS, MONTRÉS. Le paragraphe ci-dessus dit depuis longtemps qu'ils « ne sont pas
// du bruit, ce sont des vagues » — sans jamais les tracer. C'est pourtant le premier
// graphique qu'un analyste veut voir, et le seul qui rende l'aveu vérifiable.
if (T && T.fit && T.fit.residuals && T.fit.residuals.length) {
  display(multiLine({
    titre: "Résidus de l'ajustement du modèle de ventes",
    sousTitre: "Observé moins ajusté, en ventes sur 12 mois ; un modèle sain donnerait un nuage sans forme autour de zéro",
    source: "IGEDD ; ajustement du modèle du site",
    rows: T.fit.residuals.map((d) => ({date: d.date, value: d.resid, series: "Résidu"})),
    meta: [{name: "Résidu", color: series.ink}],
    yLabel: "Écart (ventes sur 12 mois)", baseline: 0, lastLabels: false,
    valueFmt: (v) => nf0.format(v), height: 200, width,
    filename: "previsions-residus-etage-2"
  }));
}
```

```js
// Le rapport entre les deux jeux d'écarts-types EST le résultat : la correction les
// multiplie par deux à trois. Publier l'un sans l'autre laisserait croire le modèle plus
// précis qu'il n'est — ou, si l'on ne publiait que le corrigé, cacherait l'ampleur de la
// correction.
const RATIOS_SE = T && T.fit
  ? Object.keys(T.fit.se_nw).map((k) => T.fit.se_nw[k] / T.fit.se_ols[k]) : [];
if (T && T.fit && RATIOS_SE.length) display(html`<p>Conséquence sur l'incertitude des
  coefficients : corriger l'autocorrélation <b>multiplie les écarts-types par
  ${nf1.format(Math.min(...RATIOS_SE))} à ${nf1.format(Math.max(...RATIOS_SE))}</b>
  selon le coefficient.
  Les trois restent nettement distinguables de zéro après correction — le lien existe —
  mais toute lecture de précision fondée sur les écarts-types ordinaires serait fausse d'un
  facteur trois. Et même corrigés, ils restent une <b>borne basse</b> : sur deux séries
  tendancielles régressées en niveau, aucune correction d'écart-type ne dit si une part du
  lien est fortuite. Seul le backtest le dit.</p>`);
```

</details>

```js
// Un titre au-dessus du graphique, parce que les cartes juste au-dessus parlent d'un
// AUTRE exercice (l'archive, ~200 prévisions depuis 2009). Sans ce rappel, le « 204 »
// des cartes se lit comme une propriété de cette courbe-ci, qui n'en couvre que quatre ans.

// Deux courbes sans légende, et une courbe bleue qui démarrait en plein graphique sans
// que rien ne dise pourquoi : impossible de voir que tout ce qui est à DROITE du trait a
// été produit sans avoir vu la suite. C'est aussi ce qui faisait chercher le futur ici —
// un graphique qui ne montre pas sa frontière ressemble à une prévision inachevée.
const META_BT = [{name: "Ventes réellement observées (IGEDD)", color: donnees.realise},
                 {name: "Ce que le modèle annonçait, sans avoir vu la suite",
                  color: donnees.prevision, dash: true}];
if (T) {
  display(multiLine({
    rows: [
      ...histo(T.series).map((d) => ({date: d.date, value: d.observed, series: META_BT[0].name})),
      ...histo(T.backtest.series).map((d) => ({date: d.date, value: d.predicted,
                                               series: META_BT[1].name}))
    ],
    meta: META_BT,
    splitAt: {date: T.backtest.split, label: "← entraînement | test →"},
    yLabel: "Ventes sur 12 mois", valueFmt: (v) => nf0.format(v), width, zero: false,
    filename: "previsions-backtest-transactions",
    // Le titre rappelle que ce n'est pas l'archive : les cartes juste au-dessus parlent
    // d'un AUTRE exercice (~200 prévisions depuis 2009), celle-ci n'en couvre que quatre ans.
    titre: "Une illustration sur une seule fenêtre : ventes observées et annoncées",
    sousTitre: `Ajustement arrêté en ${fmtMonthFR(new Date(T.backtest.split))}, prolongé sur les ${T.backtest.n_test} mois suivants ; ventes sur 12 mois · à ne pas confondre avec l'archive`,
    source: "IGEDD ; modèle du site"
  }));
}
```

```js
// La légende disait « c'est LA PREUVE que ces indicateurs avancés prévoient réellement ».
// Deux problèmes : c'est une surinterprétation, et elle porte sur la fenêtre la PLUS
// FAVORABLE au modèle — le test commence au découpage, donc couvre le choc de taux, soit
// l'épisode qu'un modèle piloté par les taux réussit le mieux. L'archive, construite pour
// éviter ce biais, mesure le contraire aux horizons courts. La fenêtre est donc nommée, et
// les chiffres de l'archive viennent immédiatement après relativiser.
if (T) display(html`<div class="hm-caption">
  Entraîné uniquement sur les données antérieures au découpage, le modèle retrouve le
  mouvement des années suivantes sans les avoir vues. À lire en sachant ce que cette courbe
  ne montre pas : la fenêtre de test commence en
  ${fmtMonthFR(new Date(T.backtest.split))} et couvre donc surtout le choc de taux,
  c'est-à-dire l'épisode qu'un modèle piloté par les taux réussit le mieux. Les cartes
  ci-dessus donnent la mesure honnête — celle de l'archive, sur tous les épisodes de
  marché depuis 2009.
</div>`);
```

## 3. De l'équation à la projection

```js
if (P && P.available) display(html`<p class="hm-enbref">En bref : pour projeter, chaque
  indicateur est maintenu à son dernier chiffre publié, la courbe est recalée sur le
  niveau réel du marché, et les premiers mois s'appuient sur un modèle sans intentions
  d'achat. Après ${moisIso(plusMois(dernierMois, P.informative_months).toISOString())},
  plus aucun indicateur ne bouge : la projection se fige.</p>`);
```

```js
// CE QUE LA PROJECTION AJOUTE À L'ÉQUATION. Le modèle est une régression de NIVEAU : il
// reconstruit la série depuis la macro sans jamais regarder où elle se trouve réellement,
// et son erreur au premier mois projeté valait donc son résidu d'ajustement (~4,2 %) là
// où recopier le dernier chiffre connu n'en coûte que 1,2 %. D'où le recalage. Il n'était
// écrit nulle part : un lecteur qui reprenait l'équation de la section 2 trouvait un écart
// sans comprendre d'où il venait.
if (P && P.available && P.anchor != null) display(html`<div class="hm-formula">
  <b>Projection du mois <i>t</i></b> = (1 − poids(<i>t</i>)) × [équation du modèle (section 2)
  + ${nf0.format(Math.round(P.anchor))} × poids(<i>t</i>)]
  + poids(<i>t</i>) × [modèle sans intentions + ${nf0.format(Math.round(P.court?.anchor ?? 0))} × poids(<i>t</i>)]
  <div class="hm-caption" style="margin-top:0.5rem">
    L'équation reconstruit un niveau à partir de la macro, sans regarder où la série se
    trouve vraiment. L'écart est mesuré au dernier mois de ventes publié
    (${moisIso(dernierMois)}), avec la même règle que la projection pour les indicateurs
    pas encore publiés : l'équation y ${P.anchor >= 0 ? "sous-estimait" : "surestimait"} le
    marché de <b>${nf0.format(Math.abs(Math.round(P.anchor)))}</b> ventes.
    Cet écart est ajouté à l'équation au premier mois projeté, puis s'éteint linéairement
    pour s'annuler au <b>${P.fade_months + 1}<sup>e</sup></b>. Gain mesuré sur l'archive, à
    son adoption : 11 % d'erreur en moins au total, 42 % sur les trois premiers mois. La durée n'est pas un
    réglage ajusté : toutes les valeurs entre 6 et 12 mois donnent le même résultat à
    0,1 point près.
  </div>
  <div class="hm-caption" style="margin-top:0.5rem">
    <b>Pourquoi le dernier mois de ventes, et pas le dernier mois où tout est publié.</b>
    Le chômage paraît plusieurs mois après les ventes. Mesuré au dernier mois où les trois
    indicateurs sont publiés, l'écart décrivait un marché de quelques mois plus tôt, et la
    courbe projetée démarrait par une marche. Mesuré au dernier mois de ventes, il part du
    marché tel qu'il est publié. La correction n'ajoute aucun paramètre : elle a été jugée
    par la règle propre à ces corrections (ne dégrader aucune plage d'horizon, ni en erreur
    ni en sens annoncé, et gagner nettement sur au moins une), et adoptée.
  </div>
  <div class="hm-caption" style="margin-top:0.5rem">
    <b>Aux premiers mois, un modèle sans intentions d'achat.</b> Les intentions d'achat
    sont bruyantes d'un mois sur l'autre : elles portent l'information des horizons longs
    mais gênent les premiers mois. La projection part donc d'un second modèle, le même sans
    elles (taux du crédit de M−${P.court?.lags?.kr ?? "?"} et chômage de
    M−${P.court?.lags?.kc ?? "?"}, recalé de la même façon), et glisse vers le modèle
    complet avec le même poids que le recalage : tout le second au premier mois, tout le
    complet au <b>${P.fade_months + 1}<sup>e</sup></b>. Aucune durée n'a été réglée pour
    cela. Mesuré sur plus de deux cents rétro-simulations depuis 2009 : 37 % d'erreur en
    moins sur les trois premiers mois, 10 % sur les trois suivants, aucune plage dégradée,
    ni en erreur ni en sens annoncé ; adopté le 12 décembre 2026.
  </div>
  <div class="hm-caption" style="margin-top:0.5rem">
    <b>Une précision sans laquelle le calcul ne se refait pas :</b> dans l'équation, un
    indicateur dont le mois demandé n'est pas encore publié est remplacé par sa dernière
    valeur connue. Avec cette convention, l'équation et le recalage redonnent exactement
    la valeur publiée — nous l'avons vérifié.
  </div>
</div>`);
```

```js
// QUELLE ENTRÉE TIENT COMBIEN DE TEMPS. `informative_months` (10) est piloté par le
// prédicteur qui dure le plus longtemps — le taux. Les trois ne s'épuisent pas ensemble,
// et l'écart est large : le chômage entrant sans décalage et publié avec deux mois de
// retard sur les ventes, il est figé DÈS LE PREMIER mois projeté. Annoncer « 10 mois
// pilotés par des indicateurs déjà publiés » sans ce détail laisse croire les trois
// entrées vivantes pendant dix mois, alors qu'il n'en reste qu'une à partir du quatrième.
if (P && P.available && P.predictors && P.predictors.length) display(html`<div>
  <div class="hm-chart-title">Jusqu'où chaque entrée est-elle encore une valeur observée ?
    <span class="sub">au-delà, elle est maintenue à sa dernière valeur connue — c'est
    l'hypothèse la plus simple, et la seule qui n'invente rien</span></div>
  <div class="hm-scroller"><table class="hm-table">
    <thead><tr><th>Entrée du modèle</th><th>Décalage</th><th>Dernier mois publié</th>
      <th>Observée jusqu'au…</th><th>Puis figée à</th></tr></thead>
    <tbody>${P.predictors.map((x) => html`<tr>
      <td>${x.label}</td>
      <td>${x.lag ? `${x.lag} mois` : "aucun"}</td>
      <td>${fmtMonthFR(new Date(x.last_observed))}</td>
      <td>${x.observed_months
            ? html`${x.observed_months}<sup>e</sup> mois projeté`
            : html`<b>aucun</b> — figée dès le 1<sup>er</sup>`}</td>
      <!-- Les trois valeurs n'ont pas la même précision : un taux se lit à deux
           décimales (3,16), un solde d'opinion est entier (−82) ; nf1 rendait 3,2.
           NE PAS mettre d'accents graves ici : ce commentaire est DANS un littéral
           gabarit, un backtick le refermerait et la cellule serait retirée du build. -->
      <td>${x.held_value.toLocaleString("fr-FR", {maximumFractionDigits: 2})}</td>
    </tr>`)}</tbody>
  </table></div>
</div>`);
```

```js
// La légende disait deux choses fausses, corrigées ensemble le 2026-08-27 :
//
// 1. « Jusqu'au repère [...] sans hypothèse » — le repère n'existe pas. Il est tracé sur
//    le dernier point `assured`, or aucun point ne l'est : le chômage entre sans décalage
//    (kc = 0), donc il manque toujours au moins un prédicteur. La carte affiche d'ailleurs
//    « dont 0 sans hypothèse » juste au-dessus. La phrase envoyait chercher une frontière
//    introuvable.
// 2. « Bande = ±1,28·RMSE » — c'est la bande CONSTANTE d'avant, remplacée depuis par une
//    bande calibrée par horizon sur les quantiles 10/90 de l'erreur signée de l'archive.
//    Elle est donc asymétrique, et le « ± » annonçait une symétrie qu'elle n'a pas.
//
// S'y ajoute l'horizon INFORMATIF (`informative_months`), qui manquait : la trajectoire
// cesse de bouger dès que tous les prédicteurs sont reportés à plat.
if (P && P.available) display(html`<div class="hm-caption">
  La projection est pilotée par des valeurs d'indicateurs déjà publiées, décalées de leurs
  délais estimés, tant qu'il en reste : au-delà du
  <strong>${P.informative_months}<sup>e</sup> mois</strong> tous les indicateurs sont
  maintenus à leur dernière valeur connue et la courbe répète sa dernière valeur — les
  ${P.horizon_months - P.informative_months} derniers mois n'ajoutent donc pas d'information,
  seulement de l'incertitude. Aucun mois n'est entièrement « sans hypothèse » : le chômage
  entre dans le modèle sans décalage, il manque donc toujours au dernier mois.
  La bande n'est pas symétrique — elle vient des quantiles 10 % / 90 % des erreurs
  réellement commises par l'archive, horizon par horizon, et le modèle surestime davantage
  qu'il ne sous-estime.
</div>`);
```

```js
// LES ENTRÉES DU MODÈLE, SOUS LA COURBE — idée reprise de la démonstration de Timestral
// (Mistral, 2026-10-15), où chaque covariable est une bande alignée sous la prévision.
// Venue de la page Prévision le 2026-10-20 : une valeur de solde d'opinion (« −82 ») sans
// axe ne parlait pas au grand public ; ici, à côté du tableau qui dit la même chose en
// chiffres, elle se lit. Chaque indicateur est tracé DÉCALÉ de son délai : la valeur posée
// sur un mois est celle qui pilote les ventes de ce mois-là. Au-delà du dernier chiffre
// publié, la zone grisée et le pointillé montrent la valeur maintenue à plat.
const CLES_ENTREES = ["rate", "intentions", "unemployment"];
const decaler = (iso, mois) => {
  const t = new Date(iso + "T00:00:00Z"); t.setUTCMonth(t.getUTCMonth() + mois); return t;
};
if (P && P.available && P.predictors) {
  const fin = new Date(P.series[P.series.length - 1].date);
  const XDOM = [new Date(Date.UTC(new Date(dernierMois).getUTCFullYear() - 5, 0, 1)), fin];
  const bandes = html`<div></div>`;
  P.predictors.forEach((x, i) => {
    const serie = data.lag_sensitivity?.[CLES_ENTREES[i]]?.predictor_series ?? [];
    const obs = serie.map((r) => ({date: decaler(r.date, x.lag), value: r.value}))
                     .filter((r) => r.date >= XDOM[0] && r.date <= fin);
    if (!obs.length) return;
    const dernier = obs[obs.length - 1];
    const plat = dernier.date < fin ? [{date: dernier.date, value: x.held_value},
                                       {date: fin, value: x.held_value}] : [];
    bandes.append(Plot.plot({
      width, height: 64, marginLeft: 20, marginRight: 60, marginTop: 18, marginBottom: 4,
      x: {type: "utc", domain: XDOM, axis: null},
      y: {axis: null, nice: true, zero: false},
      marks: [
        plat.length ? Plot.rectX([{x1: dernier.date, x2: fin}], {x1: "x1", x2: "x2",
          fill: ui.border, fillOpacity: 0.8}) : null,
        Plot.lineY(obs, {x: "date", y: "value", stroke: ui.muted, strokeWidth: 1.6}),
        plat.length ? Plot.lineY(plat, {x: "date", y: "value", stroke: ui.muted,
          strokeWidth: 1.6, strokeDasharray: "3 3"}) : null,
        Plot.text([0], {frameAnchor: "top-left", dy: -14, fontSize: 14, fill: ui.muted,
          text: () => `${x.label[0].toUpperCase()}${x.label.slice(1)}` +
            (x.lag ? `, décalé de ${x.lag} mois` : ", sans décalage")}),
        Plot.text([dernier], {x: "date", y: "value", dx: 4, dy: -8, fontSize: 14,
          textAnchor: "start", fill: ui.muted,
          text: () => `${x.held_value.toLocaleString("fr-FR", {maximumFractionDigits: 2})}`}),
        Plot.tip(obs, Plot.pointerX({x: "date", y: "value", ...TIP,
          title: (r) => `${fmtMonthFR(r.date)} (valeur de ${x.lag} mois plus tôt)\n${
            r.value.toLocaleString("fr-FR", {maximumFractionDigits: 2})}`})),
      ].filter(Boolean),
    }));
  });
  display(cadreGraphique({
    titre: "Ce qui pilote la projection, mois par mois",
    sousTitre: "Chaque indicateur décalé de son délai ; trait plein = valeurs publiées, zone grisée = valeur maintenue à plat",
    dernier: `${moisIso(dernierMois)} (ventes)`,
    source: "BCE (taux du crédit), INSEE (intentions d'achat, chômage)",
    children: bandes}));
}
```

```js
// LE REPÈRE FNAIM, avec ses précautions. La page Prévision n'en garde qu'une phrase ; les
// raisons pour lesquelles les deux chiffres ne se comparent qu'en décembre sont ici.
if (B) display(html`<div class="hm-note">
  <p><strong>Face à la seule autre prévision chiffrée du marché.</strong> Pour
  ${B.annee}, la <a href=${B.url}>${B.source}</a> annonçait
  <strong>${nf0.format(B.lo)} à ${nf0.format(B.hi)}</strong> ventes. Notre modèle projette
  <strong>${nf0.format(B.notre_prevision)}</strong> pour décembre —
  ${B.dans_la_fourchette
    ? html`<b>dans leur fourchette</b>, à ${nf1.format(Math.abs(B.ecart_au_milieu_pct))} %
           de son milieu`
    : html`<b>en dehors</b>, à ${nf1.format(Math.abs(B.ecart_au_milieu_pct))} % de son
           milieu`}.</p>
  <p class="hm-caption">${B.note} Fourchette relevée le ${B.releve_le}.</p>
</div>`);

// LE SCÉNARIO BPCE, avec ses précautions : ce qui le sépare de notre projection.
if (BB) display(html`<div class="hm-note">
  <p><strong>Le scénario ${BB.source} pour ${BB.annee}.</strong> Ils publient
  <strong>${nf0.format(BB.lo)}</strong> ventes ; notre modèle projette
  <strong>${nf0.format(BB.notre_prevision)}</strong> pour décembre, soit
  ${nf1.format(Math.abs(BB.ecart_au_milieu_pct))} % ${BB.ecart_au_milieu_pct >= 0 ? "de plus" : "de moins"}. Leur hypothèse de taux est plus dure
  que celle que nos données publiées permettent de poser : ${BB.scenario}.</p>
  <p class="hm-caption">${BB.note} Relevé le ${BB.releve_le}. À citer : « ${BB.source} ».</p>
</div>`);
```

## 4. Jusqu'où se fier à la projection

```js
if (P && P.available && data.crossover_horizon) display(html`<p class="hm-enbref">En bref : le
  modèle fait mieux qu'une simple reconduction du dernier chiffre à partir de
  ${moisIso(plusMois(dernierMois, data.crossover_horizon).toISOString())}.${lectureRegime()
    ? html` Sa fiabilité dépend surtout des mouvements de taux : le régime actuel est
      ${lectureRegime()} pour lui.` : ""}</p>`);
```

```js
// LE RÉGIME COURANT — la ventilation qui manquait, et la seule qui porte sur AUJOURD'HUI.
//
// La page publie déjà sa performance par horizon et par épisode : deux descriptions du
// passé. Aucune ne dit ce que vaut le chiffre qu'on est en train de lire. Or la
// performance du modèle dépend massivement d'une chose — le taux de crédit bouge-t-il ? —
// et le taux de bon sens affiché à côté du verdict est une moyenne de deux mondes : très
// élevé quand les taux bougent fort, proche du pile ou face quand ils sont calmes.
//
// Affiché en `hm-note` et non en `hm-takeaways` : c'est un avertissement sur le chiffre
// du dessus, pas un second verdict. Le ton suit le régime — inutile d'alarmer quand le
// modèle est dans sa zone de confort.
if (RG && V) {
  // Le verdict « favorable / moins favorable » compare des mesures de MÊME base : le bon
  // sens à l'horizon du verdict, et l'erreur évitée tous horizons — chacune contre sa
  // valeur tous régimes confondus. La version précédente comparait un bon sens à l'horizon
  // du verdict à… rien, et concluait « favorable » dès que l'erreur évitée dépassait 5 %,
  // y compris avec deux chiffres SOUS la moyenne affichée à côté.
  const dir = RG.direction_horizon ?? RG.direction;
  const dirTous = RG.direction_horizon_tous ?? V.reliability?.direction ?? null;
  const skTous = RG.skill_pct_tous;
  const lecture = lectureRegime();
  const faible = RG.skill_pct !== null && RG.skill_pct < 5;
  display(html`<div class="hm-note">
    <p><strong>Dans quel régime cette prévision est-elle publiée ?</strong>
    Le taux de crédit a bougé de <b>${RG.mouvement_pt.toLocaleString("fr-FR",
      {minimumFractionDigits: 2, maximumFractionDigits: 2})} point</b> sur
    ${RG.fenetre_mois} mois — ${RG.label}, au ${RG.percentile}<sup>e</sup> centile des
    millésimes archivés.</p>
    <p>Le modèle n'a qu'un moteur, le coût du crédit, et sa valeur en dépend
    entièrement. Dans des conditions comparables, sur ${nf0.format(RG.n)} points archivés,
    il a annoncé le bon sens <strong>${nf0.format(dir * 100)} %</strong> du temps à cet
    horizon${dirTous != null ? html` (contre ${nf0.format(dirTous * 100)} % tous régimes
    confondus)` : ""} et ${RG.skill_pct >= 0
      ? html`évité <strong>${nf1.format(RG.skill_pct)} %</strong>`
      : html`ajouté <strong>${nf1.format(Math.abs(RG.skill_pct))} %</strong>`} de l'erreur
    d'une simple prolongation du dernier chiffre${skTous != null ? html` (contre
    ${nf1.format(skTous)} % tous régimes confondus)` : ""}. Le régime actuel est donc
    <b>${lecture}</b> pour ce modèle.
    ${faible ? html` <b>La projection publiée est à prendre avec prudence : le modèle y fait à
             peine mieux qu'une simple reconduction.</b>` : ""}</p>
    ${RG.oat_mouvement_pt != null ? html`<p>En amont, l'OAT à 10 ans a bougé de
    <b>${RG.oat_mouvement_pt.toLocaleString("fr-FR", {minimumFractionDigits: 2,
      maximumFractionDigits: 2})} point</b> sur la même durée${RG.oat_percentile != null
      ? html` (${RG.oat_percentile}<sup>e</sup> centile)` : ""}. Le taux de crédit la suit
    avec plusieurs mois de retard : ce mouvement-là n'est pas encore dans le taux que lit
    le modèle, et le régime le rattrapera à mesure que les banques le répercutent.</p>` : ""}
    <p class="hm-caption">Régimes définis par terciles de l'amplitude du mouvement de taux
    sur ${RG.fenetre_mois} mois, mesurés sur les millésimes archivés. Le centile est donné
    à côté du libellé parce qu'un régime peut être proche d'une frontière. Pourquoi le
    crédit et pas l'OAT : mesuré sur les mêmes millésimes, le mouvement de l'OAT distingue
    bien moins les périodes où le modèle réussit que celui du crédit, qui est le seul taux
    qu'il lit.</p>
  </div>`);
}
```

```js
// COMMENT UTILISER CETTE PRÉVISION — l'assemblage que la page ne faisait pas.
//
// Les deux chiffres qui la déterminent existaient déjà, mais à deux endroits éloignés :
// l'horizon de bascule contre la prévision naïve (archive, section « Prévisions passées »)
// et l'horizon informatif de la trajectoire (carte de la section 3). Croisés, ils
// donnent trois régimes d'usage — et notamment le fait, contre-intuitif pour qui vient
// chercher une prévision, qu'en deçà de la bascule il vaut mieux recopier le dernier
// chiffre connu. Le dire ici coûte quatre lignes et évite un contresens de planification.
if (V && P && P.available && data.crossover_horizon) display(html`<div class="hm-note">
  <p><strong>Comment lire cette prévision, selon l'horizon.</strong> Le modèle n'est pas
  utile partout de la même façon, et les deux bornes ci-dessous sont mesurées, pas
  choisies.</p>
  <p>Ces horizons se comptent à partir du <strong>dernier mois publié</strong>
  (${fmtMonthFR(new Date(data.health.transactions_last_month + "T00:00:00Z"))}), et non
  d'aujourd'hui : les ventes de logements anciens paraissent avec quelques mois de
  décalage. C'est pourquoi le verdict de la page Prévision, qui vise
  ${V.months_ahead} mois devant <em>vous</em>, se lit au ${V.horizon}<sup>e</sup> rang de
  la trajectoire.</p>
  <table class="hm-table">
    <thead><tr><th>Horizon</th><th>Ce qu'il faut retenir</th><th>Pourquoi</th></tr></thead>
    <tbody>
      <tr><td><b>Avant ${moisIso(plusMois(dernierMois, data.crossover_horizon).toISOString())}</b><br>
        <span class="hm-caption">moins de ${data.crossover_horizon} mois</span></td>
        <td>s'en tenir au dernier chiffre connu
          (${nf0.format(P.last_observed)} ventes sur douze mois)</td>
        <td>sur l'archive, le modèle fait <i>moins bien</i> que cette simple prolongation
          jusqu'à ${data.crossover_horizon} mois</td></tr>
      <tr><td><b>De ${moisIso(plusMois(dernierMois, data.crossover_horizon).toISOString())}
        à ${moisIso(plusMois(dernierMois, P.informative_months).toISOString())}</b><br>
        <span class="hm-caption">${data.crossover_horizon} à ${P.informative_months} mois</span></td>
        <td>la zone où le modèle apporte quelque chose</td>
        <td>il passe devant la prévision naïve, et sa trajectoire est encore pilotée par
          des indicateurs déjà publiés</td></tr>
      <tr><td><b>Après ${moisIso(plusMois(dernierMois, P.informative_months).toISOString())}</b><br>
        <span class="hm-caption">au-delà de ${P.informative_months} mois</span></td>
        <td>lire un <i>niveau d'atterrissage</i> (${nf0.format(P.end_value)}), pas un
          chemin mois par mois</td>
        <td>tous les indicateurs sont alors maintenus à leur dernière valeur : la courbe
          répète ce niveau au lieu de le faire évoluer</td></tr>
    </tbody>
  </table>
  ${R && R.projected && R.projected.length ? html`<p class="hm-caption">À côté de ça, le
    <b>taux de crédit des ${R.projected.length} prochains mois est déjà déterminé</b> par
    des taux de marché publiés — c'est la seule projection du site qui ne repose sur
    aucune hypothèse (section 1).</p>` : ""}
</div>`);
```

```js
if (CMP) display(html`<div class="hm-note"><p><strong>Et les autres modèles ?</strong>
  ${CMP.statut}</p><p class="hm-caption"><a href="/previsions-passees#d-autres-modeles-juges-de-la-meme-facon">Voir
  la comparaison des modèles</a> sur la page « Le modèle face au réel ».</p></div>`);
```

## Vérifier les décalages que le modèle a retenus

<div class="hm-caption">
Choisissez un indicateur et déplacez son décalage : le modèle est réestimé avec ce délai,
et la qualité de son ajustement (le R²) monte ou descend. Le délai retenu par le modèle est
celui qui ajuste le mieux sur la période d'entraînement ; ce réglage permet de le vérifier
plutôt que de le croire sur parole.
</div>

```js
const predictorLabels = {rate: "Taux de crédit (toutes durées)", intentions: "Intentions d'achat",
                         unemployment: "Taux de chômage"};
const predictor = view(Inputs.select(Object.keys(predictorLabels), {
  label: "Indicateur à inspecter", format: (k) => predictorLabels[k], value: "rate"
}));
```

```js
// Les 3 courbes (une par prédicteur) sont pré-calculées côté export : changer de
// prédicteur ne fait plus qu'une lecture dans le JSON déjà chargé, jamais de requête.
const sens = data.available ? data.lag_sensitivity[predictor] : null;
```

```js
// Le curseur démarre TOUJOURS sur le décalage retenu par la recherche en grille : c'est
// le point de comparaison, et il se replace quand on change de prédicteur.
const lag = sens
  ? view(Inputs.range([sens.curve[0].lag, sens.curve[sens.curve.length - 1].lag],
                      {label: "Décalage appliqué (mois)", step: 1, value: sens.retained_lag}))
  : null;
```

```js
const lagN = sens ? Math.round(lag) : null;
const atLag = sens ? sens.curve.find((p) => p.lag === lagN) : null;
const dR2 = atLag ? atLag.r2 - sens.retained_r2 : 0;
const dTxt = (dR2 >= 0 ? "+" : "−") + Math.abs(dR2).toFixed(3).replace(".", ",");
```

```js
if (sens) display(html`<div class="hm-panels">
  <div>
    ${kpiCard({label: "R² au décalage choisi",
               value: atLag.r2.toFixed(3).replace(".", ","),
               delta: `${dTxt} vs retenu`, effet: "neutre"})}
    <div class="hm-caption" style="margin-top:0.6rem">
      ${lagN === sens.retained_lag
        ? `Décalage retenu par le modèle : ${sens.retained_lag} mois.`
        : dR2 > 0
          ? `Ce décalage fait mieux que celui retenu (${sens.retained_lag} mois) sur
             l'échantillon complet — attendu : la grille cherche sur la fenêtre
             d'entraînement seule, pour ne pas contaminer le backtest. Un gain ici n'est
             donc pas une erreur du modèle.`
          : `Dégradation de ${Math.abs(dR2).toFixed(3).replace(".", ",")} de R² par rapport
             au décalage retenu (${sens.retained_lag} mois) : la grille avait raison.`}
    </div>
  </div>
  <div>
    ${cadreGraphique({
      titre: `Qualité de l'ajustement selon le décalage : ${predictorLabels[predictor].toLowerCase()}`,
      sousTitre: "R² du modèle de ventes pour chaque décalage de l'indicateur, en mois",
      source: "IGEDD, Banque de France, INSEE ; calcul du site",
      children: withCsvExport(Plot.plot({
      height: 240, marginLeft: 58, marginBottom: 34,
      x: {label: "Décalage (mois)", tickFormat: "d"},
      y: {label: "R² du modèle", grid: true},
      marks: [
        Plot.lineY(sens.curve, {x: "lag", y: "r2", stroke: series.blue, strokeWidth: 2}),
        Plot.dot(sens.curve.filter((p) => p.lag === sens.retained_lag),
                 {x: "lag", y: "r2", fill: series.ink, r: 5}),
        Plot.dot(sens.curve.filter((p) => p.lag === lagN),
                 {x: "lag", y: "r2", stroke: series.ink, r: 8, strokeWidth: 2})
      ]
    }), sens.curve, "previsions-sensibilite-decalage-" + predictor)})}
    <div class="hm-caption">Point plein = décalage retenu · cercle = votre choix.</div>
  </div>
</div>`);
```

```js
// Superposition prédicteur décalé / transactions. Les deux séries n'ont ni la même unité
// ni le même ordre de grandeur (900 000 ventes contre un taux de 3 %) : elles sont donc
// centrées-réduites, comme la vue « intentions » de la page Environnement. On compare des
// FORMES — c'est bien ce que le décalage cherche à aligner.
function zscore(rows) {
  const vals = rows.map((r) => r.value).filter((v) => v != null);
  const mu = vals.reduce((a, b) => a + b, 0) / vals.length;
  const sd = Math.sqrt(vals.reduce((a, b) => a + (b - mu) ** 2, 0) / vals.length);
  return rows.map((r) => ({...r, value: sd > 0 ? (r.value - mu) / sd : 0}));
}
```

```js
if (sens) display(multiLine({
  rows: [
    ...histo(zscore(sens.transactions_series)).map((d) => ({...d, series: "Ventes (cumul 12 mois)"})),
    // Rogné APRÈS le décalage : filtrer avant ferait glisser la fenêtre affichée du
    // nombre de mois du décalage, et les deux courbes ne couvriraient plus la même période.
    ...histo(zscore(sens.predictor_series).map((d) => {
      const t = new Date(d.date + "T00:00:00Z");
      t.setUTCMonth(t.getUTCMonth() + lagN);
      return {date: t.toISOString().slice(0, 10), value: d.value,
              series: `${predictorLabels[predictor]} décalé +${lagN} m`};
    }))
  ],
  meta: [{name: "Ventes (cumul 12 mois)", color: series.ink},
         {name: `${predictorLabels[predictor]} décalé +${lagN} m`, color: series.blue, dash: true}],
  yLabel: "Écarts-types (séries centrées-réduites)", height: 320,
  yPct: true, lastLabels: false, valueFmt: (v) => nf1.format(v) + " σ", width,
  filename: "previsions-alignement-" + predictor,
  titre: `Ventes et ${predictorLabels[predictor].toLowerCase()}, décalé de ${lagN} mois`,
  // Le dernier mois de VENTES : l'indicateur décalé court au-delà, par construction.
  dernier: `${dernierPoint(histo(sens.transactions_series))} (ventes)`,
  sousTitre: "Séries centrées-réduites, en écarts-types : on compare des formes, pas des niveaux · France",
  source: "IGEDD, Banque de France, INSEE ; calcul du site"
}));
```

## Ce qu'on a essayé, et qui ne marche pas

Un site qui ne montre que ce qui a marché laisse croire que tout ce qu'on essaie marche.
Les idées ci-dessous paraissaient bonnes — plusieurs figuraient au plan de ce site, une a
été affirmée pendant des semaines avant d'être vérifiée. Toutes ont été mesurées, puis
écartées. Les publier est le pendant naturel de la page des prévisions
passées : là on montre où le modèle se trompe, ici ce qu'on a renoncé à lui ajouter.

Le seuil pour qu'un indicateur entre dans le modèle est le même pour tous : **éviter au
moins 5 % d'erreur sur des données qu'il n'a pas vues**, et l'éviter sur au moins **trois
des quatre plages d'horizon — 1 à 3 mois, 4 à 6, 7 à 12, et 13 à 18**. Jamais sur sa
capacité à coller au passé : c'est exactement ce qui fait entrer des indicateurs inutiles.

Pourquoi quatre plages plutôt qu'une moyenne ? Parce que l'erreur du modèle n'a rien à voir
d'une plage à l'autre, comme le montre le tableau ci-dessous. Une moyenne unique laisserait
passer un indicateur qui n'améliore qu'une plage étroite, ce qui n'est pas un progrès du
modèle mais une coïncidence localisée. C'est précisément le cas de la première idée
ci-dessous : la seule plage qu'elle franchit est celle où le modèle est de toute façon
battu par une simple prolongation du dernier chiffre connu.

```js
// Ces chiffres étaient ÉCRITS EN DUR dans le paragraphe ci-dessus (« il perd en deçà de six
// mois et lui prend 40 % d'erreur au-delà d'un an ») : exacts au jour où ils ont été tapés,
// et régénérés par rien. Ils viennent maintenant de l'archive, comme le verdict.
if (data.horizon_blocks && data.horizon_blocks.length) display(html`<table class="hm-table">
  <thead><tr><th>Plage d'horizon</th><th>Erreur du modèle</th>
    <th>Erreur d'une prévision naïve</th><th>Erreur évitée</th></tr></thead>
  <tbody>${data.horizon_blocks.map((b) => html`<tr>
    <td>${b.bloc} mois</td>
    <td>${nf1.format(b.mape)} %</td>
    <td>${nf1.format(b.naive_mape)} %</td>
    <td style=${{color: b.skill_pct >= 0 ? delta.positive : delta.negative, fontWeight: 600}}>
      ${b.skill_pct >= 0 ? "+" : "−"}${nf1.format(Math.abs(b.skill_pct))} %</td>
  </tr>`)}</tbody>
</table>`);
```

```js
// Ces entrées sont des CONSTANTES DATÉES côté export (voir REFUTATIONS dans
// web/export/reperes.py), pas des métriques recalculées : chaque mesure a coûté un backtest de
// plusieurs centaines de millésimes, et ce sont des résultats sur la MÉTHODE, qui ne
// bougent pas d'une semaine à l'autre.
const REF = data.refutations ?? [];
```

```js
// Une liste DÉPLIABLE : sept cartes ouvertes faisaient plusieurs écrans de texte dense.
// Fermées, elles se lisent comme un sommaire — l'idée et son verdict chiffré ; ouvertes,
// elles donnent le raisonnement complet.
if (REF.length) display(html`<p class="hm-caption">Cliquez une idée pour lire ce qu'elle
  promettait et ce qu'on en a retenu.</p>`);
if (REF.length) display(html`<div class="hm-refutations">
  ${REF.map((r) => html`<details class="hm-refutation">
    <summary><span class="hm-refutation__titre">${r.titre}</span>
      <span class="hm-refutation__mesure">${r.mesure}</span></summary>
    <p class="hm-refutation__idee"><b>L'idée.</b> ${r.idee}</p>
    <p class="hm-refutation__lecon"><b>Ce qu'on en retient.</b> ${r.lecon}</p>
    ${r.page ? html`<p class="hm-caption"><a href=${r.page.href}>${r.page.libelle}</a></p>` : ""}
    <p class="hm-caption">Mesuré le ${r.mesure_le}.</p>
  </details>`)}
</div>`);
```

<div class="hm-caption">
Aucune de ces idées n'est absurde, et plusieurs sont utilisées ailleurs dans la
profession. Elles ne résistent simplement pas à l'épreuve qui compte : tenir sur des
données jamais vues — pour le modèle, faire mieux qu'une prévision qui prolonge le dernier
chiffre connu ; pour un classement, garder le même sens d'un cycle au suivant.
</div>

<div class="hm-shortcuts" style="margin-top:1.6rem">
  <span class="lead">Voir aussi :</span>
  <a class="hm-shortcut" href="/previsions">La prévision en cours</a>
  <a class="hm-shortcut" href="/previsions-passees">Nos prévisions passées, face au réel</a>
</div>
