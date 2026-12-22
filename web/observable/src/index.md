---
title: Baromètre du Logement — marché immobilier français
toc: false
---

```js
import {bandeau} from "./components/theme.js";
import {nf0, fmtMonthFR, periodeFR, caseMarche, carteDepartements, Plot, TIP, d3} from "./components/hm.js";
const data = await FileAttachment("./data/synthese.json").json();
const cad = await FileAttachment("./data/synthese_cadrans.json").json();
```

<!--
  PAGE D'ACCUEIL — écrite, pas calculée.

  Les autres pages construisent leur contenu dans le NAVIGATEUR à partir des JSON : un
  robot d'indexation qui n'exécute pas de JavaScript n'y voit presque rien, et un aperçu
  de partage (LinkedIn, Slack) n'exécute jamais de JavaScript. Le texte ci-dessous est
  donc rendu au build, en HTML : c'est le seul cadrage qu'ait un visiteur arrivé par un
  lien sans savoir ce qu'il regarde.

  Maquette « Quatre pages plus directes », validée le 2026-12-14 (journal 05) : une idée par
  écran. La réponse et sa courbe ; la recherche de département ; trois marchés en une ligne ;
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
  celui que l'export écrirait. Aucune ligne vide dans la grille ci-dessous : une ligne vide
  fermerait le bloc HTML et la courbe sortirait de la grille.
-->
<div class="hm-hero-grille">
<!-- hm:reponse:début — régénéré par web/export/accueil.py -->
<div class="hm-reponse">
<p class="hm-reponse-chiffre"><span class="n">−6 %</span> <span class="l"><strong>de ventes de logements anciens d'ici juin 2027</strong> <span class="s">dans six mois : de 947 000 à 888 000 ventes sur douze mois, selon le modèle du site.</span></span></p>
<p class="hm-actions"><a class="hm-lien-fort" href="/previsions">D'où vient ce chiffre →</a></p>
</div>
<details class="hm-reponse-pourquoi"><summary>Ce que ce chiffre suppose</summary>
<p>Les indicateurs seuls donnent −2 % ; le −6 % suppose en plus que le marché, aujourd'hui au-dessus de ce qu'ils expliquent, s'en rapproche. Il s'y tient au-dessus sans interruption depuis juin 2025 ; par le passé, des écarts aussi longs se sont pourtant refermés comme supposé.</p>
<p>Aujourd'hui, les ventes de logements anciens plafonnent depuis 11 mois (en léger recul depuis juillet 2026), les mises en chantier progressent et le crédit renchérit (3,23 %, +0,2 pt sur un an). Le modèle prévoit pourtant un repli d'ici juin 2027.</p>
<p class="hm-reponse-maj">Dernier mois publié par les sources : octobre 2026 — elles paraissent avec quelques mois de décalage.</p>
</details>
<!-- hm:reponse:fin -->
${courbeBandeau}
</div>

</div>

```js
// --- La courbe du bandeau -------------------------------------------------------------
// La réponse du titre, dessinée : les ventes réalisées depuis 2018, puis la prévision du
// modèle jusqu'au mois du verdict, avec sa fourchette, sur fond clair (jeton `bandeau` de
// theme.json, mêmes couleurs que le code des données). Un APERÇU : si elle ne s'affiche
// pas, le chiffre à côté dit déjà tout, et c'est lui que lisent les robots. La trajectoire
// vient de synthese.json, que la page charge déjà.
const TRAJ = data.trajectoire ?? null;
const DEBUT_BANDEAU = "2018-01-01";
const realiseBandeau = data.chart.rows
  .filter((r) => r.key === "transactions" && r.level_k != null && r.date >= DEBUT_BANDEAU)
  .map((r) => ({date: new Date(r.date), v: r.level_k * 1000}));
function traceBandeau(w) {
  const der = realiseBandeau[realiseBandeau.length - 1];
  const prev = [{date: der.date, v: der.v, lo: der.v, hi: der.v},
    ...TRAJ.trajet.map((p) => ({date: new Date(p.date), v: p.predicted, lo: p.lo, hi: p.hi}))];
  const cible = prev[prev.length - 1];
  const k = (v) => `${nf0.format(v / 1000)} k`;
  const y0 = realiseBandeau[0].date.getUTCFullYear(), y1 = cible.date.getUTCFullYear();
  const annees = d3.range(y0, y1 + 1, 2).map((a) => new Date(Date.UTC(a, 0, 1)));
  const survol = [...realiseBandeau.map((d) => ({...d, quoi: "réalisé"})),
                  ...prev.slice(1).map((d) => ({...d, quoi: "prévision"}))];
  return Plot.plot({
    width: w, height: Math.round(Math.min(300, Math.max(210, w * 0.56))),
    marginLeft: 46, marginRight: 64, marginTop: 30, marginBottom: 26,
    style: {color: bandeau.texte, background: "transparent", fontSize: "13px"},
    x: {label: null, ticks: annees, tickFormat: (d) => String(d.getUTCFullYear()), tickSize: 0},
    y: {label: null, ticks: 4, tickFormat: k, tickSize: 0},
    marks: [
      Plot.gridY({ticks: 4, stroke: bandeau.grille, strokeOpacity: 1}),
      Plot.areaY(prev, {x: "date", y1: "lo", y2: "hi", fill: bandeau.fourchette, fillOpacity: 0.14}),
      Plot.lineY(realiseBandeau, {x: "date", y: "v", stroke: bandeau.realise, strokeWidth: 2}),
      Plot.lineY(prev, {x: "date", y: "v", stroke: bandeau.prevision, strokeWidth: 2, strokeDasharray: "6,5"}),
      Plot.dot([der], {x: "date", y: "v", r: 4.5, fill: bandeau.realise}),
      Plot.dot([cible], {x: "date", y: "v", r: 5, fill: bandeau.prevision}),
      Plot.text([der], {x: "date", y: "v", text: (d) => `${k(d.v)} · ${fmtMonthFR(d.date)}`,
        dy: -14, textAnchor: "end", fill: bandeau.realise, fontWeight: 400}),
      Plot.text([cible], {x: "date", y: "v", text: (d) => k(d.v),
        dx: 8, textAnchor: "start", fill: bandeau.prevision, fontWeight: 400}),
      Plot.text([cible], {x: "date", y: "v", text: (d) => fmtMonthFR(d.date),
        dx: 8, dy: 15, textAnchor: "start", fill: bandeau.texte}),
      Plot.tip(survol, Plot.pointerX({x: "date", y: "v", ...TIP,
        title: (d) => `${periodeFR(d.date)} — ${d.quoi}\n${nf0.format(d.v)} ventes sur douze mois` +
          (d.quoi === "prévision" ? `\nfourchette ${nf0.format(d.lo)} – ${nf0.format(d.hi)}` : "")})),
    ]});
}
const courbeBandeau = TRAJ && realiseBandeau.length
  ? html`<figure class="hm-hero-courbe">
      ${resize((w) => traceBandeau(w))}
      <p class="hm-hero-courbe-legende"><span><span class="trait"></span>ventes réelles, sur 12 mois</span>
        <span><span class="pointille"></span>prévision et fourchette</span></p>
    </figure>`
  : html`<span></span>`;
```

```js
// --- Votre département ---------------------------------------------------------------
// Une saisie libre plutôt qu'une liste déroulante : on tape « Rhône » ou « 69 », la liste
// de suggestions du navigateur fait le reste. La liste déroulante d'avant s'ouvrait sur
// « 01 — Ain », et son bouton invitait tout le monde dans l'Ain.
//
// L'accueil ne retient plus le dernier département (retiré le 2026-12-14 pour alléger la
// page) : la clé qu'il écrivait est effacée chez ceux qui l'avaient encore.
const annuaireDep = await FileAttachment("./data/departements.json").json();
const DEPS = annuaireDep.departements;
try { localStorage.removeItem("hm-departement"); } catch { /* stockage indisponible */ }
const sansAccent = (s) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase()
  .replace(/[-'’]/g, " ").replace(/\s+/g, " ").trim();
const libelleDep = (d) => `${d.code} — ${d.nom}`;
function trouverDep(saisie) {
  const s = sansAccent(saisie || "");
  if (!s) return null;
  const exact = DEPS.find((d) => sansAccent(libelleDep(d)) === s
    || d.code.toLowerCase() === s || sansAccent(d.nom) === s);
  if (exact) return exact;
  const debut = DEPS.filter((d) => sansAccent(d.nom).startsWith(s));
  return s.length >= 3 && debut.length === 1 ? debut[0] : null;
}
```

```js
const champDep = Inputs.text({
  label: "Votre département",
  placeholder: "Nom ou numéro : Rhône, 69, Gironde…",
  datalist: DEPS.map(libelleDep),
  autocomplete: "off",
  width: 420,
});
// Le bouton et la touche Entrée font la même chose ; une saisie incomprise ramène au champ.
function ouvrirDep() {
  const champ = champDep.querySelector("input");
  const d = trouverDep(champ.value);
  if (d) location.href = `/departement/${d.code}`;
  else champ.focus();
}
champDep.addEventListener("keydown", (e) => {
  if (e.key !== "Enter") return;
  e.preventDefault();
  ouvrirDep();
});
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
  <div class="hm-dep-ligne">${champDep}${html`<button type="button" class="hm-dep-bouton"
    onclick=${ouvrirDep}>Voir la fiche</button>`}</div>
  <p class="hm-dep-aide">Prix au m², ventes et construction, pour chacun des 101 départements,
  comparables entre eux sur la <a href="/carte">carte des départements</a>.</p>
  ${iVentes >= 0 ? html`<p class="hm-dep-constat">Les ventes progressent sur un an dans
  <strong>${enHausse} départements sur ${renseignes.length}</strong>.</p>` : ""}
</div>
<figure class="hm-dep-carte">
  ${iVentes >= 0 ? resize((w) => carteDepartements({geo: geoDep, valeurs: valeursVentes,
    mesure: mesureVentes, width: Math.min(w, 520), seuils: [-12, -5, -1, 1, 5, 12],
    etiquettesEncarts: false})) : ""}
  ${iVentes >= 0 ? html`<figcaption>${mesureVentes.label} · ${mesureVentes.periode} · ${mesureVentes.source}</figcaption>` : ""}
</figure>
</div>

```js
// --- Trois marchés en une ligne : l'ancien, le neuf, le crédit -------------------------
// Les mêmes chiffres et les mêmes phrases générées que les lignes de la Synthèse
// (synthese_cadrans.json) : une seule source, deux pages.
const parCle = Object.fromEntries(cad.cadrans.map((c) => [c.cle, c]));
const TITRES_CASES = {ancien: "Logement ancien", neuf: "Logement neuf", credit: "Crédit"};
display(html`<div class="hm-cases">${["ancien", "neuf", "credit"].filter((k) => parCle[k])
  .map((k) => caseMarche(parCle[k], {titre: TITRES_CASES[k]}))}</div>`);
```

<div class="hm-deux">
<div>
<h2>Pourquoi s'y fier</h2>
<!-- hm:erreur:début — régénéré par web/export/accueil.py -->
<p class="hm-preuve"><span class="n">5,9 %</span> <span class="d">d'erreur moyenne pour une échéance comme juin 2027 (<abbr title="recalculées après coup en tronquant les données au mois visé">prévisions rétro-simulées</abbr> depuis 2009) ; 7,4 % pour une prévision naïve. Sur les 10 échéances déjà jugées depuis la publication en direct (à 4 mois au plus), il fait pour l'instant moins bien que cette référence : 3,8 % d'erreur, contre 0,4 %.</span> <a href="/previsions-passees">Le modèle face au réel</a></p>
<!-- hm:erreur:fin -->
<p>Chaque prévision est archivée le jour même, puis comparée au réel, y compris là où elle
échoue ; mesuré sur les prévisions passées, <!-- hm:bascule — régénéré par web/export/accueil.py -->le modèle fait mieux qu'une prévision naïve dès le premier mois<!-- hm:bascule:fin -->.</p>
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
