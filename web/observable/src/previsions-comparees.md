---
title: Prévisions comparées
toc: false
---

```js
import {mille} from "./components/comparaisons.js";
import {courbePleine} from "./components/courbe-pleine.js";
const comp = await FileAttachment("./data/comparaisons.json").json();
const A = comp.ancien, C = comp.chantiers, E = C?.ecart ?? null, FFB = C?.reperes[0] ?? null;
const jour = (iso) => new Date(`${iso}T12:00:00Z`).toLocaleDateString("fr-FR", {day: "numeric", month: "long", year: "numeric"});
```

<!--
  Maquette validée le 2026-12-22 (journal 05). Tout ce que la page montre vient de
  comparaisons.json (web/export/page_comparaisons.py), lui-même tiré de previsions.json, de la
  prévision des chantiers et des repères saisis à la main (reperes.py). Le bloc « Ce que dit
  chaque source », en bas, est écrit dans le HTML au build (scripts/chapeaux.mjs) : c'est lui
  que lisent les robots.
-->

# Prévisions immobilières comparées

<div class="hm-page-une" hidden></div>

```js
display(html`<p class="hm-une hm-une--long">${comp.titre_comparees}</p>`);
document.querySelector(".hm-chapeau-chiffre [data-double]")?.remove();
```

<p class="hm-lead-court">Peu de prévisionnistes publient un chiffre de ventes de logements
anciens ou de mises en chantier. Cette page met ceux que le site suit, avec leur auteur, leur
date et leur source, à côté de la prévision du Baromètre du Logement pour l'échéance la plus
proche, et dit d'où viennent les écarts. Les périmètres et les hypothèses de crédit diffèrent
d'une source à l'autre.</p>

```js
const hauteur = (w) => w < 640 ? 340 : 380;
const lien = (r) => html`<a href=${r.url} target="_blank" rel="noopener">${r.source}</a>`;
const dix = (v) => Math.round(v / 10000) * 10000;
const fourchette = (r) => r.lo === r.hi ? mille(r.lo) : `${mille(r.lo)} à ${mille(r.hi)}`;
const tableau = (lignes) => html`<table class="hm-qui"><thead><tr><th>Qui</th><th>Année</th><th>Prévision</th><th>Ce que ça suppose</th></tr></thead>
  <tbody>${lignes.map((l) => html`<tr class=${l.nous ? "nous" : ""}><td>${l.qui}</td><td>${l.annee}</td><td class="v">${l.v}</td><td>${l.sous}</td></tr>`)}</tbody></table>`;
const R27 = A.reperes, autres26 = comp.comparables.filter((b) => b.annee < R27[0].annee);
const ventes = html`<div class="hm-reponse hm-reponse--ancien">
  <p class="hm-reponse-chiffre"><span class="s"><a href="./ancien">Logement ancien</a></span> <span class="l">Ventes de ${R27[0].annee} : qui prévoit quoi</span></p>
  <div class="hm-tete-courbe">${resize((w) => courbePleine(A, w, {hauteur: hauteur(w), titre: "Ventes de logements anciens, total des douze derniers mois",
    fin: {date: A.bout.date, libelle: A.bout.label}, scenario: A.scenario, autres: R27, aria: "Ventes de logements anciens, scénario du Baromètre et autres prévisions"}))}</div>
  <div class="hm-tete-suite">${tableau([
    {qui: "Baromètre, si le crédit suit les taux", annee: R27[0].annee, v: mille(A.bout.v_oat), sous: "crédit plus cher qu'aujourd'hui", nous: true},
    {qui: "Baromètre, à crédit inchangé", annee: R27[0].annee, v: mille(A.bout.v), sous: `entre ${mille(dix(A.bout.lo))} et ${mille(dix(A.bout.hi))}, huit fois sur dix`, nous: true},
    ...[...R27].sort((a, b) => a.lo - b.lo).map((r) => ({qui: lien(r), annee: r.annee, v: fourchette(r), sous: r.hypothese})),
    ...autres26.map((r) => ({qui: lien(r), annee: r.annee, v: fourchette(r), sous: `le Baromètre : ${mille(r.notre_prevision)}`})),
  ])}</div></div>`;
const chantiers = C ? html`<div class="hm-reponse hm-reponse--neuf">
  <p class="hm-reponse-chiffre"><span class="s"><a href="./neuf">Logement neuf</a></span> <span class="l">Mises en chantier de ${FFB.annee} : ${mille(Math.abs(C.fin.v - FFB.lo))} logements d'écart avec la FFB</span></p>
  <div class="hm-tete-courbe">${resize((w) => courbePleine(C, w, {sombre: true, autres: C.reperes, hauteur: hauteur(w), titre: "Logements mis en chantier, total des douze derniers mois",
    fin: {date: C.fin.date, libelle: C.fin.mois.replace(/^décembre /, "fin ")}, aria: "Logements mis en chantier, prévision du Baromètre et chiffre de la FFB"}))}</div>
  <div class="hm-tete-suite">${tableau([
    {qui: "Baromètre", annee: FFB.annee, v: mille(C.fin.v), sous: `entre ${mille(dix(C.fin.lo))} et ${mille(dix(C.fin.hi))}, huit fois sur dix`, nous: true},
    {qui: lien(FFB), annee: FFB.annee, v: fourchette(FFB), sous: `publié le ${jour(FFB.publie_le)}`},
  ])}
  ${E ? html`<div class="hm-ecart-ouvert" id="ecart-ffb"><h3>${E.titre}</h3>
    <div class="parts">
      <div><b>${mille(E.depart)}</b><p><strong>Le point de départ.</strong> ${E.texte_depart} ${E.tendance_url ? html`<a href=${E.tendance_url}>La note du 1er octobre</a>` : ""}</p></div>
      <div><b>${mille(E.trajectoire)}</b><p><strong>La trajectoire.</strong> ${E.texte_trajectoire}</p></div>
    </div>
    <p class="fourchette">${E.note}</p>
    <p><a class="hm-lien-fort" href="./neuf#rythme-mensuel">Le rythme mois par mois →</a></p></div>` : ""}
  </div></div>` : "";
display(html`<div class="hm-hero hm-duo">${ventes}${chantiers}</div>`);
```

```js
const M = comp.marches_ffb;
if (M) display(html`<section class="hm-comparaison">
  <h2 class="hm-ecran-titre">Les autres marchés du bâtiment en ${M.annee}, selon la ${M.source}</h2>
  <div class="hm-scroller"><table class="hm-table"><thead><tr><th>Marché</th><th>Activité ${M.annee}, en volume</th><th>Ce que publie le Baromètre</th></tr></thead>
    <tbody>${M.lignes.map((l) => html`<tr><td>${l.nom}</td><td>${l.evolution}</td><td>${l.ici}</td></tr>`)}</tbody></table></div>
  ${M.note ? html`<p class="hm-lead-court">${M.note}</p>` : ""}
  <p class="hm-lead-court">Source&nbsp;: <a href=${M.url}>${M.source}, ${M.publie_le}</a>.</p>
</section>`);
```

<div class="hm-replis">
<details>
<summary>Ce que dit chaque source, et le tableau complet</summary>
<!-- hm:comparatif -->
<!-- hm:comparatif:fin -->
</details>
</div>
