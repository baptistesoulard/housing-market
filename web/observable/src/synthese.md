---
title: Synthèse
toc: false
---

```js
import {ligneMarche} from "./components/hm.js";
import {courbeComparee, finsAncien, finsChantiers, legendeComparee, avecSources} from "./components/comparaisons.js";
const data = await FileAttachment("./data/synthese.json").json();
const cad = await FileAttachment("./data/synthese_cadrans.json").json();
const comp = await FileAttachment("./data/comparaisons.json").json();
```

<!--
  TITRE ET CHAPEAU STATIQUES — rendus au build, pas construits dans le navigateur.
  Maquette « Quatre pages plus directes », validée le 2026-12-14 (journal 05) : le titre
  de la page est une PHRASE GÉNÉRÉE (synthese_cadrans.titre, écrite aussi dans le HTML au
  build par scripts/chapeaux.mjs) ; le titre de niveau 1, statique, se lit en surtitre.
  Puis une ligne par marché (cinq depuis le 2026-12-22 : la rénovation, et le neuf en mises
  en chantier) et, côte à côte, notre prévision de l'ancien et du neuf face à celles des
  autres (comparaisons.json). Les cadrans à aiguille, le signal du mois,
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

<p class="hm-lead-court">Cinq marchés que suivent les fournisseurs du bâtiment, chacun placé
face à sa normale : le crédit, les ventes de logements anciens, les mises en chantier de
logements, les locaux non résidentiels et la rénovation. Sous chaque barre, notre prévision
quand il y en a une, et celles que d'autres ont publiées. Puis l'ancien et le neuf côte à
côte, face à ces autres prévisions.</p>

```js
// Une ligne par marché, dans l'ordre validé : crédit, ancien, neuf, non résidentiel, rénovation.
// Phrases, positions et projections : synthese_cadrans.py ; la page ne fait que poser.
display(html`<div class="hm-marches">${cad.cadrans.map(ligneMarche)}</div>`);
```

```js
// Ce que nous prévoyons, ce que d'autres attendent : l'ancien ET le neuf, à la même échelle de
// temps. Titres, textes et sources : comparaisons.json (page_comparaisons.py).
const A = comp.ancien, C = comp.chantiers;
if (A || C) display(html`<section class="hm-face">
  <h2 class="hm-ecran-titre">${comp.titre_section}</h2>
  <div class="hm-face-grille">
    ${A ? html`<div class="hm-face-carte"><p class="hm-face-sur">Logement ancien, ventes sur un an</p>
      <h3>${A.titre_carte}</h3>
      ${resize((w) => courbeComparee(A, w, {jusqua: A.bout.date, fins: finsAncien(A), fichier: "synthese-ancien-previsions",
        aria: "Ventes de logements anciens sur douze mois, prévision et scénario du Baromètre, chiffres des autres prévisionnistes"}))}
      ${avecSources(A.texte_carte, A.reperes)}
      <a class="hm-lien-fort" href="./previsions">Voir la prévision des ventes →</a></div>` : ""}
    ${C ? html`<div class="hm-face-carte"><p class="hm-face-sur">Logement neuf, mises en chantier sur un an</p>
      <h3>${C.titre_carte}</h3>
      ${resize((w) => courbeComparee(C, w, {fins: finsChantiers(C), repereMarge: true, fichier: "synthese-chantiers-previsions",
        aria: "Logements commencés sur douze mois, prévision du Baromètre et chiffre de la FFB"}))}
      ${avecSources(C.texte_carte, C.reperes)}
      <a class="hm-lien-fort" href="./previsions-comparees">Comparer les prévisions →</a></div>` : ""}
  </div>
  ${legendeComparee({scenario: Boolean(A?.scenario.length)})}
</section>`);
```

```js
import {blocLettre} from "./components/lettre.js";
display(blocLettre());
```

<div class="hm-meta">Dernières données — ${data.freshness.join(" · ")} · sources et méthode : <a href="/a-propos">À propos</a>.</div>
