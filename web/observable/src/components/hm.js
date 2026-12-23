// Composants & helpers partagés par toutes les pages du dashboard.
// Importé par les .md via  import {...} from "./components/hm.js".
import * as Plot from "npm:@observablehq/plot";
import * as d3 from "npm:d3";
import {html, svg} from "npm:htl";
import {ui, series, carte, donnees} from "./theme.js";
import {picto} from "./pictos.js";
export {picto};

// Réexportés pour que les PAGES n'aient jamais à importer `npm:` elles-mêmes :
// toutes les pages passent par ce module, une seule façon de charger une lib.
export {Plot, d3, svg};
export const csvParse = d3.csvParse;

// --- Formatage FR ------------------------------------------------------------------
const FR_TEMPS = {
  dateTime: "%A %e %B %Y à %X", date: "%d/%m/%Y", time: "%H:%M:%S", periods: ["AM", "PM"],
  days: ["dimanche", "lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi"],
  shortDays: ["dim.", "lun.", "mar.", "mer.", "jeu.", "ven.", "sam."],
  months: ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
           "septembre", "octobre", "novembre", "décembre"],
  shortMonths: ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août",
                "sept.", "oct.", "nov.", "déc."],
};
const frLocale = d3.timeFormatLocale(FR_TEMPS);

// Les graduations des AXES ne passent par aucun de nos formateurs : Plot les écrit avec
// la locale PAR DÉFAUT de d3, qui est l'anglais — « 1,000 · 1,100 » sur l'axe des volumes
// de la Synthèse, et des mois « Jan · Apr » dès que la frise resserre la période. Les
// vignettes, elles, passent par nf0/nf1 (Intl fr-FR) et étaient déjà justes. Poser la
// locale française par défaut ICI, dans le module que toutes les pages importent avant
// de tracer quoi que ce soit, corrige tous les axes du site d'un coup — plutôt qu'un
// tickFormat par graphique, qu'un graphique suivant oublierait. Séparateur de milliers :
// l'espace fine insécable, comme Intl.NumberFormat("fr-FR").
d3.formatDefaultLocale({decimal: ",", thousands: "\u202f", grouping: [3],
                        currency: ["", "\u00a0\u20ac"], percent: "\u202f%"});
d3.timeFormatDefaultLocale(FR_TEMPS);
export const fmtMonthFR = frLocale.utcFormat("%B %Y");
export const MONTHS_SHORT = ["janv.", "févr.", "mars", "avr.", "mai", "juin",
                             "juil.", "août", "sept.", "oct.", "nov.", "déc."];
export const MONTHS_FULL = ["Janvier", "Février", "Mars", "Avril", "Mai", "Juin",
                            "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre"];
export const nf0 = new Intl.NumberFormat("fr-FR", {maximumFractionDigits: 0});
export const nf1 = new Intl.NumberFormat("fr-FR", {maximumFractionDigits: 1});

// --- Vignette de survol -------------------------------------------------------------
// Plot dessine ses vignettes en 10 px. C'est la taille d'un graphique d'exploration, où
// la vignette n'est qu'une confirmation ; ici elle porte les SEULS chiffres exacts du
// site — les courbes n'ont ni quadrillage fin ni étiquettes intermédiaires, donc lire une
// valeur passe forcément par elle.
//
// La taille se passe en OPTION de la marque, jamais en CSS : Plot mesure le texte avec
// cette valeur pour dimensionner le cadre. Un `font-size` posé en feuille de style
// grossirait le texte sans agrandir la boîte, et le débordement serait rogné.
//
// À importer partout où une vignette est créée (`Plot.tip(..., {...TIP})`, ou
// `tip: {...TIP}` sur une marque) : une seule valeur pour tout le site.
export const TIP = {fontSize: 14};

// --- Export CSV au survol d'un graphique --------------------------------------------
// Bouton discret révélé au survol (.hm-chart-card / .hm-chart-export dans
// observablehq.config.js), qui télécharge les LIGNES ayant servi à tracer la courbe —
// jamais une capture du SVG. Le CSV reste donc exact même là où Plot agrège ou lisse
// l'affichage (cumuls glissants, moyennes mobiles), et reflète le filtrage déjà appliqué
// (période, légende cliquée, segmentation) puisqu'on exporte les données APRÈS filtrage,
// pas la série brute complète.
const DIACRITICS = new RegExp("[" + String.fromCharCode(0x0300) + "-" + String.fromCharCode(0x036f) + "]", "g");
function slug(s) {
  return String(s).normalize("NFD").replace(DIACRITICS, "")
    .toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "") || "graphique";
}
/** Largeur de la figure d'un écran (.hm-ecran, observablehq.config.js) : sa colonne quand il en a deux,
 *  toute la page sinon. Un graphique dessiné plus large serait réduit, et ses textes avec lui. */
export const largeurEcran = (width) => Math.min(740, Math.round(innerWidth > 900 ? (width - 48) * 0.575 : width));

export function withCsvExport(node, rows, filename) {
  if (!rows || !rows.length) return node;                    // rien à offrir : pas de bouton
  const name = slug(filename) + ".csv";
  const btn = html`<button type="button" class="hm-chart-export" title="Télécharger les données affichées (CSV)">↓ CSV</button>`;
  btn.addEventListener("click", () => {
    const url = URL.createObjectURL(new Blob([d3.csvFormat(rows)], {type: "text/csv;charset=utf-8;"}));
    const a = html`<a href=${url} download=${name}></a>`;
    document.body.append(a); a.click(); a.remove();
    URL.revokeObjectURL(url);
  });
  // À côté du CSV de la vue, le renvoi vers toutes les séries (maquette du 2026-12-07).
  return html`<div class="hm-chart-card">${node}<div class="hm-chart-exports">${btn}<a class="hm-chart-export" href="/telecharger" title="Toutes les séries du site, en CSV, JSON et Excel">Toutes les séries</a></div></div>`;
}

// --- Carte KPI (miroir st.metric) --------------------------------------------------
// Le delta est une PASTILLE sur sa propre ligne, comme le rend st.metric. Il était
// auparavant collé derrière la valeur, sur la même ligne : deux nombres se disputaient
// le même regard, et sur une colonne étroite le delta repoussait la valeur à la ligne.
// La classe hm-card--metric porte l'échelle de st.metric (libellé plus discret, valeur
// plus compacte). C'est désormais l'échelle de TOUTES les cartes du site : la Synthèse
// suivait le `**libellé**` + `### valeur` markdown d'app.py, une taille au-dessus, et
// ses trois blocs de cartes écrasaient le reste de la page.
export function kpiCard({label, value, delta, yoy, subs, effet}) {
  const d = delta ?? yoy;
  const s = (subs || []).filter(Boolean);
  return html`<div class="hm-card hm-card--metric">
    <div class="hm-card-title">${label}</div>
    <div class="hm-card-value">${value}</div>
    ${d ? html`<div class="hm-card-delta">${etiquetteVariation(d, effet)}</div>` : ""}
    ${s.length > 1
      ? html`<ul class="hm-card-subs">${s.map((x) => html`<li class="hm-card-sub">${x}</li>`)}</ul>`
      : s.map((x) => html`<div class="hm-card-sub">${x}</div>`)}
  </div>`;
}

// --- Variation et pastille d'état (charte du 2026-12-07) ----------------------------
// Une VARIATION porte deux informations distinctes : la FLÈCHE dit le sens du chiffre
// (▲ ▼, = pour zéro), la COULEUR son effet sur l'activité. `effet` vaut :
//   "volume" (défaut) — un volume (ventes, permis, m²) : la hausse porte l'activité ;
//   "inverse"         — un coût (taux) : la hausse la freine, ▲ en brique ;
//   "neutre"          — pas d'effet établi (un prix, une part, un R²) : gris.
// Les deux ne coïncident pas toujours, c'est voulu : la couleur seule ne juge jamais.
export function etiquetteVariation(texte, effet = "volume") {
  const t = String(texte);
  // Le signe se lit sur le texte déjà formaté : jamais de zéro signé (CLAUDE.md), donc
  // « 0,0 % » n'a pas de signe et prend =.
  const signe = /^\s*[-−]/.test(t) ? -1 : /^\s*\+/.test(t) ? 1 : 0;
  // Sans signe : = pour un chiffre nul, rien pour un texte (« hors échantillon : … »).
  const fleche = signe > 0 ? "▲" : signe < 0 ? "▼" : /^\s*\d/.test(t) ? "=" : "";
  const sens = effet === "neutre" || signe === 0 ? "neutre"
    : (signe > 0) === (effet !== "inverse") ? "pos" : "neg";
  return html`<span class="hm-delta ${sens}">${fleche ? html`<span aria-hidden="true">${fleche}</span> ` : ""}${t}</span>`;
}

// La pastille d'état : un rond plein à la couleur du thème, avec le SIGNE dedans — lisible
// sans la couleur. Accepte le statut (up/flat/down) ou le signe que l'export écrit
// (+ = −). « · » (sans statut) ne dessine rien.
const PASTILLE = {up: "up", flat: "flat", down: "down", "+": "up", "=": "flat", "−": "down", "-": "down"};
const SIGNE = {up: "+", flat: "=", down: "−"};
const ETAT = {up: "vent favorable", flat: "stable ou partagé", down: "vent contraire"};
export function pastilleEtat(statut) {
  const k = PASTILLE[statut];
  if (!k) return "";
  return html`<span class="hm-pastille hm-pastille--${k}" title=${ETAT[k]} aria-label=${ETAT[k]} role="img">${SIGNE[k]}</span>`;
}

// Une puce « à retenir » qui commence par un signe de pastille (« + **Aujourd'hui** — … ») :
// le signe devient la pastille, le reste est rendu tel quel. Renvoie [pastille, reste].
export function pastilleEnTete(texte) {
  const m = /^([+=−·])\s+/.exec(texte);
  return m ? [pastilleEtat(m[1]), texte.slice(m[0].length)] : ["", texte];
}

// L'étiquette d'état d'un pilier (Synthèse, accueil) : pastille + libellé, coins à 4 px —
// une étiquette se lit, elle ne se clique pas (les pilules sont réservées aux actions).
export function etiquetteEtat(p) {
  const k = PASTILLE[p.status] || "unknown";
  return html`<span class="hm-etat hm-etat--${k}">${pastilleEtat(p.status)}${p.label} · ${p.word}</span>`;
}

export function cardGrid(cards, render) {
  return html`<div class="hm-grid">${cards.map(render)}</div>`;
}

// --- Légende cliquable partagée ----------------------------------------------------
export function legend(meta, active, onToggle) {
  return html`<div class="hm-legend">${meta.map((m) => {
    const on = active.has(m.name);
    const sw = m.dash
      ? {borderBottom: `2px dashed ${m.color}`, background: "transparent", height: "0", marginBottom: "3px"}
      : {background: m.color};
    // <button aria-pressed>, pas <span onclick> : la légende EST un interrupteur, elle
    // doit donc être atteignable au clavier et annoncer son état. Le barré et l'opacité
    // ne suffisent pas — un lecteur d'écran ne lit pas du CSS. L'apparence de bouton est
    // neutralisée dans le CSS du thème (button.hm-legend-item).
    return html`<button type="button" class="hm-legend-item ${on ? "" : "off"}"
      aria-pressed=${on ? "true" : "false"} onclick=${() => onToggle(m.name)}>
      <span class="hm-swatch" style=${sw}></span>${m.name}</button>`;
  })}</div>`;
}

// Légende STATIQUE — même apparence que `legend()`, sans interrupteur. `legend()` rend des
// <button aria-pressed> parce qu'elle pilote l'affichage des séries ; sur un graphique dont
// rien ne se masque, un bouton promettrait une action qui n'existe pas. Le trait pointillé
// est reproduit dans la pastille : deux séries qui ne se distinguent que par la couleur
// sont indistinguables pour qui ne perçoit pas cette différence.
// Le modificateur `hm-legend--static` porte `cursor: default`. Il était appliqué sur la
// copie manuscrite de l'accueil, et OUBLIÉ ici, dans le helper partagé : les légendes
// statiques de « Prévision & Scénarios » héritaient donc du `cursor: pointer` de
// `.hm-legend-item` et promettaient un clic qui n'existe pas — précisément ce que le
// commentaire de ce sélecteur, dans observablehq.config.js, dit vouloir éviter. C'est le
// mode de panne ordinaire d'un composant recopié : la version dupliquée est juste, la
// partagée ne l'est pas, et rien ne les confronte. L'accueil emploie celui-ci désormais.
export function legendStatic(meta) {
  return html`<div class="hm-legend hm-legend--static">${meta.map((m) => {
    // `shape` : le trait par défaut ne dit rien d'un repère. « diamond » = un point,
    // « bar » = une fourchette verticale, comme sur le graphique.
    const sw = m.shape === "diamond"
      ? {background: m.color, width: "9px", height: "9px", borderRadius: "1px",
         transform: "rotate(45deg)", margin: "0 3px"}
      : m.shape === "bar"
      ? {background: m.color, width: "6px", height: "14px", opacity: "0.6", borderRadius: "2px", margin: "0 5px"}
      : m.dash
      ? {borderBottom: `2px dashed ${m.color}`, background: "transparent", height: "0", marginBottom: "3px"}
      : {background: m.color};
    return html`<span class="hm-legend-item"><span class="hm-swatch" style=${sw}></span>${m.name}</span>`;
  })}</div>`;
}

// --- Graphique AUTONOME : le standard de tous les graphiques du site ---------------
// Un graphique doit pouvoir être copié ou capturé SEUL et rester lisible hors de la page :
//   1. un titre qui dit ce qu'on regarde (pas « Indices de prix », mais de quoi) ;
//   2. un sous-titre : unité, périmètre, et la DATE DU DERNIER POINT — c'est elle qui dit
//      de quand date la courbe, pas la date de génération du JSON, qui ne bouge que
//      quand un chiffre change ;
//   3. la légende collée à la courbe (dès deux séries) ;
//   4. la source en pied, suivie du nom du site.
// Les titres de panneau courts et les sources regroupées en bas de section ne voyageaient
// pas avec la courbe : une capture d'un seul panneau perdait son unité et sa provenance.

const SITE_NOM = "Baromètre du Logement";
const MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
              "septembre", "octobre", "novembre", "décembre"];

/** « août 2026 », « 2e trimestre 2026 » ou « 2025 », selon le pas de la série. */
export function periodeFR(date, pas = "mois") {
  const d = date instanceof Date ? date : new Date(date);
  const y = d.getUTCFullYear(), m = d.getUTCMonth();
  if (pas === "annee") return String(y);
  if (pas === "trimestre") { const q = Math.floor(m / 3) + 1; return `${q === 1 ? "1er" : q + "e"} trimestre ${y}`; }
  return `${MOIS[m]} ${y}`;
}

/** Dernier point d'une série longue {date, value…} : la date la plus récente qui porte
 *  une valeur, écrite au pas de la série (déduit de l'écart entre ses deux dernières
 *  dates). `value` : nom du champ à tester, ou fonction ; `field` : champ de date. */
export function dernierPoint(rows, {field = "date", value = "value"} = {}) {
  if (!rows || !rows.length) return null;
  const has = typeof value === "function" ? value : (r) => r[value] != null && !Number.isNaN(r[value]);
  const iso = (v) => (v instanceof Date ? v.toISOString() : String(v)).slice(0, 10);
  const dates = [...new Set(rows.filter(has).map((r) => iso(r[field])))].sort();
  if (!dates.length) return null;
  const last = new Date(dates[dates.length - 1]);
  // Année seule (« 2025 ») : rien à déduire, c'est déjà le pas.
  if (/^\d{4}$/.test(String(dates[dates.length - 1]))) return String(dates[dates.length - 1]);
  let pas = "mois";
  if (dates.length > 1) {
    const jours = (last - new Date(dates[dates.length - 2])) / 864e5;
    pas = jours > 300 ? "annee" : jours > 60 ? "trimestre" : "mois";
  }
  return periodeFR(last, pas);
}

/** Le cadre standard. `dernier` : une chaîne déjà écrite, ou les lignes dont la déduire.
 *  `legende` : un nœud (légende cliquable de l'appelant, ou statique), facultatif. */
export function cadreGraphique({titre, sousTitre = null, dernier = null, legende = null, source, children}) {
  const fin = Array.isArray(dernier) ? dernierPoint(dernier) : dernier;
  // Insécable seulement s'il est court : « dernier point » de trois séries (« permis
  // octobre 2026, mises en chantier… ») débordait de l'écran du téléphone (aperçu du
  // 2026-12-07, page Synthèse à 722 px de large pour 390).
  // Le graphique porte le nom que lit l'œil : sans lui, un lecteur d'écran énumère les graduations.
  // Un tracé qui contient des liens reste parcouru (role="img" les cacherait).
  const trace = children?.querySelector ? [children, ...children.querySelectorAll("svg")]
    .find((n) => n.matches?.("svg") && n.querySelector("g") && !n.closest?.("[class*=swatch]")) : null;
  if (trace && !trace.hasAttribute("aria-label") && !trace.querySelector("a")) {
    trace.setAttribute("role", "img");
    trace.setAttribute("aria-label", [titre, sousTitre].filter((t) => typeof t === "string").join(". "));
  }
  const sub = [sousTitre, fin ? html`<span class=${String(fin).length <= 32 ? "hm-nowrap" : ""}>dernier point : ${fin}</span>` : null].filter(Boolean);
  return html`<figure class="hm-figure">
    <div class="hm-chart-title">${titre}${sub.length
      ? html`<span class="sub">${sub.flatMap((s, i) => (i ? [" · ", s] : [s]))}</span>` : ""}</div>
    ${legende || ""}
    ${children}
    ${source ? html`<figcaption class="hm-figure-source">${/^sources?\s*:/i.test(source) ? "" : "Source : "}${source} · ${SITE_NOM}</figcaption>` : ""}
  </figure>`;
}

/** Un texte de l'export découpé en paragraphes (séparés par une ligne vide, « \n\n »).
 *  Les « Comment lire cette page » tenaient en un seul bloc de huit à dix lignes : le
 *  découpage se décide dans l'export, qui écrit le texte, et se rend ici. */
export function enParagraphes(txt) {
  const f = document.createDocumentFragment();
  for (const p of String(txt ?? "").split(/\n\s*\n/)) {
    if (p.trim()) f.append(html`<p>${p.trim()}</p>`);
  }
  return f;
}

// --- Graphique multi-séries générique (lignes) -------------------------------------
// rows : format long {date, series, value}.  meta : [{name,color,dash}].
/** Positions verticales (px) d'étiquettes écartées d'au moins `ecart`, chacune aussi près
 *  que possible de sa position d'origine : les étiquettes trop proches forment un groupe,
 *  centré sur leur position moyenne, et les groupes qui se touchent fusionnent. */
export function separerEtiquettes(ps, ecart, min = -Infinity, max = Infinity) {
  const ordre = ps.map((_, i) => i).sort((a, b) => ps[a] - ps[b]);
  const groupes = ordre.map((i) => ({membres: [i], centre: ps[i]}));
  const sommet = (g) => g.centre - (g.membres.length - 1) * ecart / 2;
  const pied = (g) => g.centre + (g.membres.length - 1) * ecart / 2;
  for (let k = 1; k < groupes.length;) {
    if (sommet(groupes[k]) - pied(groupes[k - 1]) < ecart) {
      const membres = [...groupes[k - 1].membres, ...groupes[k].membres];
      groupes.splice(k - 1, 2, {membres, centre: membres.reduce((s, i) => s + ps[i], 0) / membres.length});
      k = Math.max(1, k - 1);
    } else k++;
  }
  const out = [];
  for (const g of groupes) {
    const h = Math.max(min, Math.min(sommet(g), max - (g.membres.length - 1) * ecart));
    g.membres.forEach((i, j) => { out[i] = h + j * ecart; });
  }
  return out;
}

export function multiLine({rows, meta, yLabel, active = null, height = 360, valueFmt,
                           baseline = null, lastLabels = true, tipUnit = "", yPct = false,
                           width = undefined, filename = null, splitAt = null,
                           legend = "auto", zero = undefined, yTickFormat = undefined,
                           titre = null, sousTitre = null, source = null, dernier = null,
                           legende = null}) {
  const parsed = rows.map((d) => ({...d, _x: new Date(d.date)}));
  const shown = active ? parsed.filter((d) => active.has(d.series)) : parsed;
  const colorDomain = meta.map((m) => m.name), colorRange = meta.map((m) => m.color);
  const dashed = new Set(meta.filter((m) => m.dash).map((m) => m.name));
  const fmt = valueFmt || ((v) => nf1.format(v));
  const last = meta.filter((m) => !active || active.has(m.name)).map((m) => {
    const s = shown.filter((d) => d.series === m.name); return s[s.length - 1];
  }).filter(Boolean).map((d) => ({...d, _yl: d.value}));
  const couleurDe = (d) => (meta.find((m) => m.name === d.series) || {}).color;
  const trace = (etiquettes, domaineY) => Plot.plot({
    // `width` est facultatif : sans lui, Plot retient ses 640 px par défaut, ce que font
    // les appelants placés dans une grille (.hm-panels), déjà contrainte par ses colonnes.
    // Un graphique seul sur toute la colonne, lui, doit recevoir la largeur réactive du
    // framework, sinon il flotte à 640 px dans un conteneur qui en fait 900.
    ...(width ? {width} : {}),
    height, marginLeft: 54, marginRight: 74,
    // `zero` explicite pour les séries de niveau élevé et peu variables (un cumul de ventes
    // autour de 900 000) : partir de zéro y écrase toutes les courbes en une seule.
    // `yTickFormat` : des graduations à sept chiffres (« 1 200 000 ») débordent de la marge
    // gauche ; « 1 200 k » tient.
    x: {label: null}, y: {label: yLabel, grid: true,
                          zero: zero ?? (baseline == null && !yPct), percent: false,
                          ...(domaineY ? {domain: domaineY} : {}),
                          ...(yTickFormat ? {tickFormat: yTickFormat} : {})},
    color: {domain: colorDomain, range: colorRange},
    marks: [
      baseline != null ? Plot.ruleY([baseline], {stroke: ui.rule, strokeDasharray: "3,3"}) : null,
      yPct ? Plot.ruleY([0], {stroke: ui.rule, strokeDasharray: "3,3"}) : null,
      // `splitAt` : la frontière entraînement / test d'un backtest. Sans elle, la courbe
      // du modèle démarre en plein graphique sans que rien ne dise pourquoi — le lecteur
      // ne peut pas voir que tout ce qui est à droite a été produit SANS avoir vu la suite.
      splitAt ? Plot.ruleX([new Date(splitAt.date)], {stroke: ui.subtle, strokeDasharray: "3,3"}) : null,
      splitAt ? Plot.text([{d: new Date(splitAt.date)}], {x: "d", frameAnchor: "top", dy: 4, dx: 4,
        text: () => splitAt.label, fill: ui.subtle, textAnchor: "start", fontSize: 14}) : null,
      Plot.lineY(shown.filter((d) => !dashed.has(d.series)), {x: "_x", y: "value", stroke: "series", strokeWidth: 2}),
      Plot.lineY(shown.filter((d) => dashed.has(d.series)), {x: "_x", y: "value", stroke: "series", strokeWidth: 2, strokeDasharray: "6,4"}),
      // Étiquette déplacée pour ne pas en chevaucher une autre : un trait la relie au bout
      // de SA courbe, sinon elle se lirait comme la valeur de la voisine.
      lastLabels ? Plot.link(etiquettes.filter((d) => d._deplacee), {x1: "_x", x2: "_x", y1: "value", y2: "_yl",
        dx: 4, stroke: couleurDe, strokeWidth: 1}) : null,
      lastLabels ? Plot.text(etiquettes, {x: "_x", y: "_yl", text: (d) => fmt(d.value),
        fill: couleurDe, dx: 8, textAnchor: "start", fontWeight: 400}) : null,
      Plot.dot(shown, Plot.pointer({x: "_x", y: "value", stroke: "series", r: 4, fill: "white", strokeWidth: 2})),
      Plot.tip(shown, Plot.pointer({x: "_x", y: "value", stroke: "series", ...TIP,
        title: (d) => `${d.series}\n${fmtMonthFR(d._x)}\n${fmt(d.value)}${tipUnit}`})),
    ].filter(Boolean),
  });
  // Des courbes qui finissent au même niveau posaient leurs valeurs l'une sur l'autre
  // (« 4 544 € » sur « 4 483 € », les destinations de locaux autour de 4 M m²). Premier
  // tracé pour connaître l'échelle, puis, seulement si des étiquettes se gênent, second
  // tracé à domaine figé avec les étiquettes écartées. Sans collision, rien ne change.
  let plot = trace(last, null);
  if (lastLabels && last.length > 1) {
    const y = plot.scale("y");
    const px = last.map((d) => y.apply(d.value));
    const [haut, bas] = [Math.min(...y.range), Math.max(...y.range)];
    const pos = separerEtiquettes(px, 15, haut + 6, bas - 6);
    if (pos.some((p, i) => Math.abs(p - px[i]) > 0.5)) {
      plot = trace(last.map((d, i) => ({...d, _yl: y.invert(pos[i]), _deplacee: Math.abs(pos[i] - px[i]) > 3})),
                   y.domain);
    }
  }
  const carte = withCsvExport(plot, shown.map(({_x, ...r}) => r), filename || meta.map((m) => m.name).join(" "));

  // LÉGENDE PAR DÉFAUT, et c'est le point de ce paramètre. `multiLine` n'en posait aucune
  // et il fallait que chaque appelant y pense : sur une vingtaine d'appels, treize
  // traçaient deux ou trois courbes sans que rien ne les nomme hors survol — prix
  // Ensemble/Appartements/Maisons, encours vs mises en vente, activité passée vs prévue,
  // département vs France… Un défaut qu'on ne corrige qu'au cas par cas se réintroduit au
  // graphique suivant ; on le corrige donc ici, où l'oubli n'est plus possible.
  //
  //   "auto" (défaut) : légende statique dès qu'il y a DEUX séries ou plus.
  //   false           : rien — pour un appelant qui pose déjà la sienne autrement.
  //
  // `active` non nul signifie que l'appelant pilote l'affichage avec `legend()`, la
  // version cliquable : en poser une seconde, inerte, à côté d'elle serait absurde.
  const auto = legend === "auto" && active == null && meta.length >= 2;
  // Avec un `titre`, le graphique sort dans le cadre standard (`cadreGraphique`) : la légende —
  // celle de l'appelant (`legende`, cliquable) ou la statique — passe sous le titre.
  if (titre) return cadreGraphique({titre, sousTitre, source, dernier: dernier ?? dernierPoint(rows),
    legende: legende ?? (auto ? legendStatic(meta) : null), children: carte});
  if (!auto) return carte;
  return html`<div>${legendStatic(meta)}${carte}</div>`;
}

// --- Graphique « marché » : bascule cumul 12m / 6m / 3m / brut (+ moyennes mobiles) -
// rows : {date, series, key, raw, roll12, roll6, roll3} (valeurs brutes, divisées par 1000 ici).
export function marketChart({rows, meta, view, showRaw = true, showMA12 = false, showMA6 = false,
                             active, yLabel, height = 420, width = undefined, filename = null,
                             titre = null, sousTitre = null, source = null, dernier = null,
                             legende = null, bande = null, prevision = null, previsionSerie = null, previsionFin = null,
                             reperes = [], zero = true}) {
  const K = 1000;
  const parsed = rows.map((d) => ({...d, _x: new Date(d.date)}));
  const vis = (d) => !active || active.has(d.series);
  const colorDomain = meta.map((m) => m.name), colorRange = meta.map((m) => m.color);
  const dashed = new Set(meta.filter((m) => m.dash).map((m) => m.name));
  const marks = [];
  // `bande` : la période de référence des cartes (« X % sous la normale 2010-19 »), en
  // gris derrière les courbes — l'écart à la normale devient visible (2026-12-11). Rognée
  // à la fenêtre affichée : hors de la frise, elle n'est pas tracée.
  if (bande && parsed.length) {
    const lo = Math.max(+new Date(bande.de), +parsed[0]._x), hi = Math.min(+new Date(bande.a), +parsed.at(-1)._x);
    if (hi > lo) {
      marks.push(Plot.rectX([{a: new Date(lo), b: new Date(hi)}], {x1: "a", x2: "b", fill: ui.borderLight}));
      marks.push(Plot.text([{a: new Date(lo)}], {x: "a", frameAnchor: "top", dy: 6, dx: 4, textAnchor: "start",
        text: () => bande.label, fill: ui.subtle, fontSize: 14}));
    }
  }
  // `prevision` : [{date, predicted, lo, hi}] dans l'unité des lignes, tracée seulement en
  // cumul 12 mois (c'est ce que le modèle prévoit) : fourchette en brique pâle, chemin
  // central en brique pointillée, partant du dernier point réalisé (code des données).
  // `previsionSerie` : la série prévue, quand la figure en porte plusieurs. Une frise qui coupe
  // les derniers mois retire aussi la prévision : elle ne se raccorde qu'au dernier point publié.
  let prevue = null;
  if (prevision && prevision.length && view === "roll12") {
    const der = parsed.filter((r) => r.roll12 != null && vis(r) && (!previsionSerie || r.series === previsionSerie)).at(-1);
    if (der && new Date(prevision[0].date) - der._x < 125 * 864e5) {
      prevue = der.series;
      const pts = [{_x: der._x, v: der.roll12 / K, lo: der.roll12 / K, hi: der.roll12 / K},
                   ...prevision.map((p) => ({_x: new Date(p.date), v: p.predicted / K, lo: p.lo / K, hi: p.hi / K}))];
      marks.push(Plot.areaY(pts, {x: "_x", y1: "lo", y2: "hi", fill: donnees.fourchette, fillOpacity: 0.15}));
      marks.push(Plot.lineY(pts, {x: "_x", y: "v", stroke: donnees.prevision, strokeWidth: 2, strokeDasharray: "6,4"}));
      marks.push(Plot.text(pts.slice(-1), {x: "_x", y: "v", text: (d) => nf0.format(d.v), dx: 8, textAnchor: "start",
        fill: donnees.prevision, fontWeight: previsionFin ? 600 : 400}));
      // `previsionFin` : le mois où elle s'arrête ; `reperes` : le chiffre d'un autre
      // prévisionniste, segment gris sur son année ({court, annee, v}, 2026-12-22).
      if (previsionFin) marks.push(Plot.text(pts.slice(-1), {x: "_x", y: "v", text: () => previsionFin, dx: 8, dy: 14,
        textAnchor: "start", fill: ui.muted, fontSize: 12}));
      for (const r of reperes) {
        const s = [{a: new Date(Date.UTC(r.annee, 0, 1)), b: new Date(Date.UTC(r.annee, 11, 31)), v: r.v / K}];
        marks.push(Plot.ruleY(s, {x1: "a", x2: "b", y: "v", stroke: donnees.comparaison, strokeWidth: 3}));
        marks.push(Plot.text(s, {x: "b", y: "v", text: (d) => nf0.format(d.v), dx: 8, textAnchor: "start", fill: ui.subtle, fontWeight: 600}));
        marks.push(Plot.text(s, {x: "b", y: "v", text: () => `${r.court}, ${r.annee}`, dx: 8, dy: 14, textAnchor: "start", fill: ui.muted, fontSize: 12}));
      }
      marks.push(Plot.tip(pts.slice(1), Plot.pointer({x: "_x", y: "v", ...TIP,
        title: (d) => `Prévision du site\n${fmtMonthFR(d._x)}\n${nf0.format(d.v)} k (fourchette ${nf0.format(d.lo)} – ${nf0.format(d.hi)} k)`})));
    }
  }
  const tipCol = {roll12: "roll12", roll6: "roll6", roll3: "roll3", raw: "raw"}[view];
  const lastLabels = [];

  const line = (data, col, width, dash, opacity = 1) => {
    const d = data.filter((r) => r[col] != null && vis(r)).map((r) => ({...r, v: r[col] / K}));
    marks.push(Plot.lineY(d.filter((r) => !dashed.has(r.series)), {x: "_x", y: "v", stroke: "series", strokeWidth: width, strokeDasharray: dash, strokeOpacity: opacity}));
    marks.push(Plot.lineY(d.filter((r) => dashed.has(r.series)), {x: "_x", y: "v", stroke: "series", strokeWidth: width, strokeDasharray: "6,4"}));
    return d;
  };

  let tipData;
  if (view === "roll12" || view === "roll6" || view === "roll3") {
    const col = tipCol;
    tipData = line(parsed, col, 2);
    for (const m of meta) { if (active && !active.has(m.name)) continue;
      const s = tipData.filter((r) => r.series === m.name); if (s.length) lastLabels.push(s[s.length - 1]); }
  } else {
    // Vue brute : ligne mensuelle (± estompée) + moyennes mobiles éventuelles.
    // Avec une moyenne mobile, le mensuel brut s'estompe : la tendance se lit d'abord.
    if (showRaw || (!showMA12 && !showMA6)) tipData = line(parsed, "raw", 1.4, null, showMA12 || showMA6 ? 0.3 : 1);
    if (showMA12) line(parsed.map((r) => ({...r, ma12: r.roll12 == null ? null : r.roll12 / 12})), "ma12", 2);
    if (showMA6) line(parsed.map((r) => ({...r, ma6: r.roll6 == null ? null : r.roll6 / 6})), "ma6", 2);
    if (!tipData) tipData = parsed.filter((r) => r.raw != null && vis(r)).map((r) => ({...r, v: r.raw / K}));
    for (const m of meta) { if (active && !active.has(m.name)) continue;
      const s = tipData.filter((r) => r.series === m.name); if (s.length) lastLabels.push(s[s.length - 1]); }
  }
  // Le dernier chiffre à droite de sa courbe ; au-dessus quand la prévision occupe la droite.
  const etiquette = {x: "_x", y: "v", text: (d) => `${nf0.format(d.v)}`,
    // Le gris de comparaison est un trait : en texte, il ne contraste pas assez.
    fill: (d) => { const c = (meta.find((m) => m.name === d.series) || {}).color; return c === donnees.comparaison ? ui.muted : c; }, fontWeight: 400};
  marks.push(Plot.text(lastLabels.filter((d) => d.series !== prevue), {...etiquette, dx: 8, textAnchor: "start"}));
  marks.push(Plot.text(lastLabels.filter((d) => d.series === prevue), {...etiquette, dy: -13, textAnchor: "end"}));
  marks.push(Plot.dot(tipData, Plot.pointer({x: "_x", y: "v", stroke: "series", r: 4, fill: "white", strokeWidth: 2})));
  marks.push(Plot.tip(tipData, Plot.pointer({x: "_x", y: "v", stroke: "series", ...TIP,
    title: (d) => `${d.series}\n${fmtMonthFR(d._x)}\n${nf0.format(d.v)} k`})));

  const plot = Plot.plot({
    // Facultatif, comme sur `multiLine` : sans lui, Plot retient ses 640 px par défaut,
    // ce que font les appelants placés dans une grille (.hm-panels), déjà contrainte par
    // ses colonnes.
    ...(width ? {width} : {}),
    height, marginLeft: 54, marginRight: 74,
    x: {label: null}, y: {label: yLabel, grid: true, zero},
    color: {domain: colorDomain, range: colorRange}, marks});
  const exportRows = parsed.filter(vis).map(({_x, ...r}) => r);
  const carte = withCsvExport(plot, exportRows, filename || meta.map((m) => m.name).join(" "));
  return titre ? cadreGraphique({titre, sousTitre, source, legende, children: carte,
                         dernier: dernier ?? dernierPoint(rows, {value: "raw"})}) : carte;
}

// --- Comparaison mensuelle par année (barres groupées) -----------------------------
export function monthlyByYear({rows, valueKey, monthNums, width = undefined,
                               filename = null, titre = null, sousTitre = null, source = null,
                               dernier = null}) {
  const data = [];
  for (const r of rows) {
    const dt = new Date(r.date), mn = dt.getUTCMonth() + 1;
    if (!monthNums.includes(mn)) continue;
    const v = r[valueKey]; if (v == null) continue;
    data.push({year: String(dt.getUTCFullYear()), month: mn, monthName: MONTHS_SHORT[mn - 1], value: v / 1000});
  }
  const order = monthNums.slice().sort((a, b) => a - b).map((m) => MONTHS_SHORT[m - 1]);
  // Couleur = ancienneté : bleu pâle pour les premières années, bleu franc pour les
  // récentes, l'année en cours à l'encre. Une rampe se lit sans légende de 26 cases.
  const annees = [...new Set(data.map((d) => d.year))].sort();
  const pale = d3.interpolateRgb("#DCE8F3", series.blue);
  const couleur = (y) => {
    const i = annees.indexOf(y);
    return i === annees.length - 1 ? series.ink : pale(annees.length > 2 ? i / (annees.length - 2) : 1);
  };
  const legende = annees.length ? html`<div class="hm-legende-annees">
    <span>${annees[0]}</span>
    <span class="hm-rampe" style=${`background:linear-gradient(90deg, ${pale(0)}, ${series.blue})`}></span>
    <span>${annees.at(-2) ?? ""}</span>
    <span class="hm-carre" style=${`background:${series.ink}`}></span><span>${annees.at(-1)}</span>
  </div>` : null;
  const plot = Plot.plot({
    ...(width ? {width} : {}),
    height: 360, marginBottom: 42, marginLeft: 54,
    fx: {label: null, domain: order},
    x: {axis: null, type: "band"}, y: {label: "en milliers", grid: true},
    marks: [
      Plot.barY(data, {fx: "monthName", x: "year", y: "value", fill: (d) => couleur(d.year),
        tip: {...TIP, format: {fx: false, x: true, y: (v) => `${nf1.format(v)} k`, fill: false}}}),
      Plot.ruleY([0]),
    ],
  });
  const carte = withCsvExport(plot, data, filename || valueKey);
  return titre ? cadreGraphique({titre, sousTitre, source, legende, children: carte,
                         dernier: dernier ?? dernierPoint(rows, {value: valueKey})}) : carte;
}

// --- Filtre de période ------------------------------------------------------------
// Rognage des lignes par la frise de la barre latérale (components/period.js), dont le
// domaine vient de l'export Python (`period` dans chaque JSON). Il ne rogne que
// l'AFFICHAGE : cumuls glissants et moyennes mobiles sont calculés en amont sur
// l'historique complet (côté Python), exactement comme app.py qui filtre APRÈS avoir
// calculé. Une fenêtre étroite montre donc les mêmes valeurs qu'en vue complète, jamais
// des cumuls tronqués sur les premiers mois affichés.
export function filterYears(rows, range, field = "date") {
  if (!range || !rows) return rows;
  const lo = Math.min(range[0], range[1]), hi = Math.max(range[0], range[1]);
  return rows.filter((r) => {
    const y = +String(r[field]).slice(0, 4);
    return y >= lo && y <= hi;
  });
}

// --- Segmentation par type de logement (SIT@DEL) ----------------------------------
// Reconstitue les lignes de la courbe principale pour un sous-ensemble de types, à
// partir du bloc colonnaire `by_type`. La somme est exacte : le cumul glissant d'une
// somme vaut la somme des cumuls glissants, et les quatre types démarrent le même mois.
// Avec tous les types sélectionnés, le résultat est identique à `main_series.rows`
// (mêmes lignes, même filtrage des mois sans valeur brute).
export function sumByType({dates, series}, codes, meta) {
  const wanted = new Set(codes);
  const out = [];
  for (const m of meta) {
    const parts = series.filter((s) => s.key === m.key && wanted.has(s.type));
    for (let i = 0; i < dates.length; i++) {
      const row = {date: dates[i], series: m.name, key: m.key};
      for (const f of ["raw", "roll12", "roll6", "roll3"]) {
        let sum = null;
        for (const p of parts) {
          const v = p[f][i];
          if (v != null) sum = (sum ?? 0) + v;
        }
        row[f] = sum === null ? null : Math.round(sum * 1000) / 1000;
      }
      if (row.raw != null) out.push(row);
    }
  }
  return out;
}

// --- Cartes et nuages de départements (page « Carte des départements ») -------------
// Une mesure s'affiche partout de la même façon : même unité, même rang, mêmes mots que
// sur les pages départementales. `formatMesure` et `positionRang` sont la seule définition
// de ces deux choses côté navigateur.

/** Le formateur d'une mesure, selon son unité (champ `unite` de carte.json). */
export function formatMesure(unite) {
  // Pas de zéro signé : une variation qui s'arrondit à 0 ne porte ni « + » ni « − ».
  const signe = (v) => (Math.round(Math.abs(v) * 10) === 0 ? "" : v > 0 ? "+" : "−");
  switch (unite) {
    case "euro": return (v) => `${nf0.format(v)} €`;
    case "euro_an": return (v) => `${nf0.format(v)} € par an`;
    case "pct": return (v) => `${nf1.format(v)} %`;
    case "pct_signe": return (v) => `${signe(v)}${nf1.format(Math.abs(v))} %`;
    case "m2": return (v) => `${nf0.format(v)} m²`;
    default: return (v) => nf1.format(v);
  }
}

/** « 2026-12-15 » → « 15 décembre 2026 » (une date du jour, sans décalage de fuseau). */
export const jourFR = (iso) => new Intl.DateTimeFormat("fr-FR",
  {day: "numeric", month: "long", year: "numeric", timeZone: "UTC"}).format(new Date(`${iso.slice(0, 10)}T00:00:00Z`));

/** Un nom pour chaque lien d'un graphique : un lecteur d'écran n'annonçait que « lien », cent
 *  fois. `noms` : [adresse, texte], dont les deux premières lignes servent. */
function nommerLiens(plot, noms) {
  const parAdresse = new Map(noms.map(([h, t]) => [h, t.split("\n").slice(0, 2).join(" : ")]));
  for (const a of plot.querySelectorAll("a")) {
    const nom = parAdresse.get(a.getAttribute("href") ?? a.getAttributeNS("http://www.w3.org/1999/xlink", "href"));
    if (nom) a.setAttribute("aria-label", nom);
  }
}

/** Le rang d'un département, dit comme sur sa propre page. `p` = part des AUTRES
 *  départements renseignés strictement en dessous (percent_rank, 0-100). */
export function positionRang(p) {
  if (p == null) return "";
  return p >= 50
    ? `plus élevé que dans ${p} % des autres départements`
    : `plus bas que dans ${100 - p} % des autres départements`;
}

/**
 * Carte des départements coloriée par UNE mesure.
 *
 * geo      : le fond de carte (departements-geo.json : features + cadres des encarts).
 * valeurs  : Map code -> {nom, couvert, v, p}.
 * mesure   : l'entrée de carte.json (echelle, unite, label, ref, ref_libelle).
 *
 * Deux échelles, jamais d'arc-en-ciel (voir « carte » dans web/theme.json, validé) :
 *  - « sequentielle » : sept classes de QUANTILES — chaque couleur regroupe à peu près le
 *    même nombre de départements, sinon Paris seul occupe la moitié du dégradé ;
 *  - « divergente » : un pivot à zéro en gris neutre, brique en dessous, bleu au-dessus,
 *    bornée au 95e centile des écarts pour qu'un département hors norme ne délave pas
 *    tous les autres (il prend la teinte extrême, sa valeur exacte reste au survol).
 * Un département sans valeur est HACHURÉ, jamais gris : un gris plein se confondrait avec
 * le pivot du divergent, c'est-à-dire avec « zéro ».
 */
export function carteDepartements({geo, valeurs, mesure, width = 640, seuils = null,
                                   etiquettesEncarts = true, survol = null,
                                   href = (code) => `/departement/${code}`}) {
  const fmt = formatMesure(mesure.unite);
  const val = (f) => valeurs.get(f.properties.code) ?? {};
  const xs = geo.features.map((f) => val(f).v).filter((v) => v != null);
  let echelle;
  if (seuils && mesure.echelle === "divergente") {
    // Classes à seuils FIXES (accueil) : une case par classe, frontières écrites sous la
    // légende. Le gris ne dit que « stable » (entre les deux seuils centraux).
    echelle = {type: "threshold", domain: seuils, range: carte.divergente};
  } else if (mesure.echelle === "divergente") {
    const m = d3.quantile(xs.map(Math.abs).sort(d3.ascending), 0.95) || 1;
    const n = carte.divergente.length;
    echelle = {type: "linear", domain: d3.range(n).map((i) => -m + (2 * m * i) / (n - 1)),
               range: carte.divergente, interpolate: "lab", clamp: true};
  } else {
    echelle = {type: "quantile", domain: xs, n: carte.sequentielle.length,
               range: carte.sequentielle};
  }
  const couleur = Plot.scale({color: echelle});
  // Un identifiant par carte : deux cartes sur une page ne doivent pas se voler le motif.
  const motif = "hm-hachures-" + Math.random().toString(36).slice(2, 9);
  const titre = (f) => {
    const d = val(f), code = f.properties.code;
    const nom = `${d.nom ?? f.properties.nom} (${code})`;
    if (d.v == null) {
      return nom + "\n" + (d.couvert === false
        ? "Hors DVF : Alsace-Moselle (Livre foncier) ou Mayotte"
        : "Non renseigné pour cette mesure");
    }
    const ref = mesure.ref != null ? `\n${mesure.ref_libelle} : ${fmt(mesure.ref)}` : "";
    return `${nom}\n${fmt(d.v)}\n${positionRang(d.p)}${ref}`;
  };
  // Étiquettes des encarts, au-dessus de chaque cadre (en longitude/latitude). Le point
  // d'ancrage est posé un peu SOUS le bord haut du cadre, et le texte remonté par `dy` :
  // ancré sur le bord, le cadre parisien — le plus haut, donc le bord même de l'emprise —
  // tombait hors du domaine projeté et son étiquette disparaissait sans erreur.
  const etiquettes = (geo.cadres ?? []).map((c) => {
    const pts = c.geometry.coordinates[0];
    const x = d3.mean(pts, (p) => p[0]);
    // Ancré vers l'intérieur de la carte : centré, le libellé d'un encart de bord était coupé.
    const cote = x < -5 ? "start" : x > 6 ? "end" : "middle";
    // Le point d'ancrage reste DANS le cadre : un coin posé juste dehors sort de la projection, et
    // le libellé disparaît sans erreur.
    const bord = cote === "start" ? d3.min(pts, (p) => p[0]) + 0.15 : cote === "end" ? d3.max(pts, (p) => p[0]) - 0.15 : x;
    return {nom: c.properties.nom, cote, x: bord, y: d3.max(pts, (p) => p[1]) - (cote === "end" ? 0.25 : 0.08)};
  });
  const plot = Plot.plot({
    // marginTop : l'étiquette de l'encart parisien, posée au-dessus de son cadre, sortirait
    // sinon du SVG. La projection DOIT rester alignée avec web/export/fond_de_carte.py,
    // qui pré-tourne les encarts pour cette projection précise.
    width, marginTop: 20,
    projection: {type: "conic-conformal", parallels: [44, 49], rotate: [-3, 0],
                 // Les cadres des encarts débordent des départements qu'ils entourent :
                 // ils doivent entrer dans l'emprise, sinon leur étiquette sort du SVG.
                 domain: {type: "FeatureCollection",
                          features: [...geo.features, ...(geo.cadres ?? [])]}},
    color: {type: "identity"},
    marks: [
      // Le socle : la même géométrie, décalée, dans un neutre chaud (charte d'illustration
      // du 2026-12-14) — un relief discret, sans ombre ni dégradé.
      Plot.geo(geo.features, {fill: carte.socle, stroke: carte.socle, strokeWidth: 1.2, dx: 2, dy: 4}),
      Plot.geo(geo.features, {
        fill: (f) => (val(f).v == null ? `url(#${motif})` : couleur.apply(val(f).v)),
        stroke: carte.contour, strokeWidth: 0.55, strokeLinejoin: "round",
        href: (f) => href(f.properties.code), title: titre, tip: {...TIP}}),
      Plot.geo(geo.cadres ?? [], {fill: "none", stroke: carte.cadre, strokeWidth: 0.7}),
      // clip: false — l'étiquette de l'encart le plus haut (Paris) déborde dans la marge,
      // au-dessus du cadre de la carte, que la projection rogne par défaut.
      ...["start", "middle", "end"].map((cote) => Plot.text(
        etiquettesEncarts ? etiquettes.filter((e) => e.cote === cote) : [], {x: "x", y: "y", text: "nom", dy: -12,
          fontSize: 12, stroke: "var(--hm-bg)", strokeWidth: 5, fill: ui.muted, textAnchor: cote, clip: false})),
    ],
  });
  plot.insertBefore(hachures(motif), plot.firstChild);
  nommerLiens(plot, geo.features.map((f) => [href(f.properties.code), titre(f)]));
  plot.setAttribute("aria-label", `Carte des départements : ${mesure.label}`);
  // Le département sous le pointeur ou le doigt : `survol(code)`, ou `survol(null)` en sortant.
  if (survol) {
    plot.addEventListener("input", () => survol(plot.value?.properties?.code ?? null));
    // Au doigt, le premier toucher lit le chiffre, le second ouvre la fiche.
    let doigt = false, lu = null;
    plot.addEventListener("pointerdown", (e) => { doigt = e.pointerType === "touch"; });
    plot.addEventListener("click", (e) => {
      const a = doigt && e.target.closest?.("a");
      const lien = a && (a.getAttribute("href") ?? a.getAttributeNS("http://www.w3.org/1999/xlink", "href"));
      const code = lien && lien.split("/").pop();
      if (!code || code === lu) return;
      e.preventDefault();
      lu = code;
      survol(code);
    }, true);
  }
  const legende = Plot.legend({color: echelle, label: mesure.label, tickFormat: fmt,
                               width: Math.min(420, width), ticks: 5,
                               ...(seuils ? {tickSize: 0} : {})});
  const aucune = geo.features.some((f) => val(f).v == null);
  const temoin = aucune ? html`<span class="hm-carte-nd">${svg`<svg width="16" height="12"
      aria-hidden="true">${hachures(motif + "-l")}<rect width="16" height="12"
      fill=${"url(#" + motif + "-l)"} stroke=${carte.cadre} /></svg>`} non renseigné</span>` : "";
  return html`<div class="hm-carte">
    <div class="hm-carte-legende">${legende}${temoin}</div>
    ${plot}
  </div>`;
}

/** Ouvre le repli qui contient l'ancre de l'adresse : un lien vers une section repliée ne mènerait
 *  sinon nulle part. À appeler dans une cellule, avec `invalidation`. */
export function ouvrirRepliVise(invalidation) {
  const ouvrir = () => {
    const id = decodeURIComponent(location.hash.slice(1)), cible = id ? document.getElementById(id) : null;
    if (!cible) return;
    let ouvert = false;
    for (let d = cible.closest("details"); d; d = d.parentElement?.closest("details")) if (!d.open) d.open = ouvert = true;
    if (!ouvert) return;
    // Les graphiques du dessus se dessinent encore et repoussent la cible : on s'y replace tant
    // que la page grandit, deux secondes au plus, et jamais après un geste du lecteur.
    const suivi = new ResizeObserver(() => cible.scrollIntoView());
    const fin = () => suivi.disconnect();
    suivi.observe(document.body);
    for (const geste of ["wheel", "touchstart", "keydown", "pointerdown"]) addEventListener(geste, fin, {once: true, passive: true});
    setTimeout(fin, 2000);
  };
  ouvrir();
  addEventListener("hashchange", ouvrir);
  invalidation.then(() => removeEventListener("hashchange", ouvrir));
}

// Le motif des départements sans valeur : des hachures, et non un aplat gris.
function hachures(id) {
  return svg`<defs><pattern id=${id} width="6" height="6" patternUnits="userSpaceOnUse"
      patternTransform="rotate(45)"><rect width="6" height="6" fill=${carte.hachures_fond} />
      <line x1="0" y1="0" x2="0" y2="6" stroke=${carte.sans_donnee} stroke-width="1.2"/>
    </pattern></defs>`;
}

/**
 * Nuage de départements : un point par département, deux mesures en abscisse et en
 * ordonnée. Les MÉDIANES tracées découpent le nuage en quatre groupes sans en nommer
 * aucun — c'est au lecteur de dire ce qu'il y voit, pas à un score.
 *
 * points : [{code, nom, x, y}] ; etiquettes : codes à nommer sur le graphique (peu !).
 * xLog / yLog : échelle logarithmique, pour un prix au m² que Paris écraserait sinon
 * (le nuage tiendrait dans le premier quart de l'axe).
 */
export function nuageDepartements({points, fmtX, fmtY, xLabel, yLabel, width = 640,
                                   height = 380, medianes = true, tendance = false,
                                   zeroY = false, xDomain, yDomain, etiquettes = [],
                                   xLog = false, yLog = false,
                                   href = (code) => `/departement/${code}`}) {
  const nommes = points.filter((d) => etiquettes.includes(d.code));
  const titre = (d) => `${d.nom} (${d.code})\n${xLabel} : ${fmtX(d.x)}\n${yLabel} : ${fmtY(d.y)}`;
  const plot = Plot.plot({
    // marginRight : une étiquette de département au bord droit (Paris, la Creuse) serait
    // rognée sans elle.
    width, height, marginLeft: 56, marginBottom: 44, marginRight: 72,
    x: {label: xLabel, domain: xDomain, grid: true, tickFormat: fmtX, ticks: width < 460 ? 3 : 5,
        ...(xLog ? {type: "log"} : {})},
    y: {label: yLabel, domain: yDomain, grid: true, tickFormat: fmtY,
        ...(yLog ? {type: "log"} : {})},
    marks: [
      medianes ? Plot.ruleX([d3.median(points, (d) => d.x)],
                            {stroke: ui.greyLine, strokeDasharray: "4,3"}) : null,
      medianes ? Plot.ruleY([d3.median(points, (d) => d.y)],
                            {stroke: ui.greyLine, strokeDasharray: "4,3"}) : null,
      zeroY ? Plot.ruleY([0], {stroke: ui.rule}) : null,
      tendance ? Plot.linearRegressionY(points, {x: "x", y: "y", stroke: series.ink,
                                                 strokeWidth: 2, ci: 0}) : null,
      Plot.dot(points, {x: "x", y: "y", r: 4, fill: series.blue, fillOpacity: 0.8,
                        stroke: "#FFFFFF", strokeWidth: 1, href: (d) => href(d.code),
                        title: titre, tip: {...TIP}}),
      Plot.text(nommes, {x: "x", y: "y", text: "nom", dx: 7, textAnchor: "start",
                         fontSize: 14, fill: ui.muted}),
    ],
  });
  plot.setAttribute("aria-label", `Nuage de points des départements : ${yLabel}, selon ${xLabel}`);
  nommerLiens(plot, points.map((d) => [href(d.code), titre(d)]));
  return plot;
}

/** Un des grands chiffres de l'accueil (comparaisons.json, `cases`) : le marché, son niveau, une phrase. */
export function caseMarche(c) {
  return html`<div class="hm-grand">
    <div aria-hidden="true">${picto(c.picto, {taille: 132}) ?? ""}</div>
    <div><h2><a href=".${c.lien.path}">${c.nom}</a></h2>
    <p class="hm-grand-valeur">${c.valeur}${c.note ? html` <small>${c.note}</small>` : ""}</p>
    <p class="hm-grand-phrase">${c.phrase}</p></div>
  </div>`;
}
