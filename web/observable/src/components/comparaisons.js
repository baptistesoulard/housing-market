// Notre prévision et celles des autres, dessinées une seule fois pour toutes les pages
// (maquette validée le 2026-12-22, journal 05) : Synthèse, Prévision, Prévisions comparées,
// Neuf et accueil. Les chiffres et les phrases viennent de comparaisons.json
// (web/export/page_comparaisons.py) ; ici, on ne fait que poser.
//
// Le code des données : réalisé en encre, prévision centrale en brique et en tirets, scénario
// en brique et en points (il n'a PAS de fourchette), les autres en gris.
import {html, svg} from "npm:htl";
import {Plot, nf0, fmtMonthFR, TIP, withCsvExport} from "./hm.js";
import {donnees, ui, brand} from "./theme.js";

const NB = "\u00a0";
const J = (d) => new Date(`${String(d).slice(0, 10)}T00:00:00Z`);
// L'espace fine d'Intl disparaît presque dans les graisses et les petits corps : insécable normale.
export const mille = (v, pas = 1000) => nf0.format(Math.round(v / pas) * pas).replace(/\u202f/g, NB);
const kilo = (v) => `${nf0.format(Math.round(v / 1000))}${NB}k`;
const halo = {stroke: brand.bg, strokeWidth: 4, paintOrder: "stroke"};

/** La courbe : réalisé, prévision et fourchette, scénario, segments des autres sur leur année.
 *  `D` est `ancien` ou `chantiers` de comparaisons.json. `o.fins` : [[date, valeur, libellé]…],
 *  les étiquettes de bout de courbe, posées dans la marge de droite (un cinquième élément vrai : le
 *  bout d'un SCÉNARIO, rond creux) ; `o.jalon`, de même forme : un point en chemin. `o.repereMarge` :
 *  le chiffre des autres dans la marge de droite, comme les bouts de courbe. */
export function courbeComparee(D, w, o = {}) {
  const depuis = o.depuis ?? "2023-01-01", jusqua = o.jusqua ?? null;
  const dedans = (d) => !jusqua || d <= jusqua;
  const hist = D.historique.filter(([d]) => d >= depuis).map(([d, v]) => ({date: J(d), v}));
  const der = {date: J(D.depart.date), v: D.depart.v, lo: D.depart.v, hi: D.depart.v};
  const prev = [der, ...D.prevision.filter((p) => dedans(p.date)).map((p) => ({...p, date: J(p.date)}))];
  const scen = o.scenario === false ? [] : (D.scenario ?? []).filter(([d]) => dedans(d)).map(([d, v]) => ({date: J(d), v}));
  const reperes = o.reperes === false ? [] : (D.reperes ?? []);
  const seg = reperes.map((r) => ({...r, a: new Date(Date.UTC(r.annee, 0, 1)),
    b: new Date(Date.UTC(r.annee, 11, 31)), v: (r.lo + r.hi) / 2}));
  const fins = (o.fins ?? []).map(([d, v, valeur, libelle, creux]) => ({date: J(d), v, valeur, libelle, creux}));
  const jalon = o.jalon ? [{date: J(o.jalon[0]), v: o.jalon[1], valeur: o.jalon[2], libelle: o.jalon[3]}] : [];
  const tout = [...hist.map((d) => d.v), ...prev.flatMap((d) => [d.lo, d.hi]), ...scen.map((d) => d.v), ...seg.map((d) => d.v)];
  const lo = Math.min(...tout), hi = Math.max(...tout), marge = (hi - lo) * 0.06;
  const domaine = [Math.max(0, Math.floor((lo - marge) / 10000) * 10000), Math.ceil((hi + marge) / 10000) * 10000];
  const xFin = new Date(Math.max(...[...prev, ...scen].map((d) => +d.date), ...seg.map((d) => +d.b)));
  const court = w < 420, hauteur = o.height ?? Math.round(Math.min(330, Math.max(230, w * 0.6)));
  // Deux bouts trop proches (870 000 et 860 000) : la seconde étiquette descend d'autant.
  const pxParUnite = (hauteur - 46) / (domaine[1] - domaine[0]);
  const [haut, bas] = [...fins].sort((a, b) => b.v - a.v);
  if (bas) { const m = Math.max(0, 34 - (haut.v - bas.v) * pxParUnite); haut.dy = -m * 0.3; bas.dy = m * 0.7; }
  const texteFin = (d, dy, opt) => Plot.text([d], {x: "date", y: "v", dx: 9, dy: dy + (d.dy ?? 0), textAnchor: "start", ...opt});
  // Sur téléphone, les mois s'abrègent : « septembre 2027 » sortirait de la figure.
  const mois = (t) => court ? t.replace(/janvier|février|septembre|octobre|novembre|décembre/, (m) => ({janvier: "janv.",
    février: "févr.", septembre: "sept.", octobre: "oct.", novembre: "nov.", décembre: "déc."})[m]) : t;
  // L'étiquette du point en chemin : au-dessus, centrée, ou dessous à gauche, où une courbe qui
  // descend laisse la place. Sur téléphone, le point seul : la page nomme déjà ce mois.
  const poseJalon = o.jalonDessus ? {dx: 0, textAnchor: "middle"} : {dx: -4, textAnchor: "end"};
  const a0 = hist[0].date.getUTCFullYear(), a1 = xFin.getUTCFullYear();
  const pas = Math.ceil((a1 - a0 + 1) / Math.max(3, Math.floor((w - 140) / 58)));
  // Sur téléphone, le nom seul : avec le chiffre, l'étiquette recouvrirait la courbe.
  const nomRepere = (r) => court ? r.court : `${r.court}${NB}: ${kilo(r.v)}`;
  const annees = [];
  for (let a = a0; a <= a1; a += pas) annees.push(new Date(Date.UTC(a, 0, 1)));
  const survol = [...hist.map((d) => ({...d, quoi: "réalisé"})), ...prev.slice(1).map((d) => ({...d, quoi: "prévision"})),
                  ...scen.slice(1).map((d) => ({...d, quoi: "scénario, crédit suivant l'OAT"}))];
  const plot = Plot.plot({
    width: w, height: hauteur,
    marginLeft: 48, marginRight: fins.length ? (court ? 82 : 112) : 16, marginTop: 18, marginBottom: 28,
    style: {background: "transparent", fontSize: "13px", overflow: "visible"},
    x: {type: "utc", label: null, domain: [hist[0].date, xFin], ticks: annees, tickFormat: (d) => String(d.getUTCFullYear()), tickSize: 0},
    y: {label: null, domain: domaine, ticks: 5, tickFormat: (v) => `${nf0.format(v / 1000)}${NB}k`, tickSize: 0},
    marks: [
      Plot.gridY({ticks: 5, stroke: ui.borderLight, strokeOpacity: 1}),
      Plot.areaY(prev, {x: "date", y1: "lo", y2: "hi", fill: donnees.fourchette, fillOpacity: 0.14}),
      Plot.ruleY(seg, {x1: "a", x2: "b", y: "v", stroke: donnees.comparaison, strokeWidth: 3}),
      Plot.lineY(hist, {x: "date", y: "v", stroke: donnees.realise, strokeWidth: 2.2}),
      Plot.lineY(prev, {x: "date", y: "v", stroke: donnees.prevision, strokeWidth: 2.2, strokeDasharray: "6 4"}),
      scen.length ? Plot.lineY(scen, {x: "date", y: "v", stroke: donnees.prevision, strokeWidth: 2.4, strokeDasharray: "1.5 4", strokeLinecap: "round"}) : null,
      // Les repères : à gauche de leur segment sur l'ancien (la courbe passe au-dessus), dessous
      // sur le neuf (elle remonte à gauche).
      o.repereMarge ? seg.map((r) => [
          texteFin({date: r.b, v: r.v}, -2, {dx: 9, fill: ui.subtle, fontWeight: 600, fontSize: court ? 13 : 14, text: () => mille(r.v)}),
          texteFin({date: r.b, v: r.v}, 13, {dx: 9, fill: ui.muted, fontSize: 12, text: () => `${r.court}, ${r.annee}`})])
        : o.repereDessous
        ? Plot.text(seg, {x: "b", y: "v", dy: 15, textAnchor: "end", fill: ui.subtle, fontWeight: 600, ...halo,
            text: nomRepere})
        : Plot.text(seg, {x: "a", y: "v", dx: -8, textAnchor: "end", fill: ui.subtle, fontWeight: 600, ...halo,
            text: nomRepere}),
      o.dernier ? Plot.dot([der], {x: "date", y: "v", r: 4.5, fill: donnees.realise}) : null,
      o.dernier ? Plot.text([der], {x: "date", y: "v", dy: -32, dx: o.dernierDx ?? 0, textAnchor: o.dernierDx ? "end" : "middle", fill: donnees.realise,
        fontWeight: 600, ...halo, text: () => mille(der.v)}) : null,
      o.dernier ? Plot.text([der], {x: "date", y: "v", dy: -17, dx: o.dernierDx ?? 0, textAnchor: o.dernierDx ? "end" : "middle", fill: ui.muted,
        ...halo, text: () => mois(fmtMonthFR(der.date))}) : null,
      // Un point du parcours (le mois du titre), étiqueté au-dessus ou au-dessous de la courbe.
      Plot.dot(jalon, {x: "date", y: "v", r: 5, fill: donnees.prevision}),
      Plot.text(court ? [] : jalon, {x: "date", y: "v", ...poseJalon, dy: o.jalonDessus ? -32 : 20, fill: donnees.prevision, fontWeight: 600,
        fontSize: 14, ...halo, text: "valeur"}),
      Plot.text(court ? [] : jalon, {x: "date", y: "v", ...poseJalon, dy: o.jalonDessus ? -17 : 35, fill: ui.muted, fontSize: 12, ...halo, text: "libelle"}),
      // Le scénario d'abord : la prévision centrale reste dessus.
      [...fins].sort((a, b) => (b.creux ? 1 : 0) - (a.creux ? 1 : 0)).map((d) => [
        Plot.dot([d], {x: "date", y: "v", r: 5, fill: d.creux ? brand.bg : donnees.prevision, stroke: donnees.prevision, strokeWidth: d.creux ? 2 : 0}),
        texteFin(d, -2, {fill: donnees.prevision, fontWeight: 600, fontSize: court ? 13 : 14, text: "valeur"}),
        texteFin(d, 13, {fill: ui.muted, fontSize: 12, text: () => mois(d.libelle)})]),
      Plot.tip(survol, Plot.pointerX({x: "date", y: "v", ...TIP,
        title: (d) => `${fmtMonthFR(d.date)} : ${d.quoi}\n${mille(d.v)} sur douze mois` +
          (d.quoi === "prévision" ? `\nfourchette ${mille(d.lo, 10000)} à ${mille(d.hi, 10000)}` : "")})),
    ].filter(Boolean)});
  plot.setAttribute("role", "img");
  plot.setAttribute("aria-label", o.aria ?? "Réalisé et prévision sur douze mois");
  const lignes = [...hist.map((d) => ({date: d.date.toISOString().slice(0, 10), nature: "réalisé", valeur: Math.round(d.v)})),
    ...prev.slice(1).map((d) => ({date: d.date.toISOString().slice(0, 10), nature: "prévision", valeur: Math.round(d.v), bas: Math.round(d.lo), haut: Math.round(d.hi)})),
    ...scen.slice(1).map((d) => ({date: d.date.toISOString().slice(0, 10), nature: "scénario crédit suivant l'OAT", valeur: Math.round(d.v)}))];
  return o.fichier ? withCsvExport(plot, lignes, o.fichier) : plot;
}

/** Les deux bouts de l'ancien, à l'échéance des titres (« fin 2027 », `bout`) : la prévision centrale
 *  et, s'il s'en sépare, le scénario. La fin de la projection ne se lit que sur la page Prévision. */
export const finsAncien = (A) => [
  [A.bout.date, A.bout.v, mille(A.bout.v), "crédit inchangé"],
  ...(A.bout.v_oat == null ? [] : [[A.bout.date, A.bout.v_oat, `≈${NB}${mille(A.bout.v_oat, 10000)}`, "s'il suit l'OAT", true]])];
export const finsChantiers = (C) => [[C.fin.date, C.fin.v, mille(C.fin.v), C.fin.mois]];

/** La légende commune, sous une ou deux courbes. */
export function legendeComparee({scenario = false, reperes = true} = {}) {
  const L = (cls, t) => html`<span><i class=${`hm-cle hm-cle--${cls}`}></i>${t}</span>`;
  return html`<p class="hm-legende-comparee">${L("realise", "réalisé, douze mois glissants")}
    ${L("prevision", "prévision du Baromètre et sa fourchette")}
    ${scenario ? L("scenario", "scénario : le crédit suit l'OAT") : ""}
    ${reperes ? L("autre", "autre prévisionniste, sur son année") : ""}</p>`;
}

/** Une phrase où le nom de chaque prévisionniste devient, une fois, un lien vers sa source. */
export function avecSources(texte, reperes) {
  let restes = [texte];
  for (const r of reperes ?? []) {
    const i = restes.findIndex((t) => typeof t === "string" && t.includes(r.court));
    if (i < 0) continue;
    const j = restes[i].indexOf(r.court);
    restes.splice(i, 1, restes[i].slice(0, j), html`<a href=${r.url}>${r.court}</a>`, restes[i].slice(j + r.court.length));
  }
  return html`<p>${restes}</p>`;
}

/** Deux points sur un axe : leur chiffre (gris) et le nôtre (brique), une ligne par source. */
export function pointsCompares(lignes, w, {aria}) {
  const court = w < 640, H = court ? 92 : 78, x0 = court ? 8 : Math.min(300, w * 0.28), x1 = w - (court ? 8 : 60);
  const vals = lignes.flatMap((l) => [l.lo, l.hi, l.nous, l.scenario ?? l.nous]);
  const lo = Math.min(...vals), hi = Math.max(...vals), m = Math.max((hi - lo) * 0.25, 1);
  const X = (v) => x0 + (v - lo + m) / (hi - lo + 2 * m) * (x1 - x0);
  const ancre = (x) => x < x0 + 34 ? "start" : x > x1 - 34 ? "end" : "middle";
  return svg`<svg viewBox=${`0 0 ${w} ${H * lignes.length + 6}`} width=${w} class="hm-points" role="img" aria-label=${aria}>
    ${lignes.map((l, i) => {
      const y = i * H + (court ? 58 : 34), a = X(l.lo), b = X(l.hi), n = X(l.nous), milieu = (a + b) / 2;
      const txt = (x, yy, t, c, o = {}) => svg`<text x=${x} y=${yy} fill=${c} text-anchor=${o.a ?? "start"} font-size=${o.z ?? 14} font-weight=${o.w ?? 400}>${t}</text>`;
      return svg`${txt(0, court ? y - 40 : y - 2, l.nom, donnees.realise, {w: 600, z: 15})}
        ${court ? "" : txt(0, y + 16, l.sous, ui.muted, {z: 13})}
        <line x1=${x0} x2=${x1} y1=${y} y2=${y} stroke=${ui.border}></line>
        <line x1=${milieu} x2=${n} y1=${y} y2=${y} stroke=${donnees.comparaison} stroke-width="2"></line>
        ${b - a > 2 ? svg`<line x1=${a} x2=${b} y1=${y} y2=${y} stroke=${donnees.comparaison} stroke-width="12" stroke-linecap="round"></line>`
                    : svg`<circle cx=${a} cy=${y} r="7" fill=${donnees.comparaison}></circle>`}
        ${txt(milieu, y + 25, l.lo === l.hi ? mille(l.lo) : `${mille(l.lo)} à ${mille(l.hi)}`, ui.subtle, {a: ancre(milieu), w: 600})}
        ${l.scenario == null ? "" : svg`<circle cx=${X(l.scenario)} cy=${y} r="6" fill=${brand.bg} stroke=${donnees.prevision} stroke-width="2"></circle>`}
        ${l.scenario == null || court ? "" : txt(X(l.scenario), y + 25, `≈${NB}${mille(l.scenario, 10000)}`, donnees.prevision, {a: "middle"})}
        <circle cx=${n} cy=${y} r="7" fill=${donnees.prevision}></circle>
        ${txt(n, y - 14, mille(l.nous), donnees.prevision, {a: ancre(n), w: 600})}`;
    })}</svg>`;
}

/** Le rythme mensuel des chantiers : ce que le cumul sur douze mois lisse. */
export function rythmeMensuel(C, w) {
  const R = C.mensuel.map((d) => ({...d, date: J(d.date)})).filter((d) => d.date >= J("2019-01-01"));
  const reel = R.filter((d) => !d.prevu), prev = [reel.at(-1), ...R.filter((d) => d.prevu)];
  const trim = (d) => `${Math.floor(d.getUTCMonth() / 3) + 1}${d.getUTCMonth() < 3 ? "er" : "e"} trimestre ${d.getUTCFullYear()}`;
  const cent = (v) => mille(v, 100);
  const plot = Plot.plot({width: w, height: 280, marginLeft: 52, marginRight: 72, marginTop: 20, marginBottom: 28,
    style: {background: "transparent", fontSize: "13px", overflow: "visible"},
    x: {type: "utc", label: null, ticks: w < 460 ? 4 : 8, tickFormat: (d) => String(d.getUTCFullYear()), tickSize: 0},
    y: {label: null, ticks: 5, tickFormat: (v) => nf0.format(v), tickSize: 0},
    marks: [
      Plot.gridY({ticks: 5, stroke: ui.borderLight, strokeOpacity: 1}),
      Plot.lineY(reel, {x: "date", y: "v", stroke: donnees.realise, strokeWidth: 2.2}),
      Plot.lineY(prev, {x: "date", y: "v", stroke: donnees.prevision, strokeWidth: 2.2, strokeDasharray: "6 4"}),
      Plot.dot(reel.slice(-1), {x: "date", y: "v", r: 4.5, fill: donnees.realise}),
      Plot.text(reel.slice(-1), {x: "date", y: "v", dy: -15, textAnchor: "end", fill: donnees.realise, fontWeight: 600, ...halo, text: (d) => cent(d.v)}),
      Plot.dot(prev.slice(-1), {x: "date", y: "v", r: 5, fill: donnees.prevision}),
      Plot.text(prev.slice(-1), {x: "date", y: "v", dx: 9, textAnchor: "start", fill: donnees.prevision, fontWeight: 600, text: (d) => cent(d.v)}),
      Plot.tip(R, Plot.pointerX({x: "date", y: "v", ...TIP, title: (d) => `${trim(d.date)}\n${cent(d.v)} logements commencés par mois, ${d.prevu ? "impliqués par la prévision" : "réalisés"}`})),
    ]});
  return withCsvExport(plot, R.map((d) => ({trimestre: d.date.toISOString().slice(0, 10), par_mois: Math.round(d.v), nature: d.prevu ? "prévision" : "réalisé"})), "chantiers-rythme-mensuel");
}
