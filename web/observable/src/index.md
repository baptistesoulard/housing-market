---
title: Baromètre du Logement — marché immobilier français
toc: false
---

```js
import {caseMarche, carteDepartements} from "./components/hm.js";
import {rechercheDepartement} from "./components/departement.js";
import {courbePleine} from "./components/courbe-pleine.js";
import {picto} from "./components/pictos.js";
const data = await FileAttachment("./data/synthese.json").json();
const comp = await FileAttachment("./data/comparaisons.json").json();
```

<!--
  PAGE D'ACCUEIL — écrite, pas calculée.

  Les autres pages construisent leur contenu dans le NAVIGATEUR à partir des JSON : un
  robot d'indexation qui n'exécute pas de JavaScript n'y voit presque rien, et un aperçu
  de partage (LinkedIn, Slack) n'exécute jamais de JavaScript. Le texte ci-dessous est
  donc rendu au build, en HTML : c'est le seul cadrage qu'ait un visiteur arrivé par un
  lien sans savoir ce qu'il regarde.

  Maquette « éditoriale » validée le 2026-12-22 (journal 05) : une idée par bande, pleine
  largeur. La réponse en deux bandes, l'ancien puis le neuf, chacune avec un très grand chiffre
  sur sa courbe ; quatre grands chiffres (le prix de l'ancien et trois autres marchés) ; le
  département ; pourquoi s'y fier et ce qui a changé. La barre latérale laisse la place à un menu
  horizontal, posé au build (scripts/postbuild.mjs).

  Corollaire à tenir : ce qui compte ici reste en markdown/HTML statique. Les blocs
  dynamiques (recherche de département, courbe, marchés, journal des changements) sont des
  APERÇUS — s'ils ne s'affichent pas, la page dit toujours ce qu'elle a à dire.
-->

<div class="hm-hero">

# Où va le marché du logement en France ?

<!--
  LA RÉPONSE — réécrite entre les marqueurs hm:reponse par web/export/accueil.py, depuis
  le verdict du modèle et le résumé de la Synthèse, et commitée par le job hebdomadaire.
  Ne pas l'éditer à la main. tests/test_web_links.py vérifie que le passage est bien
  celui que l'export écrirait. Aucune ligne vide dans le bloc ci-dessous : elle fermerait le
  bloc HTML et les courbes sortiraient de leur bande.
-->
<div class="hm-hero-corps">
<!-- hm:reponse:début — régénéré par web/export/accueil.py -->
<div class="hm-reponse hm-reponse--ancien">
<p class="hm-reponse-chiffre"><span class="s">${picto("ancien", {taille: 64})}<a href="/ancien">Logement ancien</a></span> <span class="n">−10 %</span> <span class="l">de ventes de logements anciens d'ici fin 2027 si le crédit suit les taux de marché</span></p>
<div class="hm-tete-courbe">${courbeAncien}</div>
<div class="hm-tete-notes">
<p>856 000 ventes sur douze mois, contre 947 000 aujourd'hui.</p>
<p><strong>À crédit inchangé, l'incertitude est plus large : de 770 000 à 960 000, huit fois sur dix.</strong> Le recul est probable, pas acquis : à cette échéance, le modèle annonce le bon sens 8 fois sur 10, mais son niveau n'est qu'un ordre de grandeur.</p>
<p><a class="hm-lien-fort" href="/previsions">D'où vient la prévision des ventes</a></p>
</div>
<div class="hm-tete-suite">
<details class="hm-reponse-pourquoi"><summary>Ce que la prévision des ventes suppose</summary>
<p>À crédit inchangé, la prévision donne −8 %. Les indicateurs seuls donnent −2 % ; le −8 % suppose en plus que le marché, aujourd'hui au-dessus de ce qu'ils expliquent, s'en rapproche. Il s'y tient au-dessus sans interruption depuis juin 2025 ; par le passé, des écarts aussi longs se sont pourtant refermés comme supposé.</p>
<p>Aujourd'hui, les ventes de logements anciens plafonnent depuis 11 mois (en léger recul depuis juillet 2026), les permis de construire et les mises en chantier repartent et le crédit renchérit (3,23 %, +0,2 pt sur un an). Le modèle prévoit pourtant un repli d'ici fin 2027.</p>
<p class="hm-reponse-maj">Dernier mois publié par les sources : novembre 2026 — elles paraissent avec quelques mois de décalage.</p>
</details>
</div>
</div>
<div class="hm-reponse hm-reponse--neuf">
<p class="hm-reponse-chiffre"><span class="s">${picto("neuf", {taille: 64})}<a href="/neuf">Logement neuf</a></span> <span class="n">Stable</span> <span class="l">−3 % de logements mis en chantier d'ici fin 2027</span></p>
<div class="hm-tete-courbe">${courbeNeuf}</div>
<div class="hm-tete-notes">
<p>De 315 000 à 307 000 sur douze mois d'ici fin 2027. Huit fois sur dix, entre 270 000 et 350 000.</p>
<p><a class="hm-lien-fort" href="/neuf#prevision-chantiers">D'où vient la prévision des chantiers</a></p>
</div>
</div>
<!-- hm:reponse:fin -->
</div>

</div>

```js
// --- Les deux courbes de la réponse ----------------------------------------------------
// Dix ans de réalisé (sept sur téléphone) puis la prévision, jusqu'à l'échéance du titre.
// Des APERÇUS : le chiffre et les phrases disent déjà tout, et c'est eux que lisent les robots.
const A = comp.ancien, C = comp.chantiers;
const hauteur = (w) => w < 640 ? 340 : Math.max(330, Math.min(440, window.innerHeight - 470));
const courbeAncien = A ? resize((w) => courbePleine(A, w, {hauteur: hauteur(w),
  titre: "Ventes de logements anciens en France, total des douze derniers mois",
  fin: {date: A.bout.date, libelle: A.bout.label}, scenario: A.bout.couple.includes(" à ") ? A.scenario : [], couloir: true, autres: A.reperes,
  aria: `Ventes de logements anciens sur douze mois, et ${A.bout.couple.includes(" à ") ? "scénario de crédit" : "prévision"} jusqu'à ${A.bout.label}`})) : html`<span></span>`;
const courbeNeuf = C ? resize((w) => courbePleine(C, w, {sombre: true, autres: C.reperes, hauteur: hauteur(w),
  titre: "Logements mis en chantier en France, total des douze derniers mois",
  fin: {date: C.fin.date, libelle: C.fin.mois.replace(/^décembre /, "fin ")},
  aria: `Logements mis en chantier sur douze mois, prévision jusqu'à ${C.fin.label}, et chiffre de la FFB`})) : html`<span></span>`;
```

```js
// --- Quatre grands chiffres : le prix de l'ancien, le crédit, le non résidentiel, la rénovation ----
// Les mêmes chiffres que la Synthèse et la page Ancien, une phrase chacun (comparaisons.json,
// page_comparaisons._cases).
display(html`<div class="hm-grands">${comp.cases.map(caseMarche)}</div>`);
```

```js
// --- Votre département ---------------------------------------------------------------
// L'accueil ne retient plus le dernier département (retiré le 2026-12-14 pour alléger la
// page) : la clé qu'il écrivait est effacée chez ceux qui l'avaient encore.
const DEPS = (await FileAttachment("./data/departements.json").json()).departements;
try { localStorage.removeItem("hm-departement"); } catch { /* stockage indisponible */ }
const rechercheDep = rechercheDepartement(DEPS);
```

```js
// --- La carte des ventes (charte d'illustration, maquette validée le 2026-12-14) -------
// L'évolution des ventes sur un an par département, en classes à seuils FIXES (1, 5 et
// 12 %) : le gris ne dit que « stable ». Un clic mène à la fiche. Un APERÇU : la recherche
// et le lien vers la carte complète restent, même si elle ne s'affiche pas.
const geoDep = await FileAttachment("./data/departements-geo.json").json();
const carteDep = await FileAttachment("./data/carte.json").json();
const iVentes = carteDep.indicateurs.findIndex((m) => m.key === "evol_ventes");
const mesureVentes = carteDep.indicateurs[iVentes];
const valeursVentes = new Map(carteDep.departements.map((d) => [d.code,
  {nom: d.nom, couvert: d.couvert, v: d.v[iVentes], p: d.p[iVentes]}]));
const renseignes = [...valeursVentes.values()].filter((d) => d.v != null);
const enHausse = renseignes.filter((d) => d.v > 0).length;
// La légende se lit à gauche, sous le constat ; la carte garde toute sa colonne.
const legendeVentes = iVentes < 0 ? html`<span></span>` : carteDepartements({geo: geoDep, valeurs: valeursVentes,
  mesure: mesureVentes, width: 420, seuils: mesureVentes.seuils}).querySelector(".hm-carte-legende");
```

<div class="hm-dep-panneau" id="departement">
<div class="hm-dep">
  ${iVentes >= 0 ? html`<p class="hm-dep-constat">Les ventes progressent sur un an dans
  ${enHausse} départements sur ${renseignes.length}.</p>` : ""}
  ${legendeVentes}
  ${iVentes >= 0 ? html`<p class="hm-dep-source">${mesureVentes.periode} · ${mesureVentes.source}</p>` : ""}
  ${rechercheDep}
  <p class="hm-dep-aide">Prix au m², ventes et construction, pour chacun des 101 départements,
  comparables entre eux sur la <a href="/carte">carte des départements</a>.</p>
</div>
<figure class="hm-dep-carte">
  ${iVentes >= 0 ? resize((w) => carteDepartements({geo: geoDep, valeurs: valeursVentes,
    mesure: mesureVentes, width: Math.min(w, 760), seuils: mesureVentes.seuils,
    etiquettesEncarts: false})) : ""}
</figure>
</div>

<div class="hm-deux">
<div>
<h2>Pourquoi s'y fier</h2>
<!-- hm:erreur:début — régénéré par web/export/accueil.py -->
<p class="hm-preuve"><span class="n">6,6 %</span> <span class="c">contre 11,2 % en reconduisant le dernier chiffre</span> <span class="d">d'erreur moyenne pour une échéance comme fin 2027 (<abbr title="recalculées après coup en tronquant les données au mois visé">prévisions rétro-simulées</abbr> depuis 2009) ; 11,2 % pour une prévision naïve. Sur les 10 échéances déjà jugées depuis la publication en direct (à 4 mois au plus), il fait pour l'instant moins bien que cette référence : 3,8 % d'erreur, contre 0,4 %.</span> <a href="/previsions-passees">Le modèle face au réel</a></p>
<!-- hm:erreur:fin -->
<p>Chaque prévision est archivée le jour même, puis comparée au réel, y compris là où elle
échoue ; <!-- hm:bascule — régénéré par web/export/accueil.py -->rejoué sur le passé, le modèle bat une prévision naïve dès le premier mois ; en direct, il ne l'a pas encore fait<!-- hm:bascule:fin -->.</p>
<p class="hm-sources-courtes">INSEE, SDES, DGFiP, IGEDD, Banque de France, BCE et OCDE, relus chaque lundi par un
script versionné. Rien n'est acheté ; les rares repères extérieurs sont relevés à la main,
sourcés et datés. Tout se <a href="/telecharger">télécharge</a>, et la
<a href="/a-propos">méthode</a> est publiée.</p>
</div>
<div>

<!-- L'ancre « revenir » est celle des liens du flux RSS (scripts/postbuild.mjs) : elle
     est posée en dur pour survivre au libellé. -->

## <span id="revenir"></span>Ce qui a changé

```js
// --- Le journal des changements --------------------------------------------------------
// Écrit par web/export/changements.py à chaque publication qui change quelque chose, et
// repris par scripts/postbuild.mjs dans /flux.xml. Les liens vers /flux.xml sont posés ici,
// en JavaScript, et pas en HTML statique : le framework vérifie les liens locaux du
// Markdown et ne connaît pas ce fichier, écrit après lui.
const journal = await FileAttachment("./data/changements.json").json();
const dateFr = (iso) => new Date(`${iso}T12:00:00Z`).toLocaleDateString("fr-FR",
  {day: "numeric", month: "long", year: "numeric"});
// Le prochain passage du job hebdomadaire. Le lundi, le job tourne en cours de journée :
// tant que la Synthèse n'a pas été réécrite aujourd'hui, le passage est encore à venir
// (« aujourd'hui ») ; une fois fait, c'est le lundi suivant. Les autres jours, le lundi qui
// vient. La Synthèse ne se réécrit que si son contenu change, ce qu'apporte chaque lundi.
const prochainLundi = (() => {
  const d = new Date();
  const jour = (x) => x.toLocaleDateString("fr-CA", {timeZone: "Europe/Paris"});
  const fait = data.generated_at && jour(new Date(data.generated_at)) === jour(d);
  if (d.getDay() === 1 && !fait) return "aujourd'hui, en cours de journée";
  d.setDate(d.getDate() + (((8 - d.getDay()) % 7) || 7));
  return d.toLocaleDateString("fr-FR", {weekday: "long", day: "numeric", month: "long"});
})();
```

<div class="hm-journal">
  ${journal.entrees.slice(0, 3).map((e) => html`<div class="hm-journal-entree">
    <span class="hm-journal-date">${dateFr(e.date)}</span>
    <ul>${e.items.map((i) => html`<li>${i}</li>`)}</ul>
  </div>`)}
</div>

<div class="hm-shortcuts">
  <span class="lead">Prochain passage : ${prochainLundi} · Suivre :</span>
  ${html`<a class="hm-shortcut" href="/flux.xml">Flux RSS</a>`}
  <a class="hm-shortcut" href="/fiche">Fiche du mois</a>
  <a class="hm-shortcut" href="/contact">Me contacter</a>
</div>

</div>
</div>

```js
import {blocLettre} from "./components/lettre.js";
display(blocLettre());
```
