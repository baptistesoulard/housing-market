---
title: Synthèse
toc: true
---

```js
import {ui, donnees} from "./components/theme.js";
import {filterYears, withCsvExport, cadreGraphique, enParagraphes, pastilleEtat, TIP, carteCadran, jaugeEcart, courbeVentesPrevision, carteChaleur} from "./components/hm.js";
import {periodFilter} from "./components/period.js";
const data = await FileAttachment("./data/synthese.json").json();
const journal = await FileAttachment("./data/changements.json").json();
const cad = await FileAttachment("./data/synthese_cadrans.json").json();
```

```js
// Frise de période GLOBALE (barre latérale) — même contrôle sur tous les onglets.
// Les cartes et les pastilles de cette page n'en dépendent pas : comme dans `app.py`,
// elles lisent le national plein au dernier mois disponible, indépendamment du curseur.
// Seul le graphique croisé neuf/ancien ci-dessous suit la fenêtre choisie.
const rangeS = Generators.input(periodFilter({min: data.period.min, max: data.period.max}));
```

```js
// --- Mix, horizons, signal du mois (refonte du 2026-12-11) et cadrans par marché (2026-12-13) ---
// Tout ce qui est chiffré vient de synthese.json (page_synthese._mix, _horizons, _signal) et de
// synthese_cadrans.json (synthese_cadrans.py) : la page ne fait que poser les éléments.
function mixBarres(m) {
  const max = Math.max(...m.lignes.map((l) => Math.abs(l.gap_pct)), 1);
  return html`<div class="hm-mix">${m.lignes.map((l) => {
    const w = Math.abs(l.gap_pct) / max * 50;
    const style = l.gap_pct < 0 ? {right: "50%", width: `${w}%`, background: donnees.prevision}
                                : {left: "50%", width: `${w}%`, background: "var(--hm-blue)"};
    return html`<div class="hm-mix-ligne"><span>${l.label}</span>
      <div class="hm-mix-rail" role="img" aria-label=${`${l.label} : ${l.gap_pct.toLocaleString("fr-FR")} %`}><span style=${style}></span><i></i></div>
      <b>${(l.ecart_entier > 0 ? "+" : l.ecart_entier < 0 ? "−" : "") + Math.abs(l.ecart_entier)} %</b></div>`;
  })}</div>`;
}

// Le crédit observé et le chemin que l'étage 1 tire des OAT déjà publiées : la même
// projection que la page Méthode. Réalisé en encre, OAT en gris (comparaison),
// projection en brique pointillée — le code des données.
function courbeCredit(C, w = 420) {
  if (!C || !C.projete?.length) return "";
  const pts = (l) => l.map((d) => ({date: new Date(d.date), v: d.v}));
  const obs = pts(C.credit), oat = pts(C.oat);
  const proj = [obs.at(-1), ...pts(C.projete)];
  return Plot.plot({width: w, height: 170, marginLeft: 38, marginRight: 50, marginBottom: 22,
    x: {label: null, ticks: 4}, y: {label: null, grid: true, tickFormat: (v) => v + " %"},
    marks: [
      Plot.lineY(oat, {x: "date", y: "v", stroke: donnees.comparaison, strokeWidth: 1.4}),
      Plot.lineY(obs, {x: "date", y: "v", stroke: donnees.realise, strokeWidth: 2}),
      Plot.lineY(proj, {x: "date", y: "v", stroke: donnees.prevision, strokeWidth: 2, strokeDasharray: "5,3"}),
      Plot.text(proj.slice(-1), {x: "date", y: "v", text: (d) => d.v.toFixed(2).replace(".", ",") + " %", dx: 6, textAnchor: "start", fill: donnees.prevision, fontWeight: 700}),
      Plot.text(obs.slice(-1), {x: "date", y: "v", text: () => "crédit", dy: 14, fill: donnees.realise}),
      Plot.text(oat.slice(-1), {x: "date", y: "v", text: () => "OAT", dy: -9, fill: donnees.comparaison}),
    ]});
}

function card(c) {
  // Une sous-ligne par question (rythme, puis niveau) : voir l'historique de cette
  // fonction dans le journal 05. Le centile et le total exact ont quitté les tuiles.
  const subs = [c.sub, c.level].filter(Boolean);
  return html`<div class="hm-card hm-card--metric">
    <div class="hm-card-title">${c.title}</div>
    <div class="hm-card-value">${pastilleEtat(c.pastille)} ${c.value}</div>
    ${subs.length ? html`<ul class="hm-card-subs">${subs.map((s) => html`<li class="hm-card-sub">${s}</li>`)}</ul>` : ""}
  </div>`;
}
```

<!--
  TITRE ET CHAPEAU STATIQUES — rendus au build, pas construits dans le navigateur.
  Tout le reste de la page est monté en JS à partir du JSON : un robot d'indexation, comme
  tout aperçu de partage, n'en voit rien. Ces deux blocs sont donc le SEUL texte de la page
  que lisent Google et LinkedIn. Le titre valait auparavant `${data.title}`, c'est-à-dire un titre
  VIDE dans le HTML livré. Ne pas les reconvertir en interpolation.
  Voir CLAUDE.md, « Texte statique : aucun chiffre, aucun état ».
-->

# Synthèse — vue d'ensemble du marché

<div class="hm-caption">
Les marchés finaux du bâtiment, vus d'un seul coup : quatre cadrans placent chacun, face à sa
période normale, le neuf et les locaux non résidentiels (comptés en mètres carrés, l'unité de
qui fournit les chantiers), les ventes de logements anciens et le crédit. Une tendance sur deux
ans les accompagne. Vient ensuite la seule prévision du site, celle des ventes anciennes, puis
un complément mois par mois pour ce que les cadrans ne montrent pas, le mélange des types de
logement et ce que le site sait de chaque horizon. Chiffres nationaux d'organismes publics ;
la méthode est sous « Comment lire cette page », les erreurs passées du modèle sur « Le modèle
face au réel ».
</div>

```js
// La phrase de synthèse, GÉNÉRÉE (page_synthese.rediger) : elle raconte ce que les cadrans montrent.
if (data.resume) display(html`<p class="hm-resume">${data.resume}</p>`);
// La même phrase a été écrite dans le HTML au build (pour les robots) : on ne la montre qu'une fois.
document.querySelector(".hm-chapeau-chiffre [data-double]")?.remove();
```

```js
// Le signal du mois : n'existe que quand une règle le déclenche (page_synthese._signal).
const S = data.signal;
if (S) display(html`<div class="hm-signal ${S.status === "up" ? "hm-signal--up" : ""}">
  <div><div class="hm-card-title">${pastilleEtat(S.pastille)} Signal du mois</div>
    <div class="hm-signal-titre">${S.titre}</div>
    <div class="hm-signal-texte">${S.texte} <a href=".${S.lien.path}">${S.lien.label}</a></div></div>
  <div class="hm-signal-courbe">${courbeCredit(S.courbe)}</div>
</div>`);
```

<div class="hm-meta">Dernières données — ${data.freshness.join(" · ")}</div>

<details class="hm-howto">
  <summary>Comment lire cette page</summary>
  <div class="hm-caption">${enParagraphes(data.how_to_read)}</div>
</details>

<div id="hm-period-slot"></div>

## Chaque marché face à sa normale

<div class="hm-caption">Chaque aiguille se lit contre la moyenne de la période de référence (haut du cadran) ; les bords sont à trois écarts-types. Les cadrans montrent le dernier chiffre publié, pas une estimation du mois en cours. Celui du crédit se lit en effet sur l'activité : un taux au-dessus de sa normale freine, donc l'aiguille penche à gauche.</div>

```js
display(html`<div class="hm-cadrans">${cad.cadrans.map((c) => carteCadran(c, cad.bornes_z))}</div>`);
```

## Où vont les ventes anciennes

<div class="hm-caption">La seule prévision du site. Les ventes anciennes sont le seul marché où un lien mesuré avec des indicateurs publiés en avance (taux de crédit, intentions d'achat, chômage) a tenu hors échantillon. Pour le neuf, les permis n'annoncent pas les chantiers dans les données : le site s'en tient au dernier chiffre publié et à un taux de transformation. Pour les locaux, il n'a pas de modèle.</div>

```js
const PV = cad.prevision;
if (PV) {
  display(html`<div class="hm-prevision">
    <div class="hm-prevision-cadran">
      <div class="hm-cadran-note">Prévu, au mois visé par le verdict</div>
      <div class="hm-cadran-nom">${PV.mois}</div>
      ${jaugeEcart({z: PV.z, zBas: PV.z_bas, zHaut: PV.z_haut, bornes: cad.bornes_z, couleur: donnees.prevision,
        label: `Ventes anciennes prévues pour ${PV.mois} : ${PV.ecart_types} de la normale, fourchette ${PV.fourchette}`})}
      <div class="hm-cadran-valeur">${Math.round(PV.valeur)} k</div>
      <div class="hm-cadran-ligne hm-cadran-ligne--discret">${PV.ecart_types} · fourchette ${PV.fourchette}</div>
      ${cad.horizon ? html`<div class="hm-cadran-ligne">${cad.horizon.texte}</div>` : ""}
    </div>
    <div class="hm-prevision-courbe">${courbeVentesPrevision(cad.courbe, {width: Math.min(width, 720), etiquette: `prévision ${PV.mois}`})}
      <div class="hm-caption">Ventes anciennes sur 12 mois. Bande grise : période de référence ; pointillé gris : sa moyenne ; brique : prévision et fourchette.</div></div>
  </div>`);
}
```

## Ce que les cadrans ne montrent pas

<div class="hm-caption">Le détail du neuf (permis, mises en chantier), le taux des emprunts d'État qui annonce le crédit et le second œuvre, mois par mois sur un an. Écart à la normale ; la couleur dit l'effet sur l'activité et le signe reste écrit dans la case.</div>

```js
display(carteChaleur(cad.carte));
```

```js
const MIX = data.mix;
if (MIX) {
  display(html`<h3>Ce qui se construit : surface de logements commencée, écart à la normale ${MIX.ref_label}, par type</h3>`);
  display(mixBarres(MIX));
  display(html`<div class="hm-caption">${MIX.phrase} <a href=".${MIX.lien.path}#en-m-ce-que-voient-les-materiaux">Volume, mix et taille sur ${MIX.lien.label}</a></div>`);
}
```

<div class="hm-shortcuts"><span class="lead">Et chez vous :</span><a class="hm-shortcut" href="./carte">prix, ventes et logements commencés dans votre département</a></div>

## Ce que le site sait de chaque horizon

```js
const H = data.horizons;
if (H) {
  display(html`<div class="hm-horizons">${H.plages.map((p) => html`<div class="hm-horizon"><b>${p.titre}</b>${p.texte}</div>`)}</div>`);
  display(html`<div class="hm-caption">Plages de 1 à 6, 7 à 12 et 13 à 18 mois, comptées depuis le dernier mois de ventes publié (${H.depuis}) ; la fiabilité vient des prévisions passées du modèle. Pour le neuf, aucune prévision : mesurés sur cette série, les permis n'annoncent pas les chantiers. <a href=".${H.lien.path}">${H.lien.label}</a></div>`);
}
```

## Le détail, carte par carte

```js
// Les cartes de détail : le neuf (autorisations, transformation, réservations, stock) et
// le financement. Les ventes anciennes et la prévision sont déjà portées plus haut.
const blocs = Object.fromEntries(data.blocks.map((b) => [b.cle, b]));
const stock = (blocs.aujourdhui?.cards ?? []).filter((c) => c.title.startsWith("Stock"));
for (const [titre, b, extra] of [["Le neuf : autorisations, ventes de programmes, stock", blocs.autorisations, stock],
                                 ["Financement", blocs.financement, []]]) {
  if (!b) continue;
  display(html`<h3>${titre}</h3>`);
  display(html`<div class="hm-grid">${[...b.cards, ...extra].map(card)}</div>`);
  display(html`<div class="hm-shortcuts"><span class="lead">→ détail :</span>${
    b.links.map((l) => html`<a class="hm-shortcut" href=".${l.path}">${l.label}</a>`)}</div>`);
}
```

```js
// Depuis le mois dernier : le journal des changements (changements.json), les trois
// dernières publications.
display(html`<h3>Depuis le mois dernier</h3>`);
display(html`<ul class="hm-journal">${journal.entrees.slice(0, 3).map((e) => html`<li><b>${new Date(e.date).toLocaleDateString("fr-FR", {day: "numeric", month: "long"})}</b> — ${e.items.join(" ")}</li>`)}</ul>`);
display(html`<div class="hm-meta"><a href="./#revenir">Tout le journal et le flux RSS</a> · <a href="./fiche">la fiche du mois</a></div>`);
```

---

## Neuf vs ancien — volumes en cumul 12 mois

<div class="hm-caption">
À gauche, les niveaux réels sur une échelle unique : le rapport de masse saute aux yeux
(l'ancien pèse plusieurs fois le neuf). À droite, base 100 sur la moyenne 2015 — la base des
indices INSEE, donc celle de tous les indices du site : on compare les dynamiques sans
distorsion d'échelle, et le repère reste le même d'un graphique à l'autre.
</div>

```js
// Métadonnées de séries (noms, couleurs). Les lignes, elles, dépendent de la frise :
// elles sont préparées dans leur propre bloc pour que bouger le curseur ne réinitialise
// pas l'état `visible` de la légende, défini ici.
const meta = data.chart.series_meta;
const colorDomain = meta.map((m) => m.name);
const colorRange = meta.map((m) => m.color);
const dashedKeys = new Set(meta.filter((m) => m.dash).map((m) => m.name));

// État réactif : séries visibles (toutes au départ). Cliquer une entrée de légende
// masque/affiche la série dans les DEUX panneaux (comme le clic-légende de Plotly).
const visible = Mutable(new Set(meta.map((m) => m.name)));
function toggleSeries(name) {
  const s = new Set(visible.value);
  s.has(name) ? s.delete(name) : s.add(name);
  visible.value = s;
}

// Légende cliquable partagée (active = ensemble des séries visibles).
function legend(active) {
  return html`<div class="hm-legend">${meta.map((m) => {
    const on = active.has(m.name);
    // <button aria-pressed> plutôt que <span onclick> : même raison que dans
    // components/hm.js — un interrupteur doit être atteignable au clavier et annoncer
    // son état, que le barré CSS ne dit qu'à ceux qui le voient.
    return html`<button type="button" class="hm-legend-item ${on ? "" : "off"}"
      aria-pressed=${on ? "true" : "false"} onclick=${() => toggleSeries(m.name)}>
      <span class="hm-swatch" style=${{ background: m.color, borderBottom: m.dash ? `2px dashed ${m.color}` : "none", height: m.dash ? "0" : "3px" }}></span>${m.name}
    </button>`;
  })}</div>`;
}

// Dernier point de chaque série visible, pour l'étiquette de valeur en bout de courbe.
function lastPoints(rows, field, active) {
  return meta.filter((m) => active.has(m.name)).map((m) => {
    const s = rows.filter((d) => d.series === m.name && d[field] != null);
    return s[s.length - 1];
  }).filter(Boolean);
}

// Formatage FR du survol (mois année + valeur selon le panneau).
const fmtMonthFR = d3.timeFormatLocale({
  dateTime: "%A %e %B %Y à %X", date: "%d/%m/%Y", time: "%H:%M:%S", periods: ["AM", "PM"],
  days: ["dimanche", "lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi"],
  shortDays: ["dim.", "lun.", "mar.", "mer.", "jeu.", "ven.", "sam."],
  months: ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
           "septembre", "octobre", "novembre", "décembre"],
  shortMonths: ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août",
                "sept.", "oct.", "nov.", "déc."],
}).utcFormat("%B %Y");
function tipTitle(d, y) {
  const val = y === "level_k" ? `${d.level_k.toLocaleString("fr-FR")} k` : d.index_100.toFixed(1);
  return `${d.series}\n${fmtMonthFR(d.date)}\n${val}`;
}

function panel({ rows, y, ylabel, baseline, active }) {
  const shown = (d) => d[y] != null && active.has(d.series);
  const solid = rows.filter((d) => !dashedKeys.has(d.series) && shown(d));
  const dashed = rows.filter((d) => dashedKeys.has(d.series) && shown(d));
  const pts = rows.filter(shown);
  const plot = Plot.plot({
    height: 380,
    marginLeft: 52,
    marginRight: 72,
    x: { label: null },
    y: { label: ylabel, grid: true, zero: baseline == null },
    // Domaine/plage complets : chaque série garde sa couleur même si d'autres sont masquées.
    color: { domain: colorDomain, range: colorRange, legend: false },
    marks: [
      baseline != null ? Plot.ruleY([baseline], { stroke: ui.rule, strokeDasharray: "2,3" }) : null,
      Plot.lineY(solid, { x: "date", y, stroke: "series", strokeWidth: 2.5 }),
      Plot.lineY(dashed, { x: "date", y, stroke: "series", strokeWidth: 2.5, strokeDasharray: "6,4" }),
      Plot.text(lastPoints(rows, y, active), {
        x: "date", y, text: (d) => (y === "level_k" ? `${Math.round(d[y])} k` : `${Math.round(d[y])}`),
        fill: (d) => meta.find((m) => m.name === d.series).color,
        dx: 8, textAnchor: "start", fontWeight: 700,
      }),
      // Survol type Plotly « closest » : point le plus proche + infobulle des valeurs.
      Plot.dot(pts, Plot.pointer({ x: "date", y, stroke: "series", r: 4, strokeWidth: 2, fill: "white" })),
      Plot.tip(pts, Plot.pointer({
        x: "date", y, stroke: "series", ...TIP,
        title: (d) => tipTitle(d, y),
      })),
    ].filter(Boolean),
  });
  return withCsvExport(plot, pts, "synthese-neuf-vs-ancien-" + y);
}
```

```js
// Parse des dates, après le filtre de période : `filterYears` lit l'année sur la chaîne
// 'YYYY-MM-DD' de l'export. Comme ailleurs, le filtre ne rogne que l'AFFICHAGE — les
// cumuls 12 mois et la base 100 sont calculés côté Python sur l'historique complet.
const rows = filterYears(data.chart.rows, rangeS).map((d) => ({ ...d, date: new Date(d.date) }));
```

```js
// Le DERNIER POINT de chaque série, lu sur l'historique complet (pas sur la fenêtre de la
// frise) : c'est la date qui dit au lecteur de quand date la courbe. La date de
// génération du JSON qu'on affichait à la place ne change que quand un chiffre change —
// elle pouvait dater de trois semaines alors que les sources sont relues chaque lundi, et
// elle ne disait de toute façon pas de quel MOIS parlent les données.
const derniers = meta.map((m) => {
  const s = data.chart.rows.filter((d) => d.series === m.name && d.level_k != null);
  return {name: m.name, mois: s.length ? fmtMonthFR(new Date(s[s.length - 1].date)) : null};
}).filter((d) => d.mois);
const dernierPoint = new Set(derniers.map((d) => d.mois)).size === 1
  ? derniers[0].mois
  : derniers.map((d) => `${d.name.toLowerCase()} ${d.mois}`).join(", ");

// Un graphique AUTONOME, au standard du site (`cadreGraphique` de components/hm.js) : titre,
// unité et dernier point, légende collée à la courbe, source en pied. Les deux légendes
// pilotent le même état `visible`.
function figure({titre, sous_titre, ...opts}) {
  return cadreGraphique({titre, sousTitre: sous_titre, dernier: dernierPoint, legende: legend(opts.active),
                source: "SIT@DEL (SDES), IGEDD · France", children: panel(opts)});
}
```

<div class="hm-caption" style="margin-top:0.1rem">Cliquez une série dans une légende pour la masquer ou l'afficher : les deux graphiques suivent.</div>

<div class="hm-panels">
  ${figure({ titre: "Logements autorisés, commencés et vendus", sous_titre: "Cumul 12 mois glissants, en milliers", rows, y: "level_k", ylabel: "Milliers de logements", baseline: null, active: visible })}
  ${figure({ titre: "Les mêmes volumes, en indice", sous_titre: `Base 100 = ${data.chart.base_label}`, rows, y: "index_100", ylabel: "Indice, base 100", baseline: 100, active: visible })}
</div>

<div class="hm-meta">Sources et méthode : <a href="/a-propos">À propos</a>.</div>

<!-- Marqueur de mise en page « titre à gauche, texte à droite » : voir observablehq.config.js -->
<div class="hm-edito" hidden></div>
