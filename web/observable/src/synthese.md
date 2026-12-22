---
title: Synthèse
toc: false
---

```js
import {donnees} from "./components/theme.js";
import {ligneMarche} from "./components/hm.js";
const data = await FileAttachment("./data/synthese.json").json();
const cad = await FileAttachment("./data/synthese_cadrans.json").json();
```

```js
// Le crédit observé et le chemin que l'étage 1 tire des OAT déjà publiées : la même
// projection que la page Méthode. Réalisé en encre, OAT en gris (comparaison),
// projection en brique pointillée — le code des données.
function courbeCredit(C, w = 420) {
  if (!C || !C.projete?.length) return "";
  const pts = (l) => l.map((d) => ({date: new Date(d.date), v: d.v}));
  const obs = pts(C.credit), oat = pts(C.oat);
  const proj = [obs.at(-1), ...pts(C.projete)];
  return Plot.plot({width: w, height: 280, marginLeft: 38, marginRight: 56, marginBottom: 24,
    x: {label: null, ticks: 4}, y: {label: null, grid: true, tickFormat: (v) => v + " %"},
    marks: [
      Plot.lineY(oat, {x: "date", y: "v", stroke: donnees.comparaison, strokeWidth: 1.4}),
      Plot.lineY(obs, {x: "date", y: "v", stroke: donnees.realise, strokeWidth: 2}),
      Plot.lineY(proj, {x: "date", y: "v", stroke: donnees.prevision, strokeWidth: 2, strokeDasharray: "5,3"}),
      Plot.text(proj.slice(-1), {x: "date", y: "v", text: (d) => d.v.toFixed(2).replace(".", ",") + " %", dx: 6, textAnchor: "start", fill: donnees.prevision, fontWeight: 400}),
      Plot.dot(obs.slice(-1), {x: "date", y: "v", fill: donnees.realise, r: 4}),
      Plot.dot(proj.slice(-1), {x: "date", y: "v", fill: donnees.prevision, r: 4}),
      Plot.text(obs.slice(-1), {x: "date", y: "v", text: (d) => d.v.toFixed(2).replace(".", ",") + " %", dy: 16, fill: donnees.realise, fontWeight: 400}),
      Plot.text(obs.slice(0, 1), {x: "date", y: "v", text: () => "crédit immobilier", dy: -10, textAnchor: "start", fill: donnees.realise, fontWeight: 400}),
      Plot.text(oat.slice(-1), {x: "date", y: "v", text: () => "OAT 10 ans", dy: -10, textAnchor: "end", fill: donnees.comparaison}),
    ]});
}
```

<!--
  TITRE ET CHAPEAU STATIQUES — rendus au build, pas construits dans le navigateur.
  Maquette « Quatre pages plus directes », validée le 2026-12-14 (journal 05) : le titre
  de la page est une PHRASE GÉNÉRÉE (synthese_cadrans.titre, écrite aussi dans le HTML au
  build par scripts/chapeaux.mjs) ; le titre de niveau 1, statique, se lit en surtitre.
  Puis une ligne par marché, le signal du mois et la prévision. Les cadrans à aiguille,
  la carte de chaleur, le mélange des types, les horizons, les cartes de détail, le
  journal et les courbes neuf-ancien ont quitté la page (journal 05).
  Voir CLAUDE.md, « Texte statique : aucun chiffre, aucun état ».
-->

```js
// Le pictogramme de la page (charte d'illustration, journal 05) : décoratif.
import {picto} from "./components/hm.js";
display(picto("synthese", {taille: 64, classe: "hm-picto hm-picto-tete hm-picto-page"}));
```

# Synthèse du marché

<div class="hm-page-une" hidden></div>

```js
// Le titre de la page : la phrase GÉNÉRÉE (synthese_cadrans.titre). La même a été écrite
// dans le HTML au build (pour les robots) : on ne la montre qu'une fois.
display(html`<p class="hm-une">${cad.titre}</p>`);
document.querySelector(".hm-chapeau-chiffre [data-double]")?.remove();
```

<p class="hm-lead-court">Les marchés que suivent les fournisseurs du bâtiment, chacun placé
face à sa normale avec sa tendance sur deux ans : le crédit, les ventes de logements anciens,
les ventes de logements neufs, et les locaux non résidentiels en mètres carrés commencés,
l'unité de qui fournit les chantiers. Puis le signal du mois et la prévision des ventes
anciennes ; celle du neuf est sur sa page.</p>

```js
// Une ligne par marché, dans l'ordre validé : crédit, ancien, neuf, non résidentiel.
// Phrases, positions et projections : synthese_cadrans.py ; la page ne fait que poser.
display(html`<div class="hm-marches">${cad.cadrans.map(ligneMarche)}</div>`);
```

```js
// Le signal du mois : n'existe que quand une règle le déclenche (page_synthese._signal).
const S = data.signal;
if (S) display(html`<section class="hm-signal-mois">
  <div><p class="hm-surtitre">Le signal du mois</p>
    <p class="hm-signal-titre">${S.titre}</p>
    <p class="hm-signal-texte">${S.texte}</p>
    <a class="hm-lien-fort" href=".${S.lien.path}">${S.lien.label} →</a></div>
  <div class="hm-signal-courbe">${courbeCredit(S.courbe, Math.min(width, 560))}</div>
</section>`);
```

```js
// La prévision des ventes anciennes, en une carte qui renvoie à sa page.
const T = data.trajectoire;
// Bornes à la dizaine de milliers, comme sur la page Prévision.
const mil = (v) => Math.round(v / 10000) * 10000;
if (T?.chiffre) display(html`<a class="hm-carte-prevision" href="./previsions">
  <span><span class="t">Ventes anciennes : <em>${T.chiffre} d'ici ${T.target_month}</em></span>
    <span class="d">Fourchette de ${mil(T.lo).toLocaleString("fr-FR")}
    à ${mil(T.hi).toLocaleString("fr-FR")} ventes sur douze mois.</span></span>
  <span class="go">Voir la prévision →</span></a>`);
```

<div class="hm-meta">Dernières données — ${data.freshness.join(" · ")} · sources et méthode : <a href="/a-propos">À propos</a>.</div>
