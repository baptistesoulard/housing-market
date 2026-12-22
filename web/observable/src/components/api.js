// Ports JS de calculs Python — pas un client HTTP.
//
// Ce fichier portait un client de l'API HTTP (api/routes.py) ; les pages Prévision et
// Données s'en sont détachées le 2026-08-23 pour lire des JSON statiques comme les
// six autres pages du site (voir previsions.json et le commentaire de build_previsions
// dans web/export/web_export.py) — plus de serveur à joindre pour un visiteur.
//
// Ce qui reste ici, ce sont des calculs qui ne PEUVENT PAS être pré-exportés : ils
// dépendent de données qui n'existent que dans le navigateur (le fichier de ventes
// importé sur « Confronter vos ventes », jamais envoyé nulle part) ou d'hypothèses posées par
// l'utilisateur (le panneau de scénarios de Prévision). Chacun est un PORT — même
// calcul, même critère qu'une fonction Python nommée en commentaire — et
// `tests/test_web_js_parity.py` verrouille l'accord des deux sur les mêmes données :
// deux implémentations d'un même calcul divergent tôt ou tard si rien ne les compare.
//
// Le backend Flask (api/, python -m api) reste intact et testé : ce n'est pas son
// retrait, seulement celui de son appel depuis ces deux pages. Voir
// docs/journal/03-api-http.md.

/** Régression linéaire simple y = a + b·x, en JS.
 *
 * Portée ici volontairement : elle sert aux séries de ventes société, qui restent dans le
 * navigateur et ne sont JAMAIS envoyées à l'API. Même formule fermée que `forecast.ols`
 * dans le cas à une variable — il n'y a donc pas deux méthodes concurrentes, juste deux
 * implémentations du même estimateur, chacune du côté où vivent ses données.
 */
export function ols1(xs, ys) {
  const n = xs.length;
  if (n < 8) return null;
  const mx = xs.reduce((a, b) => a + b, 0) / n;
  const my = ys.reduce((a, b) => a + b, 0) / n;
  let sxy = 0, sxx = 0, syy = 0;
  for (let i = 0; i < n; i++) {
    const dx = xs[i] - mx, dy = ys[i] - my;
    sxy += dx * dy; sxx += dx * dx; syy += dy * dy;
  }
  if (sxx === 0 || syy === 0) return null;
  const b = sxy / sxx;
  const a = my - b * mx;
  const r2 = (sxy * sxy) / (sxx * syy);
  return {a, b, r2, n};
}

/** Décale une série de `lag` mois (les dates avancent), comme `simulation.shift_indicator`. */
export function shiftMonths(rows, lag, dateKey = "date") {
  if (!lag) return rows.map((r) => ({...r}));
  return rows.map((r) => {
    const d = new Date(r[dateKey] + "T00:00:00Z");
    d.setUTCMonth(d.getUTCMonth() + lag);
    return {...r, [dateKey]: d.toISOString().slice(0, 10)};
  });
}

/** Effet à terme d'un jeu d'hypothèses macro sur le taux de crédit et les transactions.
 *
 * Port terme à terme de `forecast.scenario` : approche EN ÉCART, ancrée sur les valeurs
 * actuelles réelles (`base`), pas sur les niveaux bruts des coefficients — le modèle de
 * taux sur-prédit le niveau courant (voir le commentaire de `forecast.scenario`), donc
 * seule la SENSIBILITÉ aux variations est fiable.
 *
 * rateCoef/txCoef : `{intercept, oat}` / `{intercept, rate, intentions,
 * unemployment}`, tels qu'exportés dans previsions.json (rate.coefficients /
 * transactions.coefficients). base : scenario_baseline du même export. scen :
 * {oat, chom, intentZ} — les trois curseurs du panneau.
 */
export function computeScenario(rateCoef, txCoef, base, {oat, chom, intentZ}) {
  // Un seul taux de marché depuis le retrait de l'Euribor de l'étage 1 (voir
  // `forecast.RATE_DRIVER`) : il n'apportait rien en ajustement et dégradait de 19 % hors
  // échantillon. `forecast.scenario` fait exactement ce calcul-ci, et
  // tests/test_web_js_parity.py compare les deux sur les mêmes hypothèses.
  const intent = base.intentions_mean + intentZ * base.intentions_std;
  const dRate = rateCoef.oat * (oat - base.oat);
  const rateScen = base.rate_now + dRate;
  const dTx = txCoef.rate * dRate
    + txCoef.intentions * (intent - base.intentions)
    + txCoef.unemployment * (chom - base.unemployment);
  const tx0 = base.tx_now;
  return {
    baseline: base,
    rate: rateScen, rate_change: dRate,
    transactions: tx0 + dTx, transactions_change: dTx,
    transactions_change_pct: tx0 ? (dTx / tx0 * 100) : null,
  };
}

// ------------------------------------------------ « Confronter vos ventes » (refonte)
// Port de `forecast.confronter` (voir son commentaire de tête, revue du 2026-12-06) :
// glissements annuels de cumuls sur 12 mois, décalage choisi sur les deux premiers tiers
// et jugé sur le dernier, profil complet, et le R² que le hasard donnerait (décalages
// circulaires de l'indicateur). tests/test_web_js_parity.py compare les deux.
export const CONFRONTER = {maxLag: 18, partTrain: 2 / 3, minTrain: 12, minTest: 6, quantileHasard: 0.95,
  seuil: 0.3, covid: [2020 * 12 + 2, 2021 * 12 + 5]};

const moisIdx = (iso) => { const [y, m] = String(iso).slice(0, 7).split("-").map(Number); return y * 12 + m - 1; };
export const moisIso = (k) => `${String(Math.floor(k / 12)).padStart(4, "0")}-${String(k % 12 + 1).padStart(2, "0")}-01`;

/** {mois: cumul des 12 mois finissant à ce mois}, si les 12 sont présents (`forecast.cumul12`). */
export function cumul12(rows) {
  const v = new Map();
  for (const r of rows) if (r.value != null && !Number.isNaN(r.value)) v.set(moisIdx(r.date), Number(r.value));
  const out = new Map();
  for (const m of v.keys()) {
    let s = 0, ok = true;
    for (let k = 0; k < 12; k++) { const x = v.get(m - k); if (x == null) { ok = false; break; } s += x; }
    if (ok) out.set(m, s);
  }
  return out;
}

/** {mois: cumul(t) / cumul(t−12) − 1} (`forecast.glissement`). */
export function glissement(cumuls) {
  const out = new Map();
  for (const [m, c] of cumuls) { const p = cumuls.get(m - 12); if (p != null && p > 0) out.set(m, c / p - 1); }
  return out;
}

function r2ParDecalage(gd, gs, moisTrain, maxLag) {
  const profil = [];
  for (let lag = 0; lag <= maxLag; lag++) {
    const xs = [], ys = [];
    for (const m of moisTrain) { const x = gd.get(m - lag); if (x != null) { xs.push(x); ys.push(gs.get(m)); } }
    profil.push([lag, xs.length >= CONFRONTER.minTrain ? ols1(xs, ys) : null]);
  }
  return profil;
}

/** R² sur `test` de la droite ajustée sur `train` (`forecast._r2_juge`). */
function r2Juge(x, gs, train, test, lag, sansCovid = false) {
  const paires = (mois) => mois.filter((m) => x.get(m - lag) != null
    && !(sansCovid && m >= CONFRONTER.covid[0] && m <= CONFRONTER.covid[1])).map((m) => [x.get(m - lag), gs.get(m)]);
  const tr = paires(train), te = paires(test);
  const fit = tr.length >= CONFRONTER.minTrain ? ols1(tr.map((p) => p[0]), tr.map((p) => p[1])) : null;
  if (!fit || te.length < CONFRONTER.minTest) return null;
  const my = te.reduce((s, p) => s + p[1], 0) / te.length;
  let sst = 0, sse = 0;
  for (const [a, y] of te) { sst += (y - my) ** 2; sse += (y - (fit.a + fit.b * a)) ** 2; }
  return sst > 0 ? 1 - sse / sst : null;
}

/** Port de `forecast.tient`. */
export function tient(f) {
  if (!f || f.lag < 1 || f.r2_train <= (f.hasard ?? 0)) return false;
  return [[f.r2_oos, f.naif], [f.r2_oos_sc, f.naif_sc]]
    .every(([r2, naif]) => r2 != null && naif != null && r2 >= CONFRONTER.seuil && r2 > naif);
}

/** Le décalage qui relie l'indicateur (cumul 12 mois, `driverRows`) aux ventes mensuelles
 *  du visiteur (`salesRows`), et ce qu'il vaut hors de l'échantillon où il a été choisi. */
export function confronter(driverRows, salesRows, maxLag = CONFRONTER.maxLag) {
  const dmap = new Map();
  for (const r of driverRows) if (r.value != null && !Number.isNaN(r.value)) dmap.set(moisIdx(r.date), Number(r.value));
  const gd = glissement(dmap);
  const gs = glissement(cumul12(salesRows));
  const mois = [...gs.keys()].sort((a, b) => a - b);
  const nTrain = Math.floor(mois.length * CONFRONTER.partTrain);
  const train = mois.slice(0, nTrain), test = mois.slice(nTrain);
  const profil = r2ParDecalage(gd, gs, train, maxLag);
  let best = null;
  for (const [lag, fit] of profil) if (fit && (!best || fit.r2 > best[1].r2)) best = [lag, fit];
  if (!best) return null;
  const [lag, fit] = best;
  const nTest = test.filter((m) => gd.get(m - lag) != null).length;
  const r2Oos = r2Juge(gd, gs, train, test, lag);
  const naifLag = Math.max(lag, 1);
  const dm = [...gd.keys()].sort((a, b) => a - b);
  const dv = dm.map((m) => gd.get(m));
  const n = dv.length, maxima = [];
  // Décalage circulaire d'au moins maxLag + 12 mois : en deçà, la grille le compenserait.
  for (let k = maxLag + 12; k < n - 11; k++) {
    const gk = new Map(dm.map((m, i) => [m, dv[(i + k) % n]]));
    const r2s = r2ParDecalage(gk, gs, train, maxLag).filter(([, f]) => f).map(([, f]) => f.r2);
    if (r2s.length) maxima.push(Math.max(...r2s));
  }
  maxima.sort((a, b) => a - b);
  const hasard = maxima.length ? maxima[Math.floor(CONFRONTER.quantileHasard * (maxima.length - 1))] : null;
  return {lag, a: fit.a, b: fit.b, r2_train: fit.r2, n_train: fit.n, r2_oos: r2Oos, n_test: nTest,
          r2_oos_sc: r2Juge(gd, gs, train, test, lag, true), naif_lag: naifLag,
          naif: r2Juge(gs, gs, train, test, naifLag), naif_sc: r2Juge(gs, gs, train, test, naifLag, true),
          hasard, bout_de_grille: lag === maxLag,
          profil: profil.map(([l, f]) => ({lag: l, r2: f ? f.r2 : null})),
          debut_test: test.length ? moisIso(test[0]) : null};
}

/** Le cumul 12 mois de tous les types de logement (`neuf.json`, `by_type`) : un mois n'est
 *  rendu que si chaque type l'a. `cle` : "mises" ou "permis". */
export function sommeTypes(parType, cle) {
  const series = parType.series.filter((s) => s.key === cle);
  return parType.dates.map((date, i) => series.every((s) => s.roll12[i] != null)
    ? {date, value: series.reduce((t, s) => t + s.roll12[i], 0)} : null).filter(Boolean);
}

/** La prévision des chantiers (trimestrielle : cumul 12 mois à la fin de chaque trimestre,
 *  `date_fin`) ramenée au mois, en ligne droite depuis le dernier mois observé. */
export function mensualiserPrevision(observe, prevision) {
  const dernier = [...observe].reverse().find((r) => r.value != null);
  if (!dernier) return [];
  let m0 = moisIdx(dernier.date), v0 = dernier.value;
  const out = [];
  for (const p of prevision ?? []) {
    const m1 = moisIdx(p.date_fin);
    if (m1 <= m0) continue;
    for (let m = m0 + 1; m <= m1; m++) out.push({date: moisIso(m), value: v0 + (p.pred - v0) * (m - m0) / (m1 - m0)});
    m0 = m1; v0 = p.pred;
  }
  return out;
}

/** Le pont vers la prévision nationale : ce que le lien mesuré implique pour les douze mois
 *  qui suivent les dernières ventes du visiteur. `driverRows` (cumul 12 mois observé) est
 *  prolongé par `forecastRows` (la projection du site, même grandeur). Rend null si
 *  l'indicateur n'est connu ni observé ni projeté au mois requis. */
export function pontPrevision(fit, driverRows, forecastRows, salesRows) {
  if (!fit) return null;
  const dmap = new Map();
  for (const r of driverRows) if (r.value != null) dmap.set(moisIdx(r.date), Number(r.value));
  for (const r of forecastRows ?? []) { const k = moisIdx(r.date); if (!dmap.has(k) && r.value != null) dmap.set(k, Number(r.value)); }
  const cs = cumul12(salesRows);
  if (!cs.size) return null;
  const T = Math.max(...cs.keys());
  const cible = T + 12, src = cible - fit.lag;
  const gd = glissement(dmap).get(src);
  if (gd == null) return null;
  const croissance = fit.a + fit.b * gd;
  const derniereObs = Math.max(...driverRows.filter((r) => r.value != null).map((r) => moisIdx(r.date)));
  return {mois_debut: moisIso(T + 1), mois_fin: moisIso(cible), cumul_actuel: cs.get(T),
          croissance, cumul_prevu: cs.get(T) * (1 + croissance),
          source: moisIso(src), source_projetee: src > derniereObs};
}
