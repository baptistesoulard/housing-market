// La courbe pleine largeur de l'accueil (maquette éditoriale validée le 2026-12-22, journal 05) :
// le réalisé depuis 2003, l'écart à la moyenne 2010-19 en teinte, la prévision et sa fourchette,
// les chiffres des autres. Dessinée en SVG à la largeur de l'écran, sous le grand chiffre.
// Elle ne fait que poser : chiffres et mois viennent de comparaisons.json.
import {html, svg} from "npm:htl";
import {fmtMonthFR} from "./hm.js";
import {mille} from "./comparaisons.js";
import {donnees, ui, brand} from "./theme.js";

const J = (d) => new Date(`${String(d).slice(0, 10)}T00:00:00Z`);
const abrege = (t) => t.replace(/janvier|février|juillet|septembre|octobre|novembre|décembre/, (m) => ({janvier: "janv.",
  février: "févr.", juillet: "juil.", septembre: "sept.", octobre: "oct.", novembre: "nov.", décembre: "déc."})[m]);
const moyenne = (xs) => xs.reduce((a, b) => a + b, 0) / xs.length;
let numero = 0;

/** `D` : `ancien` ou `chantiers` de comparaisons.json. `o.fin` : {date, v, libelle}, le bout de la
 *  prévision ; `o.sous` : lignes ajoutées sous lui ; `o.sombre` : sur la bande encre. */
export function courbePleine(D, w, o = {}) {
  const tel = w < 900, H = Math.round(o.hauteur ?? (tel ? Math.max(380, Math.min(520, w * 0.62)) : Math.min(900, w * 0.7)));
  const C = o.sombre
    ? {trait: brand.bg, prevu: "#F2936B", texte: "#F7A684", gris: "#B9C1CE", aire: "#2B3850", fond: brand.ink}
    : {trait: donnees.realise, prevu: donnees.prevision, texte: "#A3360F", gris: ui.muted, aire: "#F1ECE1", fond: brand.bg};
  const depuis = w < 640 ? "2015-01-01" : "2003-01-01";
  const tout = D.historique.map(([d, v]) => ({date: J(d), v}));
  const ref = tout.filter((d) => d.date >= J("2010-01-01") && d.date < J("2020-01-01"));
  const normale = moyenne(ref.map((d) => d.v)), hist = tout.filter((d) => d.date >= J(depuis));
  const der = hist.at(-1), fin = J(o.fin.date);
  const prev = [{...der, lo: der.v, hi: der.v}, ...D.prevision.map((p) => ({...p, date: J(p.date)})).filter((p) => p.date <= fin)];
  const autres = (o.autres ?? []).map((r) => ({...r, v: (r.lo + r.hi) / 2, a: J(`${r.annee}-01-01`), b: J(`${r.annee}-12-01`)}));
  // --- échelles
  const vals = [...hist.map((d) => d.v), ...prev.flatMap((d) => [d.lo, d.hi]), ...autres.map((r) => r.v), normale];
  const lo = Math.min(...vals), hi = Math.max(...vals), haut = tel ? 60 : o.haut ?? 90, bas = 34, droite = w < 640 ? 98 : 156;
  const y0 = lo - (hi - lo) * 0.06, X = (d) => (d - hist[0].date) / (fin - hist[0].date) * (w - droite);
  const Y = (v) => haut + (hi - v) / (hi - y0) * (H - haut - bas);
  const T = w < 640 ? {n: 13, m: 15, g: 19, ep: 2.5} : {n: 15, m: 17, g: 26, ep: 3.5};
  const trace = (pts, cle = "v") => "M" + pts.map((d) => `${X(d.date).toFixed(1)},${Y(d[cle]).toFixed(1)}`).join("L");
  const halo = {"stroke": C.fond, "stroke-width": 5, "stroke-linejoin": "round", "paint-order": "stroke"};
  const texte = (x, y, t, a = {}) => svg`<text x=${x} y=${y} fill=${a.c ?? C.gris} font-size=${a.z ?? T.n} font-weight=${a.w ?? 400}
    text-anchor=${a.a ?? "start"} class=${a.serif ? "hm-serif-svg" : ""} ${halo}>${t}</text>`;
  // --- le sommet, et le creux des cinq dernières années (tus s'ils collent au dernier mois)
  const extreme = (rows, f) => rows.reduce((a, b) => (f(b.v, a.v) ? b : a));
  const loin = (d) => X(der.date) - X(d.date) > (w < 640 ? 34 : 60);
  const sommet = extreme(hist, (a, b) => a > b), creux = extreme(hist.slice(-60), (a, b) => a < b);
  const point = (d, dy) => {
    const x = Math.max(44, X(d.date));
    return svg`<circle cx=${X(d.date)} cy=${Y(d.v)} r=${T.ep + 1.5} fill=${C.trait}></circle>
      ${texte(x, Y(d.v) + dy, mille(d.v), {a: "middle", w: 600, z: T.m, c: C.trait})}
      ${texte(x, Y(d.v) + dy + T.m + 2, abrege(fmtMonthFR(d.date)), {a: "middle"})}`;
  };
  // --- l'étiquette de la moyenne : là où la courbe s'en écarte le plus, du côté laissé libre
  const largeur = w < 640 ? 100 : 118, pas = hist.filter((_, i) => i % 3 === 0 && X(hist[i].date) < X(der.date) - largeur);
  const creuxLa = loin(creux) && creux !== sommet;
  const libre = pas.filter((d) => !creuxLa || Math.abs(X(d.date) + largeur / 2 - X(creux.date)) > largeur / 2 + 42).map((d) => {
    const autour = hist.filter((e) => X(e.date) >= X(d.date) - 6 && X(e.date) <= X(d.date) + largeur);
    const dessous = Math.min(...autour.map((e) => Y(normale) - Y(e.v))), dessus = Math.min(...autour.map((e) => Y(e.v) - Y(normale)));
    return dessous > dessus ? {d, marge: dessous, dy: T.n + 5} : {d, marge: dessus, dy: -8};
  }).reduce((a, b) => (b.marge > a.marge ? b : a), {marge: -Infinity});
  const bout = prev.at(-1), xb = X(bout.date), yb = Y(bout.v), id = `hm-trace-${++numero}`;
  const g = 5, annees = [];
  for (let a = Math.ceil(hist[0].date.getUTCFullYear() / g) * g; J(`${a}-01-01`) < fin; a += g) annees.push(a);
  // --- lecture au pointeur : un mois, sa valeur
  const lecture = svg`<g visibility="hidden" pointer-events="none"><line y1=${haut * 0.4} y2=${H - bas} stroke=${C.gris}></line>
    <circle r=${T.ep + 2} fill=${C.trait}></circle><text class="v" font-size=${T.m} font-weight="600" fill=${C.trait} ${halo}></text></g>`;
  const points = [...hist.map((d) => ({...d, quoi: ""})), ...prev.slice(1).map((d) => ({...d, quoi: "prévu, "}))];
  const lire = (e) => {
    const r = fig.getBoundingClientRect(), x = (e.clientX - r.left) * w / r.width;
    const d = points.reduce((a, b) => (Math.abs(X(b.date) - x) < Math.abs(X(a.date) - x) ? b : a));
    const px = X(d.date), [l, c, t] = lecture.children, aGauche = px > w - 260;
    l.setAttribute("x1", px); l.setAttribute("x2", px);
    c.setAttribute("cx", px); c.setAttribute("cy", Y(d.v)); c.setAttribute("fill", d.quoi ? C.prevu : C.trait);
    t.setAttribute("x", px + (aGauche ? -10 : 10)); t.setAttribute("text-anchor", aGauche ? "end" : "start");
    t.setAttribute("y", H - bas - 12); t.textContent = `${fmtMonthFR(d.date)} : ${d.quoi}${mille(d.v)}`;
    lecture.setAttribute("visibility", "visible");
  };
  const fig = svg`<svg viewBox=${`0 0 ${w} ${H}`} width=${w} height=${H} class="hm-pleine" role="img" aria-label=${o.aria}
      onpointermove=${lire} onpointerdown=${lire} onpointerleave=${() => lecture.setAttribute("visibility", "hidden")}>
    <defs><clipPath id=${id}><rect class="hm-devoile" x=${X(der.date)} y="0" width=${w - X(der.date)} height=${H}></rect></clipPath></defs>
    <path d=${`${trace(hist)}L${X(der.date)},${Y(normale)}L0,${Y(normale)}Z`} fill=${C.aire}></path>
    <line x1="0" x2=${xb} y1=${Y(normale)} y2=${Y(normale)} stroke=${C.gris} stroke-dasharray="2 5"></line>
    <g clip-path=${`url(#${id})`}>
      <path d=${`${trace(prev, "hi")}L${[...prev].reverse().map((d) => `${X(d.date)},${Y(d.lo)}`).join("L")}Z`} fill=${C.prevu} opacity="0.2"></path>
      <path d=${trace(prev)} fill="none" stroke=${C.prevu} stroke-width=${T.ep} stroke-dasharray=${`${T.ep * 2.4} ${T.ep * 1.7}`}></path>
      ${autres.map((r) => svg`<line x1=${X(r.a)} x2=${X(r.b)} y1=${Y(r.v)} y2=${Y(r.v)} stroke=${C.gris} stroke-width=${T.ep}></line>
        ${texte(X(r.b) + 11, Y(r.v) + 5, w < 640 ? r.court : `${mille(r.v)}, ${r.court}`, {w: 600})}`)}
      <circle cx=${xb} cy=${yb} r=${T.ep + 3} fill=${C.prevu}></circle>
      ${texte(xb + 12, yb - 4, mille(bout.v), {serif: true, z: T.g, c: C.texte})}
      ${[o.fin.libelle, ...(w < 640 ? [] : o.sous ?? [])].map((t, i) => texte(xb + 12, yb + 15 + i * 19 + (i ? 4 : 0), abrege(t)))}
    </g>
    <path d=${trace(hist)} fill="none" stroke=${C.trait} stroke-width=${T.ep} stroke-linejoin="round"></path>
    ${libre.marge > T.n + 6 ? texte(Math.max(X(libre.d.date), w < 640 ? 20 : 8), Y(normale) + libre.dy, "moyenne 2010-19") : ""}
    <line x1="0" x2=${w} y1=${H - bas} y2=${H - bas} stroke=${C.gris}></line>
    ${annees.map((a) => texte(Math.max(X(J(`${a}-01-01`)), 20), H - bas + 22, a, {a: X(J(`${a}-01-01`)) < 20 ? "start" : "middle"}))}
    ${loin(sommet) ? point(sommet, -(T.m + 18)) : ""}${creuxLa ? point(creux, T.m + 17) : ""}
    <circle cx=${X(der.date)} cy=${Y(der.v)} r=${T.ep + 3} fill=${C.trait}></circle>
    ${w < 640 && !o.auMilieu ? "" : texte(X(der.date) - (o.auMilieu ? 0 : 8), Y(der.v) - (o.auMilieu ? 26 : 18), mille(der.v),
      {serif: true, z: T.g, c: C.trait, a: tel && o.auMilieu ? "middle" : "end"})}
    ${lecture}</svg>`;
  return html`<figure class="hm-pleine-cadre">${fig}</figure>`;
}
