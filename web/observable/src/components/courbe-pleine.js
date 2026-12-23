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

/** `D` : `ancien` ou `chantiers` de comparaisons.json. `o.titre` : ce que montre la courbe ;
 *  `o.fin` : {date, v, libelle}, le bout de la prévision ; `o.sombre` : sur la bande encre. */
export function courbePleine(D, w, o = {}) {
  const tel = w < 640, H = o.hauteur ?? (tel ? 340 : 400);
  const C = o.sombre
    ? {trait: brand.bg, prevu: "#F2936B", texte: "#F7A684", gris: "#C5CCD7", filet: "#3A475C", second: "#8A94A6", zone: "#2A364A", fond: brand.ink}
    : {trait: donnees.realise, prevu: donnees.prevision, texte: "#A3360F", gris: ui.muted, filet: "#E6E0D3", second: "#8A94A6", zone: "#F6F1E6", fond: brand.bg};
  const tout = D.historique.map(([d, v]) => ({date: J(d), v}));
  const normale = moyenne(tout.filter((d) => d.date >= J("2010-01-01") && d.date < J("2020-01-01")).map((d) => d.v));
  // `o.periode` : les années de la frise de la page. Si elle s'arrête avant le dernier mois connu, on
  // regarde le passé : ni prévision, ni prévisionnistes, ni légende.
  const [de, a_] = o.periode ?? [];
  // `o.sansPrevision` : un marché que le site ne prévoit pas.
  const ancienne = a_ != null && a_ < tout.at(-1).date.getUTCFullYear();
  const passe = ancienne || !!o.sansPrevision;
  const fin = ancienne ? J(`${a_}-12-01`) : o.sansPrevision ? tout.at(-1).date : J(o.fin.date);
  // `o.fmt`, `o.fmtAxe`, `o.pas` : une autre unité que des logements (des millions de m²).
  const chiffre = o.fmt ?? mille;
  const depuis = de ?? fin.getUTCFullYear() - (tel ? 7 : 10);
  const hist = tout.filter((d) => d.date >= J(`${depuis}-01-01`) && d.date <= fin), der = hist.at(-1);
  const annee0 = hist[0].date.getUTCFullYear();
  // `o.double` : une seconde série réalisée, en gris fin ({nom, seconde, rows}), sur la même échelle ;
  // elle est nommée au-dessus du dessin, jamais sur lui.
  const second = (o.double?.rows ?? []).map(([d, v]) => ({date: J(d), v})).filter((d) => d.date >= hist[0].date && d.date <= der.date);
  const central = [{...der, lo: der.v, hi: der.v}, ...D.prevision.map((p) => ({...p, date: J(p.date)})).filter((p) => p.date <= fin)];
  // Avec un scénario de crédit, le dessin ne montre que lui (choix de Baptiste, 2026-12-23) : la
  // prévision jusqu'au mois où ils se séparent, puis le scénario, sans fourchette puisqu'il n'en a pas.
  const sc = (o.scenario ?? []).map(([d, v]) => ({date: J(d), v})).filter((p) => p.date <= fin);
  const scenario = sc.length > 0;
  const prev = scenario ? [...central.filter((p) => p.date < sc[0].date), ...sc] : central;
  const bout = prev.at(-1);
  const autres = (passe ? [] : o.autres ?? []).map((r) => ({...r, v: (r.lo + r.hi) / 2, mois: J(`${r.annee}-12-01`)}));
  // --- échelles : des marges, une graduation tous les 50 000 ou 100 000
  // `couloir` : la zone d'incertitude de la prévision à crédit inchangé, derrière le scénario, sans
  // texte sur elle ni ligne centrale (demande de Baptiste, 2026-12-23).
  const couloir = scenario && o.couloir ? central : null;
  const zone = (pts) => svg`<path d=${`${trace(pts, "hi")}L${[...pts].reverse().map((d) => `${X(d.date)},${Y(d.lo)}`).join("L")}Z`} fill=${C.prevu} opacity="0.22"></path>`;
  const vals = [...hist.map((d) => d.v), ...second.map((d) => d.v), ...(couloir ?? []).flatMap((d) => [d.lo, d.hi]), ...prev.flatMap((d) => (scenario ? [d.v] : [d.lo, d.hi])), ...autres.map((r) => r.v), normale];
  const lo = Math.min(...vals), hi = Math.max(...vals), pas = o.pas ?? (hi - lo > 300000 ? 100000 : 50000);
  const court = o.fmtAxe ?? ((v) => v >= 1e6 ? `${(v / 1e6).toFixed(1).replace(".", ",")} M` : `${v / 1000} k`);
  const bas = Math.floor((lo - (hi - lo) * 0.12) / pas) * pas, sommetAxe = hi + (hi - lo) * 0.16;
  const M = {l: tel ? 40 : 76, r: passe ? 14 : tel ? 92 : 340, t: 34, b: 30}, T = tel ? {n: 13, m: 14, g: 20} : {n: 15, m: 16, g: 28};
  const X = (d) => M.l + (d - hist[0].date) / (fin - hist[0].date) * (w - M.l - M.r);
  const Y = (v) => M.t + (sommetAxe - v) / (sommetAxe - bas) * (H - M.t - M.b);
  // Le dernier chiffre s'écrit au-dessus de la seconde courbe quand elle passe là.
  // Sur une période passée, la courbe peut arriver d'en haut : le chiffre se pose au-dessus d'elle.
  const voisins = [...second, ...(passe ? hist : [])].filter((d) => X(d.date) > X(der.date) - (tel ? 55 : 100));
  const yDer = Math.min(Y(der.v), ...voisins.map((d) => Y(d.v) + 8));
  const trace = (pts, cle = "v") => "M" + pts.map((d) => `${X(d.date).toFixed(1)},${Y(d[cle]).toFixed(1)}`).join("L");
  const halo = {"stroke": C.fond, "stroke-width": 4, "stroke-linejoin": "round", "paint-order": "stroke"};
  const texte = (x, y, t, a = {}) => svg`<text x=${x} y=${y} fill=${a.c ?? C.gris} font-size=${a.z ?? T.n} font-weight=${a.w ?? 400}
    text-anchor=${a.a ?? "start"} class=${a.serif ? "hm-serif-svg" : ""} style=${a.u ? "text-decoration:underline;text-underline-offset:3px" : null} ${a.nu ? {} : halo}>${t}</text>`;
  const grad = [];
  for (let v = bas; v <= sommetAxe; v += pas) grad.push(v);
  const annees = [];
  for (let a = annee0; a <= fin.getUTCFullYear(); a++) annees.push(a);
  // Les bords d'une année restent dans le cadre (les séries commencent en décembre), et les noms
  // s'espacent quand la période est longue.
  const xa = (a) => Math.max(M.l, Math.min(X(J(`${a}-01-01`)), w - M.r));
  const pasAn = Math.max(1, Math.ceil((tel ? 40 : 44) / ((w - M.l - M.r) / Math.max(1, annees.length))));
  const nomme = (a) => (fin.getUTCFullYear() - a) % pasAn === 0 && xa(a + 1) - xa(a) > 16;
  // --- le sommet et le creux de la période, s'ils ne collent pas au dernier mois
  const extreme = (rows, f) => rows.reduce((a, b) => (f(b.v, a.v) ? b : a));
  const loin = (d) => X(der.date) - X(d.date) > (tel ? 48 : 90) && X(d.date) - M.l > 40;
  const repere = (d, dy) => svg`<circle cx=${X(d.date)} cy=${Y(d.v)} r="4.5" fill=${C.trait}></circle>
    ${texte(X(d.date), Y(d.v) + dy, chiffre(d.v), {a: "middle", w: 600, z: T.m, c: C.trait})}
    ${texte(X(d.date), Y(d.v) + dy + T.n + 3, mois(d.date), {a: "middle"})}`;
  const nomNormale = tel ? "moy. 2010-19" : `moyenne 2010-19 : ${chiffre(normale)}`;
  const mois = (d) => tel ? fmtMonthFR(d).replace(/^(janv|févr|sept|oct|nov|déc)[^ ]+/, "$1.") : fmtMonthFR(d);
  const sommet = extreme(hist, (a, b) => a > b), creux = extreme(hist, (a, b) => a < b);
  // --- à droite : la prévision, les bouts de sa fourchette, les autres
  // Une légende en colonne, reliée à ses points : la valeur en gras, puis qui l'annonce.
  const xb = X(bout.date);
  const legende = passe ? [] : [
    scenario ? {v: bout.v, qui: "scénario", long: `Baromètre, scénario crédit ${bout.v < central.at(-1).v ? "plus" : "moins"} cher`, c: C.texte}
      : {v: bout.v, qui: "Baromètre", long: "Baromètre", c: C.texte},
    ...autres.map((r) => ({v: r.v, qui: r.court, long: r.court, c: C.gris, url: r.url})),
    ...(o.aussi ? [{...o.aussi, c: C.texte}] : []),
  ].sort((a, b) => b.v - a.v);
  const ecart = tel ? 36 : 30, centre = moyenne(legende.map((e) => Y(e.v)));
  const haut = Math.min(Math.max(centre - ecart * (legende.length - 1) / 2, M.t + 36), H - M.b - ecart * (legende.length - 1) - 16);
  const xl = xb + (tel ? 24 : 42);
  const droite = legende.map((e, i) => {
    const y = haut + i * ecart, coude = xb + (tel ? 9 : 14) + (tel ? 2 : 5) * (i % 2);
    // Le nom d'un autre prévisionniste mène à sa publication ; la ligne entière se touche.
    const nom = (x, yy, t, a = {}) => texte(x, yy, t, {...a, u: !!e.url, nu: !!e.url});  // sans halo : il hacherait le soulignement
    const etiquette = tel ? svg`${texte(xl, y + 3, chiffre(e.v), {w: 700, z: T.m, c: e.c})}${nom(xl, y + 17, e.qui, {z: 12})}`
      : svg`${texte(xl, y + 5, chiffre(e.v), {w: 700, z: T.m, c: e.c})}${nom(xl + 68, y + 5, e.long)}`;
    return svg`<path d=${`M${xb + 8},${Y(e.v)}H${coude}L${xl - (tel ? 8 : 16)},${y}H${xl - 4}`} fill="none" stroke=${C.gris} stroke-width="1" opacity="0.7"></path>
      ${e.url ? svg`<a href=${e.url} target="_blank" rel="noopener" style="text-decoration:none" aria-label=${`${e.qui} : ${chiffre(e.v)}, voir la source`}>
          <rect x=${xl - 4} y=${y - 14} width=${tel ? 72 : 130} height=${ecart} fill="transparent"></rect>${etiquette}</a>` : etiquette}`;
  });
  // --- lecture au pointeur : le mois et sa valeur, dans un cartouche en haut du dessin
  const cadre = svg`<rect y="0" height="26" rx="4" fill=${C.trait}></rect>`, dit = svg`<text y="18" font-size=${T.n} font-weight="600" fill=${C.fond} text-anchor="middle"></text>`;
  const fil = svg`<line y1="26" y2=${H - M.b} stroke=${C.trait}></line>`, rond = svg`<circle r="5.5" stroke=${C.fond} stroke-width="2"></circle>`;
  const lecture = svg`<g visibility="hidden" pointer-events="none">${fil}${rond}${cadre}${dit}</g>`;
  const points = [...hist.map((d) => ({...d, quoi: ""})), ...prev.slice(1).map((d) => ({...d, quoi: scenario ? "scénario " : "prévu "}))];
  const lire = (e) => {
    const r = fig.getBoundingClientRect(), x = (e.clientX - r.left) * w / r.width;
    if (x < M.l - 8 || x > xb + 12) { cacher(); return; }
    const d = points.reduce((a, b) => (Math.abs(X(b.date) - x) < Math.abs(X(a.date) - x) ? b : a)), px = X(d.date);
    fil.setAttribute("x1", px); fil.setAttribute("x2", px);
    rond.setAttribute("cx", px); rond.setAttribute("cy", Y(d.v)); rond.setAttribute("fill", d.quoi ? C.prevu : C.trait);
    const p = d.quoi ? null : second.find((s) => +s.date === +d.date);
    dit.textContent = p ? `${fmtMonthFR(d.date)} : ${chiffre(d.v)} ${o.double.premiere}, ${chiffre(p.v)} ${o.double.seconde}`
      : `${fmtMonthFR(d.date)} : ${d.quoi}${chiffre(d.v)}`;
    const l = dit.textContent.length * T.n * 0.54 + 20, c = Math.max(l / 2, Math.min(w - l / 2, px));
    dit.setAttribute("x", c); cadre.setAttribute("x", c - l / 2); cadre.setAttribute("width", l);
    lecture.setAttribute("visibility", "visible");
  };
  const cacher = () => lecture.setAttribute("visibility", "hidden");
  const fig = svg`<svg viewBox=${`0 0 ${w} ${H}`} width=${w} height=${H} class="hm-pleine" role=${autres.some((r) => r.url) ? "group" : "img"} aria-label=${o.aria}
      onpointermove=${lire} onpointerdown=${lire} onpointerleave=${cacher}>
    ${passe ? "" : svg`<rect x=${X(der.date)} y=${M.t - 6} width=${xb - X(der.date)} height=${H - M.b - M.t + 6} fill=${C.zone}></rect>`}
    ${grad.map((v) => svg`<line x1=${M.l} x2=${xb} y1=${Y(v)} y2=${Y(v)} stroke=${v === bas ? C.gris : C.filet}></line>
      ${texte(M.l - (tel ? 6 : 12), Y(v) + 5, tel || o.fmtAxe ? court(v) : chiffre(v), {a: "end", nu: true})}`)}
    ${annees.map((a) => svg`<line x1=${xa(a)} x2=${xa(a)} y1=${H - M.b} y2=${H - M.b + 5} stroke=${C.gris}></line>
      ${nomme(a) ? texte((xa(a) + (a === fin.getUTCFullYear() ? xb : xa(a + 1))) / 2, H - 8, a, {a: "middle", nu: true}) : ""}`)}
    <line x1=${M.l} x2=${xb} y1=${Y(normale)} y2=${Y(normale)} stroke=${C.gris} stroke-width="1.5" stroke-dasharray="2 5"></line>
    ${second.length ? "" : der.v < normale && !passe ? texte(X(der.date) - 8, Y(normale) - 8, nomNormale, {a: "end"}) : texte(M.l + 6, Y(normale) + T.n + 5, nomNormale)}
    ${passe ? "" : texte((X(der.date) + xb) / 2, M.t - 14, scenario ? "Scénario" : "Prévision", {a: "middle", w: 600, c: C.texte})}
    ${passe ? "" : svg`<g class="hm-apparait">
      ${couloir ? zone(couloir) : ""}
      ${scenario ? svg`<path d=${trace(prev)} fill="none" stroke=${C.prevu} stroke-width="3" stroke-dasharray="1 6" stroke-linecap="round"></path>
        <circle cx=${xb} cy=${Y(bout.v)} r="5.5" fill=${C.fond} stroke=${C.prevu} stroke-width="2.5"></circle>`
      : svg`${zone(prev)}
        <path d=${trace(prev)} fill="none" stroke=${C.prevu} stroke-width="3" stroke-dasharray="7 5"></path>
        <circle cx=${xb} cy=${Y(bout.v)} r="6" fill=${C.prevu}></circle>`}
      ${o.aussi ? svg`<circle cx=${xb} cy=${Y(o.aussi.v)} r="5.5" fill=${C.fond} stroke=${C.prevu} stroke-width="2.5"></circle>` : ""}
      ${autres.map((r) => svg`<path d=${`M${X(r.mois)},${Y(r.v) - 7}l7,7l-7,7l-7,-7Z`} fill=${C.gris} stroke=${C.fond} stroke-width="1.5"></path>`)}
      ${droite}
      ${texte(xl, haut - (tel ? 24 : 30), o.fin.libelle.replace(/^fin/, "Fin"), {w: 700, z: T.m, c: C.trait})}
    </g>`}
    ${second.length ? svg`<path d=${trace(second)} fill="none" stroke=${C.second} stroke-width="1.8" stroke-linejoin="round"></path>` : ""}
    <path d=${trace(hist)} fill="none" stroke=${C.trait} stroke-width=${tel ? 2.5 : 3} stroke-linejoin="round"></path>
    ${loin(sommet) ? repere(sommet, -(T.n + 14)) : ""}${loin(creux) ? repere(creux, T.m + 10) : ""}
    <circle cx=${X(der.date)} cy=${Y(der.v)} r="6" fill=${C.trait}></circle>
    ${texte(X(der.date) - 4, yDer - (o.sombre ? 36 : 38), chiffre(der.v), {serif: true, z: T.g, c: C.trait, a: "end"})}
    ${texte(X(der.date) - 4, yDer - (o.sombre ? 18 : 19), fmtMonthFR(der.date), {a: "end"})}
    ${lecture}</svg>`;
  return html`<figure class="hm-pleine-cadre"><figcaption>${o.titre} <span>L'axe ne part pas de zéro.</span>${second.length ? html`
    <span class="hm-pleine-cles"><i style=${`border-color:${C.trait}`}></i>${o.double.nomA} <i style=${`border-color:${C.second}`}></i>${o.double.nomB} : ${chiffre(second.at(-1).v)} en ${fmtMonthFR(second.at(-1).date)} <i class="hm-cle-normale" style=${`border-color:${C.gris}`}></i>Moyenne 2010-19 ${o.double.deQuoi} : ${chiffre(normale)}</span>` : ""}</figcaption>${fig}</figure>`;
}
