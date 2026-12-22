---
title: Baromètre du Logement — marché immobilier français
toc: false
---

```js
import {caseMarche, carteDepartements, picto} from "./components/hm.js";
import {rechercheDepartement} from "./components/departement.js";
import {courbeComparee, mille} from "./components/comparaisons.js";
const data = await FileAttachment("./data/synthese.json").json();
const cad = await FileAttachment("./data/synthese_cadrans.json").json();
const comp = await FileAttachment("./data/comparaisons.json").json();
```

<!--
  PAGE D'ACCUEIL — écrite, pas calculée.

  Les autres pages construisent leur contenu dans le NAVIGATEUR à partir des JSON : un
  robot d'indexation qui n'exécute pas de JavaScript n'y voit presque rien, et un aperçu
  de partage (LinkedIn, Slack) n'exécute jamais de JavaScript. Le texte ci-dessous est
  donc rendu au build, en HTML : c'est le seul cadrage qu'ait un visiteur arrivé par un
  lien sans savoir ce qu'il regarde.

  Maquettes validées le 2026-12-14 puis le 2026-12-22 (journal 05) : une idée par écran. La
  réponse en deux colonnes, l'ancien et le neuf ; trois autres marchés ; le département ;
  pourquoi s'y fier et d'où viennent les chiffres ; ce qui a changé. Les tâches, les
  pastilles et la courbe en indice sont parties : la barre latérale porte le reste du site.

  Corollaire à tenir : ce qui compte ici reste en markdown/HTML statique. Les blocs
  dynamiques (recherche de département, courbe, marchés, journal des changements) sont des
  APERÇUS — s'ils ne s'affichent pas, la page dit toujours ce qu'elle a à dire.
-->

<div class="hm-hero hm-hero--band">

# Où va le marché du logement en France ?

<!--
  LA RÉPONSE — réécrite entre les marqueurs hm:reponse par web/export/accueil.py, depuis
  le verdict du modèle et le résumé de la Synthèse, et commitée par le job hebdomadaire.
  Ne pas l'éditer à la main. tests/test_web_links.py vérifie que le passage est bien
  celui que l'export écrirait. Aucune ligne vide dans le bloc ci-dessous : elle fermerait le
  bloc HTML et les courbes sortiraient de leur colonne.
-->
<div class="hm-hero-corps">
<!-- hm:reponse:début — régénéré par web/export/accueil.py -->
<div class="hm-duo">
<div class="hm-reponse">
<p class="hm-reponse-chiffre">${pictoAncien}<span class="n">−6 %</span> <span class="l"><strong>de ventes de logements anciens d'ici juin 2027</strong></span></p>
<p>De 947 000 à 888 000 ventes sur douze mois, à taux de crédit inchangé. Fin 2027 : environ 870 000 ventes, ou 860 000 si le crédit suit les taux de marché.</p>
${courbeAncien}
<p class="hm-actions"><a class="hm-lien-fort" href="/previsions">D'où vient la prévision des ventes →</a></p>
</div>
<div class="hm-reponse">
<p class="hm-reponse-chiffre">${pictoNeuf}<span class="n">+4 %</span> <span class="l"><strong>de logements mis en chantier d'ici juin 2027</strong></span></p>
<p>De 320 000 à 334 000 sur douze mois, puis 328 000 à fin septembre 2027. La FFB est plus prudente : 275 000 pour l'année 2027.</p>
${courbeNeuf}
<p class="hm-actions"><a class="hm-lien-fort" href="/neuf#prevision-chantiers">D'où vient la prévision des chantiers →</a></p>
</div>
</div>
<details class="hm-reponse-pourquoi"><summary>Ce que la prévision des ventes suppose</summary>
<p>Les indicateurs seuls donnent −2 % ; le −6 % suppose en plus que le marché, aujourd'hui au-dessus de ce qu'ils expliquent, s'en rapproche. Il s'y tient au-dessus sans interruption depuis juin 2025 ; par le passé, des écarts aussi longs se sont pourtant refermés comme supposé.</p>
<p>Aujourd'hui, les ventes de logements anciens plafonnent depuis 11 mois (en léger recul depuis juillet 2026), les mises en chantier progressent et le crédit renchérit (3,23 %, +0,2 pt sur un an). Le modèle prévoit pourtant un repli d'ici juin 2027.</p>
<p class="hm-reponse-maj">Dernier mois publié par les sources : octobre 2026 — elles paraissent avec quelques mois de décalage.</p>
</details>
<!-- hm:reponse:fin -->
</div>

</div>

```js
// --- Les deux courbes de la réponse ----------------------------------------------------
// Le réalisé depuis 2020 puis la prévision : le mois du titre en chemin, et jusqu'à la fin de
// l'année pour l'ancien, au dernier trimestre prévu pour le neuf (2026-12-22). Des APERÇUS : le
// chiffre et la phrase au-dessus disent déjà tout, et c'est eux que lisent les robots. Les autres prévisionnistes sont sur la Synthèse, pas ici.
const colonne = (D, cible, bout, quoi, o) => D ? html`<figure class="hm-hero-courbe">
    ${resize((w) => courbeComparee(D, w, {depuis: "2020-01-01", jusqua: bout.date, scenario: false, reperes: false,
      dernier: true, ...o, jalon: bout.date > cible.date ? [cible.date, cible.v, mille(cible.v), cible.mois] : null,
      fins: [[bout.date, bout.v, mille(bout.v), bout.label.replace(/^fin (?=\D)/, "")]], aria: `${quoi} sur douze mois, et prévision jusqu'à ${bout.label}`}))}
    <figcaption>${quoi} sur douze mois. En pointillé, la prévision et sa fourchette. L'axe ne part pas de zéro.</figcaption>
  </figure>` : html`<span></span>`;
const pictoAncien = picto("ancien", {taille: 52}), pictoNeuf = picto("neuf", {taille: 52});
const courbeAncien = colonne(comp.ancien, comp.ancien?.cible, comp.ancien?.bout, "Ventes de logements anciens", {dernierDx: 0});
const courbeNeuf = colonne(comp.chantiers, comp.chantiers?.vise, comp.chantiers?.fin, "Logements mis en chantier", {dernierDx: -10, jalonDessus: true});
```

```js
// --- Trois autres marchés en une ligne : crédit, non résidentiel, rénovation -------------
// Les mêmes chiffres et les mêmes phrases générées que les lignes de la Synthèse
// (synthese_cadrans.json) : une seule source, deux pages. L'ancien et le neuf sont au-dessus.
const parCle = Object.fromEntries(cad.cadrans.map((c) => [c.cle, c]));
display(html`<div class="hm-cases">${["credit", "locaux", "renovation"].filter((k) => parCle[k])
  .map((k) => caseMarche(parCle[k]))}</div>`);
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
```

<div class="hm-dep-panneau" id="departement">
<div class="hm-dep">
  ${iVentes >= 0 ? html`<p class="hm-dep-constat">Les ventes progressent sur un an dans
  ${enHausse} départements sur ${renseignes.length}.</p>` : ""}
  ${rechercheDep}
  <p class="hm-dep-aide">Prix au m², ventes et construction, pour chacun des 101 départements,
  comparables entre eux sur la <a href="/carte">carte des départements</a>.</p>
</div>
<figure class="hm-dep-carte">
  ${iVentes >= 0 ? resize((w) => carteDepartements({geo: geoDep, valeurs: valeursVentes,
    mesure: mesureVentes, width: Math.min(w, 520), seuils: [-12, -5, -1, 1, 5, 12],
    etiquettesEncarts: false})) : ""}
  ${iVentes >= 0 ? html`<figcaption>${mesureVentes.label} · ${mesureVentes.periode} · ${mesureVentes.source}</figcaption>` : ""}
</figure>
</div>

<div class="hm-deux">
<div>
<h2>Pourquoi s'y fier</h2>
<!-- hm:erreur:début — régénéré par web/export/accueil.py -->
<p class="hm-preuve"><span class="n">5,9 %</span> <span class="d">d'erreur moyenne pour une échéance comme juin 2027 (<abbr title="recalculées après coup en tronquant les données au mois visé">prévisions rétro-simulées</abbr> depuis 2009) ; 7,4 % pour une prévision naïve. Sur les 10 échéances déjà jugées depuis la publication en direct (à 4 mois au plus), il fait pour l'instant moins bien que cette référence : 3,8 % d'erreur, contre 0,4 %.</span> <a href="/previsions-passees">Le modèle face au réel</a></p>
<!-- hm:erreur:fin -->
<p>Chaque prévision est archivée le jour même, puis comparée au réel, y compris là où elle
échoue ; <!-- hm:bascule — régénéré par web/export/accueil.py -->rejoué sur le passé, le modèle bat une prévision naïve dès le premier mois ; en direct, il ne l'a pas encore fait<!-- hm:bascule:fin -->.</p>
</div>
<div>
<h2>D'où viennent les chiffres</h2>
<p>INSEE, SDES, DGFiP, IGEDD, Banque de France, BCE et OCDE, relus chaque lundi par un
script versionné. Rien n'est acheté ; les rares repères extérieurs sont relevés à la main,
sourcés et datés. Tout se <a href="/telecharger">télécharge</a>, et la
<a href="/a-propos">méthode</a> est publiée.</p>
</div>
</div>

<!-- L'ancre « revenir » est celle des liens du flux RSS (scripts/postbuild.mjs) : elle
     est posée en dur pour survivre au libellé. -->

## <span id="revenir"></span>Ce qui a changé récemment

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
  <a class="hm-shortcut" href="/a-propos#me-contacter">Me contacter</a>
</div>
