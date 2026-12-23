---
title: Synthèse
toc: false
---

```js
import {tableauMarches, faceAuxAutres} from "./components/tableau-marches.js";
const data = await FileAttachment("./data/synthese.json").json();
const cad = await FileAttachment("./data/synthese_cadrans.json").json();
const tab = await FileAttachment("./data/synthese_tableau.json").json();
const comp = await FileAttachment("./data/comparaisons.json").json();
```

<!--
  TITRE ET CHAPEAU STATIQUES — rendus au build, pas construits dans le navigateur.
  Maquette « tableau de bord », validée le 2026-12-22 (journal 05) : le titre de la page est une
  PHRASE GÉNÉRÉE (synthese_cadrans.titre, écrite aussi dans le HTML au build par
  scripts/chapeaux.mjs) ; le titre de niveau 1, statique, se lit en surtitre. Puis cinq marchés
  dans un tableau à explorer (période, mois, chemin de crédit : synthese_tableau.json) et nos
  prévisions face à celles des autres (comparaisons.json). La barre latérale laisse la place à un
  menu horizontal, posé au build (scripts/postbuild.mjs).
  Voir CLAUDE.md, « Texte statique : aucun chiffre, aucun état ».
-->

# Synthèse du marché

<div class="hm-page-une" hidden></div>

```js
// Le titre de la page : la phrase GÉNÉRÉE (synthese_cadrans.titre). La même a été écrite
// dans le HTML au build (pour les robots) : on ne la montre qu'une fois.
display(html`<p class="hm-une">${cad.titre}</p>`);
document.querySelector(".hm-chapeau-chiffre [data-double]")?.remove();
```

```js
// Les cinq marchés, au même mois : crédit, ancien, neuf, non résidentiel, rénovation.
display(tableauMarches(tab));
```

<p class="hm-lead-court">Cinq marchés que suivent les fournisseurs du bâtiment : le crédit, les ventes de
logements anciens, les mises en chantier de logements, les locaux non résidentiels et la
rénovation. Glissez sur une courbe pour les lire tous au même mois. Ligne fine : la normale
2010-19. Pointillé et teinte : notre prévision et sa fourchette, quand il y en a une. Chaque
courbe a son échelle, qui ne part pas de zéro.</p>

```js
// Ce que nous prévoyons, ce que d'autres attendent : titres, textes et sources de comparaisons.json.
if (comp.ancien || comp.chantiers) display(faceAuxAutres(comp, resize, tab));
```

```js
import {blocLettre} from "./components/lettre.js";
display(blocLettre());
```

<div class="hm-meta">Dernières données — ${data.freshness.join(" · ")} · sources et méthode : <a href="/a-propos">À propos</a>.</div>
