---
title: Prévisions comparées
toc: false
---

```js
import {courbeComparee, finsChantiers, legendeComparee, avecSources, pointsCompares, mille} from "./components/comparaisons.js";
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
display(html`<p class="hm-legende-comparee"><span><i class="hm-cle hm-cle--point-autre"></i>autre prévisionniste</span>
  <span><i class="hm-cle hm-cle--point-nous"></i>Baromètre, échéance la plus proche</span>
  ${comp.comparables.some((b) => b.notre_scenario) ? html`<span><i class="hm-cle hm-cle--point-scenario"></i>Baromètre, si le crédit suit l'OAT</span>` : ""}</p>`);
```

```js
if (FFB) display(html`<section class="hm-comparaison">
  <h2 class="hm-ecran-titre">Mises en chantier de logements</h2>
  ${resize((w) => pointsCompares([{nom: `${FFB.source}, année ${FFB.annee}`, sous: `publié le ${jour(FFB.publie_le)}`,
    lo: FFB.lo, hi: FFB.hi, nous: C.fin.v}], w, {aria: `Mises en chantier : ${FFB.source} ${mille(FFB.lo)}, Baromètre ${mille(C.fin.v)} à ${C.fin.label}`}))}
</section>`);
```

```js
if (C) display(html`<section class="hm-face-carte hm-ecart" id="ecart-ffb">
  <div>${E ? html`<h3>${E.titre}</h3>
    <div class="hm-ecart-part"><b>${mille(E.depart)}</b><div><p><strong>Le point de départ.</strong> ${E.texte_depart}
      ${E.tendance_url ? html`<a href=${E.tendance_url}>La note du 1er octobre</a>` : ""}</p></div></div>
    <div class="hm-ecart-part"><b>${mille(E.trajectoire)}</b><p><strong>La trajectoire.</strong> ${E.texte_trajectoire}</p></div>
    <p class="hm-lead-court">${E.note}</p>`
    : html`<h3>${C.titre_carte}</h3>${avecSources(C.texte_carte, C.reperes)}`}
    <a class="hm-lien-fort" href="./neuf#prevision-chantiers">Le rythme mois par mois →</a></div>
  <figure>${resize((w) => courbeComparee(C, w, {depuis: "2021-01-01", height: Math.min(400, Math.max(260, w * 0.7)), repereDessous: true,
      fins: finsChantiers(C), fichier: "comparees-chantiers", aria: "Logements commencés sur douze mois : réalisé, prévision du Baromètre et chiffre de la FFB"}))}
    ${legendeComparee()}</figure>
</section>`);
```

```js
if (comp.comparables.length) display(html`<section class="hm-comparaison">
  <h2 class="hm-ecran-titre">Ventes de logements anciens</h2>
  ${resize((w) => pointsCompares(comp.comparables.map((b) => ({nom: `${b.source}, année ${b.annee}`,
    sous: b.hypothese ?? `relevé le ${jour(b.releve_le)}`, lo: b.lo, hi: b.hi, nous: b.notre_prevision, scenario: b.notre_scenario})), w,
    {aria: comp.comparables.map((b) => `${b.source} ${b.annee} : ${mille(b.lo)}, Baromètre ${mille(b.notre_prevision)}`).join(" ; ")}))}
  ${A ? avecSources(A.texte_carte, A.reperes) : ""}
</section>`);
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
