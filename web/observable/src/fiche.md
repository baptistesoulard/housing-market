---
title: Fiche du mois
toc: false
---

```js
import {nf0, picto} from "./components/hm.js";
import {mille} from "./components/comparaisons.js";
// La fiche RANGE sur une page ce que le site dit déjà (maquette du 2026-12-22) : lignes, points à
// surveiller et score viennent de comparaisons.json (page_comparaisons.py), aucune phrase ici.
const S = await FileAttachment("./data/synthese.json").json();
const comp = await FileAttachment("./data/comparaisons.json").json();
const F = comp.fiche, A = comp.ancien;
const publie = new Date(S.generated_at);
const jourFr = (d) => d.toLocaleDateString("fr-FR", {day: "numeric", month: "long", year: "numeric", timeZone: "Europe/Paris"});
const moisFr = (d) => { const t = d.toLocaleDateString("fr-FR", {month: "long", year: "numeric", timeZone: "Europe/Paris"});
  return t[0].toUpperCase() + t.slice(1); };
```

# Fiche du mois

<!--
  CHAPEAU STATIQUE, rendu au build — voir CLAUDE.md, « Texte statique : aucun chiffre, aucun état ».
-->

<div class="hm-page-une" hidden></div>

```js
import {blocLettre} from "./components/lettre.js";
// Au retour du lien de confirmation de la lettre, le bloc se montre en TÊTE de page : en bas,
// sous la fiche, un nouvel abonné ne voit pas que son clic a pris.
const confirmee = new URLSearchParams(location.search).get("lettre") === "confirmee";
if (confirmee) {
  const merci = blocLettre();
  merci.classList.add("hm-fiche-ecran");
  display(merci);
}
```

<p class="hm-une hm-fiche-ecran">Le marché du logement en une page, pour votre comité de direction.</p>

<p class="hm-lead-court hm-fiche-ecran">À imprimer ou à enregistrer en PDF : où en sont le crédit,
l'ancien, le neuf, le non résidentiel et la rénovation face à leur normale, ce que nous en
attendons, deux scénarios pour les ventes de logements anciens et trois points à surveiller. Tout
y vient des pages du site, qui en donnent le détail et la méthode.</p>

<div class="hm-actions hm-fiche-ecran">
  <button type="button" class="hm-btn hm-btn--primary" onclick="window.print()">Imprimer ou enregistrer en PDF</button>
</div>

```js
const scenario = (nom, pct, v) => html`<div class="hm-face-carte"><p>${nom}</p>
  <p><span class="n">${(pct < 0 ? "−" : pct > 0 ? "+" : "") + nf0.format(Math.abs(Math.round(pct)))}&nbsp;%</span> ${v} ventes</p></div>`;
display(html`<article class="hm-fiche">
  <header class="hm-fiche-tete">
    <div><div class="hm-fiche-marque">Baromètre du Logement</div>
      <div class="sur">Fiche pour comité de direction</div><h2>${moisFr(publie)}</h2></div>
    <div class="date">Données publiées <br>au ${jourFr(publie)}</div>
  </header>
  <p class="hm-fiche-phrase">${F.phrase}</p>
  <table class="hm-fiche-table"><thead><tr><th>Marché</th><th>Niveau</th><th>Face à la normale</th><th>Et ensuite</th></tr></thead>
    <tbody>${F.lignes.map((l) => html`<tr><th scope="row"><span class="hm-fiche-marche">${picto(l.cle === "neuf_m2" ? "neuf" : l.cle, {taille: 36})}${l.nom}</span></th><td><b>${l.valeur}</b><small>${l.note}</small></td>
      <td>${l.ecart}</td><td>${l.ensuite}</td></tr>`)}</tbody></table>
  ${A && A.bout.v_oat != null ? html`<section><h3>Ventes anciennes ${A.bout.quand}&nbsp;: ${A.bout.couple}, selon le crédit</h3>
    <div class="hm-fiche-scenarios">${scenario("Crédit inchangé", A.bout.pct, mille(A.bout.v))}
      ${scenario("Crédit suivant l'OAT publiée", A.bout.pct_oat, `≈ ${mille(A.bout.v_oat, 10000)}`)}</div></section>` : ""}
  ${F.surveiller.length ? html`<section><h3>${["", "Un point", "Deux points", "Trois points"][F.surveiller.length] ?? "Points"} à surveiller</h3>
    <ol>${F.surveiller.map((p) => html`<li><strong>${p.titre}</strong> ${p.texte}</li>`)}</ol></section>` : ""}
  <footer class="hm-fiche-pied">Sources&nbsp;: Banque de France, IGEDD, SDES, INSEE, FFB. ${F.score ?? ""}
    Pas un conseil en investissement. ${window.location.host}</footer>
</article>`);
```

```js
if (!confirmee) {
  const lettre = blocLettre();
  lettre.classList.add("hm-fiche-ecran");
  display(lettre);
}
```

<style>
.hm-fiche-ecran button.hm-btn { font: inherit; font-weight: 700; cursor: pointer; }
.hm-fiche { max-width: 794px; box-sizing: border-box; border: 1px solid var(--hm-border); border-radius: 4px;
  padding: 40px 44px 32px; display: flex; flex-direction: column; gap: 22px; color: var(--hm-ink); margin-top: 1.4rem; }
.hm-fiche h2 { margin: 0; font-size: 2rem; line-height: 1.15; }
.hm-fiche h3 { margin: 0 0 0.5rem; font-size: 1.25rem; font-family: var(--hm-font-serif); font-weight: 600; }
.hm-fiche p { margin: 0; max-width: none; }
.hm-fiche-tete { display: flex; justify-content: space-between; align-items: flex-end; gap: 16px;
  border-bottom: 2px solid var(--hm-ink); padding-bottom: 14px; }
.hm-fiche-tete .sur, .hm-fiche-tete .date { font-size: var(--fs-note); color: var(--hm-muted); }
.hm-fiche-tete .date { text-align: right; }
.hm-fiche-marque { display: flex; align-items: center; gap: 10px; margin-bottom: 10px;
  font-family: var(--hm-font-serif); font-size: 1.2rem; font-weight: 600; }
.hm-fiche-marche { display: flex; align-items: center; gap: 8px; }
.hm-fiche-marche .hm-picto { margin-left: -4px; }
#observablehq-main .hm-fiche-phrase { font-family: var(--hm-font-serif); font-size: 1.45rem; font-weight: 600; line-height: 1.25; }
/* Le filet brique de la charte, comme sur la lettre et la vignette de partage. */
.hm-fiche-phrase::after { content: ""; display: block; width: 104px; height: 6px; border-radius: 3px;
  margin-top: 12px; background: var(--hm-accent); print-color-adjust: exact; -webkit-print-color-adjust: exact; }
.hm-fiche-table { width: 100%; max-width: none; border-collapse: collapse; margin: 0; font-size: 0.95rem; }
.hm-fiche-table th, .hm-fiche-table td { text-align: left; vertical-align: top; padding: 0.6rem 0.8rem 0.6rem 0;
  border-bottom: 1px solid var(--hm-border); }
.hm-fiche-table thead th { color: var(--hm-muted); font-weight: 600; }
.hm-fiche-table td b { display: block; font-family: var(--hm-font-serif); font-size: 1.35rem; font-weight: 600; white-space: nowrap; }
.hm-fiche-table td small { white-space: nowrap; color: var(--hm-muted); font-size: 0.875rem; }
.hm-fiche-scenarios { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
.hm-fiche-scenarios .hm-face-carte { padding: 0.8rem 1.1rem; }
.hm-fiche-scenarios .n { font-family: var(--hm-font-serif); font-size: 1.8rem; font-weight: 600; color: var(--hm-accent-text); }
.hm-fiche ol { margin: 0; padding-left: 1.3rem; max-width: none; }
.hm-fiche li { margin: 0 0 0.35rem; max-width: none; }
.hm-fiche-pied { border-top: 1px solid var(--hm-border); padding-top: 10px; font-size: 0.8rem; line-height: 1.5; color: var(--hm-muted); }
@media (max-width: 640px) {
  .hm-fiche { padding: 20px 16px; }
  .hm-fiche-tete { flex-direction: column; align-items: flex-start; }
  .hm-fiche-tete .date { text-align: left; }
  .hm-fiche-tete .date br { display: none; }
  .hm-fiche-scenarios { grid-template-columns: 1fr; }
  /* Quatre colonnes ne tiennent pas : chaque marché devient un bloc, l'intitulé au-dessus. */
  .hm-fiche-table thead { display: none; }
  .hm-fiche-table, .hm-fiche-table tbody { display: block; }
  .hm-fiche-table tr { display: grid; grid-template-columns: 1fr auto; gap: 0.1rem 1rem; padding: 0.8rem 0; border-bottom: 1px solid var(--hm-border); }
  .hm-fiche-table th, .hm-fiche-table td { border: 0; padding: 0; }
  .hm-fiche-table th, .hm-fiche-table td:last-child { grid-column: 1 / -1; }
  .hm-fiche-table td:nth-child(3)::before { content: "normale "; color: var(--hm-muted); }
}
/* Marge de page NULLE : le navigateur n'a plus où imprimer sa date et son adresse, qui mangeaient
   la hauteur et poussaient la dernière ligne sur une 2e page. La marge blanche est celle de la fiche. */
@page { size: A4; margin: 0; }
@media print {
  #observablehq-sidebar, #observablehq-sidebar-toggle, #observablehq-header, #observablehq-footer,
  #observablehq-toc, .hm-fiche-ecran, .hm-barre, h1, .hm-skip { display: none !important; }
  #observablehq-center { margin: 0 !important; padding: 0 !important; }
  .hm-fiche { border: 0; padding: 11mm 13mm 0; max-width: none; margin: 0; gap: 12px; }
  /* La cellule du bloc d'inscription laisse sinon ses marges, et une page blanche. */
  .observablehq:has(> .hm-lettre) { display: none !important; }
  .observablehq:has(> .hm-fiche) { margin: 0 !important; }
  /* Six marchés, deux scénarios et le pied tiennent sur UNE page A4. */
  .hm-fiche-table th, .hm-fiche-table td { padding: 0.35rem 0.8rem 0.35rem 0; }
  .hm-fiche-table td small { display: block; line-height: 1.2; }
  .hm-fiche-pied { padding-top: 6px; }
}
</style>
