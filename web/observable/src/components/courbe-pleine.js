// Les courbes de l'accueil : dix ans de réalisé, puis la prévision jusqu'à l'échéance du titre.
// Une échelle, des années, une zone « Prévision » nommée, et ce que montre le dessin écrit
// au-dessus. Tout tient sur un écran, sous le grand chiffre (journal 05).
// Elle ne fait que poser : chiffres et mois viennent de comparaisons.json.
import {html, svg} from "npm:htl";
import {fmtMonthFR} from "./hm.js";
import {mille} from "./comparaisons.js";
import {donnees, ui, brand} from "./theme.js";

const J = (d) => new Date(`${String(d).slice(0, 10)}T00:00:00Z`);
const moyenne = (xs) => xs.reduce((a, b) => a + b, 0) / xs.length;

/** Écarte des étiquettes {y, h} qui se toucheraient, sans en changer l'ordre ; `fixe` ne bouge pas. */
function ecarter(etiquettes) {
  const tri = [...etiquettes].sort((a, b) => a.y - b.y), k = tri.findIndex((e) => e.fixe);
  for (let i = k + 1; i < tri.length; i++) tri[i].y = Math.max(tri[i].y, tri[i - 1].y + tri[i - 1].h);
  for (let i = k - 1; i >= 0; i--) tri[i].y = Math.min(tri[i].y, tri[i + 1].y - tri[i].h);
  return tri;
}

/** `D` : `ancien` ou `chantiers` de comparaisons.json. `o.titre` : ce que montre la courbe ;
 *  `o.fin` : {date, v, libelle}, le bout de la prévision ; `o.sombre` : sur la bande encre. */
export function courbePleine(D, w, o = {}) {
  const tel = w < 640, H = o.hauteur ?? (tel ? 340 : 400);
  const C = o.sombre
    ? {trait: brand.bg, prevu: "#F2936B", texte: "#F7A684", gris: "#C5CCD7", filet: "#3A475C", zone: "#2A364A", fond: brand.ink}
    : {trait: donnees.realise, prevu: donnees.prevision, texte: "#A3360F", gris: ui.muted, filet: "#E6E0D3", zone: "#F6F1E6", fond: brand.bg};
  const tout = D.historique.map(([d, v]) => ({date: J(d), v}));
  const normale = moyenne(tout.filter((d) => d.date >= J("2010-01-01") && d.date < J("2020-01-01")).map((d) => d.v));
  const fin = J(o.fin.date), annee0 = fin.getUTCFullYear() - (tel ? 7 : 10);
  const hist = tout.filter((d) => d.date >= J(`${annee0}-01-01`)), der = hist.at(-1);
  const prev = [{...der, lo: der.v, hi: der.v}, ...D.prevision.map((p) => ({...p, date: J(p.date)})).filter((p) => p.date <= fin)];
  const bout = prev.at(-1);
  // Le scénario de crédit, à partir du mois où il se sépare de la prévision.
  const sc = (o.scenario ?? []).map(([d, v]) => ({date: J(d), v})).filter((p) => p.date <= fin);
  const scBout = sc.at(-1);
  if (sc.length) { const av = prev.filter((p) => p.date < sc[0].date).at(-1); if (av) sc.unshift(av); }
  const autres = (o.autres ?? []).map((r) => ({...r, v: (r.lo + r.hi) / 2, a: J(`${r.annee}-01-01`), b: J(`${r.annee}-12-01`)}));
  // --- échelles : des marges, une graduation tous les 50 000 ou 100 000
  const vals = [...hist.map((d) => d.v), ...prev.flatMap((d) => [d.lo, d.hi]), ...autres.map((r) => r.v), normale];
  const lo = Math.min(...vals), hi = Math.max(...vals), pas = hi - lo > 300000 ? 100000 : 50000;
  const court = (v) => v >= 1e6 ? `${(v / 1e6).toFixed(1).replace(".", ",")} M` : `${v / 1000} k`;
  const bas = Math.floor((lo - (hi - lo) * 0.12) / pas) * pas, sommetAxe = hi + (hi - lo) * 0.16;
  const M = {l: tel ? 40 : 76, r: tel ? (autres.length ? 98 : 86) : 214, t: 34, b: 30}, T = tel ? {n: 13, m: 14, g: 20} : {n: 15, m: 16, g: 28};
  const X = (d) => M.l + (d - hist[0].date) / (fin - hist[0].date) * (w - M.l - M.r);
  const Y = (v) => M.t + (sommetAxe - v) / (sommetAxe - bas) * (H - M.t - M.b);
  const trace = (pts, cle = "v") => "M" + pts.map((d) => `${X(d.date).toFixed(1)},${Y(d[cle]).toFixed(1)}`).join("L");
  const halo = {"stroke": C.fond, "stroke-width": 4, "stroke-linejoin": "round", "paint-order": "stroke"};
  const texte = (x, y, t, a = {}) => svg`<text x=${x} y=${y} fill=${a.c ?? C.gris} font-size=${a.z ?? T.n} font-weight=${a.w ?? 400}
    text-anchor=${a.a ?? "start"} class=${a.serif ? "hm-serif-svg" : ""} ${a.nu ? {} : halo}>${t}</text>`;
  const grad = [];
  for (let v = bas; v <= sommetAxe; v += pas) grad.push(v);
  const annees = [];
  for (let a = annee0; a <= fin.getUTCFullYear(); a++) annees.push(a);
  const xa = (a) => X(J(`${a}-01-01`)), largeurAn = xa(annee0 + 1) - xa(annee0);
  // --- le sommet et le creux de la période, s'ils ne collent pas au dernier mois
  const extreme = (rows, f) => rows.reduce((a, b) => (f(b.v, a.v) ? b : a));
  const loin = (d) => X(der.date) - X(d.date) > (tel ? 48 : 90) && X(d.date) - M.l > 40;
  const repere = (d, dy) => svg`<circle cx=${X(d.date)} cy=${Y(d.v)} r="4.5" fill=${C.trait}></circle>
    ${texte(X(d.date), Y(d.v) + dy, mille(d.v), {a: "middle", w: 600, z: T.m, c: C.trait})}
    ${texte(X(d.date), Y(d.v) + dy + T.n + 3, mois(d.date), {a: "middle"})}`;
  const nomNormale = tel ? "moyenne 2010-19" : `moyenne 2010-19 : ${mille(normale)}`;
  const mois = (d) => tel ? fmtMonthFR(d).replace(/^(janv|févr|sept|oct|nov|déc)[^ ]+/, "$1.") : fmtMonthFR(d);
  const sommet = extreme(hist, (a, b) => a > b), creux = extreme(hist, (a, b) => a < b);
  // --- à droite : la prévision, les bouts de sa fourchette, les autres
  const xb = X(bout.date), dix = (v) => mille(v, 10000);
  const droite = ecarter([
    {y: Y(bout.v), h: tel ? 40 : 46, fixe: true, dessin: (y) => svg`${texte(xb + 14, y + 6, mille(bout.v), {serif: true, z: T.g, c: C.texte})}
      ${texte(xb + 14, y + 6 + T.n + 5, tel ? o.fin.libelle.replace("décembre", "déc.") : o.fin.libelle)}`},
    {y: Y(bout.hi), h: tel ? 26 : 30, dessin: (y) => texte(xb + 14, y + 5, tel ? dix(bout.hi) : `haut de fourchette ${dix(bout.hi)}`, {c: C.texte})},
    {y: Y(bout.lo), h: 20, dessin: (y) => texte(xb + 14, y + 5, tel ? dix(bout.lo) : `bas de fourchette ${dix(bout.lo)}`, {c: C.texte})},
    ...(scBout ? [{y: Y(scBout.v), h: tel ? 30 : 34, dessin: (y) => svg`${texte(xb + 14, y + 6, tel ? mille(scBout.v) : `${mille(scBout.v)} en scénario`, {c: C.texte, w: 600})}
      ${tel ? texte(xb + 14, y + 6 + T.n + 2, "en scénario", {c: C.texte, z: 11}) : ""}`}] : []),
    ...autres.map((r) => ({y: Y(r.v), h: 20, dessin: (y) => texte(xb + 14, y + 5, tel ? `${r.court} ${mille(r.v)}` : `${r.court} : ${mille(r.v)}`, {w: 600})})),
  ]);
  // --- lecture au pointeur : le mois et sa valeur, dans un cartouche en haut du dessin
  const cadre = svg`<rect y="0" height="26" rx="4" fill=${C.trait}></rect>`, dit = svg`<text y="18" font-size=${T.n} font-weight="600" fill=${C.fond} text-anchor="middle"></text>`;
  const fil = svg`<line y1="26" y2=${H - M.b} stroke=${C.trait}></line>`, rond = svg`<circle r="5.5" stroke=${C.fond} stroke-width="2"></circle>`;
  const lecture = svg`<g visibility="hidden" pointer-events="none">${fil}${rond}${cadre}${dit}</g>`;
  const points = [...hist.map((d) => ({...d, quoi: ""})), ...prev.slice(1).map((d) => ({...d, quoi: "prévu "}))];
  const lire = (e) => {
    const r = fig.getBoundingClientRect(), x = (e.clientX - r.left) * w / r.width;
    if (x < M.l - 8 || x > xb + 12) { cacher(); return; }
    const d = points.reduce((a, b) => (Math.abs(X(b.date) - x) < Math.abs(X(a.date) - x) ? b : a)), px = X(d.date);
    fil.setAttribute("x1", px); fil.setAttribute("x2", px);
    rond.setAttribute("cx", px); rond.setAttribute("cy", Y(d.v)); rond.setAttribute("fill", d.quoi ? C.prevu : C.trait);
    dit.textContent = `${fmtMonthFR(d.date)} : ${d.quoi}${mille(d.v)}`;
    const l = dit.textContent.length * T.n * 0.54 + 20, c = Math.max(l / 2, Math.min(w - l / 2, px));
    dit.setAttribute("x", c); cadre.setAttribute("x", c - l / 2); cadre.setAttribute("width", l);
    lecture.setAttribute("visibility", "visible");
  };
  const cacher = () => lecture.setAttribute("visibility", "hidden");
  const fig = svg`<svg viewBox=${`0 0 ${w} ${H}`} width=${w} height=${H} class="hm-pleine" role="img" aria-label=${o.aria}
      onpointermove=${lire} onpointerdown=${lire} onpointerleave=${cacher}>
    <rect x=${X(der.date)} y=${M.t - 6} width=${xb - X(der.date)} height=${H - M.b - M.t + 6} fill=${C.zone}></rect>
    ${grad.map((v) => svg`<line x1=${M.l} x2=${xb} y1=${Y(v)} y2=${Y(v)} stroke=${v === bas ? C.gris : C.filet}></line>
      ${texte(M.l - (tel ? 6 : 12), Y(v) + 5, tel ? court(v) : mille(v), {a: "end", nu: true})}`)}
    ${annees.map((a) => svg`<line x1=${xa(a)} x2=${xa(a)} y1=${H - M.b} y2=${H - M.b + 5} stroke=${C.gris}></line>
      ${tel && (a - annee0) % 2 === 0 ? "" : texte(xa(a) + (a === fin.getUTCFullYear() ? xb - xa(a) : largeurAn) / 2, H - 8, a, {a: "middle", nu: true})}`)}
    <line x1=${M.l} x2=${xb} y1=${Y(normale)} y2=${Y(normale)} stroke=${C.gris} stroke-width="1.5" stroke-dasharray="2 5"></line>
    ${der.v < normale ? texte(X(der.date) - 8, Y(normale) - 8, nomNormale, {a: "end"}) : texte(M.l + 6, Y(normale) + T.n + 5, nomNormale)}
    ${texte((X(der.date) + xb) / 2, M.t - 14, "Prévision", {a: "middle", w: 600, c: C.texte})}
    <g class="hm-apparait">
      <path d=${`${trace(prev, "hi")}L${[...prev].reverse().map((d) => `${X(d.date)},${Y(d.lo)}`).join("L")}Z`} fill=${C.prevu} opacity="0.22"></path>
      <path d=${trace(prev)} fill="none" stroke=${C.prevu} stroke-width="3" stroke-dasharray="7 5"></path>
      ${autres.map((r) => svg`<line x1=${X(r.a)} x2=${X(r.b)} y1=${Y(r.v)} y2=${Y(r.v)} stroke=${C.gris} stroke-width="3"></line>`)}
      ${scBout ? svg`<path d=${trace(sc)} fill="none" stroke=${C.prevu} stroke-width="3" stroke-dasharray="1 6" stroke-linecap="round"></path>
        <circle cx=${xb} cy=${Y(scBout.v)} r="5" fill=${C.fond} stroke=${C.prevu} stroke-width="2.5"></circle>` : ""}
      <circle cx=${xb} cy=${Y(bout.v)} r="6" fill=${C.prevu}></circle>
      ${droite.map((e) => e.dessin(e.y))}
    </g>
    <path d=${trace(hist)} fill="none" stroke=${C.trait} stroke-width=${tel ? 2.5 : 3} stroke-linejoin="round"></path>
    ${loin(sommet) ? repere(sommet, -(T.n + 14)) : ""}${loin(creux) ? repere(creux, T.m + 10) : ""}
    <circle cx=${X(der.date)} cy=${Y(der.v)} r="6" fill=${C.trait}></circle>
    ${texte(X(der.date) - 4, Y(der.v) - (o.sombre ? 36 : 38), mille(der.v), {serif: true, z: T.g, c: C.trait, a: "end"})}
    ${texte(X(der.date) - 4, Y(der.v) - (o.sombre ? 18 : 19), fmtMonthFR(der.date), {a: "end"})}
    ${lecture}</svg>`;
  return html`<figure class="hm-pleine-cadre"><figcaption>${o.titre} <span>L'axe ne part pas de zéro.</span></figcaption>${fig}</figure>`;
}
