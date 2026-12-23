---
title: Prévision et scénarios
toc: false
---

```js
import {cardGrid, kpiCard, legendStatic, withCsvExport, cadreGraphique, filterYears, nf0, nf1, fmtMonthFR, Plot, TIP, d3, svg} from "./components/hm.js";
import {series, donnees, ui} from "./components/theme.js";
import {periodFilter} from "./components/period.js";
import {computeScenario} from "./components/api.js";
import {courbeComparee, finsAncien, legendeComparee} from "./components/comparaisons.js";
```

```js
// Le modèle est réajusté chaque semaine par web_export.py (via api.engine, sans Flask) et
// publié ici en JSON : aucun serveur à joindre pour un visiteur. Les scénarios appliquent
// en JS la même formule fermée que `forecast.scenario` (computeScenario, components/api.js).
//
// PAGE GRAND PUBLIC depuis le 2026-10-20 : une réponse, son pourquoi, jusqu'où s'y fier,
// et des scénarios en unités parlantes. Tout ce qui dit COMMENT le chiffre est fabriqué —
// équations, recalage, entrées figées, régime de taux, comparaison des modèles — est sur
// /methode-prevision. Une explication nouvelle va là-bas, pas ici.
const data = await FileAttachment("./data/previsions.json").json();
const R = data.available ? data.rate : null;
const T = data.available ? data.transactions : null;
const P = data.available ? data.projection : null;
const V = data.available ? data.verdict : null;
// Les deux chemins (crédit inchangé, crédit suivant l'OAT) et leur titre : page_comparaisons.py.
const A = (await FileAttachment("./data/comparaisons.json").json()).ancien;
// L'échéance des titres : la fin de l'année (`verdict.fin_annee`, 2026-12-22). Le mois du verdict,
// à six mois du lecteur, reste dit comme une étape.
const E = V?.fin_annee ?? V;
const W = E?.pourquoi ?? null;
const ARCHIVE = await FileAttachment("./data/archive.json").json();
// Les ventes OBSERVÉES jusqu'au dernier chiffre publié. La série du modèle (T.series)
// s'arrête au dernier mois AJUSTÉ — celui où les trois indicateurs sont connus, quelques
// mois plus tôt — et la courbe rouge laissait un trou de plusieurs mois avant la
// projection. Le réalisé complet est celui de l'archive des prévisions.
// Le réalisé de l'archive commence en 2009 : avant, on reprend la série du modèle, pour
// que « Tout l'historique » montre bien tout l'historique.
const REALISE = (() => {
  const archive = (ARCHIVE.realized ?? []).map((r) => ({date: new Date(r.date), v: r.value}));
  const debut = archive.length ? archive[0].date : null;
  const avant = (T?.series ?? []).filter((r) => r.observed != null && (!debut || new Date(r.date) < debut))
    .map((r) => ({date: new Date(r.date), v: r.observed}));
  return avant.concat(archive);
})();
// L'épisode en cours, s'il est de ceux où le modèle perd contre la naïve : la moyenne
// depuis 2009 ne doit pas être le seul score montré quand le régime actuel est perdant.
const EP_PERD = (() => {
  const e = (ARCHIVE.episodes ?? []).at(-1);
  return e && e.skill != null && e.skill <= -0.01 ? e : null;
})();
```

```js
// La frise de période, comme sur les autres onglets. Elle ne rogne que l'AFFICHAGE de
// l'historique : le modèle reste ajusté sur toute la profondeur disponible.
const periode = Generators.input(periodFilter({
  min: data.period.min, max: data.period.max,
  presets: [["5 ans", 5], ["10 ans", 10], [`Depuis ${data.period.min}`, null]],
  // Au premier passage, les années récentes : sur tout l'historique, les dix-huit mois
  // projetés n'occupaient qu'un liseré au bord droit — la prévision est le sujet de la page.
  defaut: [Math.max(data.period.min, data.period.max - 5), data.period.max],
}));
```

```js
// --- Mise en forme commune ------------------------------------------------------------
// Des chiffres ARRONDIS, partout où un lecteur les lit : « 902 161 » avec une incertitude
// de ± 80 000 affiche une précision que le modèle n'a pas. Le millier pour un niveau, la
// dizaine de milliers pour les bornes d'une fourchette.
const k1 = (v) => nf0.format(Math.round(v / 1000) * 1000);
const k10 = (v) => nf0.format(Math.round(v / 10000) * 10000);
// Jamais de zéro signé (« −0 ») : une valeur qui s'arrondit à zéro s'écrit sans signe,
// comme partout ailleurs sur le site (commun._variation côté Python).
const signe = (v, f = k1) => {
  const txt = f(Math.abs(v));
  return (/^0([,.]0*)?$/.test(txt) ? "" : v > 0 ? "+" : v < 0 ? "−" : "") + txt;
};
const pct1 = (v) => signe(v, (x) => nf1.format(x)) + " %";
const moisIso = (iso) => fmtMonthFR(new Date(String(iso).slice(0, 10) + "T00:00:00Z"));
const plusMois = (iso, n) => {
  const t = new Date(String(iso).slice(0, 10) + "T00:00:00Z");
  t.setUTCMonth(t.getUTCMonth() + n);
  return t;
};
// Une part dite en mots (« un tiers », « la moitié ») quand elle tombe près d'une fraction
// simple ; sinon en pourcentage arrondi.
function partEnMots(p) {
  const F = [[1 / 4, "un quart"], [1 / 3, "un tiers"], [1 / 2, "la moitié"],
             [2 / 3, "deux tiers"], [3 / 4, "les trois quarts"]];
  const proche = F.find(([v]) => Math.abs(v - p) <= 0.03);
  return proche ? proche[1] : `${nf0.format(p * 100)}\u00a0%`;
}
const moisCourt = d3.utcFormat("%b %Y");   // « sept. 2026 » (locale française posée par hm.js)
const dernierMois = data.available ? data.health.transactions_last_month : null;
const moisObserve = dernierMois ? moisIso(dernierMois) : "—";
```

```js
// Le pictogramme de la page (charte d'illustration, journal 05) : décoratif.
import {picto} from "./components/hm.js";
display(picto("previsions", {taille: 64, classe: "hm-picto hm-picto-tete hm-picto-page hm-picto-grand"}));
```

# Prévision des ventes

<!--
  CHAPEAU STATIQUE, rendu au build — voir CLAUDE.md, « Texte statique : aucun chiffre, aucun état ».
  Format des pages de marché (Ancien, 2026-12-14) : le titre est la phrase GÉNÉRÉE du verdict
  (verdict.py), le statique se lit en surtitre ; un écran par question, le reste replié.
-->

<div class="hm-page-une" hidden></div>

```js
// LE VERDICT en titre : la phrase est GÉNÉRÉE (web/export/verdict.py). Elle a été écrite
// dans le HTML au build pour les robots : une seule à l'écran. UNE mesure de fiabilité ici,
// celle de l'échéance annoncée ; les autres sont sur les pages Méthode et Face au réel.
if (V) {
  document.querySelector(".hm-chapeau-chiffre [data-double]")?.remove();
  const une = A?.titre_page ?? V.sentence;
  display(html`<p class=${une.length > 90 ? "hm-une hm-une--long" : "hm-une"}>${une}</p>`);
  display(html`<p class="hm-sous-une">${A?.sous_titre_page ?? html`Fourchette probable : de ${k10(E.lo)} à ${k10(E.hi)}
    ventes, huit fois sur dix.`}${EP_PERD
    ? html` Mais dans l'épisode en cours, il fait moins bien qu'une prévision naïve.` : ""}</p>`);
} else if (!data.available) display(html`<div class="hm-api-offline">
  <div class="hm-api-offline-title">Modèle non calibré à la dernière publication</div>
  <p>${data.reason}</p>
  <p>En attendant, <a href="/synthese">la synthèse du marché</a> et les pages de détail
  restent complètes.</p>
</div>`);
```

<p class="hm-lead-court">Cette page projette les ventes de logements anciens en France pour
les mois qui viennent, à partir de trois indicateurs publics : le taux du crédit immobilier,
l'envie d'acheter des ménages et le chômage. Elle dit où va le marché, d'où vient ce
mouvement, jusqu'à quel point s'y fier, et ce qui changerait si les conditions changeaient.
La fabrication du chiffre est sur la page <a href="/methode-prevision">Méthode</a>.</p>

```js
// Les deux scénarios de crédit, côte à côte : la prévision centrale et ce que donnerait un crédit
// qui suit l'OAT déjà publiée. Sans second chemin (l'étage 1 n'éloigne pas le crédit), une case.
const pct0 = (v) => { const r = Math.round(v); return (r > 0 ? "+" : r < 0 ? "−" : "") + Math.abs(r); };
const chiffreCase = (v, n, quand) => html`<div><p class="n">${pct0(v)}&nbsp;%</p><p>${n} ventes ${quand}</p></div>`;
if (A) display(html`<div class="hm-face-grille hm-scenarios-tete">
  <section class="hm-face-carte"><h2>Si le crédit reste à ${A.credit.actuel}</h2>
    <p class="hm-face-sur">La prévision centrale du Baromètre</p>
    <div class="hm-chiffres-scenario">${chiffreCase(A.bout.pct, k1(A.bout.v), A.bout.quand)}</div></section>
  ${A.bout.v_oat != null ? html`<section class="hm-face-carte"><h2>S'il suit les taux de marché</h2>
    <p class="hm-face-sur">Un scénario : crédit vers ${A.credit.projete}, ${A.credit.quand}</p>
    <div class="hm-chiffres-scenario">${chiffreCase(A.bout.pct_oat, `≈ ${k1(A.bout.v_oat)}`, A.bout.quand)}</div></section>` : ""}
</div>`);
// Sur téléphone, le chiffre avant le texte : la fraîcheur, le chapeau et « Voir aussi » passent
// sous les cartes. Le HTML du build ne change pas (les robots lisent le chapeau à sa place).
if (A && window.matchMedia("(max-width: 640px)").matches) {
  let apres = document.querySelector(".hm-scenarios-tete")?.closest("#observablehq-main > *");
  for (const sel of [".hm-fraicheur", ".hm-lead-court", ".hm-suite"]) {
    const bloc = document.querySelector(sel)?.closest("#observablehq-main > *");
    if (apres && bloc) { apres.after(bloc); apres = bloc; }
  }
}
```

<div id="hm-period-slot"></div>

```js
// Les deux cartes qui ouvraient cette section répétaient le verdict juste au-dessus
// (même chiffre, même fourchette) : retirées le 2026-10-20. La fin de projection est
// désormais dite là où elle sert, dans « Peut-on s'y fier ? ».
const finInfo = P && P.available ? moisIso(plusMois(dernierMois, P.informative_months).toISOString()) : null;
const finProj = P && P.available ? moisIso(P.series[P.series.length - 1].date) : null;
```

```js
// La courbe : le réalisé, la prévision centrale et sa fourchette, le second chemin en points.
// Les chiffres des autres prévisionnistes sont sur /previsions-comparees et la Synthèse.
if (A) {
  const depuis = `${Math.min(periode[0], periode[1])}-01-01`;
  const reel = REALISE.map((r) => [r.date.toISOString().slice(0, 10), r.v]);
  display(cadreGraphique({
    titre: "Ventes de logements anciens sur douze mois",
    sousTitre: `${A.cible.date < A.bout.date ? `Première étape, à six mois (${A.cible.mois}) : ${k1(A.cible.v)} ventes. ` : ""}La fourchette est celle de la prévision centrale : 8 cas sur 10 · France`,
    dernier: `${moisObserve} (observé)`, legende: legendeComparee({scenario: A.scenario.length > 0, reperes: false}),
    source: "IGEDD ; projection du modèle du site (taux de crédit, intentions d'achat, chômage)",
    children: courbeComparee({...A, historique: reel}, width, {depuis, jusqua: A.bout.date, reperes: false, dernier: true, height: 400,
      fins: finsAncien(A), fichier: "previsions-projection",
      aria: "Ventes de logements anciens sur douze mois, prévision centrale et scénario où le crédit suit l'OAT"}),
  }));
  // La fin de la projection ne se lit qu'ici, et comme un risque (page_comparaisons, `risque`).
  display(html`<div class="hm-deux-notes">
    ${A.phrase_fiabilite ? html`<div><h3>Jusqu'où s'y fier</h3><p>${A.phrase_fiabilite}</p></div>` : ""}
    ${A.risque?.texte ? html`<div class="hm-note"><h3>${A.risque.titre}</h3><p>${A.risque.texte}</p></div>` : ""}</div>`);
  if (A.bout.v_oat != null) display(html`<p class="hm-caption">Le second chemin est un scénario, pas une seconde prévision&nbsp;:
    rejoué sur le passé, ajouter le crédit projeté n'a pas rendu la prévision plus juste. Il reste donc à
    part, sans fourchette.</p>`);
}
```

```js
// LE POURQUOI, en clair. Le verdict disait où va le marché, jamais pourquoi — et la
// réponse n'est pas celle qu'on attend. La décomposition est calculée par l'export
// (engine.decomposition) et s'additionne exactement au mouvement projeté : l'effet de
// chaque indicateur, plus la résorption de l'écart entre le marché et ce que les
// indicateurs expliquent. C'est cette seconde part, la plus fragile, qu'il fallait dire.
const SEUIL = 500;   // en deçà, un effet est du bruit d'arrondi : « n'ajoute rien »
const NOMS = {kr: "Taux du crédit immobilier", ki: "Intentions d'achat", kc: "Chômage"};
// Libellés courts pour le graphique sur téléphone : les longs étaient coupés par la marge.
const NOMS_COURTS = {kr: "Taux du crédit", ki: "Intentions d'achat", kc: "Chômage",
                     ecart: W?.ecart_actuel > 0 ? "Excès qui s'efface" : "Retard comblé", total: "Total"};
const SUJETS = {kr: "le taux du crédit immobilier", ki: "les intentions d'achat", kc: "le chômage"};
const CONTRIB = W ? [
  ...W.entrees.map((e) => ({cle: e.cle, nom: NOMS[e.cle], v: e.effet})),
  {cle: "ecart", nom: W.ecart_actuel > 0 ? "Excès de ventes qui s'efface" : "Retard de ventes comblé", v: W.resorption},
] : [];
const mouvement = W ? W.cible.valeur - W.depuis.valeur : null;
```

```js
// L'ÉCRAN DU POURQUOI. Titre GÉNÉRÉ ici, depuis la décomposition : le facteur qui pèse le
// plus. Puis la phrase-clé (part de l'indicateur, part de l'hypothèse), écrite seulement si
// toutes les contributions vont dans le sens du mouvement — sinon des « parts » n'auraient
// pas de sens. Le détail facteur par facteur est replié sous « Aller plus loin ».
const DE = {kr: "du taux du crédit immobilier", ki: "des intentions d'achat", kc: "du chômage"};
function titrePourquoi() {
  if (Math.abs(mouvement) < SEUIL) return `D'ici ${E.target_month}, la projection ne bouge presque pas.`;
  const sens = mouvement < 0 ? "Le recul" : "La hausse";
  const premier = [...CONTRIB].sort((a, b) => Math.abs(b.v) - Math.abs(a.v))[0];
  return premier.cle === "ecart"
    ? `${sens} projeté${mouvement < 0 ? "" : "e"} vient surtout d'une hypothèse\u00a0: ${W.ecart_actuel > 0 ? "l'excès de ventes d'aujourd'hui s'efface" : "le retard de ventes d'aujourd'hui se comble"}.`
    : `${sens} projeté${mouvement < 0 ? "" : "e"} vient surtout ${DE[premier.cle]}.`;
}
const viennent = (part) => `${part} ${/^(deux|les) /.test(part) ? "viennent" : "vient"}`;
function phraseCle() {
  const entrees = W.entrees.reduce((a, e) => a + e.effet, 0);
  const memeSens = [entrees, W.resorption].every((v) => Math.abs(v) < SEUIL || Math.sign(v) === Math.sign(mouvement));
  const moteurs = W.entrees.filter((e) => Math.abs(e.effet) >= SEUIL).map((e) => DE[e.cle]);
  const sens = mouvement < 0 ? "recul" : "hausse";
  return memeSens && Math.abs(mouvement) >= SEUIL && moteurs.length && Math.abs(W.resorption) >= SEUIL
    ? html` ${partEnMots(entrees / mouvement).replace(/^./, (c) => c.toUpperCase())} de ce ${sens}
      vient ${moteurs.join(" et ")}&nbsp;; ${viennent(partEnMots(W.resorption / mouvement))} de ce qu'on vend
      aujourd'hui ${W.ecart_actuel > 0 ? "plus" : "moins"} que le crédit, l'envie d'acheter et l'emploi ne le
      justifient, et que nous supposons que les ventes y reviennent.` : "";
}
// L'ESCALIER (charte d'illustration validée le 2026-12-14, journal 05) : du dernier chiffre
// publié au mois visé, une marche par cause, en ventes sur douze mois. Le départ en neutre
// chaud, chaque marche hachurée, l'arrivée en brique pointillée (code des données : c'est
// une prévision). Une marche plate dit qu'un indicateur ne bouge pas d'ici le mois visé :
// au-delà de son dernier point publié, le modèle le reporte à plat. Axe tronqué, marqué.
function graphiqueDecomposition(w) {
  const court = w < 520;
  const pas = CONTRIB.map((d) => ({...d, nom: NOMS_COURTS[d.cle]}));
  const dep = W.depuis.valeur, arr = W.cible.valeur;
  let cur = dep;
  const cols = [{t: "dep", lo: null, hi: dep, v1: k1(dep), l: [moisCourt(new Date(W.depuis.mois)), "dernier chiffre"]}];
  for (const d of pas) {
    const nul = Math.abs(d.v) < SEUIL;
    cols.push({t: nul ? "nul" : "pas", lo: Math.min(cur, cur + d.v), hi: Math.max(cur, cur + d.v),
               niveau: cur + d.v, v1: nul ? "rien" : signe(d.v), l: coupe(d.nom)});
    cur += d.v;
  }
  cols.push({t: "arr", lo: null, hi: arr, v1: `≈\u00a0${k1(arr)}`, l: [E.target_month, "projection"]});
  const niveaux = cols.flatMap((c) => [c.lo, c.hi]).filter((v) => v != null);
  const etendue = d3.max(niveaux) - d3.min(niveaux) || 1;
  const bas = d3.min(niveaux) - etendue * 0.9, haut = d3.max(niveaux) + etendue * 0.15;
  const H = court ? 220 : 250, Y0 = H - 46, Y1 = 30;
  const y = (v) => Y0 - (v - bas) / (haut - bas) * (Y0 - Y1);
  const n = cols.length, gap = court ? 10 : 22, cw = (w - 24 - gap * (n - 1)) / n;
  const x = (i) => 16 + i * (cw + gap);
  const hach = (x0, y0, h) => d3.range(y0 + 4, y0 + h, 4).map((yy) =>
    svg`<line x1=${x0} y1=${yy} x2=${x0 + cw} y2=${yy} stroke="#D9D1C1" stroke-width="0.6"></line>`);
  let niveauPrec = null;
  const marques = cols.map((c, i) => {
    const x0 = x(i), cx = x0 + cw / 2;
    const fil = niveauPrec == null ? "" : svg`<line x1=${x(i - 1) + cw} y1=${y(niveauPrec)} x2=${x0} y2=${y(niveauPrec)} stroke=${ui.subtle} stroke-width="0.8" stroke-dasharray="2 3"></line>`;
    let forme, haut_ = y(c.hi);
    if (c.t === "dep") { forme = svg`<rect x=${x0} y=${y(c.hi)} width=${cw} height=${Y0 - y(c.hi)} fill="#EDE6D8" stroke=${donnees.realise} stroke-width="1.1"></rect>`; niveauPrec = c.hi; }
    else if (c.t === "pas") { forme = svg`<rect x=${x0} y=${y(c.hi)} width=${cw} height=${y(c.lo) - y(c.hi)} fill="#FBF8F2" stroke=${donnees.realise} stroke-width="1.1"></rect>${hach(x0, y(c.hi), y(c.lo) - y(c.hi))}`; niveauPrec = c.niveau; }
    else if (c.t === "nul") { forme = svg`<line x1=${x0} y1=${y(c.niveau)} x2=${x0 + cw} y2=${y(c.niveau)} stroke=${donnees.realise} stroke-width="1.6"></line>`; haut_ = y(c.niveau); niveauPrec = c.niveau; }
    else { forme = svg`<rect x=${x0} y=${y(c.hi)} width=${cw} height=${Y0 - y(c.hi)} fill=${donnees.fourchette} fill-opacity="0.16" stroke=${donnees.prevision} stroke-width="1.2" stroke-dasharray="4 3"></rect>`; }
    const coul = c.t === "arr" ? donnees.prevision : c.t === "dep" ? donnees.realise : ui.subtle;
    return svg`${fil}${forme}
      <text x=${cx} y=${haut_ - 9} text-anchor="middle" class="hm-serif-svg" font-size=${court ? 13 : 15} font-weight="600" fill=${coul}>${c.v1}</text>
      ${c.l.map((t, j) => svg`<text x=${cx} y=${Y0 + 17 + j * 13} text-anchor="middle" font-size=${court ? 11 : 12} fill=${ui.subtle}>${t}</text>`)}`;
  });
  const plot = svg`<svg viewBox=${`0 0 ${w} ${H}`} width=${w} style="max-width:100%;height:auto" role="img"
      aria-label=${`Du dernier chiffre publié à ${E.target_month} : ${cols.map((c) => `${c.l.join(" ")} ${c.v1}`).join(" ; ")}`}>
    <line x1="0" y1=${Y0} x2=${w} y2=${Y0} stroke=${donnees.realise} stroke-width="1"></line>
    <path d=${`M3 ${Y0 - 5} l6 -4 M3 ${Y0 + 1} l6 -4`} stroke=${donnees.realise} stroke-width="0.8"></path>
    ${marques}</svg>`;
  return withCsvExport(plot, [{facteur: "Dernier chiffre", ventes: Math.round(dep)},
    ...pas.map(({nom, v}) => ({facteur: nom, ventes: Math.round(v)})),
    {facteur: `Projection ${E.target_month}`, ventes: Math.round(arr)}], "previsions-decomposition");
}
// Un libellé sur deux lignes, coupé au mot le plus proche du milieu.
function coupe(t) {
  const m = t.split(" ");
  if (m.length < 2) return [t];
  let best = 1, ecart = Infinity;
  for (let i = 1; i < m.length; i++) {
    const e = Math.abs(m.slice(0, i).join(" ").length - m.slice(i).join(" ").length);
    if (e < ecart) { ecart = e; best = i; }
  }
  return [m.slice(0, best).join(" "), m.slice(best).join(" ")];
}
if (W) display(html`<section class="hm-ecran">
  <div><h2 class="hm-ecran-titre">${titrePourquoi()}</h2>
    <p>Entre ${moisIso(W.depuis.mois)} et ${E.target_month}, la projection passe de
    ${k1(W.depuis.valeur)} à ${k1(W.cible.valeur)} ventes sur douze mois, soit
    <b>${signe(mouvement)}</b>.${phraseCle()}</p>
    <a class="hm-lien-fort" href="#aller-plus-loin">Le mouvement, facteur par facteur →</a></div>
  <figure>${resize((w) => graphiqueDecomposition(Math.min(w, 740)))}
    <figcaption>Du dernier chiffre publié à l'échéance annoncée, en ventes sur douze mois ; une marche plate : l'indicateur ne bouge pas d'ici là, le modèle le reporte à plat · IGEDD, Banque de France, INSEE ; modèle du site</figcaption></figure>
</section>`);
```

```js
// LES BORNES D'USAGE, en MOIS NOMMÉS et en IMAGE : une frise de la projection en trois
// zones, dont la largeur suit le nombre de mois. Le titre nomme la zone où le modèle
// apporte une information ; le texte porte LA mesure de fiabilité de la page (celle de
// l'échéance annoncée). Comment ces bornes sont mesurées : page Méthode.
if (P && P.available && data.crossover_horizon) {
  const h0 = Math.max(1, data.crossover_horizon), h1 = P.informative_months, hN = P.series.length;
  const mois = (h) => moisCourt(plusMois(dernierMois, h));
  const moisLong = (h) => moisIso(plusMois(dernierMois, h).toISOString());
  const zones = [
    h0 > 1 ? {cls: "naive", n: h0 - 1, de: mois(1), a: mois(h0 - 1),
              titre: "Le dernier chiffre connu fait aussi bien",
              texte: `s'en tenir à ${k1(P.last_observed)} ventes`} : null,
    h1 >= h0 ? {cls: "modele", n: h1 - h0 + 1, de: mois(h0), a: mois(h1),
              titre: "Le modèle apporte une vraie information",
              texte: E.horizon >= h0 && E.horizon <= h1 ? `dont l'échéance annoncée : ${E.target_month}` : ""} : null,
    hN > h1 ? {cls: "niveau", n: hN - h1, de: mois(h1 + 1), a: mois(hN),
              titre: "Un ordre de grandeur",
              texte: `la courbe se fige vers ${k1(P.end_value)} ventes${E.horizon > h1 ? `, dont l'échéance annoncée : ${E.target_month}` : ""}`} : null,
  ].filter(Boolean);
  const titre = h1 >= h0
    ? `Le modèle apporte une vraie information ${h0 === h1 ? `pour ${moisLong(h0)}` : `de ${moisLong(h0)} à ${moisLong(h1)}`}.`
    : "Sur cette projection, le dernier chiffre connu fait aussi bien que le modèle.";
  display(html`<section class="hm-ecran">
    <div><h2 class="hm-ecran-titre">${titre}</h2>
      <p>${h0 > 1 ? html`Plus tôt, un cumul de douze mois bouge peu et le dernier chiffre connu suffit. ` : ""}Plus
      tard, les indicateurs ne sont pas encore publiés&nbsp;: la courbe garde sa dernière valeur, et le niveau
      n'est qu'un ordre de grandeur${E.horizon > h1 ? `, ${E.target_month} compris (le sens, lui, reste mesuré à cette échéance)` : ""}.</p>
      <a class="hm-lien-fort" href="/previsions-passees">Nos prévisions passées, face au réel →</a></div>
    <figure><div class="hm-frise hm-frise--colonne" role="img" aria-label=${zones.map((z) => `${z.de} à ${z.a} : ${z.titre}`).join(" ; ")}>
      ${zones.map((z) => html`<div class="hm-frise-zone hm-frise-zone--${z.cls}" style=${{flexGrow: z.n}}>
        <div class="hm-frise-dates">${z.de === z.a ? z.de : `${z.de} → ${z.a}`}</div>
        <div class="hm-frise-titre">${z.titre}</div>
        ${z.texte ? html`<div class="hm-frise-texte">${z.texte}</div>` : ""}
      </div>`)}
    </div>
    <figcaption>Les mois se comptent depuis le dernier chiffre publié (${moisObserve}).
      <a href="/methode-prevision">Comment ces bornes sont mesurées</a></figcaption></figure>
  </section>`);
}
```

<h2 class="hm-ecran-titre" id="scenarios">Et si les conditions changeaient ?</h2>

Choisissez un scénario, ou réglez vous-même les trois leviers. Le résultat se lit par rapport
à la prévision centrale, en fin de projection, plus loin que les titres : c'est le temps qu'il faut pour qu'un
changement d'aujourd'hui atteigne pleinement les ventes.


```js
const base = data.available ? data.scenario_baseline : null;
const r1 = (v) => Math.round(v * 10) / 10;
const r01 = (v) => Math.round(v * 100) / 100;
```

```js
// Trois curseurs en UNITÉS PARLANTES. Le taux était réglé en « points d'OAT » et l'envie
// d'acheter en écarts-types (« 0,4 ») : deux unités que personne ne lit. Le taux se règle
// désormais directement en taux du crédit, converti en OAT pour la formule (étage 1 :
// le taux du crédit suit l'OAT avec un coefficient publié sur la page Méthode) ; l'envie
// d'acheter se règle en cinq crans relatifs à aujourd'hui, un cran valant un demi
// écart-type de l'enquête INSEE.
//
// Les éléments sont gardés dans des CONSTANTES avant `view()` : c'est ce qui permet aux
// boutons de scénario de leur écrire une valeur (`viewof` n'existe pas dans Framework).
const ENVIES = new Map([["Nettement en baisse", -1], ["En baisse", -0.5], ["Inchangée", 0],
                        ["En hausse", 0.5], ["Nettement en hausse", 1]]);
const tauxInput = base ? Inputs.range([2, 5], {label: "Taux du crédit immobilier (%, de 2 à 5)",
  step: 0.01, value: r01(base.rate_now)}) : null;
const chomInput = base ? Inputs.range([6.5, 11], {label: "Taux de chômage (%, de 6,5 à 11)",
  step: 0.1, value: r1(base.unemployment)}) : null;
// Une saisie hors bornes restait affichée sans effet : elle est ramenée à la borne.
for (const entree of [tauxInput, chomInput]) {
  const n = entree?.querySelector('input[type="number"]');
  n?.addEventListener("change", () => {
    const v = n.value === "" ? NaN : +n.value, borne = Math.min(+n.max, Math.max(+n.min, v));
    if (Number.isNaN(v)) { n.value = entree.value; return; }
    if (borne !== v) { n.value = borne; n.dispatchEvent(new Event("input", {bubbles: true})); }
  });
}
// Le libellé ne nomme que la case du nombre : le curseur, à côté, prend le même.
for (const [entree, nom] of [[tauxInput, "Taux du crédit immobilier, en %"], [chomInput, "Taux de chômage, en %"]])
  entree?.querySelector('input[type="range"]')?.setAttribute("aria-label", nom);
// Une liste déroulante plutôt que cinq boutons radio : sur téléphone, les cinq crans
// passaient sur trois lignes, et le libellé se retrouvait loin de son réglage.
const envieInput = base ? Inputs.select(ENVIES, {label: "Envie d'acheter des ménages",
  value: 0}) : null;
```

```js
// SCÉNARIOS NOMMÉS : ils écrivent dans les curseurs, qui restent la source de vérité — le
// lecteur voit ainsi à quelles hypothèses correspond le scénario choisi.
// Le dernier mois de taux du crédit que l'étage 1 déduit de l'OAT déjà publiée.
const OAT_IMPLIQUE = R && R.projected && R.projected.length ? R.projected[R.projected.length - 1] : null;
const SCENARIOS = base ? [
  {nom: "Sans changement", taux: r01(base.rate_now), chom: r1(base.unemployment), envie: 0,
   aide: "Les conditions actuelles, prolongées : le résultat est la prévision centrale."},
  {nom: "Détente du crédit", taux: r01(base.rate_now - 0.4), chom: r1(base.unemployment), envie: 0.5,
   aide: "Le taux du crédit baisse de 0,4 point et les ménages reprennent confiance."},
  // Revue du 2026-12-06 : l'étage 1 du modèle donne DÉJÀ le taux du crédit des mois que
  // l'OAT publiée détermine. Ce scénario le pose dans le curseur, seul, sans autre
  // hypothèse. Ce n'est pas la prévision centrale : mesuré sur 212 millésimes, prolonger
  // ainsi le taux dans l'étage 2 dégradait l'erreur à 7-12 et 13-18 mois (journal 06,
  // reperes.REFUTATIONS).
  ...(OAT_IMPLIQUE ? [{nom: "Ce que l'OAT publiée implique déjà",
   taux: Math.min(5, Math.max(2, r01(OAT_IMPLIQUE.rate))), chom: r1(base.unemployment), envie: 0,
   aide: `Le taux du crédit rejoint ${OAT_IMPLIQUE.rate.toLocaleString("fr-FR", {minimumFractionDigits: 2, maximumFractionDigits: 2})} %, le niveau que l'OAT déjà publiée annonce pour ${moisIso(OAT_IMPLIQUE.date)}, et rien d'autre ne bouge.`}] : []),
  {nom: "Choc sur l'emploi", taux: r01(base.rate_now), chom: 9.5, envie: -1,
   aide: "Le chômage monte à 9,5 % et les ménages se retiennent nettement."},
] : [];
function appliquer(sc) {
  const set = (el, v) => {
    if (el && v != null) { el.value = v; el.dispatchEvent(new Event("input", {bubbles: true})); }
  };
  set(tauxInput, sc.taux);
  set(chomInput, sc.chom);
  set(envieInput, sc.envie);
}
// Chaque scénario porte sa description À L'ÉCRAN : elle n'était que dans l'infobulle,
// invisible sur téléphone et pour qui ne survole pas.
if (base) display(html`<div class="hm-scenarios" data-hm-scenario>
  ${SCENARIOS.map((sc) => {
    const b = html`<button class="hm-scenario" type="button">
      <span class="hm-scenario-nom">${sc.nom}</span>
      <span class="hm-scenario-aide">${sc.aide}</span></button>`;
    b.onclick = () => appliquer(sc);
    return b;
  })}
</div>`);
```

```js
const taux = tauxInput ? view(tauxInput) : null;
const chom = chomInput ? view(chomInput) : null;
const envie = envieInput ? view(envieInput) : null;
```

```js
// Même formule qu'avant (computeScenario, vérifiée contre forecast.scenario par
// tests/test_web_js_parity.py) : on lui passe l'OAT qui correspond au taux du crédit
// choisi. Le résultat est l'EFFET du scénario ; il s'ajoute à la prévision centrale de fin
// de projection. Il s'ajoutait au niveau d'aujourd'hui : le scénario « conditions actuelles
// prolongées » affichait alors 951 000 ventes sous une courbe qui en annonçait 893 000.
// Les curseurs partent de valeurs ARRONDIES à leur pas (au centième pour le crédit) : l'écart
// se mesure donc depuis ce point de départ arrondi, sans quoi « Sans changement » affichait
// −1 000 ventes (0,01 pt × 91 523), revue du 2026-12-06.
const sc = base && P && P.available ? (() => {
  const oat = base.oat + (taux - r01(base.rate_now)) / R.coefficients.oat;
  const chomEff = base.unemployment + (chom - r1(base.unemployment));
  const r = computeScenario(R.coefficients, T.coefficients, base,
                            {oat, chom: chomEff, intentZ: base.intentions_z + envie});
  return {...r, centrale: P.end_value, scenario: P.end_value + r.transactions_change};
})() : null;
```

```js
if (sc) display(cardGrid([
  {label: `Prévision centrale (${finProj})`, value: `≈ ${k1(sc.centrale)}`,
   subs: ["ventes sur douze mois, si rien ne change"]},
  {label: "Dans ce scénario", value: `≈ ${k1(sc.scenario)}`,
   delta: pct1((sc.scenario / sc.centrale - 1) * 100),
   subs: [Math.abs(sc.transactions_change) < SEUIL ? "pas d'écart avec la prévision centrale"
          : `soit ${signe(sc.transactions_change)} ventes par rapport à la prévision centrale`]},
], kpiCard));
```

```js
if (sc) {
  const debut = new Date(Date.UTC(new Date(dernierMois).getUTCFullYear() - 3, 0, 1));
  const observe = REALISE.filter((r) => r.date >= debut);
  const projete = [{date: new Date(dernierMois + "T00:00:00Z"), v: P.last_observed}]
    .concat(P.series.map((r) => ({date: new Date(r.date), v: r.predicted})));
  const fin = projete[projete.length - 1].date;
  const ecart = Math.abs(sc.transactions_change) >= SEUIL;
  display(cadreGraphique({
    titre: "Prévision centrale et scénario choisi",
    sousTitre: "Ventes de logements anciens sur douze mois · le scénario se lit en fin de projection",
    dernier: `${moisObserve} (observé)`,
    legende: legendStatic([
      {name: "Ventes observées", color: donnees.realise},
      {name: "Prévision centrale", color: donnees.prevision, dash: true},
      {name: "Niveau atteint dans le scénario (rond creux)", color: donnees.prevision}]),
    source: "IGEDD ; scénario calculé avec le modèle du site",
    children: Plot.plot({
      width, height: 280, marginLeft: 66, marginRight: 90, marginBottom: 42,
      x: {type: "utc", label: null},
      y: {label: "Ventes sur 12 mois", grid: true, zero: false, tickFormat: (v) => nf0.format(v),
          domain: [Math.min(...observe.map((d) => d.v), ...projete.map((d) => d.v), sc.scenario) * 0.97,
                   Math.max(...observe.map((d) => d.v), ...projete.map((d) => d.v), sc.scenario) * 1.03]},
      marks: [
        Plot.lineY(observe, {x: "date", y: "v", stroke: donnees.realise, strokeWidth: 2}),
        Plot.lineY(projete, {x: "date", y: "v", stroke: donnees.prevision, strokeWidth: 2, strokeDasharray: "5 3"}),
        ecart ? Plot.ruleX([{date: fin}], {x: "date", y1: sc.centrale, y2: sc.scenario, stroke: donnees.prevision, strokeWidth: 2}) : null,
        Plot.dot([{date: fin, v: sc.scenario}], {x: "date", y: "v", r: 6, fill: "var(--hm-bg)", stroke: donnees.prevision, strokeWidth: 2.5}),
        Plot.text([{date: fin, v: sc.scenario}], {x: "date", y: "v", dx: 10, textAnchor: "start", fontWeight: 400,
          fill: donnees.prevision, text: (d) => `≈ ${k1(d.v)}`}),
      ].filter(Boolean),
    }),
  }));
}
```

## Aller plus loin

<div class="hm-replis">

<details>
<summary>Le mouvement projeté, facteur par facteur</summary>

```js
// Les phrases suivent les chiffres : le sens (« retire » / « ajoute »), les mois et les
// valeurs viennent de la décomposition. Le solde d'opinion des intentions d'achat (« −82 »)
// n'est jamais affiché : il ne parle à personne ; on dit dans quel sens il a bougé.
function phraseEntree(e) {
  const effet = Math.abs(e.effet) < SEUIL ? null : e.effet;
  const verbe = effet == null ? "" : effet < 0 ? `retire environ ${k1(-effet)} ventes` : `ajoute environ ${k1(effet)} ventes`;
  const delai = e.lag ? `avec environ ${e.lag} mois de retard` : "sans délai";
  if (e.cle === "kr") return effet == null ? null
    : html`<li><b>Le taux du crédit immobilier</b> est passé de ${nf1.format(e.de.valeur)} %
      (${moisIso(e.de.mois)}) à ${nf1.format(e.a.valeur)} % (${moisIso(e.a.mois)}). Il agit
      sur les ventes ${delai} : ce mouvement ${verbe}.</li>`;
  if (e.cle === "kc") return effet == null ? null
    : html`<li><b>Le chômage</b> est passé de ${nf1.format(e.de.valeur)} % à
      ${nf1.format(e.a.valeur)} % : ce mouvement ${verbe}.</li>`;
  if (e.cle === "ki") return effet == null ? null
    : html`<li><b>L'envie d'acheter des ménages</b> ${effet > 0 ? "s'est améliorée" : "s'est dégradée"}
      (intentions d'achat de l'INSEE) : ${verbe}.</li>`;
  return null;
}
if (W) {
  const actifs = W.entrees.map(phraseEntree).filter(Boolean);
  const figes = W.entrees.filter((e) => Math.abs(e.effet) < SEUIL);
  const g = W.ecart_actuel;
  display(html`<ul>
    ${actifs}
    ${figes.length ? (() => {
      const pluriel = figes.length > 1 || figes[0].cle === "ki";
      const sujet = figes.map((e) => SUJETS[e.cle]).join(" et ").replace(/^./, (c) => c.toUpperCase());
      return html`<li><b>${sujet}</b> n'${pluriel ? "ajoutent" : "ajoute"} rien :
        ${figes.every((e) => e.a.reporte)
          ? (pluriel ? "leurs derniers chiffres publiés sont maintenus tels quels, faute de valeurs plus récentes."
                     : "son dernier chiffre publié est maintenu tel quel, faute de valeur plus récente.")
          : (pluriel ? "ils n'ont presque pas bougé." : "il n'a presque pas bougé.")}</li>`;
    })() : ""}
    ${Math.abs(W.resorption) >= SEUIL ? html`<li><b>Le marché est aujourd'hui environ
      ${k1(Math.abs(g))} ventes ${g > 0 ? "au-dessus" : "au-dessous"}</b> de ce que ces trois
      indicateurs expliquent. Le modèle suppose que cet écart se réduit :
      ${W.resorption < 0 ? `environ ${k1(-W.resorption)} ventes en moins` : `environ ${k1(W.resorption)} ventes en plus`}
      d'ici ${E.target_month}. C'est la part la plus fragile de la prévision : un marché peut
      rester longtemps ${g > 0 ? "au-dessus" : "au-dessous"} de ce niveau.</li>` : ""}
  </ul>`);
}
```

</details>

<details>
<summary>Pourquoi une prévision nationale, et pas par département</summary>

Les taux, le chômage et l'envie d'acheter se mesurent à l'échelle du pays : la prévision est
nationale, et c'est délibéré. Pour votre département, les pages départementales donnent les
prix, les ventes et les logements mis en chantier réellement observés.

</details>

</div>

<div class="hm-meta">Ce qu'annoncent la FNAIM, BPCE et d'autres : <a href="/previsions-comparees">prévisions comparées</a> · nos prévisions passées : <a href="/previsions-passees">le modèle face au réel</a> · comment la prévision est fabriquée : <a href="/methode-prevision">la méthode</a> · votre département : <a href="/carte">la carte</a>.</div>
