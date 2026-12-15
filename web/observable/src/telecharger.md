---
title: Télécharger les données
toc: true
---

```js
import {nf0} from "./components/hm.js";
```

```js
// Le catalogue est écrit par l'export (web/export/telechargements.py) ; les fichiers sont
// copiés à /donnees/<nom> par scripts/postbuild.mjs, avec l'index, le ZIP et le classeur.
const cat = await FileAttachment("./data/telechargements.json").json();
const origine = window.location.origin;
const moisFr = (iso) => {
  if (!iso) return "—";
  if (/^\d{4}$/.test(iso)) return iso;
  return new Date(`${iso.slice(0, 10)}T12:00:00Z`).toLocaleDateString("fr-FR", {month: "long", year: "numeric"});
};
const taille = (o) => o >= 1e6 ? `${(o / 1e6).toLocaleString("fr-FR", {maximumFractionDigits: 1})} Mo`
  : `${Math.max(1, Math.round(o / 1e3))} Ko`;
const publie = new Date(cat.generated_at).toLocaleDateString("fr-FR",
  {weekday: "long", day: "numeric", month: "long", year: "numeric", timeZone: "Europe/Paris"});
```

```js
// Le pictogramme de la page (charte d'illustration, journal 05) : décoratif.
import {picto} from "./components/hm.js";
display(picto("telecharger", {taille: 64, classe: "hm-picto hm-picto-tete hm-picto-page"}));
```

# Télécharger les données

<!--
  CHAPEAU STATIQUE, rendu au build — voir CLAUDE.md, « Texte statique : aucun chiffre, aucun état ».
-->

<div class="hm-lead">

Toutes les séries que le site trace, en CSV pour un tableur et en JSON pour un programme,
aux mêmes adresses d'une semaine à l'autre. Elles sont réécrites chaque lundi par le job
qui met le site à jour : brancher un fichier sur une de ces adresses suffit pour recevoir
les nouveaux chiffres.

</div>

Chaque fichier dit ce qu'il contient, d'où il vient et jusqu'à quand il va. Les séries
viennent d'organismes publics et se réutilisent sous leurs licences, détaillées dans les
[mentions légales](/mentions-legales) ; la liste complète des sources, avec leurs
références d'origine, est sur la page [À propos](/a-propos).

```js
// Les liens vers /donnees/ sont posés en JavaScript, pas en HTML statique : le framework
// vérifie les liens locaux du Markdown et ne connaît pas ces fichiers, écrits après lui
// par postbuild.mjs (même raison que pour /flux.xml sur l'accueil).
display(html`<div class="hm-actions">
  <a class="hm-btn hm-btn--primary" href="/donnees/barometre-logement.xlsx" download>Tout télécharger (classeur Excel)</a>
  <a class="hm-btn" href="/donnees/toutes-les-series.zip" download>Archive ZIP des CSV</a>
</div>`);
display(html`<div class="hm-meta">Dernière mise à jour du catalogue : ${publie}. Le
  classeur a un onglet par série nationale ; les deux séries mensuelles par département,
  trop longues pour un onglet, sont dans l'archive ZIP.</div>`);
```

## Par page

```js
display(html`<div class="hm-scroller"><table class="hm-table">
  <thead><tr><th>Page</th><th>Fichier</th><th>Ce qu'il contient</th><th>Jusqu'à</th><th>Télécharger</th></tr></thead>
  <tbody>${cat.pages.flatMap((p) => p.fichiers.map((f, i) => html`<tr>
    <td>${i === 0 ? html`<a href=${p.chemin}><strong>${p.page}</strong></a>` : ""}</td>
    <td><strong>${f.titre}</strong><br><span class="hm-meta-inline">${f.producteurs}</span></td>
    <td>${f.contenu}${f.lignes ? html` <span class="hm-meta-inline">${nf0.format(f.lignes)} lignes.</span>` : ""}</td>
    <td>${f.format === "csv" ? moisFr(f.dernier) : "—"}</td>
    <td><a href=${`/donnees/${f.nom}`} download>${f.format.toUpperCase()}</a> <span class="hm-meta-inline">${taille(f.octets)}</span></td>
  </tr>`))}</tbody>
</table></div>`);
```

## Pour un programme : les adresses

Une adresse ne change jamais. Un champ peut s'ajouter à un fichier ; aucun ne disparaît
sans être annoncé dans le journal des changements de l'accueil. L'index liste tous les
fichiers avec leur adresse, leurs colonnes, leur nombre de lignes et leur dernière date.

```js
display(html`<ul class="hm-adresses">
  <li><code>${origine}/donnees/index.json</code> — l'index</li>
  <li><code>${origine}/donnees/macro.csv</code> — un fichier, par son nom</li>
  <li><code>${origine}/data/departements/75.json</code> — un département (code INSEE)</li>
</ul>`);
```

<div class="hm-note">

**À retenir** — une série révisée par sa source est réécrite telle que la source la publie
aujourd'hui. Seule l'archive des prévisions garde ce qui a été publié tel quel, ligne par
ligne : c'est elle qui permet de juger le modèle sur ce qu'il disait sur le moment.

</div>

## Et sous chaque graphique

Au survol de chaque graphique, le bouton « CSV » télécharge exactement les données
affichées, et « Toutes les séries » ramène ici.

<style>
.hm-adresses code { overflow-wrap: anywhere; }
</style>
