---
title: Carte des départements
toc: false
---

```js
import {carteDepartements, nf0, nuageDepartements, formatMesure, cadreGraphique} from "./components/hm.js";
const geo = await FileAttachment("./data/departements-geo.json").json();
import {rechercheDepartement} from "./components/departement.js";
const data = await FileAttachment("./data/carte.json").json();
const annuaireDep = await FileAttachment("./data/departements.json").json();
```

<!--
  TITRE ET CHAPEAU STATIQUES — rendus au build. Les cartes et les nuages sont dessinés dans
  le navigateur : un robot n'en voit rien. Ce texte, et le tableau des 101 départements en
  bas de page (écrit par scripts/postbuild.mjs à chaque build), sont ce qu'il lit.
  Aucun chiffre ici : rien ne régénère ce paragraphe (voir CLAUDE.md, « Texte statique :
  aucun chiffre, aucun état »).
-->

```js
// Le pictogramme de la page (charte d'illustration, journal 05) : décoratif.
import {picto} from "./components/hm.js";
display(picto("carte", {taille: 64, classe: "hm-picto hm-picto-tete hm-picto-page"}));
```

# Carte des départements

<div class="hm-page-une" hidden></div>

```js
// Le titre GÉNÉRÉ depuis carte.json, pour la mesure affichée : celui des ventes est écrit au build
// pour les robots (scripts/chapeaux.mjs), et retiré ici.
const SUJETS = {evol_ventes: "Les ventes", log_evol: "Les mises en chantier"};
const renseignees = data.departements.map((d) => d.v[RANG_MESURE.get(mesure.key)]).filter((v) => v != null);
display(html`<p class="hm-une">${SUJETS[mesure.key] && renseignees.length
  ? `${SUJETS[mesure.key]} progressent sur un an dans ${renseignees.filter((v) => v > 0).length} départements sur ${renseignees.length}.`
  : `${mesure.label}, par département.`}</p>`);
document.querySelector(".hm-chapeau-chiffre [data-double]")?.remove();
```

<p class="hm-lead-court">Les départements côte à côte : ce que coûte un mètre carré, comment les
prix ont bougé, combien de logements se vendent et se construisent, qui y habite, et ce qui s'y
construit hors logement. Chaque carte colorie une seule mesure, publiée par un organisme public :
la DGFiP (<abbr title="Demandes de valeurs foncières : les ventes enregistrées chez le notaire">DVF</abbr>),
l'INSEE ou le SDES. Rien ici n'est un score ni un classement.</p>

```js
import {ouvrirRepliVise} from "./components/hm.js";
ouvrirRepliVise(invalidation);
```

```js
const MESURES = data.indicateurs;
const RANG_MESURE = new Map(MESURES.map((m, i) => [m.key, i]));

// Les valeurs d'une mesure, par département : le JSON est colonnaire (un tableau de
// valeurs par département, dans l'ordre du catalogue), recomposé ici.
function valeursDe(m) {
  const i = RANG_MESURE.get(m.key);
  return new Map(data.departements.map((d) => [d.code,
    {nom: d.nom, couvert: d.couvert, v: d.v[i], p: d.p[i]}]));
}

const parCle = (k) => MESURES.find((m) => m.key === k);
// Une adresse peut viser une mesure (« /carte?mesure=log_evol », lien de la page Neuf).
const demandee = parCle(new URL(location.href).searchParams.get("mesure"));
const mesureInput = Inputs.select(MESURES, {label: "Mesure affichée",
  format: (m) => m.label, value: demandee ?? parCle("evol_ventes") ?? MESURES[0]});

// Trois mesures en un geste, le catalogue derrière « Tous les indicateurs » (maquette du
// 2026-12-22). Les boutons écrivent dans la liste, qui reste la source de vérité.
const DIRECTS = [["Ventes anciennes", "evol_ventes"], ["Mises en chantier", "log_evol"], ["Prix", "prix_m2"]]
  .filter(([, k]) => parCle(k));
const boutons = DIRECTS.map(([nom, k]) => Object.assign(html`<button type="button">${nom}</button>`, {onclick: () => {
  mesureInput.value = parCle(k); mesureInput.dispatchEvent(new Event("input", {bubbles: true})); montrerListe(false); }}));
const tous = Object.assign(html`<button type="button">Tous les indicateurs</button>`, {onclick: () => montrerListe(true)});
function montrerListe(ouverte) {
  mesureInput.hidden = !ouverte;
  const k = mesureInput.value.key;
  boutons.forEach((b, i) => b.setAttribute("aria-pressed", String(!ouverte && DIRECTS[i][1] === k)));
  tous.setAttribute("aria-pressed", String(ouverte));
}
montrerListe(!DIRECTS.some(([, k]) => k === mesureInput.value.key));
```

```js
const mesure = Generators.input(mesureInput);
```

<div class="hm-montrer" role="group" aria-label="Mesure affichée sur la carte">Montrer ${boutons} ${tous}</div>

<div class="hm-carte-choix" id="votre-departement">${mesureInput}${rechercheDepartement(annuaireDep.departements)}</div>

```js
const fmtMesure = formatMesure(mesure.unite);
// Le panneau : la France, puis le département survolé, avec le nombre derrière la variation.
const PETIT = 1000;   // logements commencés par an : dessous, un seul programme fait la variation
const panneau = html`<div class="hm-carte-repere" aria-live="polite"></div>`;
const valeurDe = (d, k) => d.v[RANG_MESURE.get(k)];
function montrerDep(code) {
  const d = data.departements.find((x) => x.code === code), v = d && valeurDe(d, mesure.key);
  panneau.replaceChildren(...(d ? html`<div><h2>${d.nom}</h2>
    <p class="n">${v == null ? "non renseigné" : fmtMesure(v)}</p>
    <p>${mesure.label}${mesure.ref != null ? ` (${mesure.ref_libelle} : ${fmtMesure(mesure.ref)})` : ""}</p>
    ${mesure.key === "log_evol" && d.logements != null ? html`<p><b>${nf0.format(d.logements)}</b> logements commencés sur douze
      mois${valeurDe(d, "log_ecart") == null ? "" : `, ${fmtMesure(Math.round(valeurDe(d, "log_ecart")))} face à 2010-19`}.</p>
      ${d.logements < PETIT ? html`<p>Moins de ${nf0.format(PETIT)} logements par an&nbsp;: un seul programme suffit à faire bouger ce chiffre.</p>` : ""}` : ""}
    <p><a href=${`/departement/${d.code}`}>Voir la fiche →</a></p></div>`
  : html`<div>${mesure.ref != null ? html`<h2>France</h2><p class="n">${fmtMesure(mesure.ref)}</p>
      <p>${mesure.ref_libelle === "France" ? "valeur nationale" : mesure.ref_libelle}</p>` : ""}
    <p>${window.matchMedia("(pointer: coarse)").matches ? "Touchez un département pour lire son chiffre, touchez-le encore pour ouvrir sa fiche."
      : "Passez sur un département pour lire son chiffre ; un clic ouvre sa fiche."}</p>
    <p><a href="#tableau-departements">Voir en tableau →</a></p>
    ${mesure.note ? html`<p>Note&nbsp;: ${mesure.note}.</p>` : ""}</div>`).childNodes);
}
montrerDep(null);
// Une carte n'a pas de « dernier point » au sens d'une courbe : sa date, c'est la période
// de la mesure, qui va donc dans le sous-titre — avec le repère et le nombre de
// départements renseignés, pour qu'une capture de la carte se lise seule.
display(cadreGraphique({
  titre: `${mesure.label}, par département`,
  sousTitre: `${mesure.periode}${mesure.ref != null ? ` · ${mesure.ref_libelle} : ${fmtMesure(mesure.ref)}` : ""} · ${mesure.n} départements renseignés`,
  source: `${mesure.source} ; fond de carte Etalab (IGN Admin Express), Licence ouverte 2.0`,
  children: html`<div class="hm-carte-duo">${carteDepartements({geo, valeurs: valeursDe(mesure), mesure, seuils: mesure.seuils ?? null,
      // Le dernier département lu reste au panneau : son lien doit pouvoir s'atteindre.
      survol: (code) => { if (code) montrerDep(code); }, width: width > 860 ? Math.min(width - 300, 760) : width})}
    ${panneau}</div>`}));
```

<div class="hm-caption">
Une teinte unique, du clair au foncé, pour une grandeur : chaque classe regroupe à peu près
autant de départements. Deux teintes de part et d'autre d'un gris pour une évolution : brique en
baisse, bleu en hausse, gris quand presque rien ne bouge. Aucune couleur ne dit « bien » ou « mal ». Les
départements sans valeur sont hachurés. L'outre-mer est en encarts, hors échelle, et Paris et la
petite couronne sont agrandis au nord-est.
</div>

## Deux mesures face à face

<div class="hm-caption">
Chaque point est un département. Les deux lignes pointillées marquent les médianes : elles
découpent les départements en quatre groupes, sans en désigner aucun — c'est au lecteur de
dire ce qu'il y voit. Un nuage qui penche montre que deux mesures vont ensemble sur la
période observée ; il ne dit pas que l'une cause l'autre, ni qu'elles iront encore ensemble
demain.
</div>

```js
const axeX = Inputs.select(MESURES, {label: "En abscisse", format: (m) => m.label,
  value: MESURES.find((m) => m.key === "prix_m2")});
const axeY = Inputs.select(MESURES, {label: "En ordonnée", format: (m) => m.label,
  value: MESURES.find((m) => m.key === "evol_5ans")});
display(html`<div class="hm-choix">${axeX}${axeY}</div>`);
const mesureX = Generators.input(axeX);
const mesureY = Generators.input(axeY);
```

```js
const vx = valeursDe(mesureX), vy = valeursDe(mesureY);
const pointsFace = data.departements
  .map((d) => ({code: d.code, nom: d.nom, x: vx.get(d.code).v, y: vy.get(d.code).v}))
  .filter((d) => d.x != null && d.y != null);
display(cadreGraphique({
  titre: `${mesureY.label}, selon : ${mesureX.label.toLowerCase()}`,
  sousTitre: `Un point par département ; pointillés = médianes · ${pointsFace.length} départements · ${mesureX.periode === mesureY.periode ? mesureX.periode : `${mesureX.periode} / ${mesureY.periode}`}`,
  source: mesureX.source === mesureY.source ? mesureX.source : `${mesureX.source} ; ${mesureY.source}`,
  children: nuageDepartements({
    points: pointsFace, xLabel: mesureX.label, yLabel: mesureY.label,
    fmtX: formatMesure(mesureX.unite), fmtY: formatMesure(mesureY.unite),
    xLog: mesureX.unite === "euro", yLog: mesureY.unite === "euro",
    width: Math.min(width, 760), etiquettes: ["75", "23"]})}));
```

## L'âge des propriétaires et les prix : une relation qui s'est retournée

Une idée revient souvent : dans les départements âgés, où beaucoup de logements
appartiennent à des ménages de plus de soixante-cinq ans, les prix décrocheraient à mesure
que ces logements seront hérités puis vendus, pendant que les départements qui attirent des
habitants monteraient. Avant de la mettre en carte, nous l'avons mesurée sur les prix
réellement enregistrés chez le notaire, sur deux périodes consécutives, en partant à chaque
fois du recensement publié au début de la période.

Chaque point est un département : à gauche les plus jeunes, à droite les plus âgés ; en
haut ceux dont les prix ont le plus progressé par rapport au département médian. L'indice
d'âge du parc multiplie la part de propriétaires par la part des habitants de soixante-cinq
ans et plus : le recensement ne croise l'âge et le statut d'occupation que depuis peu, et ce
produit classe les départements presque exactement comme la mesure directe. La droite
résume la tendance de chaque période.

```js
const R = data.retournement;
const tousX = R.fenetres.flatMap((f) => f.points.map((p) => p.x));
const tousY = R.fenetres.flatMap((f) => f.points.map((p) => p.y));
const signeRho = (r) => (r > 0 ? "+" : r < 0 ? "−" : "") + Math.abs(r).toFixed(2).replace(".", ",");
const sens = (r) => (r <= -0.2 ? "moins que les autres"
  : r >= 0.2 ? "plus que les autres" : "ni plus ni moins que les autres");
const largeurPanneau = Math.max(300, Math.min(460, Math.floor(width / 2) - 16));
const fmtIndice = (v) => v.toFixed(0) + " %";
const fmtEcart = (v) => (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v).toFixed(0) + " pts";
display(html`<div class="hm-panels">${R.fenetres.map((f) => cadreGraphique({
  titre: `Prix ${f.debut} → ${f.fin} selon l'âge du parc`,
  sousTitre: `Écart de croissance du prix au m² au département médian ; parc du recensement ${f.millesime} · corrélation de rang ${signeRho(f.rho)} · ${f.n} départements`,
  source: "DVF (DGFiP), recensement (INSEE) ; calcul du site",
  children: nuageDepartements({points: f.points, xLabel: "Indice d'âge du parc",
    yLabel: "Écart de croissance du prix", fmtX: fmtIndice, fmtY: fmtEcart,
    medianes: false, tendance: true, zeroY: true, width: largeurPanneau, height: 340,
    xDomain: [Math.min(...tousX), Math.max(...tousX)],
    yDomain: [Math.min(...tousY), Math.max(...tousY)], etiquettes: ["75", "23"]})}))}</div>`);
display(html`<p>${R.fenetres.map((f, i) => `${i ? " " : ""}Entre ${f.debut} et ${f.fin}, les
  prix des départements âgés ont progressé ${sens(f.rho)} (corrélation de rang
  ${signeRho(f.rho)}).`).join("")}</p>`);
```

Une relation qui change de sens d'une période à l'autre ne dit pas où iront les prix dans
quinze ans : elle dit dans quel cycle on se trouve. Sur la première période, les
départements âgés étaient surtout les moins chers, à une époque où les métropoles chères
décrochaient du reste du pays ; sur la seconde, le Covid, le littoral puis la correction des
grandes villes ont inversé l'ordre. C'est pourquoi cette page décrit et ne classe pas, et
pourquoi l'idée figure parmi
[ce que nous avons essayé, et qui ne marche pas](/methode-prevision#ce-qu-on-a-essaye-et-qui-ne-marche-pas).

## Les départements en tableau

Les mêmes chiffres, sans carte : le prix médian au mètre carré du dernier trimestre publié
et son évolution sur un an, département par département. Chaque nom ouvre la page du
département, avec son historique complet et son profil.

<details class="hm-howto" id="tableau-departements">
<summary>Afficher le tableau des départements</summary>
<!-- hm:tableau-departements — écrit par scripts/postbuild.mjs à chaque build --><!-- hm:tableau-departements:fin -->
</details>

<!-- Marqueur de mise en page « titre à gauche, texte à droite » : voir observablehq.config.js -->
