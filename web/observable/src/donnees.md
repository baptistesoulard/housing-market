---
title: Confronter vos ventes
toc: false
---

```js
import {multiLine, cadreGraphique, dernierPoint, nf0, nf1, csvParse, Plot, TIP, fmtMonthFR, d3, ouvrirRepliVise, largeurEcran} from "./components/hm.js";
import {series, donnees} from "./components/theme.js";
import {periodFilter} from "./components/period.js";
import {confronter, tient, pontPrevision, cumul12, glissement, moisIso, sommeTypes, mensualiserPrevision} from "./components/api.js";
import {verdict, raison, part, meilleur} from "./components/redaction-confronter.js";
const ancienData = await FileAttachment("./data/ancien.json").json();
const neufData = await FileAttachment("./data/neuf.json").json();
const prevData = await FileAttachment("./data/previsions.json").json();
const chantiersPrev = await FileAttachment("./data/neuf_chantiers_prevision.json").json().catch(() => null);
const exempleData = await FileAttachment("./data/confronter.json").json();
ouvrirRepliVise(invalidation);
```

```js
// Le pictogramme de la page (charte d'illustration, journal 05) : décoratif.
import {picto} from "./components/hm.js";
display(picto("confronter", {taille: 64, classe: "hm-picto hm-picto-tete hm-picto-page"}));
```

# Confronter vos ventes

<div class="hm-page-une" hidden></div>

<p class="hm-une">Le logement annonce-t-il vos ventes, et avec combien de mois d'avance&#160;?</p>

<!-- CHAPEAU STATIQUE, rendu au build — voir CLAUDE.md, « Texte statique : aucun chiffre, aucun état ». -->

<p class="hm-lead-court">Chargez vos ventes mensuelles : chiffre d'affaires, volumes ou commandes.
La page cherche l'indicateur du logement qui les précède, parmi les mises en chantier, les permis de
construire et les ventes de logements anciens, puis le met à l'épreuve sur des mois qu'il n'a pas
vus, contre vos propres ventes passées.</p>

```js
// Trois sources possibles : le fichier choisi, le fichier gardé sur cet appareil, l'exemple.
// Garder le fichier est un CHOIX : la case n'est cochée d'office que si un fichier l'est déjà.
const CLE_VENTES = "hmCompanySales";
const dejaGarde = (() => { try { return !!localStorage.getItem(CLE_VENTES); } catch { return false; } })();
const MODELE = ["Date,Ventes,Serie", "2024-01-01,1250,Gamme A", "2024-02-01,1310,Gamme A",
  "2024-03-01,1480,Gamme A"].join("\n") + "\n";

const champ = html`<input type="file" accept=".csv,.txt">`;
const caseGarder = html`<input type="checkbox">`;
caseGarder.checked = dejaGarde;
const boutonExemple = html`<button type="button" class="hm-btn">Revenir à l'exemple</button>`;
const zone = html`<div class="hm-import">
  <div class="hm-import-ligne">
    <label class="hm-btn hm-btn--primary hm-fichier">Charger mes ventes (CSV)${champ}</label>
    <a class="hm-btn" download="modele-ventes.csv"
       href=${"data:text/csv;charset=utf-8," + encodeURIComponent(MODELE)}>Télécharger le modèle</a>
    ${boutonExemple}
    <label class="hm-garder">${caseGarder} Garder mon fichier sur cet appareil</label>
  </div>
  <p><b>Votre fichier ne quitte pas ce navigateur.</b> Une colonne <b>Date</b> au mois, une colonne
  <b>Ventes</b> ou <b>CA</b>, au moins trois ans et demi de mois à la suite ; une colonne
  <b>Serie</b> facultative sépare vos familles de produits.</p>
</div>`;
zone.value = {fichier: null, exemple: false, garder: dejaGarde};
const emettre = (ajout) => { zone.value = {...zone.value, ...ajout}; zone.dispatchEvent(new CustomEvent("input")); };
champ.oninput = (e) => e.stopPropagation();
champ.onchange = () => emettre({fichier: champ.files[0] ?? null, exemple: false});
caseGarder.oninput = (e) => e.stopPropagation();
caseGarder.onchange = () => emettre({garder: caseGarder.checked});
boutonExemple.onclick = () => { champ.value = ""; emettre({fichier: null, exemple: true}); };
const choix = view(zone);
```

```js
const EXEMPLE = {rows: exempleData.exemple.rows.map((r) => ({...r, serie: "Toutes"})), exemple: true};

// Lecture locale : `.text()` lit le fichier choisi sans aucune requête réseau.
const parsed = await (async () => {
  if (!choix.fichier) {
    if (!choix.exemple) {
      try {
        const saved = localStorage.getItem(CLE_VENTES);
        if (saved) return {rows: JSON.parse(saved), source: "fichier gardé sur cet appareil"};
      } catch { /* stockage indisponible */ }
    }
    return EXEMPLE;
  }
  const raw = csvParse(await choix.fichier.text());
  const cols = raw.columns.map((c) => c.trim());
  const dateCol = cols.find((c) => /^date$/i.test(c));
  const valueCol = cols.find((c) => /^(sales|ventes|ca|valeur|value)$/i.test(c));
  const serieCol = cols.find((c) => /^(serie|série|famille|produit|product)$/i.test(c));
  if (!dateCol || !valueCol) {
    return {error: `Colonnes attendues : « Date » et « Sales », « Ventes » ou « CA ». Trouvé : ${cols.join(", ")}`};
  }
  const rows = raw.map((r) => {
    const d = new Date(r[dateCol]);
    if (isNaN(d)) return null;
    // Toute date est ramenée au 1er du mois, la grille des séries du site.
    const date = `${d.getUTCFullYear()}-${String(d.getUTCMonth() + 1).padStart(2, "0")}-01`;
    const value = Number(String(r[valueCol]).replace(",", ".").replace(/\s/g, ""));
    return isNaN(value) ? null : {date, value, serie: serieCol ? r[serieCol] : "Toutes"};
  }).filter(Boolean).sort((a, b) => a.date.localeCompare(b.date));
  if (!rows.length) return {error: "Aucune ligne exploitable dans ce fichier."};
  return {rows, source: choix.fichier.name};
})();
```

```js
// Écrit sur l'appareil seulement si la case est cochée, effacé dès qu'elle est décochée.
try {
  if (!choix.garder) localStorage.removeItem(CLE_VENTES);
  else if (parsed.rows && !parsed.exemple) localStorage.setItem(CLE_VENTES, JSON.stringify(parsed.rows));
} catch { /* stockage indisponible */ }
```

```js
const salesRows = parsed.rows ?? null;
const exemple = !!parsed.exemple;
const seriesNames = salesRows ? [...new Set(salesRows.map((r) => r.serie))] : [];
const moisLong = (iso) => fmtMonthFR(new Date(iso));
display(parsed.error ? html`<div class="hm-api-offline"><b>Import impossible.</b><p>${parsed.error}</p></div>`
  : exemple ? html`<div class="hm-note"><b>Exemple affiché :</b> la production française de matériaux
      de construction (indice INSEE, ${moisLong(salesRows[0].date)} à
      ${moisLong(salesRows.at(-1).date)}), à la place de vos ventes.</div>`
  : html`<div class="hm-note"><b>${salesRows.length} mois lus</b> depuis ${parsed.source}, de
      ${moisLong(salesRows[0].date)} à ${moisLong(salesRows.at(-1).date)}.</div>`);
```

```js
const serie = seriesNames.length > 1
  ? view(Inputs.select(seriesNames, {label: "Famille de produits"}))
  : (seriesNames[0] ?? null);
```

```js
// Agrégation mensuelle de la famille retenue (somme si plusieurs lignes le même mois).
const mySales = (() => {
  if (!salesRows) return null;
  const acc = new Map();
  for (const r of salesRows) {
    if (serie && r.serie !== serie) continue;
    acc.set(r.date, (acc.get(r.date) ?? 0) + r.value);
  }
  return [...acc.entries()].map(([date, value]) => ({date, value}))
                           .sort((a, b) => a.date.localeCompare(b.date));
})();
```

```js
// Le sélecteur de type est créé ici et posé sous le tableau du deuxième écran.
const TYPES = new Map([["Tous les logements", null],
  ...neufData.by_type.types.map((t) => [t.label ?? t.name, t.code])]);
const selecteurType = Inputs.select(TYPES, {label: "Type de logement"});
const typeLogement = Generators.input(selecteurType);
```

```js
const txSeries = ancienData.main_series.rows.filter((r) => r.roll12 != null)
  .map((r) => ({date: r.date, value: r.roll12}));
const parType = (cle) => typeLogement == null ? sommeTypes(neufData.by_type, cle)
  : (() => {
      const s = neufData.by_type.series.find((x) => x.type === typeLogement && x.key === cle);
      return neufData.by_type.dates.map((date, i) => ({date, value: s.roll12[i]})).filter((r) => r.value != null);
    })();
const nomType = [...TYPES].find(([, code]) => code === typeLogement)[0];

// Les mesures tournent ICI, sur des données qui n'ont pas quitté la page. `confronter` et
// `tient` sont les ports de `forecast` (tests/test_web_js_parity.py).
const candidats = mySales ? [
  {cle: "chantiers", nom: "Logements mis en chantier", sous: nomType, sujet: "Les mises en chantier",
   courbe: "Logements commencés", source: "SIT@DEL (SDES)", rows: parType("mises")},
  {cle: "ancien", nom: "Ventes dans l'ancien", sous: "Transactions", sujet: "Les ventes de logements anciens",
   courbe: "Ventes dans l'ancien", source: "IGEDD", rows: txSeries},
  {cle: "permis", nom: "Permis de construire", sous: nomType, sujet: "Les permis de construire",
   courbe: "Logements autorisés", source: "SIT@DEL (SDES)", rows: parType("permis")},
].map((c) => { const fit = confronter(c.rows, mySales); return {...c, fit, tient: tient(fit)}; }) : [];
const best = meilleur(candidats);
const V = mySales ? verdict(candidats, {exemple}) : null;
```

<div id="hm-period-slot"></div>

```js
// La frise règle la courbe seule, jamais la mesure : le décalage se choisit sur tout l'historique.
const bornes = mySales?.length ? [+mySales[0].date.slice(0, 4), +mySales.at(-1).date.slice(0, 4)] : null;
const periode = bornes ? Generators.input(periodFilter({min: bornes[0], max: bornes[1],
  presets: [["10 ans", 10], [`Depuis ${bornes[0]}`, null]],
  defaut: [Math.max(bornes[0], bornes[1] - 9), bornes[1]], memoire: false})) : null;
```

```js
// Écran 1 : le verdict, et les deux évolutions superposées.
function courbes() {
  const lag = best.fit.lag;
  const gs = glissement(cumul12(mySales));
  const gd = glissement(new Map(best.rows.map((r) => {
    const [y, m] = r.date.split("-").map(Number); return [y * 12 + m - 1, r.value]; })));
  const debut = Math.min(...gs.keys()), fin = Math.max(...gs.keys());
  const nomVentes = exemple ? "Production de matériaux (à la place de vos ventes)" : "Vos ventes";
  const nomInd = lag ? `${best.courbe}, décalé de ${lag} mois` : best.courbe;
  const vu = (r) => !periode || (+r.date.slice(0, 4) >= periode[0] && +r.date.slice(0, 4) <= periode[1]);
  return multiLine({
    rows: [...[...gs].map(([k, v]) => ({date: moisIso(k), value: v * 100, series: nomVentes})),
           ...[...gd].map(([k, v]) => [k + lag, v]).filter(([k]) => k >= debut && k <= fin)
             .map(([k, v]) => ({date: moisIso(k), value: v * 100, series: nomInd}))].filter(vu),
    meta: [{name: nomVentes, color: series.ink}, {name: nomInd, color: series.blue}],
    yLabel: "Évolution sur un an (%)", height: 360, yPct: true, lastLabels: false,
    valueFmt: (v) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${nf1.format(Math.abs(v))} %`, width: largeurEcran(width),
    splitAt: best.fit.debut_test && vu({date: String(best.fit.debut_test)}) ? {date: best.fit.debut_test, label: "jugé ici →"} : null,
    filename: "confronter-evolutions",
    titre: "Évolution sur un an des cumuls de douze mois",
    dernier: dernierPoint(mySales),
    sousTitre: "le décalage est choisi à gauche du trait, jugé à droite",
    source: `${exemple ? "INSEE (IPI, NAF 23)" : "vos données, restées dans votre navigateur"} ; ${best.source}`,
  });
}
if (V) display(html`<section class="hm-ecran hm-ecran--bordure hm-ecran--haut">
  <div><h2 class="hm-ecran-titre">${V.titre}</h2>${V.textes.map((t) => html`<p>${t}</p>`)}</div>
  <figure>${best ? courbes() : ""}</figure>
</section>`);
```

```js
// Écran 2 : l'épreuve, indicateur par indicateur.
function epreuve() {
  const juges = candidats.filter((c) => c.fit);
  const lags = [...new Set(juges.map((c) => c.fit.naif_lag))];
  const commun = lags.length === 1 ? juges[0].fit : null;
  const chiffres = (a, b) => [html`<td data-titre="Avec 2020-21">${part(a)}</td>`, html`<td data-titre="Sans 2020-21">${part(b)}</td>`];
  const ligne = (c) => html`<tr>
    <th scope="row">${c.nom}<small>${c.sous}${c.fit ? ` · ${c.fit.lag} mois d'avance` : ""}</small>
      ${c.fit && !commun ? html`<small>vos ventes ${c.fit.naif_lag} mois plus tôt : ${part(c.fit.naif)} et ${part(c.fit.naif_sc)}</small>` : ""}</th>
    ${chiffres(c.fit?.r2_oos, c.fit?.r2_oos_sc)}
    <td class="verdict"><span class=${c.tient ? "hm-epreuve-oui" : "hm-epreuve-non"}>${c.tient ? "Le lien tient" : "Ne tient pas"}</span>
      ${c.tient ? "" : html`<small>${raison(c)}</small>`}</td></tr>`;
  return html`<table class="hm-epreuve">
    <thead><tr><th>Évolutions expliquées</th><th>Avec 2020-21</th><th>Sans 2020-21</th><th>Verdict</th></tr></thead>
    <tbody>
      ${commun ? html`<tr class="repere"><th scope="row">Vos ventes, ${commun.naif_lag} mois plus tôt<small>Le repère à battre</small></th>
        ${chiffres(commun.naif, commun.naif_sc)}<td class="verdict"></td></tr>` : ""}
      ${candidats.map(ligne)}
    </tbody></table>`;
}
if (V) display(html`<section class="hm-ecran hm-ecran--bordure hm-ecran--haut">
  <div><h2 class="hm-ecran-titre">Un indicateur doit faire mieux que vos ventes passées</h2>
    <p>Sinon il n'apporte rien&#160;: vos propres chiffres suffisent. Il doit aussi expliquer au moins
    30&#160;% des évolutions sur les mois qu'il n'a pas vus, que l'on garde ou non la crise sanitaire.</p></div>
  <div>${epreuve()}${selecteurType}</div>
</section>`);
```

```js
// Écran 3 : ce que la prévision du site implique, pour un fichier de visiteur seulement.
const signePct = (v) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${nf1.format(Math.abs(v * 100))} %`;
const projections = {
  ancien: prevData?.available && prevData.projection?.available
    ? prevData.projection.series.map((r) => ({date: String(r.date).slice(0, 10), value: r.predicted})) : [],
  chantiers: typeLogement == null ? mensualiserPrevision(sommeTypes(neufData.by_type, "mises"), chantiersPrev?.prevision) : [],
};
// Le meilleur lien qui tient ET dont l'indicateur a une prévision sur ce site.
const porteur = meilleur(candidats.filter((c) => c.tient && projections[c.cle]?.length));
const pont = !exemple && porteur ? pontPrevision(porteur.fit, porteur.rows, projections[porteur.cle], mySales) : null;
function carte() {
  if (pont) return html`<div class="hm-pont">
    <div class="titre">Vos ventes de ${moisLong(pont.mois_debut)} à ${moisLong(pont.mois_fin)}, si le lien se maintient</div>
    <div class="valeur">${signePct(pont.croissance)}</div>
    <p>par rapport aux douze mois précédents, soit environ ${nf0.format(pont.cumul_prevu)} dans
    l'unité de votre fichier. Ce chiffre s'appuie sur ${porteur.courbe.toLowerCase()},
    ${pont.source_projetee ? "projetés par le site : il ajoute l'incertitude de la prévision à celle du lien."
      : "déjà publiés : il ne dépend que du lien."}</p></div>`;
  return html`<div class="hm-pont">
    <div class="titre">Vos douze prochains mois, si le lien se maintient</div>
    <div class="valeur">—</div>
    <p>${exemple ? "Chargez votre fichier pour le savoir."
      : !candidats.some((c) => c.tient) ? "Aucun lien ne tient : prolonger un lien qui ne tient pas reviendrait à habiller une prévision au hasard."
      : "L'indicateur qui tient n'a pas de prévision sur ce site, ou elle ne va pas assez loin."}</p></div>`;
}
if (V) display(html`<section class="hm-ecran hm-ecran--bordure hm-ecran--haut">
  <div><h2 class="hm-ecran-titre">Avec votre fichier, la page regarde aussi devant</h2>
    <p>Si le lien tient, elle applique notre prévision des mises en chantier, tous logements, ou des
    ventes dans l'ancien, à vos douze prochains mois.</p>
    ${exemple ? html`<p>Sur l'exemple, aucun chiffre n'est affiché&#160;: ce serait publier une prévision des
      matériaux que le site ne suit pas.</p>` : ""}</div>
  ${carte()}
</section>`);
```

## Aller plus loin

<div class="hm-replis">

<details>
<summary>La ressemblance à chaque décalage</summary>

```js
// Un pic net dit un décalage ; un plateau dit qu'aucun ne se distingue. Le tireté dit d'où
// une ressemblance cesse d'être une coïncidence.
{
  const juges = candidats.filter((c) => c.fit);
  const rows = juges.flatMap((c) => c.fit.profil.filter((p) => p.r2 != null)
    .map((p) => ({lag: p.lag, r2: p.r2 * 100, series: c.nom})));
  const hasards = juges.filter((c) => c.fit.hasard != null).map((c) => ({y: c.fit.hasard * 100, series: c.nom}));
  if (rows.length) display(cadreGraphique({
    titre: "Ressemblance à chaque décalage, sur la période où il est choisi",
    sousTitre: "en %, évolutions sur un an ; tireté : ce que le hasard produirait",
    source: `${exemple ? "INSEE" : "vos données, restées dans votre navigateur"} ; IGEDD, SIT@DEL (SDES)`,
    children: Plot.plot({width: Math.min(width, 672), height: 280, marginLeft: 48,
      x: {label: "décalage (mois)", ticks: d3.range(0, 19, 3)},
      y: {label: "ressemblance (%)", domain: [0, 100], grid: true},
      color: {domain: juges.map((c) => c.nom), range: [series.blue, series.gold, series.violet], legend: true},
      marks: [
        Plot.ruleY(hasards, {y: "y", stroke: "series", strokeDasharray: "4,4", strokeOpacity: 0.7}),
        Plot.lineY(rows, {x: "lag", y: "r2", stroke: "series", strokeWidth: 2.2}),
        Plot.dot(rows, {x: "lag", y: "r2", fill: "series", r: 2.5}),
        Plot.tip(rows, Plot.pointer({x: "lag", y: "r2", ...TIP,
          title: (d) => `${d.series}\ndécalage ${d.lag} mois\nressemblance ${nf0.format(d.r2)} %`}))]})
  }));
}
```

</details>

<details>
<summary>Comment la page choisit et juge un décalage</summary>

<p>Vos ventes et chaque indicateur sont d'abord ramenés à leur évolution sur un an : le cumul des
douze derniers mois comparé à celui d'un an plus tôt. Cela retire la saison et la tendance, qui
feraient se ressembler n'importe quelles séries.</p>

<p>La page essaie tous les décalages de 0 à 18 mois sur les deux premiers tiers de votre
historique, retient celui où les deux évolutions se ressemblent le plus, et le juge sur le
dernier tiers, qu'il n'a pas vu. Le même exercice est fait avec vos propres ventes, décalées
d'autant de mois : c'est le repère à battre. Tout est refait en retirant la crise sanitaire, de
mars 2020 à juin 2021.</p>

<p>« Le hasard » est la même recherche, menée sur l'indicateur décalé n'importe comment dans le
temps : deux séries qui suivent un cycle se ressemblent toujours un peu.</p>

</details>

<details>
<summary>Ce que ce test ne dit pas</summary>

<p>Une ressemblance n'est pas une cause. Un lien qui tient sur le passé peut se rompre : la page
le recalcule à chaque visite avec les séries du jour. Un refus ne dit pas que le logement ne
compte pas pour votre activité, seulement qu'aucun de ces indicateurs ne vous permet de planifier
à l'avance. Les séries sont nationales : une entreprise régionale peut suivre un autre cycle.</p>

<p>Les séries et la date de leur dernier point figurent au
<a href="/a-propos#d-ou-viennent-les-donnees">tableau des sources</a>.</p>

</details>

<details>
<summary>Oublier mes ventes</summary>

<p>Le fichier n'est conservé sur cet appareil que si la case « Garder mon fichier » est cochée.</p>

```js
display(Inputs.button("Effacer le fichier gardé sur cet appareil", {reduce: () => {
  try { localStorage.removeItem(CLE_VENTES); } catch { /* privé */ }
  location.reload();
}}));
```

</details>

</div>
