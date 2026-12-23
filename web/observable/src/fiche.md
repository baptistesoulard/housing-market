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

```js
display(picto("fiche", {taille: 64, classe: "hm-picto hm-picto-tete hm-picto-page"}));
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
attendons pour les ventes anciennes, les chantiers et le crédit, deux courbes avec notre prévision
et les points à surveiller. Tout y vient des pages du site, qui en donnent le détail et la
méthode.</p>

<div class="hm-actions hm-fiche-ecran">
  <button type="button" class="hm-btn hm-btn--primary" onclick="window.print()">Imprimer ou enregistrer en PDF</button>
</div>

```js
import {courbeFiche} from "./components/courbe-fiche.js";
const tuile = (t) => html`<div class="hm-fiche-tuile"><div class="nom">${picto(t.cle, {taille: 30})}<span>${t.nom}</span></div>
  <div class="v">${t.valeur}</div><div class="u">${t.unite}</div>
  <div class="prevu"><b>${t.prevu}</b><div class="u">${t.prevu_note}</div></div>
  <div class="detail">${t.note}</div></div>`;
const figure = (titre, trajet, normale) => trajet && html`<figure><h3>${titre}</h3>
  ${courbeFiche(trajet, normale, A?.bout.date)}</figure>`;
// La rénovation est un solde : son écart dit déjà « en moyenne ».
const ecart = (l) => l.cle === "renovation" ? l.ecart : `${l.ecart} face à la normale`;
const autres = F.lignes.filter((l) => ["neuf_m2", "locaux", "renovation"].includes(l.cle));
display(html`<article class="hm-fiche">
  <header class="hm-fiche-tete">
    <div class="hm-fiche-marque">Baromètre du Logement</div>
    <div class="date"><b>Fiche de ${moisFr(publie).toLowerCase()}</b><br>données au ${jourFr(publie)}</div>
  </header>
  <p class="hm-fiche-phrase">${F.phrase}</p>
  <div class="hm-fiche-tuiles">${F.tuiles.map(tuile)}</div>
  <div>
    <div class="hm-fiche-courbes">${figure("Ventes anciennes sur un an", A, F.normales.ancien)}${figure("Logements commencés sur un an", comp.chantiers, F.normales.chantiers)}</div>
    <p class="hm-fiche-legende"><i class="reel"></i> réalisé <i class="prevu"></i> notre prévision <span>zone pâle&nbsp;: huit fois sur dix</span> <i class="normale"></i> moyenne 2010-19</p>
  </div>
  <section><h3>Les autres marchés</h3>
    <table class="hm-fiche-table"><tbody>${autres.map((l) => html`<tr><th scope="row"><span class="hm-fiche-marche">${picto(l.cle === "neuf_m2" ? "neuf" : l.cle, {taille: 26})}${l.nom}</span></th><td><b>${l.valeur}</b><small>${l.note}</small></td>
      <td>${ecart(l)}</td><td>${l.ensuite}</td></tr>`)}</tbody></table></section>
  ${F.surveiller.length ? html`<section><h3>À surveiller</h3>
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
  padding: 40px 44px 32px; display: flex; flex-direction: column; gap: 18px; color: var(--hm-ink); margin-top: 1.4rem;
  line-height: 1.4; }
.hm-fiche h3 { margin: 0 0 0.35rem; font-size: 1.05rem; font-family: var(--hm-font-serif); font-weight: 600; }
.hm-fiche p { margin: 0; max-width: none; }
.hm-fiche figure { margin: 0; max-width: none; min-width: 0; }
.hm-fiche-tete { display: flex; justify-content: space-between; align-items: center; gap: 16px;
  border-bottom: 2px solid var(--hm-ink); padding-bottom: 10px; }
.hm-fiche-tete .date { font-size: var(--fs-note); color: var(--hm-muted); text-align: right; }
.hm-fiche-tete .date b { color: var(--hm-ink); }
.hm-fiche-marque { display: flex; align-items: center; gap: 10px; font-family: var(--hm-font-serif); font-size: 1.2rem; font-weight: 600; }
#observablehq-main .hm-fiche-phrase { font-family: var(--hm-font-serif); font-size: 1.45rem; font-weight: 600; line-height: 1.22; }
/* Le filet brique de la charte, comme sur la lettre et la vignette de partage. */
.hm-fiche-phrase::after { content: ""; display: block; width: 104px; height: 6px; border-radius: 3px;
  margin-top: 12px; background: var(--hm-accent); print-color-adjust: exact; -webkit-print-color-adjust: exact; }
.hm-fiche-tuiles { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }
.hm-fiche-tuile { border: 1px solid var(--hm-border); border-radius: 4px; padding: 10px 12px; background: var(--hm-papier); }
.hm-fiche-tuile .nom, .hm-fiche-marche { display: flex; align-items: center; gap: 6px; }
.hm-fiche-marche { white-space: nowrap; }
.hm-fiche-tuile .nom { font-weight: 700; font-size: 0.95rem; margin-bottom: 2px; }
.hm-fiche-tuile .v { font-family: var(--hm-font-serif); font-size: 1.85rem; font-weight: 600; line-height: 1.2; white-space: nowrap; }
.hm-fiche-tuile .u { font-size: 0.8rem; color: var(--hm-muted); }
.hm-fiche-tuile .prevu { border-top: 1px dashed var(--hm-accent); margin-top: 8px; padding-top: 6px; }
.hm-fiche-tuile .prevu b { font-family: var(--hm-font-serif); font-size: 1.45rem; font-weight: 600; color: var(--hm-accent-text); }
.hm-fiche-tuile .detail { font-size: 0.8rem; line-height: 1.3; margin-top: 6px; }
.hm-fiche-courbes { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
.hm-fiche-courbes svg { display: block; width: 100%; height: auto; max-width: none; overflow: visible;
  print-color-adjust: exact; -webkit-print-color-adjust: exact; }
#observablehq-main .hm-fiche-legende { font-size: 0.75rem; color: var(--hm-muted); margin-top: 4px; }
.hm-fiche-legende i { display: inline-block; width: 16px; border-top: 2px solid var(--hm-ink); vertical-align: middle; margin-left: 6px; }
.hm-fiche-legende i.prevu { border-top: 2px dashed var(--hm-accent); }
.hm-fiche-legende i.normale { border-top-color: var(--hm-muted); opacity: 0.6; }
.hm-fiche-legende span { margin-left: 6px; }
.hm-fiche-table { width: 100%; max-width: none; border-collapse: collapse; margin: 0; font-size: 0.85rem; }
.hm-fiche-table th, .hm-fiche-table td { text-align: left; vertical-align: baseline; padding: 0.35rem 0.8rem 0.35rem 0;
  border-bottom: 1px solid var(--hm-border); }
.hm-fiche-table td b { font-family: var(--hm-font-serif); font-size: 1.15rem; font-weight: 600; white-space: nowrap; }
.hm-fiche-table td small { display: block; white-space: nowrap; color: var(--hm-muted); font-size: 0.75rem; line-height: 1.2; }
.hm-fiche ol { margin: 0; padding-left: 1.2rem; max-width: none; font-size: 0.9rem; }
.hm-fiche li { margin: 0 0 0.2rem; max-width: none; }
.hm-fiche-pied { border-top: 1px solid var(--hm-border); padding-top: 8px; font-size: 0.72rem; line-height: 1.45; color: var(--hm-muted); }
@media (max-width: 640px) {
  .hm-fiche { padding: 20px 16px; }
  .hm-fiche-tete { flex-direction: column; align-items: flex-start; }
  .hm-fiche-tete .date { text-align: left; }
  .hm-fiche-tuiles, .hm-fiche-courbes { grid-template-columns: 1fr; }
  /* Quatre colonnes ne tiennent pas : chaque marché devient un bloc, l'intitulé au-dessus. */
  .hm-fiche-table, .hm-fiche-table tbody { display: block; }
  .hm-fiche-table tr { display: grid; grid-template-columns: auto 1fr; gap: 0.1rem 1rem; padding: 0.6rem 0; border-bottom: 1px solid var(--hm-border); }
  .hm-fiche-table th, .hm-fiche-table td { border: 0; padding: 0; }
  .hm-fiche-table th, .hm-fiche-table td:last-child { grid-column: 1 / -1; }
}
/* Marge de page NULLE : le navigateur n'a plus où imprimer sa date et son adresse, qui mangeaient
   la hauteur et poussaient la dernière ligne sur une 2e page. La marge blanche est celle de la fiche. */
@page { size: A4; margin: 0; }
@media print {
  #observablehq-sidebar, #observablehq-sidebar-toggle, #observablehq-header, #observablehq-footer,
  #observablehq-toc, .hm-fiche-ecran, .observablehq:has(> .hm-picto-page), .hm-barre, h1, .hm-skip { display: none !important; }
  #observablehq-center { margin: 0 !important; padding: 0 !important; }
  .hm-fiche { border: 0; padding: 11mm 13mm 0; max-width: none; margin: 0; gap: 12px; }
  /* Le papier reste deux colonnes et trois tuiles, quelle que soit la fenêtre. */
  .hm-fiche-tuiles { grid-template-columns: repeat(3, 1fr); }
  .hm-fiche-courbes { grid-template-columns: 1fr 1fr; }
  /* La cellule du bloc d'inscription laisse sinon ses marges, et une page blanche. */
  .observablehq:has(> .hm-lettre) { display: none !important; }
  .observablehq:has(> .hm-fiche) { margin: 0 !important; }
  /* Tout tient sur UNE page A4 : à recompter après tout ajout. */
}
</style>
