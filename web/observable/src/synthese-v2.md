---
title: Synthèse V2
toc: true
---

```js
import {ui, donnees} from "./components/theme.js";
import {jaugeEcart, courbeVentesPrevision, carteChaleur, enParagraphes} from "./components/hm.js";
const v2 = await FileAttachment("./data/synthese_v2.json").json();
const data = await FileAttachment("./data/synthese.json").json();
```

<!--
  VARIANTE DE TRAVAIL (2026-12-12) : la Synthèse sous une autre forme, à comparer à
  /synthese avant de garder les meilleurs éléments de chacune. Absente de l'index de
  recherche (`indexable: false` dans site.config.js). Titre et chapeau statiques, sans
  chiffre : voir CLAUDE.md, « Texte statique ».
-->

# Synthèse V2 — jauges et carte de chaleur

Cette page présente la Synthèse autrement : deux cadrans disent où se situent les ventes
de logements anciens par rapport à leur période normale, aujourd'hui puis au mois visé par
le modèle de prévision, avec la courbe juste dessous. Une carte de chaleur place ensuite
tous les indicateurs du site face à leur propre normale, mois par mois. L'aiguille et les
couleurs se lisent en écarts-types de la normale, ce qui permet de comparer des mètres
carrés, des logements et des taux sur la même échelle. La Synthèse d'origine reste
disponible dans le menu.

```js
const J = v2.jauges, P = J.prevision;
const signe = (x, n) => (x > 0 ? "+" : x < 0 ? "−" : "") + Math.abs(x).toFixed(n).replace(".", ",");
const mois = (d) => d3.utcFormat("%B %Y")(new Date(d));
```

## Les ventes anciennes face à leur normale

<div class="hm-caption">L'aiguille se lit contre la normale ${v2.ref_label} (haut du cadran) ; les bords du cadran sont à trois écarts-types.</div>

```js
display(html`<div class="hm-jauges">
  <div class="hm-jauge-carte">
    <div class="hm-card-title">Aujourd'hui, dernier mois publié</div>
    <div class="hm-jauge-mois">${mois(J.aujourdhui.date)}</div>
    ${jaugeEcart({z: J.aujourdhui.z, bornes: v2.bornes_z, couleur: donnees.realise,
      label: `Ventes anciennes aujourd'hui : ${signe(J.aujourdhui.z, 1)} écart-type par rapport à la normale ${v2.ref_label}`})}
    <div class="hm-jauge-valeur">${Math.round(J.aujourdhui.valeur)} k <span>${signe(J.aujourdhui.ecart_pct, 0)} % vs normale</span></div>
    <div class="hm-jauge-sous">${signe(J.aujourdhui.z, 1)} écart-type</div>
  </div>
  ${P ? html`<div class="hm-jauge-carte">
    <div class="hm-card-title">Prévu, le mois visé par le verdict</div>
    <div class="hm-jauge-mois">${P.mois}</div>
    ${jaugeEcart({z: P.z, zBas: P.z_bas, zHaut: P.z_haut, bornes: v2.bornes_z, couleur: donnees.prevision,
      label: `Ventes anciennes prévues pour ${P.mois} : ${signe(P.z, 1)} écart-type par rapport à la normale, fourchette de ${signe(P.z_bas, 1)} à ${signe(P.z_haut, 1)}`})}
    <div class="hm-jauge-valeur hm-jauge-valeur--prevision">${Math.round(P.valeur)} k <span>${signe(P.ecart_pct, 0)} % vs normale</span></div>
    <div class="hm-jauge-sous">${signe(P.z, 1)} écart-type · fourchette ${signe(P.z_bas, 1)} à ${signe(P.z_haut, 1)}</div>
  </div>` : ""}
  <div class="hm-jauge-lire">
    <b>Comment lire</b>
    <p>Trait plein : le réalisé. Trait brique : la prévision, avec sa fourchette (l'arc brique du cadran).</p>
    ${v2.horizon ? html`<p>${v2.horizon.texte}</p>` : ""}
    <a href="./previsions">Prévision &amp; Scénarios</a>
  </div>
</div>`);
```

## La courbe

<div class="hm-caption">Ventes anciennes sur 12 mois. Bande grise : la période de référence ; pointillé gris : sa moyenne.</div>

```js
display(courbeVentesPrevision(v2.courbe, {width, etiquette: P ? `prévision ${P.mois}` : "prévision"}));
```

## Tous les indicateurs, mois par mois

<div class="hm-caption">Écart à la normale sur les douze derniers mois. Les volumes sont en cumul sur 12 mois.</div>

```js
display(carteChaleur(v2.carte));
```

<div class="hm-caption">Écart en % pour les volumes, en points pour les taux et le solde d'opinion. Le nombre d'écarts-types fixe la teinte ; le signe reste écrit dans la case. Normale : moyenne ${v2.ref_label}.</div>
