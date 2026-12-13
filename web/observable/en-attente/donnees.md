---
title: Confronter vos ventes
toc: true
---

```js
import {multiLine, cardGrid, kpiCard, dernierPoint, nf0, nf1, csvParse, cadreGraphique, Plot, TIP, fmtMonthFR, d3} from "./components/hm.js";
import {series, ui} from "./components/theme.js";
import {confronter, pontPrevision, cumul12, glissement, moisIso, shiftMonths} from "./components/api.js";
```

```js
// Les deux drivers amont (transactions IGEDD, permis SIT@DEL par type) viennent des
// mêmes JSON que les pages Logement ancien / Logement neuf — pas d'un serveur à
// joindre : le cumul 12 mois de ancien.json EST la série que l'ancienne route API
// /market/transactions-run-rate exposait (vérifié : même valeur au dernier point).
const ancienData = await FileAttachment("./data/ancien.json").json();
const neufData = await FileAttachment("./data/neuf.json").json();
// La série d'exemple (production de crédits, Banque de France) et la projection nationale
// (le pont de la section 3) viennent des mêmes JSON que les pages Crédit et Prévision.
const macroData = await FileAttachment("./data/macro.json").json();
const prevData = await FileAttachment("./data/previsions.json").json();
```

# Confronter vos ventes au marché du logement

<!--
  CHAPEAU STATIQUE, rendu au build — voir CLAUDE.md, « Texte statique : aucun chiffre, aucun état ».
-->

Chargez vos ventes mensuelles — chiffre d'affaires, volumes, commandes — et cette page
cherche si un indicateur du logement les précède, et de combien de mois : les ventes de
logements anciens, ou les permis et mises en chantier d'un type de logement. Elle compare
des évolutions sur un an, pas des niveaux, choisit le décalage sur le début de votre
historique et le met à l'épreuve sur la fin, qu'il n'a pas vue. Elle dit aussi quelle
ressemblance le hasard produirait : deux séries qui suivent le même cycle se ressemblent
toujours un peu.

Pas de fichier sous la main ? Le modèle de fichier et la série d'exemple, juste en
dessous, montrent ce que la page en tire, et ce qu'elle refuse d'en tirer. Les séries de marché sont celles du site, et la
date de leur dernier point figure dans le
[tableau des sources](/a-propos#d-ou-viennent-les-donnees).

<div class="hm-privacy">
<b>Votre fichier ne quitte pas ce navigateur.</b> Il est lu localement, et toutes les
régressions qui en dépendent sont calculées ici, en JavaScript : rien n'est téléversé
nulle part. Il n'est <b>conservé sur cet appareil que si vous le demandez</b> (case
« Garder mon fichier »), pour le retrouver à votre prochaine visite face aux indicateurs
mis à jour.
</div>

## 1. Importer vos ventes mensuelles

<div class="hm-caption">
CSV avec une colonne <code>Date</code> (mensuelle, ex. <code>2023-01-01</code>) et une
colonne de valeurs — <code>Sales</code>, <code>Ventes</code> ou <code>CA</code>. Une
colonne facultative <code>Serie</code> sépare vos familles de produits. Il faut au moins
trois ans et demi de mois consécutifs : un an pour former un cumul, un an de plus pour
mesurer son évolution, puis assez de points pour choisir un décalage et le vérifier.
</div>

```js
const upload = view(Inputs.file({label: "Fichier CSV", accept: ".csv,.txt"}));
```

```js
// Le modèle de fichier, fabriqué ici (aucun fichier servi) : trois lignes au bon format.
const MODELE = ["Date,Ventes,Serie", "2024-01-01,1250,Gamme A", "2024-02-01,1310,Gamme A",
  "2024-03-01,1480,Gamme A"].join("\n") + "\n";
display(html`<div class="hm-shortcuts">
  <a class="hm-shortcut" download="modele-ventes.csv"
     href=${"data:text/csv;charset=utf-8," + encodeURIComponent(MODELE)}>Télécharger le modèle de fichier</a>
</div>`);
```

```js
const essai = view(Inputs.button("Essayer avec une série d'exemple", {value: false,
  reduce: () => true}));
```

```js
// Garder le fichier est un CHOIX (2026-10-04) : jusque-là il restait dans le navigateur
// sans que la page le dise — elle affirmait même que « rien n'en est conservé ». La case
// est cochée d'office seulement si un fichier est déjà gardé, pour ne pas l'effacer en
// silence à l'ouverture.
const CLE_VENTES = "hmCompanySales";
const dejaGarde = (() => { try { return !!localStorage.getItem(CLE_VENTES); } catch { return false; } })();
```

```js
const garder = view(Inputs.toggle({label: "Garder mon fichier sur cet appareil", value: dejaGarde}));
```

```js
// Lecture locale. `Inputs.file` donne un FileAttachment : `.text()` lit le fichier choisi
// par l'utilisateur sans aucune requête réseau.
const parsed = await (async () => {
  if (!upload && essai) {
    // Une VRAIE série publique, et non plus une série fabriquée (revue du 2026-12-06 :
    // l'ancien exemple — les ventes anciennes décalées de cinq mois — retrouvait cinq mois
    // et ne démontrait rien). La production mensuelle de crédits à l'habitat hors
    // renégociations, Banque de France : le chiffre d'affaires d'une banque ou d'un
    // courtier. Ce que la page en tire, et ce qu'elle refuse d'en tirer, est le message.
    const rows = macroData.credit.monthly.filter((r) => r.pure != null)
      .map((r) => ({date: r.date, value: r.pure, serie: "Toutes"}));
    return {rows, source: "série d'exemple : production mensuelle de crédits à l'habitat hors renégociations, en milliards d'euros (Banque de France)",
            exemple: true};
  }
  if (!upload) {
    // Reprise du fichier gardé sur cet appareil, s'il y en a un.
    try {
      const saved = localStorage.getItem(CLE_VENTES);
      if (saved) return {rows: JSON.parse(saved), source: "fichier gardé sur cet appareil"};
    } catch { /* stockage indisponible */ }
    return null;
  }
  const text = await upload.text();
  const raw = csvParse(text);
  const cols = raw.columns.map((c) => c.trim());
  const dateCol = cols.find((c) => /^date$/i.test(c));
  const valueCol = cols.find((c) => /^(sales|ventes|ca|valeur|value)$/i.test(c));
  const serieCol = cols.find((c) => /^(serie|série|famille|produit|product)$/i.test(c));
  if (!dateCol || !valueCol) {
    return {error: `Colonnes attendues : « Date » et « Sales »/« Ventes »/« CA ». ` +
                   `Trouvé : ${cols.join(", ")}`};
  }
  const rows = raw.map((r) => {
    const d = new Date(r[dateCol]);
    if (isNaN(d)) return null;
    // Toute date est ramenée au 1er du mois : c'est la grille de l'API, et une jointure
    // sur des dates au 15 ou au 31 renverrait zéro ligne, en silence.
    const date = `${d.getUTCFullYear()}-${String(d.getUTCMonth() + 1).padStart(2, "0")}-01`;
    const value = Number(String(r[valueCol]).replace(",", ".").replace(/\s/g, ""));
    return isNaN(value) ? null : {date, value, serie: serieCol ? r[serieCol] : "Toutes"};
  }).filter(Boolean).sort((a, b) => a.date.localeCompare(b.date));
  if (!rows.length) return {error: "Aucune ligne exploitable dans ce fichier."};
  return {rows, source: upload.name};
})();
```

```js
// Le fichier n'est écrit sur l'appareil que si la case est cochée, et effacé dès qu'elle
// est décochée. La série d'exemple n'est jamais gardée.
try {
  if (!garder) localStorage.removeItem(CLE_VENTES);
  else if (parsed?.rows && !parsed.exemple) localStorage.setItem(CLE_VENTES, JSON.stringify(parsed.rows));
} catch { /* stockage indisponible */ }
```

```js
display(!parsed ? html`<div class="hm-caption">Aucun fichier chargé pour l'instant.</div>`
  : parsed.error ? html`<div class="hm-api-offline"><b>Import impossible.</b>
      <p>${parsed.error}</p></div>`
  : html`<div class="hm-caption">${parsed.rows.length} mois lus depuis
      <b>${parsed.source}</b> — de ${parsed.rows[0].date} à
      ${parsed.rows[parsed.rows.length - 1].date}.</div>`);
```

```js
const salesRows = parsed && parsed.rows ? parsed.rows : null;
const seriesNames = salesRows ? [...new Set(salesRows.map((r) => r.serie))] : [];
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

## 2. Un indicateur précède-t-il vos ventes ?

<div class="hm-caption">
Deux indicateurs sont testés sur <i>votre</i> série, exactement de la même façon : les
<b>ventes de logements anciens</b>, et les <b>permis</b> (ou les mises en chantier) du type
de logement choisi. Chaque série est d'abord ramenée à son <b>évolution sur un an</b>
(cumul des douze derniers mois, comparé à celui d'un an plus tôt) : cela retire la saison
et la tendance, qui feraient se ressembler n'importe quelles séries. Puis la page essaie
tous les décalages de 0 à 18 mois sur les deux premiers tiers de votre historique, retient
celui où les deux évolutions se ressemblent le plus, et le juge sur le dernier tiers, qu'il
n'a pas vu. C'est ce second chiffre qui compte.
</div>

```js
// Cumul 12 mois des transactions IGEDD, déjà calculé côté export (queries.monthly).
const txSeries = ancienData.main_series.rows
  .filter((r) => r.roll12 != null)
  .map((r) => ({date: r.date, value: r.roll12}));
const housingTypesList = neufData.by_type.types.map((t) => t.name);
// Ce que le lecteur lit : « Maison individuelle pure », pas l'intitulé de l'entrepôt.
const TYPE_LIB = new Map(neufData.by_type.types.map((t) => [t.name, t.label ?? t.name]));
const METRIQUE_LIB = {Permis: "Permis de construire", MisesEnChantier: "Mises en chantier"};

// Cumul 12 mois des permis (ou mises en chantier) d'UN type SIT@DEL, depuis neuf.json.
function permitsSeries(typeName, metric) {
  const t = neufData.by_type.types.find((x) => x.name === typeName);
  const s = t && neufData.by_type.series.find(
    (x) => x.type === t.code && x.key === (metric === "Permis" ? "permis" : "mises"));
  if (!s) return null;
  return neufData.by_type.dates
    .map((date, i) => ({date, value: s.roll12[i]}))
    .filter((r) => r.value != null);
}
```

```js
const housingType = view(Inputs.select(housingTypesList, {label: "Type de logement",
  format: (t) => TYPE_LIB.get(t) ?? t,
  value: housingTypesList.find((t) => /pure/i.test(t)) ?? housingTypesList[0]}));
const metric = view(Inputs.select(new Map(Object.entries(METRIQUE_LIB).map(([k, v]) => [v, k])),
  {label: "Indicateur de construction"}));
```

```js
const permits = housingType ? permitsSeries(housingType, metric) : null;
const nomPm = `${METRIQUE_LIB[metric]} — ${TYPE_LIB.get(housingType) ?? housingType}`;
```

```js
// Les deux mesures tournent ICI, sur vos données qui n'ont pas quitté la page. `confronter`
// est le port JS de `forecast.confronter` (tests/test_web_js_parity.py).
const fitTx = mySales ? confronter(txSeries, mySales) : null;
const fitPm = mySales && permits ? confronter(permits, mySales) : null;
```

```js
// Un lien « tient » s'il explique au moins 30 % des évolutions du dernier tiers, qu'il n'a
// pas vu, ET s'il fait mieux, sur la période où il a été choisi, que ce que le hasard
// produit avec la même recherche. Sinon il ne sert pas à planifier.
const SEUIL_TIENT = 0.3;
const tient = (f) => !!f && f.r2_oos != null && f.r2_oos >= SEUIL_TIENT && f.r2_train > (f.hasard ?? 0);
const pct0 = (v) => v == null ? "—" : `${nf0.format(v * 100)} %`;
const horsEchantillon = (f) => f.r2_oos == null ? "trop peu de mois pour juger"
  : f.r2_oos < 0 ? "fait moins bien qu'une simple moyenne" : `explique ${pct0(f.r2_oos)} des évolutions`;
const candidats = [fitTx && {fit: fitTx, rows: txSeries, name: "Ventes dans l'ancien", tx: true},
                   fitPm && {fit: fitPm, rows: permits, name: nomPm, sitadel: true}].filter(Boolean);
// Le meilleur est jugé HORS échantillon, pas sur la période où le décalage a été choisi.
const bestDriver = candidats.length ? candidats.slice().sort((x, y) =>
  (y.fit.r2_oos ?? -Infinity) - (x.fit.r2_oos ?? -Infinity))[0] : null;
```

```js
// La pastille colorée de `kpiCard` suit un SIGNE ; un lien qui ne tient pas n'en a pas :
// il passe en première ligne, sans pastille, et seule une réussite en porte une.
const carte = (titre, f) => ({label: titre,
  value: f ? `${f.lag} mois` : "—",
  delta: f && tient(f) ? `hors échantillon : ${horsEchantillon(f)}` : null,
  subs: f ? [...(tient(f) ? [] : [`hors échantillon : ${horsEchantillon(f)}`]),
             `choisi sur ${f.n_train} mois (ressemblance ${pct0(f.r2_train)}), jugé sur ${f.n_test} mois à partir de ${fmtMonthFR(new Date(f.debut_test))}`,
             f.hasard != null ? `le hasard donnerait ${pct0(f.hasard)} de ressemblance` : "hasard non mesurable sur cet historique"]
          : ["historique commun trop court"]});
display(!mySales ? html`<div class="hm-caption">Chargez un fichier pour lancer la
    comparaison.</div>`
  : !fitTx && !fitPm ? html`<div class="hm-caption">Historique trop court : il faut au moins
      trois ans et demi de mois consécutifs en commun avec les séries de marché.</div>`
  : cardGrid([carte("Ventes dans l'ancien : avance sur vos ventes", fitTx),
              carte(`${METRIQUE_LIB[metric]} : avance sur vos ventes`, fitPm)], kpiCard));
```

```js
// LE VERDICT, en mots. Trois issues : le lien tient ; il ne tient pas hors échantillon ;
// il ne fait pas mieux que le hasard. Plus l'avertissement du bout de grille.
if (bestDriver) {
  const f = bestDriver.fit;
  const ok = tient(f);
  display(html`<p class="hm-enbref">${ok
    ? html`<b>Un lien qui tient.</b> L'évolution de vos ventes suit celle de
      l'indicateur « ${bestDriver.name} » avec <b>${f.lag} mois</b> de retard, et ce lien,
      choisi sur le début de votre historique, ${horsEchantillon(f)} sur la fin, qu'il
      n'avait pas vue.`
    : f.r2_oos != null && f.r2_oos < SEUIL_TIENT
      ? html`<b>Pas de lien exploitable.</b> Sur la période où il a été choisi, le meilleur
        décalage (${f.lag} mois, « ${bestDriver.name} ») ressemble à vos ventes à
        ${pct0(f.r2_train)} ; mais sur la fin de votre historique, qu'il n'a pas vue, il
        ${horsEchantillon(f)}.${f.hasard != null && f.hasard >= f.r2_train ? html` Et le
        hasard produit une ressemblance aussi forte : sur un historique dominé par un seul
        cycle, presque tout se ressemble.` : ""} Ne bâtissez pas de plan sur ce décalage.`
      : html`<b>Pas assez d'historique pour conclure.</b> Le meilleur décalage
        (${f.lag} mois) ne peut pas être vérifié sur une période qu'il n'a pas vue.`}
    ${f.bout_de_grille ? html` <b>Attention :</b> le décalage retenu est le plus long essayé ;
      le vrai pourrait être plus long encore.` : ""}</p>`);
}
```

```js
// Le profil : la ressemblance à CHAQUE décalage, pas seulement au meilleur. Un pic net dit
// un décalage ; un plateau dit qu'aucun ne se distingue. Le trait du hasard dit à partir
// d'où une ressemblance cesse d'être une coïncidence.
if (candidats.length) {
  const rows = candidats.flatMap((c) => c.fit.profil.filter((p) => p.r2 != null)
    .map((p) => ({lag: p.lag, r2: p.r2 * 100, series: c.name})));
  const hasards = candidats.filter((c) => c.fit.hasard != null)
    .map((c) => ({y: c.fit.hasard * 100, series: c.name}));
  const couleurs = [series.blue, series.gold];
  display(cadreGraphique({
    titre: "Ressemblance à chaque décalage, sur la période où il est choisi",
    sousTitre: "en %, évolutions sur un an ; tireté : ce que le hasard produirait (même recherche, indicateur décalé au hasard)",
    source: "vos données, restées dans votre navigateur ; IGEDD, SIT@DEL (SDES)",
    children: Plot.plot({width, height: 280, marginLeft: 48,
      x: {label: "décalage (mois)", ticks: d3.range(0, 19, 3)},
      y: {label: "ressemblance (%)", domain: [0, 100], grid: true},
      color: {domain: candidats.map((c) => c.name), range: couleurs, legend: true},
      marks: [
        Plot.ruleY(hasards, {y: "y", stroke: "series", strokeDasharray: "4,4", strokeOpacity: 0.7}),
        Plot.lineY(rows, {x: "lag", y: "r2", stroke: "series", strokeWidth: 2.2}),
        Plot.dot(rows, {x: "lag", y: "r2", fill: "series", r: 2.5}),
        Plot.tip(rows, Plot.pointer({x: "lag", y: "r2", ...TIP,
          title: (d) => `${d.series}\ndécalage ${d.lag} mois\nressemblance ${nf0.format(d.r2)} %`}))]})
  }));
}
```

```js
// Superposition des ÉVOLUTIONS sur un an : vos ventes et l'indicateur, décalé du nombre de
// mois retenu. Le trait vertical sépare la période où le décalage a été choisi de celle où
// il est jugé.
if (bestDriver) {
  const gs = glissement(cumul12(mySales));
  const dmap = new Map(bestDriver.rows.map((r) => [r.date, r.value]));
  const gdShift = [...glissement(new Map(bestDriver.rows.map((r) => {
    const [y, m] = r.date.split("-").map(Number); return [y * 12 + m - 1, r.value]; }))).entries()]
    .map(([k, v]) => ({date: moisIso(k + bestDriver.fit.lag), value: v * 100}));
  const debut = gs.size ? Math.min(...gs.keys()) : null;
  const nomInd = `${bestDriver.name}, décalé de ${bestDriver.fit.lag} mois`;
  display(multiLine({
    rows: [...[...gs.entries()].map(([k, v]) => ({date: moisIso(k), value: v * 100, series: "Vos ventes"})),
           ...gdShift.filter((r) => debut == null || r.date >= moisIso(debut)).map((r) => ({...r, series: nomInd}))],
    meta: [{name: "Vos ventes", color: series.ink}, {name: nomInd, color: series.blue, dash: true}],
    yLabel: "Évolution sur un an (%)", height: 340, yPct: true, lastLabels: false,
    valueFmt: (v) => `${v > 0 ? "+" : ""}${nf1.format(v)} %`, width,
    splitAt: bestDriver.fit.debut_test ? {date: bestDriver.fit.debut_test, label: "jugé ici, sans l'avoir vu →"} : null,
    filename: "donnees-evolutions-ventes",
    titre: "Vos ventes et l'indicateur, en évolution sur un an",
    dernier: `${dernierPoint(mySales)} (vos ventes)`,
    sousTitre: "Cumul des douze derniers mois comparé à celui d'un an plus tôt",
    source: `vos données, restées dans votre navigateur ; ${bestDriver.sitadel ? "SIT@DEL (SDES)" : "IGEDD"}`
  }));
}
```

## 3. Ce que la prévision nationale implique pour vous

<div class="hm-caption">
Quand vos ventes suivent les ventes de logements anciens et que le lien tient sur la
période qu'il n'a pas vue, le site peut prolonger le raisonnement : les ventes anciennes
déjà publiées, puis sa propre prévision, disent ce que ce lien implique pour vos douze
prochains mois. Seules les ventes anciennes ont une prévision sur ce site ; les permis et
les chantiers n'en ont pas, parce qu'ils n'annoncent pas les mois suivants.
</div>

```js
const projSeries = prevData?.available && prevData.projection?.available
  ? prevData.projection.series.map((r) => ({date: String(r.date).slice(0, 10), value: r.predicted})) : [];
const pont = fitTx && tient(fitTx) ? pontPrevision(fitTx, txSeries, projSeries, mySales) : null;
const signePct = (v) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${nf1.format(Math.abs(v * 100))} %`;
display(!mySales ? html`<div class="hm-caption">Chargez un fichier pour voir ce que la
    prévision implique pour vous.</div>`
  : !fitTx || !tient(fitTx) ? html`<div class="hm-caption">Pas de prolongement possible : le
      lien entre vos ventes et les ventes de logements anciens ne tient pas sur la fin de
      votre historique. Prolonger un lien qui ne tient pas reviendrait à habiller une
      prévision au hasard.</div>`
  : !pont ? html`<div class="hm-caption">L'indicateur n'est ni publié ni projeté assez loin
      pour couvrir vos douze prochains mois.</div>`
  : html`<p class="hm-enbref">Si ce lien se maintient, vos ventes de
      ${fmtMonthFR(new Date(pont.mois_debut))} à ${fmtMonthFR(new Date(pont.mois_fin))}
      seraient d'environ <b>${nf0.format(pont.cumul_prevu)}</b>, soit
      <b>${signePct(pont.croissance)}</b> par rapport aux douze mois précédents
      (${nf0.format(pont.cumul_actuel)}).</p>
      <p class="hm-caption">Ce chiffre applique le lien mesuré à l'évolution des ventes de
      logements anciens en ${fmtMonthFR(new Date(pont.source))}, ${pont.source_projetee
        ? html`<b>projetée</b> par le site : il hérite donc de l'incertitude de la
          <a href="/previsions">prévision nationale</a>, en plus de celle du lien.`
        : html`<b>déjà publiée</b> : il ne dépend d'aucune prévision, seulement du lien.`}
      Unités : celles de votre fichier.</p>`);
```

```js
if (mySales) display(html`<div style="margin-top:1.2rem">
  ${Inputs.button("Oublier mes ventes (efface le stockage local)", {reduce: () => {
    try { localStorage.removeItem(CLE_VENTES); } catch { /* privé */ }
    location.reload();
  }})}
</div>`);
```
