---
title: Méthode de la prévision
toc: true
---

```js
import {multiLine, cardGrid, kpiCard, legendStatic, withCsvExport, filterYears, cadreGraphique, dernierPoint, nf0, nf1, fmtMonthFR, jourFR, Plot, TIP, d3, svg} from "./components/hm.js";
import {series, donnees, ui, delta} from "./components/theme.js";
import {periodFilter} from "./components/period.js";
import {computeScenario} from "./components/api.js";
```

```js
// Le modèle est réajusté chaque semaine par web_export.py (via api.engine, sans Flask —
// voir docs/journal/03-api-http.md) et publié ici comme les cinq premières pages : plus de
// serveur à joindre pour un visiteur. Ce qui restait interactif sans recalcul serveur l'est
// resté : la courbe de sensibilité est pré-calculée pour les 3 prédicteurs (le curseur ne
// fait plus qu'y lire un point), et le panneau de scénarios applique en JS la même formule
// fermée que `forecast.scenario` (voir computeScenario, components/api.js) — huit
// multiplications, pas de quoi justifier un aller-retour réseau.
const data = await FileAttachment("./data/previsions.json").json();
const R = data.available ? data.rate : null;
const T = data.available ? data.transactions : null;
const P = data.available ? data.projection : null;
const V = data.available ? data.verdict : null;
const VF = V?.fin_annee ?? V;   // l'échéance des titres du site
const B = data.available ? data.benchmark : null;
const BB = data.available ? (data.benchmark_bpce ?? null) : null;
const RG = data.available ? (data.regime ?? null) : null;
const B2 = data.available ? data.benchmark_taux : null;
const pct2 = (v) => `${v.toFixed(2).replace(".", ",")}\u00a0%`;
const pct = (v) => nf1.format(v * 100) + " %";
// La comparaison des modèles vit dans archive.json (page « Le modèle face au réel ») ;
// cette page n'en lit que la phrase de statut. Elle était sur la page Prévision, trop
// technique pour une page grand public.
const CMP = (await FileAttachment("./data/archive.json").json()).comparaison ?? null;
const moisIso = (iso) => fmtMonthFR(new Date(String(iso).slice(0, 10) + "T00:00:00Z"));
const plusMois = (iso, n) => {
  const t = new Date(String(iso).slice(0, 10) + "T00:00:00Z");
  t.setUTCMonth(t.getUTCMonth() + n);
  return t;
};
const dernierMois = data.available ? data.health.transactions_last_month : null;
// « 75 % » se dit « 3 fois sur 4 » quand la fraction simple tombe juste (à 2 points près).
function frequence(p) {
  for (const d of [2, 3, 4, 5, 10]) {
    const n = Math.round(p * d);
    if (n > 0 && n < d && Math.abs(n / d - p) <= 0.02) return `${n} fois sur ${d}`;
  }
  return `${nf0.format(p * 100)} % du temps`;
}
// Le régime de taux courant, comparé à la moyenne SUR LA MÊME BASE : le bon sens à
// l'horizon du verdict, et l'erreur évitée tous horizons. Partagé par la phrase-clé de la
// section 4 et par l'encadré du régime, pour qu'ils ne puissent pas se contredire.
function lectureRegime() {
  if (!RG || !V) return null;
  const dir = RG.direction_horizon ?? RG.direction;
  const dirTous = RG.direction_horizon_tous ?? V.reliability?.direction ?? null;
  const ecarts = [dirTous == null ? 0 : (dir - dirTous) * 100,
                  RG.skill_pct_tous == null ? 0 : RG.skill_pct - RG.skill_pct_tous];
  return ecarts.every((e) => e >= 1) ? "plus favorable que d'habitude"
    : ecarts.every((e) => e <= -1) ? "moins favorable que d'habitude"
    : "proche de la moyenne";
}
```

```js
// La frise de période, comme sur les autres onglets. Elle ne rogne que l'AFFICHAGE de
// l'historique : rien n'est recalculé, le modèle reste ajusté sur toute la profondeur
// disponible — un modèle réestimé au gré d'un curseur ne serait plus celui que l'archive
// des prévisions passées a jugé.
const periode = Generators.input(periodFilter({
  min: data.period.min, max: data.period.max,
  defaut: [data.period.max - 9, data.period.max], memoire: false,
  note: "Rogne l'historique affiché. Les projections, postérieures au dernier mois publié, restent visibles.",
}));
```

```js
// Deux façons de rogner, et la distinction n'est pas cosmétique. `histo` applique la frise
// entière aux séries observées. `depuis` n'applique QUE la borne basse, et sert aux séries
// PROJETÉES : elles sont postérieures au dernier mois publié, donc au maximum de la frise,
// et la borne haute les ferait disparaître dès qu'on touche au curseur — c'est-à-dire
// masquer la prévision sur une page de prévision.
const histo = (rows, field = "date") => filterYears(rows, periode, field);
const depuis = (rows, field = "date") => {
  const lo = Math.min(periode[0], periode[1]);
  return rows.filter((r) => +String(r[field]).slice(0, 4) >= lo);
};
```

```js
// Le pictogramme de la page (charte d'illustration, journal 05) : décoratif.
import {picto} from "./components/hm.js";
display(picto("previsions", {taille: 64, classe: "hm-picto hm-picto-tete hm-picto-page"}));
```

# Méthode de la prévision

<!--
  CHAPEAU STATIQUE, rendu au build — voir CLAUDE.md, « Texte statique : aucun chiffre, aucun état ».
  Maquette « Quatre pages plus directes », validée le 2026-12-14 (journal 05) : une première
  partie courte — les étapes et le schéma du modèle, sa fiabilité face à la prévision naïve,
  d'où vient la prévision en cours, cinq idées écartées — puis TOUT le détail d'avant, replié
  sous « Le détail, équation par équation » (il s'ouvre seul quand un lien vise une de ses
  sections). Page créée le 2026-10-17 en scindant /previsions.
-->

<div class="hm-page-une" hidden></div>

<p class="hm-une hm-une--long">Trois indicateurs suffisent à prévoir les ventes anciennes : le crédit, les intentions d'achat et le chômage.</p>

<p class="hm-lead-court">Cette page explique comment est fabriquée la <a href="/previsions">prévision des
ventes de logements anciens</a>, et jusqu'où s'y fier. Deux étages : le prix du crédit, puis les
ventes. Le modèle est rejoué sur le passé, sur des données qu'il n'a pas vues, comparé au réel et
publié avec ses erreurs, et avec les idées essayées puis écartées.</p>

```js
// --- Les données du schéma : les vraies séries depuis 2019 --------------------------------
const macro = await FileAttachment("./data/macro.json").json();
const synth = await FileAttachment("./data/synthese.json").json();
```

```js
// LE MODÈLE EN UN SCHÉMA (maquette du 2026-12-14) : quatre entrées avec leur valeur du mois
// et leur tendance depuis 2019, les deux étages numérotés comme les étapes, les délais
// mesurés sur les liens, la sortie avec sa prévision. Tout vient des JSON publiés.
function schemaModele() {
  const T0 = new Date("2019-01-01");
  const serie = (rows, k = "value") => rows.filter((d) => new Date(d.date) >= T0).map((d) => [new Date(d.date), d[k]]);
  const taux = (nom) => serie(macro.rates.rows.filter((r) => r.series.startsWith(nom)));
  const ls = data.lag_sensitivity ?? {};
  const moy6 = (pts) => pts.map(([d], i) => [d, d3.mean(pts.slice(Math.max(0, i - 5), i + 1), (p) => p[1])]);
  const E = {
    oat: {lab: "Taux de l'État à 10 ans", pts: taux("OAT 10"), fmt: (v) => `${nf1.format(v)} %`, gris: true},
    credit: {lab: "Crédit immobilier", pts: taux("Taux Cr"), fmt: (v) => `${v.toFixed(2).replace(".", ",")} %`},
    intent: {lab: "Intentions d'achat (solde)", pts: moy6(serie(ls.intentions?.predictor_series ?? [])),
             brut: serie(ls.intentions?.predictor_series ?? []), fmt: (v) => (v < 0 ? "−" : "") + nf0.format(Math.abs(v))},
    chom: {lab: "Chômage", pts: serie(ls.unemployment?.predictor_series ?? macro.chomage), fmt: (v) => `${nf1.format(v)} %`},
  };
  // Charte d'illustration (2026-12-14) : cartes sur papier à liseré fin, intitulés en
  // petites capitales, étapes en chiffres serif dans un anneau, délais en italique.
  const CARTE_FOND = "#FFFDF8";
  const CW = 170, CH = 74, Y = {oat: 0, credit: 118, intent: 214, chom: 310};
  const mini = (pts, x, y, w, h, col) => {
    if (!pts.length) return svg``;
    const xs = d3.scaleTime(d3.extent(pts, (p) => p[0]), [x, x + w]);
    const ys = d3.scaleLinear(d3.extent(pts, (p) => p[1]), [y + h, y]).nice();
    const der = pts.at(-1);
    return svg`<path d="${d3.line().x((p) => xs(p[0])).y((p) => ys(p[1]))(pts)}" fill="none" stroke="${col}" stroke-width="1.1" stroke-linejoin="round"></path>
      <circle cx="${xs(der[0])}" cy="${ys(der[1])}" r="2.2" fill="${col}"></circle>`;
  };
  const carte = (k) => {
    const e = E[k], y = Y[k], col = e.gris ? donnees.comparaison : donnees.realise;
    const der = (e.brut ?? e.pts).at(-1);
    return svg`<rect x="0.5" y="${y + 0.5}" width="${CW - 1}" height="${CH - 1}" rx="6" fill="${CARTE_FOND}" stroke="${ui.papierBord}"></rect>
      <text x="14" y="${y + 21}" font-size="9.5" font-weight="600" letter-spacing="0.06em" fill="${ui.subtle}">${e.lab.toUpperCase()}</text>
      <text x="14" y="${y + 56}" font-size="22" class="hm-serif-svg" fill="${donnees.realise}">${der ? e.fmt(der[1]) : "—"}</text>
      ${mini(e.pts, CW - 78, y + 34, 62, 28, col)}`;
  };
  const delai = (k) => (k ? `${k} mois` : "sans délai");
  const NX = 232, NY = Y.intent + CH / 2;
  const liens = [["credit", T.lags.kr], ["intent", T.lags.ki], ["chom", T.lags.kc]].map(([k, lag]) => {
    const y = Y[k] + CH / 2;
    return svg`<path d="M${CW} ${y} C ${CW + 34} ${y}, ${NX - 40} ${NY}, ${NX - 11} ${NY}" fill="none" stroke="${donnees.realise}" stroke-width="0.9"></path>
      <text x="${CW + 6}" y="${y + (k === "chom" ? 16 : -7)}" font-size="11.5" font-style="italic" class="hm-serif-svg" fill="${ui.subtle}">${delai(lag)}</text>`;
  });
  // La sortie : ventes sur 12 mois depuis 2019, puis la prévision et sa fourchette.
  const OX = 278, OY = Y.credit, OW = 202, OH = Y.chom + CH - Y.credit;
  const ventes = synth.chart.rows.filter((r) => r.key === "transactions" && r.level_k != null && new Date(r.date) >= T0)
    .map((r) => [new Date(r.date), r.level_k]);
  // Jusqu'à l'échéance des titres du site (verdict.fin_annee), comme les autres courbes.
  const tr = (data.projection?.series ?? []).filter((p) => p.date.slice(0, 10) <= VF.target_date)
    .map((p) => [new Date(p.date), p.predicted / 1000, p.lo / 1000, p.hi / 1000]);
  let sortie = svg``;
  if (ventes.length && tr.length) {
    const der = ventes.at(-1), fin = tr.at(-1);
    const cx = OX + 16, cy = OY + 108, cw = OW - 32, ch = OH - 140;
    const xs = d3.scaleTime([T0, fin[0]], [cx, cx + cw]);
    const ys = d3.scaleLinear([d3.min([...ventes.map((p) => p[1]), ...tr.map((p) => p[2])]),
                               d3.max([...ventes.map((p) => p[1]), ...tr.map((p) => p[3])])], [cy + ch, cy]).nice();
    const bande = [[der[0], der[1], der[1]], ...tr.map((p) => [p[0], p[2], p[3]])];
    const k = (v) => `${nf0.format(v)} k`;
    sortie = svg`<text x="${OX + 16}" y="${OY + 24}" font-size="9.5" font-weight="600" letter-spacing="0.06em" fill="${ui.subtle}">VENTES DE LOGEMENTS ANCIENS</text>
      <text x="${OX + 16}" y="${OY + 60}" font-size="30" class="hm-serif-svg" fill="${donnees.realise}">${k(der[1])}</text>
      <text x="${OX + 16}" y="${OY + 86}" font-size="15" class="hm-serif-svg" font-style="italic" fill="${donnees.prevision}">→ ${k(fin[1])} ${/^fin /.test(VF.target_month) ? "" : "en "}${VF.target_month}</text>
      <path d="${d3.area().x((p) => xs(p[0])).y0((p) => ys(p[1])).y1((p) => ys(p[2]))(bande)}" fill="${donnees.fourchette}" opacity="0.14"></path>
      <path d="${d3.line().x((p) => xs(p[0])).y((p) => ys(p[1]))(ventes)}" fill="none" stroke="${donnees.realise}" stroke-width="1.4" stroke-linejoin="round"></path>
      <path d="${d3.line().x((p) => xs(p[0])).y((p) => ys(p[1]))([der, ...tr])}" fill="none" stroke="${donnees.prevision}" stroke-width="1.4" stroke-dasharray="4 3"></path>
      <circle cx="${xs(fin[0])}" cy="${ys(fin[1])}" r="3.5" fill="${CARTE_FOND}" stroke="${donnees.prevision}" stroke-width="1.25"></circle>
      <text x="${cx}" y="${cy + ch + 18}" font-size="11" fill="${ui.subtle}">${T0.getUTCFullYear()}</text>
      <text x="${cx + cw}" y="${cy + ch + 18}" font-size="11" fill="${ui.subtle}" text-anchor="end">${fin[0].getUTCFullYear()}</text>`;
  }
  return html`<figure class="hm-schema-flux">
    <svg viewBox="-2 -2 484 390" role="img" aria-label=${`Schéma du modèle : le taux de l'État conduit le crédit immobilier avec ${delai(R.lag)} de délai ; le crédit, les intentions d'achat et le chômage conduisent les ventes de logements anciens, avec ${delai(T.lags.kr)}, ${delai(T.lags.ki)} et ${delai(T.lags.kc)} de délai.`}>
      <defs><marker id="hm-fleche" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto"><path d="M1 1 L7 4 L1 7" fill="none" stroke="${donnees.realise}" stroke-width="1.1"></path></marker></defs>
      ${["oat", "credit", "intent", "chom"].map(carte)}
      <line x1="${CW / 2}" y1="${CH}" x2="${CW / 2}" y2="${Y.credit - 3}" stroke="${donnees.realise}" stroke-width="0.9" marker-end="url(#hm-fleche)"></line>
      <circle cx="${CW / 2}" cy="${(CH + Y.credit) / 2}" r="10" fill="${ui.papier}" stroke="${donnees.realise}" stroke-width="0.9"></circle>
      <text x="${CW / 2}" y="${(CH + Y.credit) / 2 + 4.5}" font-size="13" class="hm-serif-svg" fill="${donnees.realise}" text-anchor="middle">1</text>
      <text x="${CW / 2 + 17}" y="${(CH + Y.credit) / 2 + 4}" font-size="12" font-style="italic" class="hm-serif-svg" fill="${ui.subtle}">${delai(R.lag)} plus tard</text>
      ${liens}
      <circle cx="${NX}" cy="${NY}" r="11" fill="${ui.papier}" stroke="${donnees.realise}" stroke-width="0.9"></circle>
      <text x="${NX}" y="${NY + 4.5}" font-size="13" class="hm-serif-svg" fill="${donnees.realise}" text-anchor="middle">2</text>
      <line x1="${NX + 11}" y1="${NY}" x2="${OX - 3}" y2="${NY}" stroke="${donnees.realise}" stroke-width="0.9" marker-end="url(#hm-fleche)"></line>
      <rect x="${OX}" y="${OY}" width="${OW}" height="${OH}" rx="8" fill="${CARTE_FOND}" stroke="${donnees.realise}" stroke-width="1"></rect>
      ${sortie}
    </svg>
    <figcaption>Les vraies séries depuis ${T0.getUTCFullYear()} · les délais sont ceux que le modèle a mesurés</figcaption>
  </figure>`;
}
```

```js
// Les étapes, dépliables ; la deuxième est ouverte. Chiffres lus dans previsions.json.
const etape = (n, titre, sous, texte, ouvert = false) => html`<details class="hm-etape" open=${ouvert}>
  <summary><span class="hm-etape-titre">${n}. ${titre}</span><span class="hm-etape-sous">${sous}</span></summary>
  <p>${texte}</p></details>`;
if (R && T && V) display(html`<section class="hm-methode-tete">
  <div class="hm-etapes">
    ${etape(1, "Le crédit", `suit l'OAT avec ${R.lag} mois de retard`,
      `Le taux du crédit immobilier suit celui des emprunts de l'État à 10 ans, avec le délai que les banques mettent à le répercuter (${R.lag} mois, mesuré). Les OAT déjà publiées disent donc où ira le crédit dans les mois qui viennent.`)}
    ${etape(2, "Les ventes", "crédit, intentions d'achat, chômage",
      `Les ventes sont reliées à trois indicateurs, chacun avec son délai mesuré : le crédit (${T.lags.kr} mois), les intentions d'achat des ménages (${T.lags.ki} mois) et le chômage (${T.lags.kc ? `${T.lags.kc} mois` : "sans délai"}).`, true)}
    ${etape(3, "La projection", "part du dernier chiffre",
      "La projection part du dernier chiffre de ventes publié, puis rejoint peu à peu l'équation. Au-delà des derniers chiffres publiés, chaque indicateur est maintenu à sa dernière valeur : l'hypothèse la plus simple, et la seule qui n'invente rien.")}
    ${etape(4, "Jusqu'où se fier", `rejoué depuis ${String(data.health?.backfill_start ?? "2009").slice(0, 4)}`,
      "Le modèle est rejoué sur le passé comme si l'on était à chaque date, avec les seules données connues ce jour-là, puis comparé au réel et à une prévision naïve qui recopie le dernier chiffre.")}
  </div>
  ${schemaModele()}
</section>`);
```

```js
// Il bat la prévision naïve… : le titre se lit sur les plages d'horizon publiées.
const HB = data.horizon_blocks ?? [];
function titreFiabilite(hb) {
  const gagne = hb.map((b) => b.mape < b.naive_mape);
  if (gagne.every(Boolean)) return "Il bat la prévision naïve à tous les horizons.";
  if (!gagne.some(Boolean)) return "Il ne bat la prévision naïve à aucun horizon.";
  const i = gagne.findIndex((g, j) => gagne.slice(j).every(Boolean));
  return i > 0 ? `Il bat la prévision naïve au-delà de ${hb[i - 1].bloc.split("-")[1]} mois.`
               : `Il bat la prévision naïve sur ${gagne.filter(Boolean).length} plages d'horizon sur ${hb.length}.`;
}
if (HB.length) {
  const mx = d3.max(HB, (b) => Math.max(b.mape, b.naive_mape));
  display(html`<section class="hm-ecran hm-ecran--bordure">
    <div><h2 class="hm-ecran-titre">${titreFiabilite(HB)}</h2>
      <p>Erreur moyenne des prévisions rejouées depuis ${String(data.health?.backfill_start ?? "2009").slice(0, 4)}, selon la distance au mois visé. En brique, le modèle ; en gris, une prévision qui recopie le dernier chiffre.</p>
      <a class="hm-lien-fort" href="/previsions-passees">Le modèle face au réel →</a></div>
    <div class="hm-fiab">${HB.map((b) => html`<div class="hm-fiab-ligne">
      <span class="hm-fiab-nom">${b.bloc} mois</span>
      <span class="hm-fiab-piste"><span style=${`width:${(b.mape / mx * 100).toFixed(1)}%;background:${donnees.prevision}`}></span></span>
      <b>${nf1.format(b.mape)} %</b>
      <span class="hm-fiab-piste"><span style=${`width:${(b.naive_mape / mx * 100).toFixed(1)}%;background:${donnees.comparaison}`}></span></span>
      <span class="hm-fiab-naive">${nf1.format(b.naive_mape)} %</span></div>`)}</div>
  </section>`);
}
```

```js
// D'où vient la prévision en cours : la phrase générée du verdict (deux_lectures), à
// l'échéance des titres du site.
if (VF?.deux_lectures && VF.direction !== "stable") {
  const chiffre = `${VF.change_pct < 0 ? "−" : "+"}${nf0.format(Math.abs(VF.change_pct))} %`;
  display(html`<section class="hm-ecran hm-ecran--bordure">
    <div><h2 class="hm-ecran-titre">D'où vient le ${chiffre} actuel</h2></div>
    <p class="hm-ecran-texte">${VF.deux_lectures}</p>
  </section>`);
}
```

```js
// Essayé, puis écarté : cinq des idées refusées (reperes.REFUTATIONS), puis le lien vers toutes.
const REFS = data.refutations ?? [];
if (REFS.length) display(html`<section class="hm-ecran hm-ecran--bordure">
  <div><h2 class="hm-ecran-titre">Essayé, puis écarté</h2>
    <p>${REFS.length} idées mesurées et refusées, toutes publiées.</p></div>
  <div><ul class="hm-liste-sobre">${REFS.slice(0, 5).map((r) => html`<li>${r.titre}</li>`)}</ul>
    <a class="hm-lien-fort" href="#ce-qu-on-a-essaye-et-qui-ne-marche-pas">Les ${REFS.length} idées et leurs mesures →</a></div>
</section>`);
```

```js
// Le détail s'ouvre seul quand l'adresse vise une de ses sections (liens d'autres pages,
// sommaire de la page) : un lien vers une section repliée ne mènerait sinon nulle part.
{
  const ouvrir = () => {
    const id = decodeURIComponent(location.hash.slice(1));
    const cible = id ? document.getElementById(id) : null;
    const repli = cible?.closest("details.hm-detail");
    if (repli && !repli.open) { repli.open = true; requestAnimationFrame(() => cible.scrollIntoView()); }
  };
  ouvrir();
  addEventListener("hashchange", ouvrir);
  invalidation.then(() => removeEventListener("hashchange", ouvrir));
}
```

<details class="hm-detail" id="le-detail">
<summary><span class="t">Le détail, équation par équation</span><span class="d">Délais, coefficients, recalage, contrôles et les idées écartées : tout le reste de la page.</span></summary>

<details class="hm-howto">
  <summary>Les mots de cette page</summary>
  <div class="hm-caption">

**Horizon.** Le nombre de mois qui séparent le dernier chiffre publié du mois prévu. Les
ventes paraissent avec quelques mois de retard : un horizon de huit mois peut donc viser un
mois situé six mois devant vous.

**Prévision naïve.** La prévision la plus simple possible, qui recopie le dernier chiffre
connu : « le marché restera où il est ». C'est la référence que le modèle doit battre pour
mériter d'être publié.

**Erreur évitée.** La part de l'erreur de la prévision naïve que le modèle évite. Positive,
le modèle fait mieux ; négative, il fait moins bien.

**Bon sens.** La part des prévisions qui ont annoncé le bon sens du marché, hausse ou
baisse, par rapport au dernier chiffre connu.

**Rétro-simulation, millésime.** On rejoue le modèle comme si l'on était à une date
passée, en ne lui donnant que les données connues ce jour-là ; chaque date de départ est un
millésime. On compare ensuite à ce qui s'est réellement passé.

**Recalage.** La correction qui fait partir la projection du dernier chiffre observé
plutôt que du niveau que l'équation reconstruit.

**Fourchette probable.** La zone où sont tombées huit réalisations sur dix lors des
prévisions passées faites à la même distance.

  </div>
</details>

<details class="hm-howto">
  <summary>Le report à plat des indicateurs, et pourquoi ni le neuf ni la rénovation</summary>
  <div class="hm-caption">

**Le report à plat des indicateurs.** Chacun n'est publié que jusqu'à un certain mois ;
au-delà, la projection le maintient à sa dernière valeur connue. C'est l'hypothèse la plus
simple, et la seule qui n'invente rien — la substituer par les anticipations de marché a été
mesuré, puis écarté (voir la dernière section). Les trois ne s'épuisent pas ensemble : celui
qui a le plus long décalage nourrit encore la trajectoire bien après que les autres sont
figés, et la page publie pour chacun jusqu'à quel mois il reste une valeur réellement
observée.

**Pourquoi ni le neuf ni la rénovation.** Le lien entre les permis de construire et les
mises en chantier a été mesuré puis écarté faute d'avance réelle, et aucune série de volume
publiée ne permet aujourd'hui de modéliser la rénovation. Le marché de l'ancien décrit la
santé de la demande de logement en général : c'est à ce titre qu'il éclaire les autres, pas
comme un substitut.

**Les prévisions déjà publiées** sont archivées et confrontées au réel sur leur propre page,
horizon par horizon et épisode par épisode.

  </div>
</details>

```js
if (data.available) display(html`<div class="hm-caption">Dernier chiffre publié :
    ${moisIso(dernierMois)} · l'illustration hors échantillon de la section 2 est entraînée
    jusqu'en ${moisIso(data.health.forecast_split)}.</div>`);
else display(html`<div class="hm-api-offline">
  <div class="hm-api-offline-title">Modèle non calibré à la dernière publication</div>
  <p>${data.reason}</p>
  <p>En attendant, <a href="/synthese">la synthèse du marché</a> et les pages de détail
  restent complètes.</p>
</div>`);
```

<div id="hm-period-slot"></div>

## 1. Le taux de crédit : ce que l'OAT 10 ans détermine d'avance

```js
// EN BREF — chaque section de cette page ouvre sur la phrase à retenir ; le détail suit
// pour qui veut vérifier. La page faisait près de dix écrans sans un seul résumé.
if (R) {
  const derObs = R.series.filter((r) => r.observed != null).at(-1);
  const derProj = R.projected?.at(-1);
  display(html`<p class="hm-enbref">En bref : le taux du crédit suit les taux d'emprunt de
    l'État à 10 ans avec environ ${R.lag} mois de retard, et en répercute à peu près
    ${nf0.format(R.coefficients.oat * 100)} %.${derProj && derObs ? html` Les taux déjà publiés
    fixent donc le taux du crédit jusqu'en ${moisIso(derProj.date)} : environ
    ${nf1.format(derProj.rate)} %, contre ${nf1.format(derObs.observed)} % en
    ${moisIso(derObs.date)}.` : ""}</p>`);
}
```

Le crédit immobilier français est à taux fixe, et les banques publient des barèmes qu'elles
lissent : leur réaction aux taux de marché n'est pas immédiate. Le modèle **mesure ce délai**
au lieu de le supposer — et c'est ce qui lui donne son intérêt, puisque les taux de marché
déjà publiés déterminent alors le taux de crédit des mois à venir.

```js
// LÉGENDE STATIQUE. Le graphique porte trois courbes dont deux se ressemblent beaucoup, et
// les étiquettes de fin de ligne donnaient la valeur sans jamais dire l'identité : rien
// n'indiquait laquelle était l'observé. Statique et non cliquable, contrairement aux
// légendes de « Marché du neuf » : à trois séries dont une projection, masquer l'une ne
// sert à rien — la comparaison EST le propos de ce graphique.
const legendeTaux = R ? [
  {name: "Taux réellement pratiqué", color: donnees.realise},
  {name: `Sortie brute du modèle (OAT décalée de ${R.lag} mois)`,
   color: series.blue, dash: true},
  ...(R.projected.length
      ? [{name: "Ce que nous publions : brut recalé sur le dernier taux connu",
          color: donnees.prevision, dash: true}]
      : []),
  ...(B2 ? [{name: `Anticipation ${B2.source} (${B2.horizon})`, color: series.violet}] : []),
] : [];
```

```js
const tauxPlot = (w) => {
  // La courbe BRUTE est tracée d'un seul tenant, ajustement puis mois à venir. Elle
  // s'arrêtait auparavant au dernier mois observé et la projection repartait 0,5 pt plus
  // bas, sans que rien n'explique le saut : deux fragments du MÊME modèle, calculés sur des
  // bases différentes, que personne ne pouvait interpréter. Continue, elle rend l'écart
  // avec la courbe publiée lisible — cet écart EST le biais de niveau qu'on corrige.
  // `publie` est transporté jusqu'ici, sans quoi la vignette de survol ne peut pas montrer
  // la valeur verte : les mois projetés ne portaient que la sortie brute, et le lecteur
  // survolait la courbe publiée sans jamais pouvoir en lire le chiffre.
  const rows = histo(R.series).concat(
    depuis(R.projected).map((d) => ({date: d.date, observed: null,
                                     modelled: d.modelled, publie: d.rate})));
  const proj = depuis(R.projected).map((d) => ({date: d.date, value: d.rate}));
  return cadreGraphique({
    titre: "Taux du crédit habitat : observé, modélisé et publié",
    sousTitre: "Taux moyen toutes durées, en % · France",
    dernier: `${dernierPoint(histo(R.series), {value: "observed"})} (observé)`,
    legende: legendStatic(legendeTaux),
    source: "BCE (taux des nouveaux crédits à l'habitat, OAT 10 ans) ; modèle du site",
    children: withCsvExport(Plot.plot({
    width: w, height: 300, marginLeft: 54, marginRight: 78, marginBottom: 34,
    x: {type: "utc", label: null},
    y: {label: "Taux (%)", grid: true, zero: false, tickFormat: (v) => nf1.format(v) + " %"},
    marks: [
      Plot.lineY(rows, {x: (d) => new Date(d.date), y: "modelled", stroke: series.blue,
                        strokeWidth: 2, strokeDasharray: "6 4"}),
      Plot.lineY(rows, {x: (d) => new Date(d.date), y: "observed", stroke: donnees.realise,
                        strokeWidth: 2}),
      proj.length ? Plot.lineY(proj, {x: (d) => new Date(d.date), y: "value",
                                      stroke: donnees.prevision, strokeWidth: 2,
                                      strokeDasharray: "3 3"}) : null,
      proj.length ? Plot.dot(proj.slice(-1), {x: (d) => new Date(d.date), y: "value",
                                              fill: donnees.prevision, r: 4.5, stroke: "white",
                                              strokeWidth: 2}) : null,
      proj.length ? Plot.text(proj.slice(-1), {x: (d) => new Date(d.date), y: "value",
                    text: (d) => " " + nf1.format(d.value) + " %", fill: donnees.prevision,
                    textAnchor: "start", dx: 6, dy: -10, fontWeight: 400}) : null,
      // LE REPÈRE ANALYSTE, posé à sa date. Un point isolé et non un prolongement de
      // courbe : son horizon (fin 2027) est bien au-delà du dernier mois que nos taux de
      // marché publiés déterminent (janvier 2027), et tracer un trait entre les deux
      // suggérerait une trajectoire que ni eux ni nous ne publions. L'espace vide entre le
      // dernier point vert et ce repère EST l'information — il montre que les deux
      // prévisions ne portent pas sur le même moment.
      B2 && depuis([B2]).length ? Plot.dot([B2], {x: (d) => new Date(d.date), y: "valeur",
                    fill: series.violet, r: 5, stroke: "white", strokeWidth: 2}) : null,
      B2 && depuis([B2]).length ? Plot.text([B2], {x: (d) => new Date(d.date), y: "valeur",
                    text: (d) => pct2(d.valeur), fill: series.violet,
                    dy: -12, fontWeight: 400}) : null,
      // L'étiquette de fin du RÉEL doit viser le dernier mois RÉELLEMENT observé, pas la
      // dernière ligne : depuis que la courbe brute se prolonge, les derniers points ont
      // un `observed` nul et l'étiquette se serait affichée « NaN % » dans le vide.
      Plot.text(histo(R.series).slice(-1), {x: (d) => new Date(d.date), y: "observed",
                text: (d) => " " + nf1.format(d.observed) + " %", fill: donnees.realise,
                textAnchor: "start", dx: 6, dy: 12, fontWeight: 400}),
      Plot.crosshairX(rows, {x: (d) => new Date(d.date), y: "modelled", color: ui.subtle}),
      Plot.tip(rows, Plot.pointerX({
        x: (d) => new Date(d.date), y: "modelled", ...TIP,
        title: (d) => [
          fmtMonthFR(new Date(d.date)),
          d.observed == null
            ? "Taux pratiqué : pas encore publié"
            : `Taux pratiqué : ${nf1.format(d.observed)} %`,
          `Modèle brut (marché décalé de ${R.lag} mois) : ${nf1.format(d.modelled)} %`,
          // La valeur recalée n'existe que sur les mois projetés : sur l'historique c'est
          // le taux pratiqué lui-même qui sert d'ancrage, l'afficher n'aurait pas de sens.
          // L'écart corrigé est donc rappelé là, et là seulement, où il se lit.
          ...(d.publie == null ? [] : [
            `Ce que nous publions : ${nf1.format(d.publie)} %`,
            `Écart corrigé : ${nf1.format(d.modelled - d.publie)} pt`,
          ]),
        ].join("\n"),
      })),
      // Le repère analyste a SA propre vignette : il n'appartient à aucune des séries
      // mensuelles, donc le pointeur en X du graphique ne l'atteindrait jamais.
      B2 && depuis([B2]).length ? Plot.tip([B2], Plot.pointer({
        x: (d) => new Date(d.date), y: "valeur", ...TIP,
        title: (d) => [
          d.source,
          `Anticipation : ${pct2(d.valeur)}, ${d.horizon}`,
          `Publié le ${jourFR(d.publie_le)}`,
          "Mesure différente de la courbe : voir le texte dessous.",
        ].join("\n"),
      })) : null,
    ].filter(Boolean),
  }), rows, "previsions-modele-taux")});
};
```

```js
if (R) display(html`<div class="hm-panels">
  <div>${resize((w) => tauxPlot(w))}</div>
  <div>
    ${cardGrid([
      // Cette carte est le RÉSULTAT de l'étage 1, pas un sous-produit : c'est le seul
      // chiffre prospectif du site qui ne repose sur aucune hypothèse. Les taux de marché
      // déjà parus déterminent le barème des banques `R.lag` mois plus tard, donc autant
      // de mois de taux de crédit sont écrits d'avance. À comparer aux ZÉRO mois assurés
      // de la projection de transactions. Elle passait après les deux cartes techniques.
      ...(R.projected && R.projected.length ? [{
        label: "Taux de crédit déjà déterminé",
        value: `${R.projected.length} mois`,
        subs: ["par des taux de marché déjà publiés — aucune hypothèse",
               `jusqu'à ${fmtMonthFR(new Date(R.projected[R.projected.length - 1].date))}`]
      }] : []),
      {label: "Délai de répercussion", value: `${R.lag} mois`,
       subs: ["entre le marché et le barème des banques"]},
      {label: "Part du mouvement répercutée",
       value: nf0.format(R.coefficients.marche * 100) + " %",
       subs: ["par point de taux de marché"]},
    ], kpiCard)}
    <div class="hm-caption" style="margin-top:0.6rem">
      <b>Un point de taux de marché en plus ⇒ environ
      +${nf1.format(R.coefficients.marche)} pt de taux de crédit, atteint en
      ${R.lag} mois.</b><br>
      <span style="color:${ui.subtle}">Source : BCE.</span>
    </div>
  </div>
</div>`);
```

```js
// COMMENT LIRE CE GRAPHIQUE. Il portait trois courbes sans dire ce que chacune est, et
// deux d'entre elles sortaient du MÊME modèle sur des bases différentes : la reconstitution
// brute s'arrêtait au dernier mois observé, la projection repartait 0,5 pt plus bas. Le
// lecteur voyait un saut inexpliqué. Les deux formant maintenant une lecture cohérente, il
// reste à dire laquelle sert à quoi — sans quoi l'écart entre elles reste énigmatique.
if (R && R.projected.length) display(html`<div class="hm-note">
  <p><strong>Comment lire ces trois courbes.</strong></p>
  <ul>
    <li><b style="color:${donnees.realise}">Le taux réellement pratiqué</b> — le taux moyen
    des nouveaux crédits à l'habitat en France, publié par la BCE. Il s'arrête à
    ${fmtMonthFR(new Date(R.series[R.series.length - 1].date))}, dernier mois publié.</li>
    <li><b style="color:${series.blue}">La sortie brute du modèle</b> — ce que la formule
    donne à partir des taux de marché d'il y a ${R.lag} mois. Elle continue au-delà du
    réel, puisque ces taux de marché-là sont déjà connus. Elle est plus nerveuse que le
    réel : les marchés bougent chaque jour, les barèmes bancaires par paliers.</li>
    <li><b style="color:${donnees.prevision}">Ce que nous publions</b> — la même sortie brute,
    recalée sur le dernier taux réellement pratiqué.</li>
  </ul>
  <p>L'écart entre la courbe bleue et la verte, aujourd'hui
  <b>${nf1.format(R.projected[0].modelled - R.projected[0].rate)} point</b>, n'est pas une
  erreur : c'est la part du mouvement des marchés que les banques ne répercutent pas. Le
  modèle sur-prédit systématiquement le niveau, donc seules ses <i>variations</i> sont
  fiables — et c'est le recalage qui les transforme en un taux publiable.</p>
</div>`);
```

```js
// LA FORMULE, EN CLAIR. Elle avait disparu en réécrivant la section : les cartes donnaient
// le délai et la sensibilité totale, mais plus l'équation ni les deux coefficients. Or
// c'est elle qui rend le modèle vérifiable — un lecteur doit pouvoir refaire le calcul.
// Même dispositif que le taux de transformation sur « Marché du neuf » (.hm-formula), pour
// que les deux pages présentent leurs calculs de la même façon.
//
// Le décalage est écrit DANS l'équation, sur chaque terme, et non relégué en légende :
// c'est le paramètre qui a le plus changé le modèle, et le lire hors de la formule
// laisserait croire à une relation contemporaine.
// Un seul format pour les coefficients : hm.js n'expose que nf0 et nf1, et un coefficient
// de 0,669 arrondi a une decimale deviendrait 0,7 -- l'equation ne serait plus verifiable.
const nfCoef = new Intl.NumberFormat("fr-FR", {minimumFractionDigits: 2, maximumFractionDigits: 3});

if (R) display(html`<div class="hm-formula">
  <b>Taux de crédit du mois <i>t</i></b> (toutes durées) =
  ${nfCoef.format(R.coefficients.intercept)}
  + ${nfCoef.format(R.coefficients.oat)} × OAT(<i>t</i> − ${R.lag} mois)
  <div class="hm-caption" style="margin-top:0.5rem">
    Un seul coefficient, et il se lit tel quel : un point d'OAT en plus finit par ajouter
    <b>${nf1.format(R.coefficients.oat)} point</b> au taux de crédit, au bout de
    ${R.lag} mois. L'Euribor 3 mois figurait ici jusqu'au 25 août 2026 ; mesuré, il
    n'apportait rien à l'ajustement et dégradait la prévision de 19 % sur des données
    jamais vues. Le crédit immobilier français est à taux fixe, adossé à du financement
    long : c'est l'OAT qui le tarife.
  </div>
</div>`);
```

```js
// Ce que le délai rend possible, et qui n'existait pas avant : des mois de taux de crédit
// déterminés SANS aucune hypothèse. À rapprocher de la projection des transactions, dont
// la fenêtre « sans hypothèse » vaut zéro mois sur dix-huit.
if (R && R.projected.length) display(html`<div class="hm-note">
  <p><strong>${R.projected.length} mois de taux de crédit sont déjà joués.</strong> Puisque
  les barèmes réagissent avec ${R.lag} mois de retard, les taux de marché déjà publiés
  déterminent le taux de crédit jusqu'en
  ${fmtMonthFR(new Date(R.projected[R.projected.length - 1].date))} :
  <strong>${nf1.format(R.projected[R.projected.length - 1].rate)} %</strong>, contre
  ${nf1.format(R.series[R.series.length - 1].observed)} % au dernier mois observé. Aucune
  hypothèse de marché n'entre dans ce chiffre — seulement des taux déjà publiés et le délai
  mesuré.</p>
  ${B2 ? html`<p class="hm-caption">Pour situer : ${B2.source} anticipe
  <b>${pct2(B2.valeur)}</b> ${B2.horizon}. ${B2.note}
  (Publié le ${jourFR(B2.publie_le)}, <a href="${B2.url}">source</a>.)</p>` : ""}
</div>`);
```

<details class="hm-howto">
  <summary>Pourquoi un délai, et ce qu'il ne dit pas</summary>

```js
if (R) display(html`<p>Sans délai, le modèle expliquait <b>83,8 %</b> de la variance du taux
  de crédit ; avec, <b>${pct(R.r2)}</b>. L'écart ne vient pas d'un paramètre de plus ajusté
  au passé : testé à l'aveugle — entraîné jusqu'en 2019, jugé sur le choc de taux de 2022
  qu'il n'avait pas vu — le délai réduit l'erreur de <b>42 %</b>. Et il est stable :
  recherché à chaque millésime annuel depuis 2012, il reste entre 5 et 7 mois sans jamais
  s'effondrer à zéro.</p>
  <p>Il change aussi la lecture de l'écart 2023-2025, quand le taux de crédit est resté sous
  ce que l'OAT laissait attendre. On l'attribuait entièrement à des banques retenant leurs
  barèmes ; une bonne part n'était que ce délai de répercussion. L'écart résiduel passe de
  0,77 à 0,59 point — le comportement des banques en explique donc le reste, pas le tout.</p>
  <p><b>Trois limites.</b> Le délai est une <i>moyenne</i> : la transmission a été plus
  rapide lors de la remontée de 2022 que pendant les années de taux bas. Le modèle
  sur-prédit le niveau, parce que les banques ne répercutent jamais la totalité d'un
  mouvement — c'est pourquoi tout ce qui en découle, projection comme scénarios, est ancré
  sur le dernier taux réellement observé et n'en utilise que les <i>variations</i>. Enfin ce
  modèle n'améliore <b>pas</b> la prévision des ventes : celle-ci utilise le taux de
  crédit observé, jamais le taux reconstitué.</p>`);
```

</details>

## 2. Les ventes : l'équation, et sa mise à l'épreuve

```js
const delaiTxt = (k) => (k ? `${k} mois de retard` : "sans délai");
if (T) display(html`<p class="hm-enbref">En bref : les ventes s'expliquent par le taux du
  crédit (${delaiTxt(T.lags.kr)}), l'envie d'acheter des ménages (${delaiTxt(T.lags.ki)}) et
  le chômage (${delaiTxt(T.lags.kc)}).${V && V.reliability ? html` Rejoué sur
  ${nf0.format(V.reliability.n)} prévisions passées, le modèle annonce le bon sens du marché
  ${frequence(V.reliability.direction)} à l'échéance de la page Prévision.` : ""}</p>`);
```

```js
// Le R² a QUITTÉ les cartes de tête, et ce n'est pas un détail de mise en page. Deux
// séries fortement tendancielles régressées en niveau produisent mécaniquement un R²
// élevé : celui-ci vaut 91 % avec une autocorrélation des résidus de 0,88 (Durbin-Watson
// 0,24). Il ne prouve rien, et l'afficher en premier invitait le lecteur à admirer le
// chiffre le moins informatif de la page. Il est descendu dans le repli technique, avec
// l'explication qui va avec.
//
// À la place : les deux mesures issues de l'archive, c'est-à-dire de prévisions
// réellement confrontées au réel, rejouées chaque mois depuis 2009.
//
// ATTENTION — ces cartes et le graphique plus bas mesurent DEUX EXERCICES DIFFÉRENTS, et
// rien ne le disait. Les cartes viennent de l'archive : le modèle est réajusté à chaque
// mois depuis 2009 et confronté à ce qui a suivi, d'où les ~200 prévisions déjà échues.
// Le graphique, lui, montre UN seul ajustement (arrêté au découpage) prolongé sur les
// années suivantes — quatre ans de courbe. Un lecteur qui voit « 204 » au-dessus d'un
// graphique qui couvre 2022-2026 cherche forcément 204 mois dedans, et ne les trouve pas.
//
// La FORMULE est rappelée sous les décalages : trois nombres « 10 / 2 / 0 » ne veulent
// rien dire sans elle, et le 0 du chômage mérite d'être lu — c'est lui qui fait qu'aucun
// mois projeté n'est jamais « sans hypothèse ».
const LAGS_CARD = (T) => ({
  label: "Décalages retenus (taux / intentions / chômage)",
  value: `${T.lags.kr} / ${T.lags.ki} / ${T.lags.kc} mois`,
  subs: [`ventes(mois M) expliquées par le taux de M−${T.lags.kr}, `
         + `les intentions d'achat de M−${T.lags.ki} et le chômage de `
         + (T.lags.kc ? `M−${T.lags.kc}` : "M (sans décalage)"),
         "chaque décalage est cherché, pas supposé — voir « Vérifier les décalages »"],
});

if (V && V.reliability) display(cardGrid([
  {label: `Sens du marché annoncé juste (${V.reliability.horizon} mois)`,
   value: nf0.format(V.reliability.direction * 100) + " %",
   subs: [`sur ${nf0.format(V.reliability.n)} prévisions à ${V.reliability.horizon} mois déjà échues`,
          "rejouées chaque mois depuis 2009 — pas sur le graphique ci-dessous"]},
  {label: `Erreur moyenne à ${V.reliability.horizon} mois`,
   value: nf1.format(V.reliability.mape) + " %",
   subs: [`une prévision naïve se trompe de ${nf1.format(V.reliability.naive_mape)} %`,
          "même source : l'archive des prévisions passées"]},
  LAGS_CARD(T)
], kpiCard));
else if (T) display(cardGrid([
  {label: "Erreur moyenne sur des données non vues", value: nf1.format(T.backtest.mape) + " %"},
  LAGS_CARD(T)
], kpiCard));
```

```js
// L'ÉQUATION DE L'ÉTAGE 2. L'étage 1 publie la sienne en clair depuis toujours ; celui-ci
// n'affichait que ses décalages, donc QUELLES variables entrent — jamais ce que le modèle
// en fait. Un lecteur ne pouvait pas refaire le calcul, ni voir combien coûte un point de
// taux. Même dispositif (.hm-formula) que l'étage 1 et que le taux de transformation de
// « Marché du neuf » : les calculs du site se présentent tous de la même façon.
if (T && T.coefficients) display(html`<div class="hm-formula">
  <b>Ventes de logements anciens sur 12 mois, au mois <i>t</i></b> =
  ${nf0.format(T.coefficients.intercept)}
  ${T.coefficients.rate < 0 ? "−" : "+"} ${nf0.format(Math.abs(T.coefficients.rate))}
    × taux de crédit(<i>t</i> − ${T.lags.kr} mois)
  ${T.coefficients.intentions < 0 ? "−" : "+"} ${nf0.format(Math.abs(T.coefficients.intentions))}
    × intentions d'achat(<i>t</i> − ${T.lags.ki} mois)
  ${T.coefficients.unemployment < 0 ? "−" : "+"} ${nf0.format(Math.abs(T.coefficients.unemployment))}
    × taux de chômage(<i>t</i>${T.lags.kc ? ` − ${T.lags.kc} mois` : ""})
  ${T.fit ? html`<div class="hm-caption" style="margin-top:0.5rem">
    Ajustée sur <b>${T.fit.n} mois</b>, de ${fmtMonthFR(new Date(T.fit.start))} à
    ${fmtMonthFR(new Date(T.fit.end))}. Chaque coefficient est donné avec son incertitude
    à un écart-type, corrigée de l'autocorrélation des résidus (Newey-West,
    ${T.fit.nw_lags} mois) : ${["rate", "intentions", "unemployment"].map((k, i) => html`${
      i ? ", " : ""}${["taux", "intentions", "chômage"][i]} ±
      ${nf0.format(T.fit.se_nw[k])}`)}.
  </div>` : ""}
  <div class="hm-caption" style="margin-top:0.5rem">
    Chaque coefficient se lit tel quel, en ventes annuelles : un point de taux de crédit en
    plus coûte <b>${nf0.format(Math.abs(T.coefficients.rate))}</b> ventes,
    un point de chômage en plus <b>${nf0.format(Math.abs(T.coefficients.unemployment))}</b>,
    et un point de solde d'opinion sur les intentions d'achat en rapporte
    <b>${nf0.format(Math.abs(T.coefficients.intentions))}</b>. Le chômage entre
    ${T.lags.kc ? `avec ${T.lags.kc} mois de décalage` : "sans décalage"} — c'est ce qui
    fait qu'aucun mois projeté n'est jamais entièrement « sans hypothèse ».
  </div>
  <div class="hm-caption" style="margin-top:0.5rem">
    <b>Cette équation décrit le passé, où les trois entrées sont observées.</b> Pour
    projeter, il faut leurs valeurs futures — qui n'existent pas. Chacune est alors
    maintenue à sa dernière valeur connue, et elles ne s'épuisent pas au même moment : le
    tableau de la section 3 donne, pour chaque entrée, jusqu'à quel mois projeté elle reste
    une valeur réellement observée. C'est là que se joue la portée réelle de la prévision,
    bien plus que dans les coefficients ci-dessus.
  </div>
</div>`);
```

<details class="hm-howto">
  <summary>Pourquoi le R² n'est pas en tête de page</summary>

```js
if (T) display(html`<p>Le R² de ce modèle vaut <b>${pct(T.r2)}</b>, et ce chiffre n'est
  pas une preuve. Les deux séries qu'il relie sont fortement tendancielles, et une
  régression de niveau entre deux tendances produit mécaniquement un R² élevé —
  l'autocorrélation des résidus au premier retard vaut 0,88, la statistique de
  Durbin-Watson 0,24 quand une régression saine donne 2. Les résidus ne sont pas du bruit,
  ce sont des vagues.</p>
  <p>La vraie mise à l'épreuve est ailleurs, et elle est publiée : chaque prévision est
  rejouée sur les données du moment, puis confrontée à ce qui s'est passé. C'est ce que
  mesurent les deux cartes ci-dessus, et c'est le sujet entier de la page
  <a href="/previsions-passees">Le modèle face au réel</a>.</p>`);
```

```js
// LES RÉSIDUS, MONTRÉS. Le paragraphe ci-dessus dit depuis longtemps qu'ils « ne sont pas
// du bruit, ce sont des vagues » — sans jamais les tracer. C'est pourtant le premier
// graphique qu'un analyste veut voir, et le seul qui rende l'aveu vérifiable.
if (T && T.fit && T.fit.residuals && T.fit.residuals.length) {
  display(multiLine({
    titre: "Résidus de l'ajustement du modèle de ventes",
    sousTitre: "Observé moins ajusté, en ventes sur 12 mois ; un modèle sain donnerait un nuage sans forme autour de zéro",
    source: "IGEDD ; ajustement du modèle du site",
    rows: T.fit.residuals.map((d) => ({date: d.date, value: d.resid, series: "Résidu"})),
    meta: [{name: "Résidu", color: series.ink}],
    yLabel: "Écart (ventes sur 12 mois)", baseline: 0, lastLabels: false,
    valueFmt: (v) => nf0.format(v), height: 200, width,
    filename: "previsions-residus-etage-2"
  }));
}
```

```js
// Le rapport entre les deux jeux d'écarts-types EST le résultat : la correction les
// multiplie par deux à trois. Publier l'un sans l'autre laisserait croire le modèle plus
// précis qu'il n'est — ou, si l'on ne publiait que le corrigé, cacherait l'ampleur de la
// correction.
const RATIOS_SE = T && T.fit
  ? Object.keys(T.fit.se_nw).map((k) => T.fit.se_nw[k] / T.fit.se_ols[k]) : [];
if (T && T.fit && RATIOS_SE.length) display(html`<p>Conséquence sur l'incertitude des
  coefficients : corriger l'autocorrélation <b>multiplie les écarts-types par
  ${nf1.format(Math.min(...RATIOS_SE))} à ${nf1.format(Math.max(...RATIOS_SE))}</b>
  selon le coefficient.
  Les trois restent nettement distinguables de zéro après correction — le lien existe —
  mais toute lecture de précision fondée sur les écarts-types ordinaires serait fausse d'un
  facteur trois. Et même corrigés, ils restent une <b>borne basse</b> : sur deux séries
  tendancielles régressées en niveau, aucune correction d'écart-type ne dit si une part du
  lien est fortuite. Seul le backtest le dit.</p>`);
```

</details>

```js
// Un titre au-dessus du graphique, parce que les cartes juste au-dessus parlent d'un
// AUTRE exercice (l'archive, ~200 prévisions depuis 2009). Sans ce rappel, le « 204 »
// des cartes se lit comme une propriété de cette courbe-ci, qui n'en couvre que quatre ans.

// Deux courbes sans légende, et une courbe bleue qui démarrait en plein graphique sans
// que rien ne dise pourquoi : impossible de voir que tout ce qui est à DROITE du trait a
// été produit sans avoir vu la suite. C'est aussi ce qui faisait chercher le futur ici —
// un graphique qui ne montre pas sa frontière ressemble à une prévision inachevée.
const META_BT = [{name: "Ventes réellement observées (IGEDD)", color: donnees.realise},
                 {name: "Ce que le modèle annonçait, sans avoir vu la suite",
                  color: donnees.prevision, dash: true}];
if (T) {
  display(multiLine({
    rows: [
      ...histo(T.series).map((d) => ({date: d.date, value: d.observed, series: META_BT[0].name})),
      ...histo(T.backtest.series).map((d) => ({date: d.date, value: d.predicted,
                                               series: META_BT[1].name}))
    ],
    meta: META_BT,
    splitAt: {date: T.backtest.split, label: "← entraînement | test →"},
    yLabel: "Ventes sur 12 mois", valueFmt: (v) => nf0.format(v), width, zero: false,
    filename: "previsions-backtest-transactions",
    // Le titre rappelle que ce n'est pas l'archive : les cartes juste au-dessus parlent
    // d'un AUTRE exercice (~200 prévisions depuis 2009), celle-ci n'en couvre que quatre ans.
    titre: "Une illustration sur une seule fenêtre : ventes observées et annoncées",
    sousTitre: `Ajustement arrêté en ${fmtMonthFR(new Date(T.backtest.split))}, prolongé sur les ${T.backtest.n_test} mois suivants ; ventes sur 12 mois · à ne pas confondre avec l'archive`,
    source: "IGEDD ; modèle du site"
  }));
}
```

```js
// La légende disait « c'est LA PREUVE que ces indicateurs avancés prévoient réellement ».
// Deux problèmes : c'est une surinterprétation, et elle porte sur la fenêtre la PLUS
// FAVORABLE au modèle — le test commence au découpage, donc couvre le choc de taux, soit
// l'épisode qu'un modèle piloté par les taux réussit le mieux. L'archive, construite pour
// éviter ce biais, mesure le contraire aux horizons courts. La fenêtre est donc nommée, et
// les chiffres de l'archive viennent immédiatement après relativiser.
if (T) display(html`<div class="hm-caption">
  Entraîné uniquement sur les données antérieures au découpage, le modèle retrouve le
  mouvement des années suivantes sans les avoir vues. À lire en sachant ce que cette courbe
  ne montre pas : la fenêtre de test commence en
  ${fmtMonthFR(new Date(T.backtest.split))} et couvre donc surtout le choc de taux,
  c'est-à-dire l'épisode qu'un modèle piloté par les taux réussit le mieux. Les cartes
  ci-dessus donnent la mesure honnête — celle de l'archive, sur tous les épisodes de
  marché depuis 2009.
</div>`);
```

## 3. De l'équation à la projection

```js
if (P && P.available) display(html`<p class="hm-enbref">En bref : pour projeter, chaque
  indicateur est maintenu à son dernier chiffre publié, la courbe est recalée sur le
  niveau réel du marché, et les premiers mois s'appuient sur un modèle sans intentions
  d'achat. Après ${moisIso(plusMois(dernierMois, P.informative_months).toISOString())},
  plus aucun indicateur ne bouge : la projection se fige.</p>`);
```

```js
// CE QUE LA PROJECTION AJOUTE À L'ÉQUATION. Le modèle est une régression de NIVEAU : il
// reconstruit la série depuis la macro sans jamais regarder où elle se trouve réellement,
// et son erreur au premier mois projeté valait donc son résidu d'ajustement (~4,2 %) là
// où recopier le dernier chiffre connu n'en coûte que 1,2 %. D'où le recalage. Il n'était
// écrit nulle part : un lecteur qui reprenait l'équation de la section 2 trouvait un écart
// sans comprendre d'où il venait.
if (P && P.available && P.anchor != null) display(html`<div class="hm-formula">
  <b>Projection du mois <i>t</i></b> = (1 − poids(<i>t</i>)) × [équation du modèle (section 2)
  + ${nf0.format(Math.round(P.anchor))} × poids(<i>t</i>)]
  + poids(<i>t</i>) × [modèle sans intentions + ${nf0.format(Math.round(P.court?.anchor ?? 0))} × poids(<i>t</i>)]
  <div class="hm-caption" style="margin-top:0.5rem">
    L'équation reconstruit un niveau à partir de la macro, sans regarder où la série se
    trouve vraiment. L'écart est mesuré au dernier mois de ventes publié
    (${moisIso(dernierMois)}), avec la même règle que la projection pour les indicateurs
    pas encore publiés : l'équation y ${P.anchor >= 0 ? "sous-estimait" : "surestimait"} le
    marché de <b>${nf0.format(Math.abs(Math.round(P.anchor)))}</b> ventes.
    Cet écart est ajouté à l'équation au premier mois projeté, puis s'éteint linéairement
    pour s'annuler au <b>${P.fade_months + 1}<sup>e</sup></b>. Gain mesuré sur l'archive, à
    son adoption : 11 % d'erreur en moins au total, 42 % sur les trois premiers mois. La durée n'est pas un
    réglage ajusté : toutes les valeurs entre 6 et 12 mois donnent le même résultat à
    0,1 point près.
  </div>
  <div class="hm-caption" style="margin-top:0.5rem">
    <b>Pourquoi le dernier mois de ventes, et pas le dernier mois où tout est publié.</b>
    Le chômage paraît plusieurs mois après les ventes. Mesuré au dernier mois où les trois
    indicateurs sont publiés, l'écart décrivait un marché de quelques mois plus tôt, et la
    courbe projetée démarrait par une marche. Mesuré au dernier mois de ventes, il part du
    marché tel qu'il est publié. La correction n'ajoute aucun paramètre : elle a été jugée
    par la règle propre à ces corrections (ne dégrader aucune plage d'horizon, ni en erreur
    ni en sens annoncé, et gagner nettement sur au moins une), et adoptée.
  </div>
  <div class="hm-caption" style="margin-top:0.5rem">
    <b>Aux premiers mois, un modèle sans intentions d'achat.</b> Les intentions d'achat
    sont bruyantes d'un mois sur l'autre : elles portent l'information des horizons longs
    mais gênent les premiers mois. La projection part donc d'un second modèle, le même sans
    elles (taux du crédit de M−${P.court?.lags?.kr ?? "?"} et chômage de
    M−${P.court?.lags?.kc ?? "?"}, recalé de la même façon), et glisse vers le modèle
    complet avec le même poids que le recalage : tout le second au premier mois, tout le
    complet au <b>${P.fade_months + 1}<sup>e</sup></b>. Aucune durée n'a été réglée pour
    cela. Mesuré sur plus de deux cents rétro-simulations depuis 2009 : 37 % d'erreur en
    moins sur les trois premiers mois, 10 % sur les trois suivants, aucune plage dégradée,
    ni en erreur ni en sens annoncé ; adopté le 12 décembre 2026.
  </div>
  <div class="hm-caption" style="margin-top:0.5rem">
    <b>Une précision sans laquelle le calcul ne se refait pas :</b> dans l'équation, un
    indicateur dont le mois demandé n'est pas encore publié est remplacé par sa dernière
    valeur connue. Avec cette convention, l'équation et le recalage redonnent exactement
    la valeur publiée — nous l'avons vérifié.
  </div>
</div>`);
```

```js
// QUELLE ENTRÉE TIENT COMBIEN DE TEMPS. `informative_months` (10) est piloté par le
// prédicteur qui dure le plus longtemps — le taux. Les trois ne s'épuisent pas ensemble,
// et l'écart est large : le chômage entrant sans décalage et publié avec deux mois de
// retard sur les ventes, il est figé DÈS LE PREMIER mois projeté. Annoncer « 10 mois
// pilotés par des indicateurs déjà publiés » sans ce détail laisse croire les trois
// entrées vivantes pendant dix mois, alors qu'il n'en reste qu'une à partir du quatrième.
if (P && P.available && P.predictors && P.predictors.length) display(html`<div>
  <div class="hm-chart-title">Jusqu'où chaque entrée est-elle encore une valeur observée ?
    <span class="sub">au-delà, elle est maintenue à sa dernière valeur connue — c'est
    l'hypothèse la plus simple, et la seule qui n'invente rien</span></div>
  <div class="hm-scroller"><table class="hm-table">
    <thead><tr><th>Entrée du modèle</th><th>Décalage</th><th>Dernier mois publié</th>
      <th>Observée jusqu'au…</th><th>Puis figée à</th></tr></thead>
    <tbody>${P.predictors.map((x) => html`<tr>
      <td>${x.label}</td>
      <td>${x.lag ? `${x.lag} mois` : "aucun"}</td>
      <td>${fmtMonthFR(new Date(x.last_observed))}</td>
      <td>${x.observed_months
            ? html`${x.observed_months}<sup>e</sup> mois projeté`
            : html`<b>aucun</b> — figée dès le 1<sup>er</sup>`}</td>
      <!-- Les trois valeurs n'ont pas la même précision : un taux se lit à deux
           décimales (3,16), un solde d'opinion est entier (−82) ; nf1 rendait 3,2.
           NE PAS mettre d'accents graves ici : ce commentaire est DANS un littéral
           gabarit, un backtick le refermerait et la cellule serait retirée du build. -->
      <td>${x.held_value.toLocaleString("fr-FR", {maximumFractionDigits: 2})}</td>
    </tr>`)}</tbody>
  </table></div>
</div>`);
```

```js
// La légende disait deux choses fausses, corrigées ensemble le 2026-08-27 :
//
// 1. « Jusqu'au repère [...] sans hypothèse » — le repère n'existe pas. Il est tracé sur
//    le dernier point `assured`, or aucun point ne l'est : le chômage entre sans décalage
//    (kc = 0), donc il manque toujours au moins un prédicteur. La carte affiche d'ailleurs
//    « dont 0 sans hypothèse » juste au-dessus. La phrase envoyait chercher une frontière
//    introuvable.
// 2. « Bande = ±1,28·RMSE » — c'est la bande CONSTANTE d'avant, remplacée depuis par une
//    bande calibrée par horizon sur les quantiles 10/90 de l'erreur signée de l'archive.
//    Elle est donc asymétrique, et le « ± » annonçait une symétrie qu'elle n'a pas.
//
// S'y ajoute l'horizon INFORMATIF (`informative_months`), qui manquait : la trajectoire
// cesse de bouger dès que tous les prédicteurs sont reportés à plat.
if (P && P.available) display(html`<div class="hm-caption">
  La projection est pilotée par des valeurs d'indicateurs déjà publiées, décalées de leurs
  délais estimés, tant qu'il en reste : au-delà du
  <strong>${P.informative_months}<sup>e</sup> mois</strong> tous les indicateurs sont
  maintenus à leur dernière valeur connue et la courbe répète sa dernière valeur — les
  ${P.horizon_months - P.informative_months} derniers mois n'ajoutent donc pas d'information,
  seulement de l'incertitude. Aucun mois n'est entièrement « sans hypothèse » : le chômage
  entre dans le modèle sans décalage, il manque donc toujours au dernier mois.
  La bande n'est pas symétrique — elle vient des quantiles 10 % / 90 % des erreurs
  réellement commises par l'archive, horizon par horizon, et le modèle surestime davantage
  qu'il ne sous-estime.
</div>`);
```

```js
// LES ENTRÉES DU MODÈLE, SOUS LA COURBE — idée reprise de la démonstration de Timestral
// (Mistral, 2026-10-15), où chaque covariable est une bande alignée sous la prévision.
// Venue de la page Prévision le 2026-10-20 : une valeur de solde d'opinion (« −82 ») sans
// axe ne parlait pas au grand public ; ici, à côté du tableau qui dit la même chose en
// chiffres, elle se lit. Chaque indicateur est tracé DÉCALÉ de son délai : la valeur posée
// sur un mois est celle qui pilote les ventes de ce mois-là. Au-delà du dernier chiffre
// publié, la zone grisée et le pointillé montrent la valeur maintenue à plat.
const CLES_ENTREES = ["rate", "intentions", "unemployment"];
const decaler = (iso, mois) => {
  const t = new Date(iso + "T00:00:00Z"); t.setUTCMonth(t.getUTCMonth() + mois); return t;
};
if (P && P.available && P.predictors) {
  const fin = new Date(P.series[P.series.length - 1].date);
  const XDOM = [new Date(Date.UTC(new Date(dernierMois).getUTCFullYear() - 5, 0, 1)), fin];
  const bandes = html`<div></div>`;
  P.predictors.forEach((x, i) => {
    const serie = data.lag_sensitivity?.[CLES_ENTREES[i]]?.predictor_series ?? [];
    const obs = serie.map((r) => ({date: decaler(r.date, x.lag), value: r.value}))
                     .filter((r) => r.date >= XDOM[0] && r.date <= fin);
    if (!obs.length) return;
    const dernier = obs[obs.length - 1];
    const plat = dernier.date < fin ? [{date: dernier.date, value: x.held_value},
                                       {date: fin, value: x.held_value}] : [];
    bandes.append(Plot.plot({
      width, height: 64, marginLeft: 20, marginRight: 60, marginTop: 18, marginBottom: 4,
      x: {type: "utc", domain: XDOM, axis: null},
      y: {axis: null, nice: true, zero: false},
      marks: [
        plat.length ? Plot.rectX([{x1: dernier.date, x2: fin}], {x1: "x1", x2: "x2",
          fill: ui.border, fillOpacity: 0.8}) : null,
        Plot.lineY(obs, {x: "date", y: "value", stroke: ui.muted, strokeWidth: 1.6}),
        plat.length ? Plot.lineY(plat, {x: "date", y: "value", stroke: ui.muted,
          strokeWidth: 1.6, strokeDasharray: "3 3"}) : null,
        Plot.text([0], {frameAnchor: "top-left", dy: -14, fontSize: 14, fill: ui.muted,
          text: () => `${x.label[0].toUpperCase()}${x.label.slice(1)}` +
            (x.lag ? `, décalé de ${x.lag} mois` : ", sans décalage")}),
        Plot.text([dernier], {x: "date", y: "value", dx: 4, dy: -8, fontSize: 14,
          textAnchor: "start", fill: ui.muted,
          text: () => `${x.held_value.toLocaleString("fr-FR", {maximumFractionDigits: 2})}`}),
        Plot.tip(obs, Plot.pointerX({x: "date", y: "value", ...TIP,
          title: (r) => `${fmtMonthFR(r.date)} (valeur de ${x.lag} mois plus tôt)\n${
            r.value.toLocaleString("fr-FR", {maximumFractionDigits: 2})}`})),
      ].filter(Boolean),
    }));
  });
  display(cadreGraphique({
    titre: "Ce qui pilote la projection, mois par mois",
    sousTitre: "Chaque indicateur décalé de son délai ; trait plein = valeurs publiées, zone grisée = valeur maintenue à plat",
    dernier: `${moisIso(dernierMois)} (ventes)`,
    source: "BCE (taux du crédit), INSEE (intentions d'achat, chômage)",
    children: bandes}));
}
```

```js
// LE REPÈRE FNAIM, avec ses précautions. La page Prévision n'en garde qu'une phrase ; les
// raisons pour lesquelles les deux chiffres ne se comparent qu'en décembre sont ici.
if (B) display(html`<div class="hm-note">
  <p><strong>Face à la seule autre prévision chiffrée du marché.</strong> Pour
  ${B.annee}, la <a href=${B.url}>${B.source}</a> annonçait
  <strong>${nf0.format(B.lo)} à ${nf0.format(B.hi)}</strong> ventes. Notre modèle projette
  <strong>${nf0.format(B.notre_prevision)}</strong> pour décembre —
  ${B.dans_la_fourchette
    ? html`<b>dans leur fourchette</b>, à ${nf1.format(Math.abs(B.ecart_au_milieu_pct))} %
           de son milieu`
    : html`<b>en dehors</b>, à ${nf1.format(Math.abs(B.ecart_au_milieu_pct))} % de son
           milieu`}.</p>
  <p class="hm-caption">${B.note} Fourchette relevée le ${B.releve_le}.</p>
</div>`);

// LE SCÉNARIO BPCE, avec ses précautions : ce qui le sépare de notre projection.
if (BB) display(html`<div class="hm-note">
  <p><strong>Le scénario ${BB.source} pour ${BB.annee}.</strong> Ils publient
  <strong>${nf0.format(BB.lo)}</strong> ventes ; notre modèle projette
  <strong>${nf0.format(BB.notre_prevision)}</strong> pour décembre, soit
  ${nf1.format(Math.abs(BB.ecart_au_milieu_pct))} % ${BB.ecart_au_milieu_pct >= 0 ? "de plus" : "de moins"}. Leur hypothèse de taux est plus dure
  que celle que nos données publiées permettent de poser : ${BB.scenario}.</p>
  <p class="hm-caption">${BB.note} Relevé le ${BB.releve_le}. À citer : « ${BB.source} ».</p>
</div>`);
```

## 4. Jusqu'où se fier à la projection

```js
if (P && P.available && data.crossover_horizon) display(html`<p class="hm-enbref">En bref : le
  modèle fait mieux qu'une simple reconduction du dernier chiffre à partir de
  ${moisIso(plusMois(dernierMois, data.crossover_horizon).toISOString())}.${lectureRegime()
    ? html` Sa fiabilité dépend surtout des mouvements de taux : le régime actuel est
      ${lectureRegime()} pour lui.` : ""}</p>`);
```

```js
// LE RÉGIME COURANT — la ventilation qui manquait, et la seule qui porte sur AUJOURD'HUI.
//
// La page publie déjà sa performance par horizon et par épisode : deux descriptions du
// passé. Aucune ne dit ce que vaut le chiffre qu'on est en train de lire. Or la
// performance du modèle dépend massivement d'une chose — le taux de crédit bouge-t-il ? —
// et le taux de bon sens affiché à côté du verdict est une moyenne de deux mondes : très
// élevé quand les taux bougent fort, proche du pile ou face quand ils sont calmes.
//
// Affiché en `hm-note` et non en `hm-takeaways` : c'est un avertissement sur le chiffre
// du dessus, pas un second verdict. Le ton suit le régime — inutile d'alarmer quand le
// modèle est dans sa zone de confort.
if (RG && V) {
  // Le verdict « favorable / moins favorable » compare des mesures de MÊME base : le bon
  // sens à l'horizon du verdict, et l'erreur évitée tous horizons — chacune contre sa
  // valeur tous régimes confondus. La version précédente comparait un bon sens à l'horizon
  // du verdict à… rien, et concluait « favorable » dès que l'erreur évitée dépassait 5 %,
  // y compris avec deux chiffres SOUS la moyenne affichée à côté.
  const dir = RG.direction_horizon ?? RG.direction;
  const dirTous = RG.direction_horizon_tous ?? V.reliability?.direction ?? null;
  const skTous = RG.skill_pct_tous;
  const lecture = lectureRegime();
  const faible = RG.skill_pct !== null && RG.skill_pct < 5;
  display(html`<div class="hm-note">
    <p><strong>Dans quel régime cette prévision est-elle publiée ?</strong>
    Le taux de crédit a bougé de <b>${RG.mouvement_pt.toLocaleString("fr-FR",
      {minimumFractionDigits: 2, maximumFractionDigits: 2})} point</b> sur
    ${RG.fenetre_mois} mois — ${RG.label}, au ${RG.percentile}<sup>e</sup> centile des
    millésimes archivés.</p>
    <p>Le modèle n'a qu'un moteur, le coût du crédit, et sa valeur en dépend
    entièrement. Dans des conditions comparables, sur ${nf0.format(RG.n)} points archivés,
    il a annoncé le bon sens <strong>${nf0.format(dir * 100)} %</strong> du temps à cet
    horizon${dirTous != null ? html` (contre ${nf0.format(dirTous * 100)} % tous régimes
    confondus)` : ""} et ${RG.skill_pct >= 0
      ? html`évité <strong>${nf1.format(RG.skill_pct)} %</strong>`
      : html`ajouté <strong>${nf1.format(Math.abs(RG.skill_pct))} %</strong>`} de l'erreur
    d'une simple prolongation du dernier chiffre${skTous != null ? html` (contre
    ${nf1.format(skTous)} % tous régimes confondus)` : ""}. Le régime actuel est donc
    <b>${lecture}</b> pour ce modèle.
    ${faible ? html` <b>La projection publiée est à prendre avec prudence : le modèle y fait à
             peine mieux qu'une simple reconduction.</b>` : ""}</p>
    ${RG.oat_mouvement_pt != null ? html`<p>En amont, l'OAT à 10 ans a bougé de
    <b>${RG.oat_mouvement_pt.toLocaleString("fr-FR", {minimumFractionDigits: 2,
      maximumFractionDigits: 2})} point</b> sur la même durée${RG.oat_percentile != null
      ? html` (${RG.oat_percentile}<sup>e</sup> centile)` : ""}. Le taux de crédit la suit
    avec plusieurs mois de retard : ce mouvement-là n'est pas encore dans le taux que lit
    le modèle, et le régime le rattrapera à mesure que les banques le répercutent.</p>` : ""}
    <p class="hm-caption">Régimes définis par terciles de l'amplitude du mouvement de taux
    sur ${RG.fenetre_mois} mois, mesurés sur les millésimes archivés. Le centile est donné
    à côté du libellé parce qu'un régime peut être proche d'une frontière. Pourquoi le
    crédit et pas l'OAT : mesuré sur les mêmes millésimes, le mouvement de l'OAT distingue
    bien moins les périodes où le modèle réussit que celui du crédit, qui est le seul taux
    qu'il lit.</p>
  </div>`);
}
```

```js
// COMMENT UTILISER CETTE PRÉVISION — l'assemblage que la page ne faisait pas.
//
// Les deux chiffres qui la déterminent existaient déjà, mais à deux endroits éloignés :
// l'horizon de bascule contre la prévision naïve (archive, section « Prévisions passées »)
// et l'horizon informatif de la trajectoire (carte de la section 3). Croisés, ils
// donnent trois régimes d'usage — et notamment le fait, contre-intuitif pour qui vient
// chercher une prévision, qu'en deçà de la bascule il vaut mieux recopier le dernier
// chiffre connu. Le dire ici coûte quatre lignes et évite un contresens de planification.
if (V && P && P.available && data.crossover_horizon) display(html`<div class="hm-note">
  <p><strong>Comment lire cette prévision, selon l'horizon.</strong> Le modèle n'est pas
  utile partout de la même façon, et les deux bornes ci-dessous sont mesurées, pas
  choisies.</p>
  <p>Ces horizons se comptent à partir du <strong>dernier mois publié</strong>
  (${fmtMonthFR(new Date(data.health.transactions_last_month + "T00:00:00Z"))}), et non
  d'aujourd'hui : les ventes de logements anciens paraissent avec quelques mois de
  décalage. C'est pourquoi le verdict de la page Prévision, qui vise
  ${V.months_ahead} mois devant <em>vous</em>, se lit au ${V.horizon}<sup>e</sup> rang de
  la trajectoire.</p>
  <table class="hm-table">
    <thead><tr><th>Horizon</th><th>Ce qu'il faut retenir</th><th>Pourquoi</th></tr></thead>
    <tbody>
      <tr><td><b>Avant ${moisIso(plusMois(dernierMois, data.crossover_horizon).toISOString())}</b><br>
        <span class="hm-caption">moins de ${data.crossover_horizon} mois</span></td>
        <td>s'en tenir au dernier chiffre connu
          (${nf0.format(P.last_observed)} ventes sur douze mois)</td>
        <td>sur l'archive, le modèle fait <i>moins bien</i> que cette simple prolongation
          jusqu'à ${data.crossover_horizon} mois</td></tr>
      <tr><td><b>De ${moisIso(plusMois(dernierMois, data.crossover_horizon).toISOString())}
        à ${moisIso(plusMois(dernierMois, P.informative_months).toISOString())}</b><br>
        <span class="hm-caption">${data.crossover_horizon} à ${P.informative_months} mois</span></td>
        <td>la zone où le modèle apporte quelque chose</td>
        <td>il passe devant la prévision naïve, et sa trajectoire est encore pilotée par
          des indicateurs déjà publiés</td></tr>
      <tr><td><b>Après ${moisIso(plusMois(dernierMois, P.informative_months).toISOString())}</b><br>
        <span class="hm-caption">au-delà de ${P.informative_months} mois</span></td>
        <td>lire un <i>niveau d'atterrissage</i> (${nf0.format(P.end_value)}), pas un
          chemin mois par mois</td>
        <td>tous les indicateurs sont alors maintenus à leur dernière valeur : la courbe
          répète ce niveau au lieu de le faire évoluer</td></tr>
    </tbody>
  </table>
  ${R && R.projected && R.projected.length ? html`<p class="hm-caption">À côté de ça, le
    <b>taux de crédit des ${R.projected.length} prochains mois est déjà déterminé</b> par
    des taux de marché publiés — c'est la seule projection du site qui ne repose sur
    aucune hypothèse (section 1).</p>` : ""}
</div>`);
```

```js
if (CMP) display(html`<div class="hm-note"><p><strong>Et les autres modèles ?</strong>
  ${CMP.statut}</p><p class="hm-caption"><a href="/previsions-passees#d-autres-modeles-juges-de-la-meme-facon">Voir
  la comparaison des modèles</a> sur la page « Le modèle face au réel ».</p></div>`);
```

## Vérifier les décalages que le modèle a retenus

<div class="hm-caption">
Choisissez un indicateur et déplacez son décalage : le modèle est réestimé avec ce délai,
et la qualité de son ajustement (le R²) monte ou descend. Le délai retenu par le modèle est
celui qui ajuste le mieux sur la période d'entraînement ; ce réglage permet de le vérifier
plutôt que de le croire sur parole.
</div>

```js
const predictorLabels = {rate: "Taux de crédit (toutes durées)", intentions: "Intentions d'achat",
                         unemployment: "Taux de chômage"};
const predictor = view(Inputs.select(Object.keys(predictorLabels), {
  label: "Indicateur à inspecter", format: (k) => predictorLabels[k], value: "rate"
}));
```

```js
// Les 3 courbes (une par prédicteur) sont pré-calculées côté export : changer de
// prédicteur ne fait plus qu'une lecture dans le JSON déjà chargé, jamais de requête.
const sens = data.available ? data.lag_sensitivity[predictor] : null;
```

```js
// Le curseur démarre TOUJOURS sur le décalage retenu par la recherche en grille : c'est
// le point de comparaison, et il se replace quand on change de prédicteur.
const lag = sens
  ? view(Inputs.range([sens.curve[0].lag, sens.curve[sens.curve.length - 1].lag],
                      {label: "Décalage appliqué (mois)", step: 1, value: sens.retained_lag}))
  : null;
```

```js
const lagN = sens ? Math.round(lag) : null;
const atLag = sens ? sens.curve.find((p) => p.lag === lagN) : null;
const dR2 = atLag ? atLag.r2 - sens.retained_r2 : 0;
const dTxt = (dR2 >= 0 ? "+" : "−") + Math.abs(dR2).toFixed(3).replace(".", ",");
```

```js
if (sens) display(html`<div class="hm-panels">
  <div>
    ${kpiCard({label: "R² au décalage choisi",
               value: atLag.r2.toFixed(3).replace(".", ","),
               delta: `${dTxt} vs retenu`, effet: "neutre"})}
    <div class="hm-caption" style="margin-top:0.6rem">
      ${lagN === sens.retained_lag
        ? `Décalage retenu par le modèle : ${sens.retained_lag} mois.`
        : dR2 > 0
          ? `Ce décalage fait mieux que celui retenu (${sens.retained_lag} mois) sur
             l'échantillon complet — attendu : la grille cherche sur la fenêtre
             d'entraînement seule, pour ne pas contaminer le backtest. Un gain ici n'est
             donc pas une erreur du modèle.`
          : `Dégradation de ${Math.abs(dR2).toFixed(3).replace(".", ",")} de R² par rapport
             au décalage retenu (${sens.retained_lag} mois) : la grille avait raison.`}
    </div>
  </div>
  <div>
    ${resize((w) => cadreGraphique({
      titre: `Qualité de l'ajustement selon le décalage : ${predictorLabels[predictor].toLowerCase()}`,
      sousTitre: "R² du modèle de ventes pour chaque décalage de l'indicateur, en mois",
      source: "IGEDD, Banque de France, INSEE ; calcul du site",
      children: withCsvExport(Plot.plot({
      width: w, height: 240, marginLeft: 58, marginBottom: 34,
      x: {label: "Décalage (mois)", tickFormat: "d"},
      y: {label: "R² du modèle", grid: true},
      marks: [
        Plot.lineY(sens.curve, {x: "lag", y: "r2", stroke: series.blue, strokeWidth: 2}),
        Plot.dot(sens.curve.filter((p) => p.lag === sens.retained_lag),
                 {x: "lag", y: "r2", fill: series.ink, r: 5}),
        Plot.dot(sens.curve.filter((p) => p.lag === lagN),
                 {x: "lag", y: "r2", stroke: series.ink, r: 8, strokeWidth: 2})
      ]
    }), sens.curve, "previsions-sensibilite-decalage-" + predictor)}))}
    <div class="hm-caption">Point plein = décalage retenu · cercle = votre choix.</div>
  </div>
</div>`);
```

```js
// Superposition prédicteur décalé / transactions. Les deux séries n'ont ni la même unité
// ni le même ordre de grandeur (900 000 ventes contre un taux de 3 %) : elles sont donc
// centrées-réduites, comme la vue « intentions » de la page Environnement. On compare des
// FORMES — c'est bien ce que le décalage cherche à aligner.
function zscore(rows) {
  const vals = rows.map((r) => r.value).filter((v) => v != null);
  const mu = vals.reduce((a, b) => a + b, 0) / vals.length;
  const sd = Math.sqrt(vals.reduce((a, b) => a + (b - mu) ** 2, 0) / vals.length);
  return rows.map((r) => ({...r, value: sd > 0 ? (r.value - mu) / sd : 0}));
}
```

```js
if (sens) display(multiLine({
  rows: [
    ...histo(zscore(sens.transactions_series)).map((d) => ({...d, series: "Ventes (cumul 12 mois)"})),
    // Rogné APRÈS le décalage : filtrer avant ferait glisser la fenêtre affichée du
    // nombre de mois du décalage, et les deux courbes ne couvriraient plus la même période.
    ...histo(zscore(sens.predictor_series).map((d) => {
      const t = new Date(d.date + "T00:00:00Z");
      t.setUTCMonth(t.getUTCMonth() + lagN);
      return {date: t.toISOString().slice(0, 10), value: d.value,
              series: `${predictorLabels[predictor]} décalé +${lagN} m`};
    }))
  ],
  meta: [{name: "Ventes (cumul 12 mois)", color: series.ink},
         {name: `${predictorLabels[predictor]} décalé +${lagN} m`, color: series.blue, dash: true}],
  yLabel: "Écarts-types (séries centrées-réduites)", height: 320,
  yPct: true, lastLabels: false, valueFmt: (v) => nf1.format(v) + " σ", width,
  filename: "previsions-alignement-" + predictor,
  titre: `Ventes et ${predictorLabels[predictor].toLowerCase()}, décalé de ${lagN} mois`,
  // Le dernier mois de VENTES : l'indicateur décalé court au-delà, par construction.
  dernier: `${dernierPoint(histo(sens.transactions_series))} (ventes)`,
  sousTitre: "Séries centrées-réduites, en écarts-types : on compare des formes, pas des niveaux · France",
  source: "IGEDD, Banque de France, INSEE ; calcul du site"
}));
```

## Ce qu'on a essayé, et qui ne marche pas

Un site qui ne montre que ce qui a marché laisse croire que tout ce qu'on essaie marche.
Les idées ci-dessous paraissaient bonnes — plusieurs figuraient au plan de ce site, une a
été affirmée pendant des semaines avant d'être vérifiée. Toutes ont été mesurées, puis
écartées. Les publier est le pendant naturel de la page des prévisions
passées : là on montre où le modèle se trompe, ici ce qu'on a renoncé à lui ajouter.

Le seuil pour qu'un indicateur entre dans le modèle est le même pour tous : **éviter au
moins 5 % d'erreur sur des données qu'il n'a pas vues**, et l'éviter sur au moins **trois
des quatre plages d'horizon — 1 à 3 mois, 4 à 6, 7 à 12, et 13 à 18**. Jamais sur sa
capacité à coller au passé : c'est exactement ce qui fait entrer des indicateurs inutiles.

Pourquoi quatre plages plutôt qu'une moyenne ? Parce que l'erreur du modèle n'a rien à voir
d'une plage à l'autre, comme le montre le tableau ci-dessous. Une moyenne unique laisserait
passer un indicateur qui n'améliore qu'une plage étroite, ce qui n'est pas un progrès du
modèle mais une coïncidence localisée. C'est précisément le cas de la première idée
ci-dessous : la seule plage qu'elle franchit est celle où le modèle est de toute façon
battu par une simple prolongation du dernier chiffre connu.

```js
// Ces chiffres étaient ÉCRITS EN DUR dans le paragraphe ci-dessus (« il perd en deçà de six
// mois et lui prend 40 % d'erreur au-delà d'un an ») : exacts au jour où ils ont été tapés,
// et régénérés par rien. Ils viennent maintenant de l'archive, comme le verdict.
if (data.horizon_blocks && data.horizon_blocks.length) display(html`<table class="hm-table">
  <thead><tr><th>Plage d'horizon</th><th>Erreur du modèle</th>
    <th>Erreur d'une prévision naïve</th><th>Erreur évitée</th></tr></thead>
  <tbody>${data.horizon_blocks.map((b) => html`<tr>
    <td>${b.bloc} mois</td>
    <td>${nf1.format(b.mape)} %</td>
    <td>${nf1.format(b.naive_mape)} %</td>
    <td style=${{color: b.skill_pct >= 0 ? delta.positive : delta.negative, fontWeight: 600}}>
      ${b.skill_pct >= 0 ? "+" : "−"}${nf1.format(Math.abs(b.skill_pct))} %</td>
  </tr>`)}</tbody>
</table>`);
```

```js
// Ces entrées sont des CONSTANTES DATÉES côté export (voir REFUTATIONS dans
// web/export/reperes.py), pas des métriques recalculées : chaque mesure a coûté un backtest de
// plusieurs centaines de millésimes, et ce sont des résultats sur la MÉTHODE, qui ne
// bougent pas d'une semaine à l'autre.
const REF = data.refutations ?? [];
```

```js
// Une liste DÉPLIABLE : sept cartes ouvertes faisaient plusieurs écrans de texte dense.
// Fermées, elles se lisent comme un sommaire — l'idée et son verdict chiffré ; ouvertes,
// elles donnent le raisonnement complet.
if (REF.length) display(html`<p class="hm-caption">Cliquez une idée pour lire ce qu'elle
  promettait et ce qu'on en a retenu.</p>`);
if (REF.length) display(html`<div class="hm-refutations">
  ${REF.map((r) => html`<details class="hm-refutation">
    <summary><span class="hm-refutation__titre">${r.titre}</span>
      <span class="hm-refutation__mesure">${r.mesure}</span></summary>
    <p class="hm-refutation__idee"><b>L'idée.</b> ${r.idee}</p>
    <p class="hm-refutation__lecon"><b>Ce qu'on en retient.</b> ${r.lecon}</p>
    ${r.page ? html`<p class="hm-caption"><a href=${r.page.href}>${r.page.libelle}</a></p>` : ""}
    <p class="hm-caption">Mesuré le ${r.mesure_le}.</p>
  </details>`)}
</div>`);
```

<div class="hm-caption">
Aucune de ces idées n'est absurde, et plusieurs sont utilisées ailleurs dans la
profession. Elles ne résistent simplement pas à l'épreuve qui compte : tenir sur des
données jamais vues — pour le modèle, faire mieux qu'une prévision qui prolonge le dernier
chiffre connu ; pour un classement, garder le même sens d'un cycle au suivant.
</div>

<div class="hm-shortcuts" style="margin-top:1.6rem">
  <span class="lead">Voir aussi :</span>
  <a class="hm-shortcut" href="/previsions">La prévision en cours</a>
  <a class="hm-shortcut" href="/previsions-passees">Nos prévisions passées, face au réel</a>
</div>

</details>
