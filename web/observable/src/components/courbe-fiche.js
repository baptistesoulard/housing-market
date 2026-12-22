// La courbe d'un marché sur la fiche du mois : réalisé à l'encre, prévision en brique pointillée,
// fourchette pâle, moyenne 2010-19 en gris. SVG à la main : elle doit tenir à l'impression.
const NS = "http://www.w3.org/2000/svg";
const L = 345, H = 190, GAUCHE = 36;

function el(nom, attributs, texte) {
  const n = document.createElementNS(NS, nom);
  for (const [k, v] of Object.entries(attributs)) n.setAttribute(k, v);
  if (texte != null) n.textContent = texte;
  return n;
}

/** `trajet` : historique [[date, v]] et prevision [{date, v, lo, hi}] ; `bout` : dernier mois tracé. */
export function courbeFiche(trajet, normale, bout) {
  const reel = trajet.historique.filter(([d]) => d >= "2015").map(([d, v]) => [new Date(d), v]);
  const prevu = trajet.prevision.filter((p) => !bout || p.date <= bout).map((p) => ({...p, d: new Date(p.date)}));
  const x0 = +reel[0][0], x1 = +(prevu.at(-1)?.d ?? reel.at(-1)[0]);
  const tout = [...reel.map((p) => p[1]), ...prevu.flatMap((p) => [p.lo, p.hi]), normale ?? reel[0][1]];
  const y0 = Math.min(...tout) * 0.94, y1 = Math.max(...tout) * 1.03;
  const X = (d) => GAUCHE + (d - x0) / (x1 - x0) * (L - GAUCHE - 4);
  const Y = (v) => 6 + (y1 - v) / (y1 - y0) * (H - 24);
  const pt = (d, v) => `${X(d).toFixed(1)},${Y(v).toFixed(1)}`;
  const svg = el("svg", {viewBox: `0 0 ${L} ${H}`, role: "img", "aria-label": "Évolution depuis 2015 et prévision",
    "font-size": 11});
  const pas = y1 > 600000 ? 200000 : 50000;
  for (let v = Math.ceil(y0 / pas) * pas; v < y1; v += pas) {
    svg.append(el("line", {x1: GAUCHE, x2: L, y1: Y(v), y2: Y(v), stroke: "var(--hm-border)"}),
      el("text", {x: 0, y: Y(v) + 4, fill: "var(--hm-muted)"}, `${v / 1000} k`));
  }
  if (normale != null) svg.append(el("line", {x1: GAUCHE, x2: L, y1: Y(normale), y2: Y(normale),
    stroke: "var(--hm-muted)", "stroke-opacity": 0.6, "stroke-width": 1.5}));
  const [dernierD, dernierV] = reel.at(-1);
  if (prevu.length) {
    const bande = [pt(dernierD, dernierV), ...prevu.map((p) => pt(p.d, p.hi)), ...prevu.map((p) => pt(p.d, p.lo)).reverse()];
    svg.append(el("polygon", {points: bande.join(" "), fill: "var(--hm-accent)", "fill-opacity": 0.16}));
  }
  svg.append(el("polyline", {points: reel.map(([d, v]) => pt(d, v)).join(" "), fill: "none",
    stroke: "var(--hm-ink)", "stroke-width": 2}));
  if (prevu.length) svg.append(el("polyline", {points: [pt(dernierD, dernierV), ...prevu.map((p) => pt(p.d, p.v))].join(" "),
    fill: "none", stroke: "var(--hm-accent)", "stroke-width": 2.2, "stroke-dasharray": "4 3"}));
  for (const an of [2016, 2020, 2024, new Date(x1).getFullYear()]) {
    svg.append(el("text", {x: X(+new Date(`${an}-01-01`)), y: H - 3, "text-anchor": "middle", fill: "var(--hm-muted)"}, an));
  }
  return svg;
}
