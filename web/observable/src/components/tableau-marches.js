// Le tableau de bord de la Synthèse (maquette validée le 2026-12-22, journal 05) : cinq marchés,
// un curseur de mois partagé, trois périodes, deux chemins de crédit ; puis nos prévisions face à
// celles des autres, sur un axe. Les séries et les phrases viennent de synthese_tableau.json
// (web/export/synthese_tableau.py) et de comparaisons.json ; ici, on ne fait que poser.
import {html, svg} from "npm:htl";
import {fmtMonthFR, picto} from "./hm.js";
import {mille, avecSources} from "./comparaisons.js";
import {donnees, ui} from "./theme.js";

const NB = "\u00a0";
const rang = (d) => +d.slice(0, 4) * 12 + +d.slice(5, 7) - 1;
const nomMois = (r) => fmtMonthFR(new Date(Date.UTC(Math.floor(r / 12), r % 12, 1)));
const nombre = (v, n) => { const [e, d] = Math.abs(v).toFixed(n).split("."); return e.replace(/\B(?=(\d{3})+$)/g, NB) + (d ? `,${d}` : ""); };
// Vrai signe moins, jamais de zéro signé.
const signe = (v, n) => { const t = nombre(v, n); return /[1-9]/.test(t) ? (v < 0 ? "−" : "+") + t : t; };
const points = (d) => `${signe(d, 0)}${NB}pt${Math.abs(d) < 1.5 ? "" : "s"}`;

/** La façon de lire chaque marché : sa valeur, son évolution sur un an, son écart à la normale. */
const volume = (format) => ({format, an: (a, b) => { const p = (a / b - 1) * 100; return `${signe(p, Math.abs(p) >= 9.95 ? 0 : 1)}${NB}%`; },
  ecart: (a, n) => `${signe((a / n - 1) * 100, 0)}${NB}%`});
const LECTURE = {
  credit: {format: (v) => `${nombre(v, 2)}${NB}%`, an: (a, b) => `${signe(a - b, 1)}${NB}pt`, ecart: (a, n) => `${signe(a - n, 1)}${NB}pt`},
  ancien: volume((v) => mille(v * 1000)), neuf: volume((v) => mille(v * 1000)),
  locaux: volume((v) => `${nombre(v, 1)}${NB}M${NB}m²`),
  // Un solde d'opinion : ses écarts sont des points, jamais des pourcentages.
  renovation: {format: (v) => (v < 0 && Math.round(v) ? "−" : "") + nombre(v, 0), an: (a, b) => points(a - b), ecart: (a, n) => points(a - n)}};

const H = 112, M = {l: 4, r: 8, t: 8, b: 22};

/** Le tableau et ses commandes. */
export function tableauMarches(T) {
  const lignes = T.lignes.map((m) => ({...m, i0: rang(m.debut), L: LECTURE[m.cle]}));
  const dernier = Math.max(...lignes.map((m) => m.i0 + m.v.length - 1));
  const finX = Math.max(...lignes.map((m) => m.i0 + m.v.length - 1 + (m.prevision?.c.length ?? 0)));
  const debut = Math.min(...lignes.map((m) => m.i0));
  const commun = Math.min(...lignes.map((m) => m.i0 + m.v.length - 1));
  // Le crédit qui suit les taux de marché s'affiche d'abord (choix de Baptiste, 2026-12-23).
  const suitDabord = T.choix ? 1 : 0;
  const etat = {depuis: 1, suit: suitDabord, w: suitDabord, mois: null};
  const x0 = () => [Math.max(debut, finX - 12 * 6), Math.max(debut, finX - 12 * 11), debut][etat.depuis];
  const calme = matchMedia("(prefers-reduced-motion: reduce)");
  // --- une ligne : ses éléments, créés une fois, mis à jour ensuite
  const vues = lignes.map((m) => {
    const p = (cls) => svg`<path class=${cls} fill="none"></path>`;
    const v = {m, val: html`<div role="cell" class="hm-tb-val"></div>`, an: html`<span></span>`, ec: html`<span></span>`,
      bande: svg`<path fill=${donnees.prevision}></path>`, norme: svg`<line stroke="#6B7280" stroke-dasharray="2 4"></line>`,
      central: svg`<path fill="none" stroke=${donnees.prevision} stroke-width="1.5" stroke-dasharray="2 4" opacity="0.6"></path>`,
      prevu: svg`<path fill="none" stroke=${donnees.prevision} stroke-width="2" stroke-dasharray="6 4"></path>`,
      reel: svg`<path fill="none" stroke=${donnees.realise} stroke-width="2" stroke-linejoin="round"></path>`,
      fil: p("hm-tb-fil"), rond: svg`<circle r="4" fill=${donnees.realise} stroke="#fff" stroke-width="1.5"></circle>`,
      ans: svg`<g fill=${ui.muted} font-size="13" text-anchor="middle"></g>`, suite: html`<strong></strong>`};
    v.svg = svg`<svg height=${H} role="img">${v.norme}${v.bande}${v.central}${v.prevu}${v.reel}${v.fil}${v.rond}${v.ans}</svg>`;
    v.svg.setAttribute("aria-label", `${m.nom} depuis ${m.debut.slice(0, 4)}, face à la normale 2010-19${m.prevision ? ", et prévision" : ""}`);
    v.cadre = html`<div role="cell" class="hm-tb-courbe">${v.svg}</div>`;
    const viser = (e) => {
      const r = v.cadre.getBoundingClientRect(), x = e.clientX - r.left;
      const k = Math.round(x0() + (x - M.l) / (r.width - M.l - M.r) * (finX - x0()));
      choisir(Math.max(x0(), Math.min(dernier, k)));
    };
    v.cadre.addEventListener("pointermove", (e) => { if (e.pointerType === "mouse" || e.buttons) viser(e); });
    v.cadre.addEventListener("pointerdown", viser);
    v.cadre.addEventListener("pointerleave", (e) => { if (e.pointerType === "mouse") choisir(null); });
    v.el = html`<div role="row" class="hm-tb-ligne">
      <div role="cell" class="hm-tb-nom">${picto(m.cle, {taille: 44}) ?? ""}<div><h2><a href=${`.${m.lien.path}`}>${m.nom}</a></h2><small>${m.unite}</small></div></div>
      ${v.val}
      <div role="cell" class="hm-tb-var"><span class="hm-tb-tel">sur un an&nbsp;: </span>${v.an}</div>
      <div role="cell" class="hm-tb-var"><span class="hm-tb-tel">face à la normale&nbsp;: </span>${v.ec}</div>
      ${v.cadre}
      <div role="cell" class=${`hm-tb-suite${m.prevision ? "" : " hm-tb-suite--sans"}`}>${v.suite}
        ${m.autres.map((a) => html`<span><a href=${a.url}>${a.court}</a>&nbsp;: ${a.texte}</span>`)}</div></div>`;
    return v;
  });
  const enTete = html`<div role="columnheader" class="hm-tb-mois"></div>`;
  function dessiner() {
    const a0 = x0(), jour = etat.mois ?? dernier;
    enTete.textContent = nomMois(etat.mois ?? commun);
    for (const v of vues) {
      const {m} = v, bout = m.i0 + m.v.length - 1, W = Math.max(180, v.cadre.clientWidth || 360);
      const vus = m.v.map((y, i) => [m.i0 + i, y]).filter(([r, y]) => r >= a0 && y != null);
      const P = m.prevision, mil = P?.c.map((c, i) => c + (P.o[i] - c) * etat.w);
      const tout = [...vus.map((d) => d[1]), m.normale, ...(P ? [...P.c, ...P.o, ...(P.lo ?? []), ...(P.hi ?? [])] : [])];
      const lo = Math.min(...tout), hi = Math.max(...tout), marge = (hi - lo) * 0.05 || 1;
      const X = (r) => M.l + (r - a0) / (finX - a0) * (W - M.l - M.r), Y = (y) => M.t + (hi + marge - y) / (hi - lo + 2 * marge) * (H - M.t - M.b);
      const trace = (pts) => pts.length ? "M" + pts.map(([r, y]) => `${X(r).toFixed(1)},${Y(y).toFixed(1)}`).join("L") : "";
      const der = vus.at(-1), suite = (xs) => [der, ...xs.map((y, i) => [bout + 1 + i, y])];
      v.svg.setAttribute("width", W); v.svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
      v.reel.setAttribute("d", trace(vus));
      for (const [k, y] of [["x1", M.l], ["x2", W - M.r], ["y1", Y(m.normale)], ["y2", Y(m.normale)]]) v.norme.setAttribute(k, y);
      v.prevu.setAttribute("d", P ? trace(suite(mil)) : "");
      // Le scénario n'a pas de fourchette : elle s'efface, et la prévision centrale reste en fin pointillé.
      v.central.setAttribute("d", P && etat.w > 0.02 && P.lo && P.o.some((o, i) => o !== P.c[i]) ? trace(suite(P.c)) : "");
      v.bande.setAttribute("d", P?.lo ? `${trace(suite(P.hi))}L${trace(suite(P.lo).reverse()).slice(1)}Z` : "");
      v.bande.setAttribute("opacity", m.cle === "ancien" ? 0.2 * (1 - etat.w) : 0.2);
      const pas = Math.max(1, Math.ceil((finX - a0) / 12 / Math.max(2, W / 80))), ans = [];
      for (let a = Math.ceil(a0 / 12); a * 12 <= finX; a++) if (a % pas === 0 && X(a * 12) > 16 && X(a * 12) < W - 16)
        ans.push(svg`<text x=${X(a * 12)} y=${H - 5}>${a}</text>`);
      v.ans.replaceChildren(...ans);
      // --- le mois lu : le dernier de chaque série, ou celui du curseur
      const j = Math.min(jour, bout) - m.i0, y = m.v[j], avant = m.v[j - 12];
      v.val.textContent = y == null ? "n. c." : m.L.format(y);
      v.an.textContent = y == null || avant == null ? "n. c." : m.L.an(y, avant);
      v.ec.textContent = y == null ? "n. c." : m.L.ecart(y, m.normale);
      v.rond.setAttribute("visibility", y == null ? "hidden" : "visible");
      if (y != null) { v.rond.setAttribute("cx", X(m.i0 + j)); v.rond.setAttribute("cy", Y(y)); }
      v.fil.setAttribute("d", etat.mois == null ? "" : `M${X(m.i0 + j)},${M.t}V${H - M.b}`);
      v.suite.textContent = m.suite[etat.suit];
    }
    curseur.min = a0; curseur.value = jour;
    curseur.setAttribute("aria-valuetext", nomMois(jour));
    lu.textContent = nomMois(etat.mois ?? commun);
    retour.style.visibility = etat.mois == null ? "hidden" : "visible";
    note.hidden = !etat.suit;
  }
  let attente = 0;
  const redessiner = () => { attente ||= requestAnimationFrame(() => { attente = 0; dessiner(); }); };
  function choisir(k) { const m = k != null && k >= dernier ? null : k; if (m !== etat.mois) { etat.mois = m; redessiner(); } }
  // --- les commandes
  const groupe = (nom, choix, actif, agir) => {
    const bs = choix.map((t, i) => html`<button type="button" aria-pressed=${String(i === actif)} onclick=${() => {
      bs.forEach((b, k) => b.setAttribute("aria-pressed", String(k === i))); agir(i); }}>${t}</button>`);
    return html`<div class="hm-tb-choix"><span>${nom}</span><div role="group" aria-label=${nom}>${bs}</div></div>`;
  };
  let image = 0;
  const suivre = (i) => {
    etat.suit = i;
    cancelAnimationFrame(image);
    if (calme.matches) { etat.w = i; dessiner(); return; }
    const de = etat.w, t0 = performance.now(), pas = (t) => {
      const x = Math.min(1, Math.max(0, (t - t0) / 480));
      etat.w = de + (i - de) * (1 - (1 - x) ** 3);
      dessiner();
      if (x < 1) image = requestAnimationFrame(pas);
    };
    image = requestAnimationFrame(pas);
  };
  const curseur = html`<input type="range" id="hm-tb-curseur" max=${dernier} step="1" oninput=${(e) => choisir(+e.target.value)}>`;
  const lu = html`<b></b>`;
  const retour = html`<button type="button" class="hm-tb-retour" onclick=${() => choisir(null)}>Dernier mois</button>`;
  const note = html`<p class="hm-tb-note" hidden>Ce choix ne joue que sur le crédit et les ventes anciennes. Le crédit qui suit les taux de marché est un scénario, sans fourchette&nbsp;; notre prévision, elle, garde le crédit à son niveau actuel.</p>`;
  const tete = (t, cls = "") => html`<div role="columnheader" class=${cls}>${t}</div>`;
  const el = html`<div class="hm-tb">
    <div class="hm-tb-commandes">
      ${T.choix ? groupe("Si le crédit", T.choix, suitDabord, suivre) : ""}
      ${groupe("Période", ["5 ans", "10 ans", "Depuis 2003"], 1, (i) => { etat.depuis = i; etat.mois = null; dessiner(); })}
      <div class="hm-tb-choix hm-tb-curseur"><label for="hm-tb-curseur">Mois&nbsp;: ${lu}</label>${curseur}${retour}</div>
    </div>
    ${note}
    <div role="table" aria-label="Les cinq marchés, au même mois" class="hm-tb-table">
      <div role="row" class="hm-tb-ligne hm-tb-tete">${tete("Marché")}${enTete}${tete("Sur un an", "d")}${tete("Face à la normale", "d")}${tete("Évolution et prévision")}${tete("Et ensuite")}</div>
      ${vues.map((v) => v.el)}</div></div>`;
  new ResizeObserver(redessiner).observe(el);
  dessiner();
  return el;
}

/** Notre prévision (rond plein), sa fourchette, notre scénario (rond creux) et les autres (carrés gris). */
function etendue({lo, hi, v, scenario, autres, aria}, w) {
  const H = 118, y = 52, vals = [lo, hi, v, ...autres.map((a) => a.v), ...(scenario ? [scenario] : [])];
  const mn = Math.min(...vals), mx = Math.max(...vals), m = (mx - mn) * 0.12, X = (z) => 14 + (z - mn + m) / (mx - mn + 2 * m) * (w - 28);
  const t = (x, yy, s, o = {}) => svg`<text x=${x} y=${yy} fill=${o.c ?? ui.muted} font-size=${o.z ?? 13} font-weight=${o.w ?? 400} text-anchor=${o.a ?? "middle"}>${s}</text>`;
  const pas = [10000, 20000, 25000, 50000, 100000, 200000].find((p) => (mx - mn + 2 * m) / p <= Math.max(3, w / 95)) ?? 200000;
  const grad = [];
  for (let z = Math.ceil((mn - m) / pas) * pas; z <= mx + m; z += pas) if (X(z) > 26 && X(z) < w - 26) grad.push(z);
  // Prévision et scénario proches : chaque chiffre s'écarte de son côté.
  const pres = scenario != null && Math.abs(X(v) - X(scenario)) < 74, gauche = scenario != null && scenario < v;
  // Les noms des autres sous leur carré ; deux carrés trop proches : le second nom part vers la droite.
  const tri = [...autres].sort((a, b) => a.v - b.v);
  return svg`<svg viewBox=${`0 0 ${w} ${H}`} width=${w} height=${H} role="img" aria-label=${aria}>
    <line x1="4" x2=${w - 4} y1=${y} y2=${y} stroke=${ui.border}></line>
    <rect x=${X(lo)} y=${y - 11} width=${X(hi) - X(lo)} height="22" fill=${donnees.prevision} opacity="0.2"></rect>
    ${grad.map((z) => svg`<line x1=${X(z)} x2=${X(z)} y1="90" y2="95" stroke=${donnees.comparaison}></line>${t(X(z), 110, mille(z))}`)}
    ${tri.map((a, i) => svg`<rect x=${X(a.v) - 6} y=${y - 6} width="12" height="12" fill="#fff" stroke=${ui.muted} stroke-width="2"></rect>
      ${t(X(a.v), y + 27, a.court, {w: 600, a: i && X(a.v) - X(tri[i - 1].v) < 56 ? "start" : "middle"})}`)}
    ${scenario == null ? "" : svg`<circle cx=${X(scenario)} cy=${y} r="6.5" fill="#fff" stroke=${donnees.prevision} stroke-width="2"></circle>
      ${t(X(scenario) + (pres ? (gauche ? 4 : -4) : 0), 28, mille(scenario, 10000), {c: "#A3360F", w: 700, z: 15, a: pres ? (gauche ? "end" : "start") : "middle"})}`}
    <circle cx=${X(v)} cy=${y} r="7.5" fill=${donnees.prevision}></circle>
    ${t(X(v) + (pres ? (gauche ? -4 : 4) : 0), 28, mille(v), {c: "#A3360F", w: 700, z: 15, a: pres ? (gauche ? "start" : "end") : "middle"})}</svg>`;
}

const autres = (D) => (D.reperes ?? []).map((r) => ({court: r.court, v: (r.lo + r.hi) / 2}));

/** Deux cartes : l'ancien et les chantiers, nos prévisions face à celles des autres. */
export function faceAuxAutres(comp, resize) {
  const A = comp.ancien, C = comp.chantiers;
  const carte = (sur, D, donneesAxe, legende, vers, lien) => html`<div class="hm-tb-carte"><p class="hm-face-sur">${sur}</p><h3>${D.titre_carte}</h3>
    ${resize((w) => etendue(donneesAxe, w))}
    <p class="hm-tb-legende">${legende}</p>${avecSources(D.texte_carte, D.reperes)}<a class="hm-lien-fort" href=${vers}>${lien}</a></div>`;
  return html`<section class="hm-tb-face"><h2>${comp.titre_section}</h2><div>
    ${A ? carte("Logement ancien, ventes sur un an", A, {...A.bout, scenario: A.bout.v_oat, autres: autres(A), aria: `Ventes anciennes, ${A.bout.label} : prévision du Baromètre, sa fourchette et les chiffres des autres prévisionnistes`},
      `Rond plein : notre prévision, et sa fourchette.${A.bout.v_oat == null ? "" : " Rond creux : le scénario où le crédit suit les taux de marché."} Carrés : les autres.`, "./previsions", "Voir la prévision des ventes") : ""}
    ${C ? carte("Logement neuf, mises en chantier sur un an", C, {...C.fin, autres: autres(C), aria: `Mises en chantier, ${C.fin.mois} : prévision du Baromètre, sa fourchette et le chiffre de la FFB`},
      "Rond plein : notre prévision, et sa fourchette. Carré : la FFB.", "./previsions-comparees", "Comparer les prévisions") : ""}
  </div></section>`;
}
