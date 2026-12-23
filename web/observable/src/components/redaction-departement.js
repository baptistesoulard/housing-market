// Les phrases des 101 fiches départementales (maquette validée le 2026-12-22, journal 05).
//
// Module PUR, sans dépendance ni DOM : importé par la page (`departement/[code].md`) ET par
// `scripts/postbuild.mjs`, qui écrit le titre, le sous-titre et les quatre cases dans le HTML.
// Un robot et un lecteur lisent donc les mêmes mots. Comme les modules `redaction_*.py` : des
// faits en entrée, des phrases en sortie, une branche par situation
// (tests/test_redaction_departement.py).
//
// Aucune préposition devant le nom du département (voir depMeta dans site.config.js) : il est
// apposé, en tête, jamais accordé.
const NB = "\u00a0";
export const NORMALE = "2010-19";
const nf = (v, d = 0) => Number(v).toLocaleString("fr-FR", {minimumFractionDigits: d, maximumFractionDigits: d});
const evol = (a, b) => (a == null || !b ? null : (a / b - 1) * 100);
/** « +52 % », « −2,5 % » : une décimale sous dix, jamais de zéro signé. */
export function signe(v) {
  const d = Math.abs(v) < 9.95 && Math.abs(v - Math.round(v)) >= 0.05 ? 1 : 0, t = nf(Math.abs(v), d);
  return `${Number(Math.abs(v).toFixed(d)) === 0 ? "" : v > 0 ? "+" : "−"}${t}${NB}%`;
}
const sans = (v) => signe(v).replace(/^[+−]/, "");
/** Au millier ; sous dix mille m², à la centaine, sinon les petits départements liraient « 0 ». */
export const surface = (v) => v >= 1e6 ? `${nf(v / 1e6, 1)} M${NB}m²`
  : `${nf(v >= 1e4 ? Math.round(v / 1000) * 1000 : Math.round(v / 100) * 100)}${NB}m²`;
const MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
  "octobre", "novembre", "décembre"];
const mois = (iso) => `${MOIS[+iso.slice(5, 7) - 1]} ${iso.slice(0, 4)}`;
export const trimestre = (iso) => { const q = Math.floor(+iso.slice(5, 7) / 3) + 1;
  return `${q === 1 ? "1er" : q + "e"} trimestre ${iso.slice(0, 4)}`; };

/** Le cumul de quatre trimestres ; `null` là où l'un d'eux manque (la courbe s'interrompt). */
export function cumulVentes(serie) {
  const rang = (iso) => +iso.slice(0, 4) * 4 + (+iso.slice(5, 7) - 1) / 3;
  const par = new Map(serie.dates.map((d, i) => [rang(d), serie.ventes[i]])), out = [];
  for (let r = rang(serie.dates[0]) + 3; r <= rang(serie.dates.at(-1)); r++) {
    const q = [0, 1, 2, 3].map((k) => par.get(r - k));
    out.push({date: `${Math.floor(r / 4)}-${String((r % 4) * 3 + 1).padStart(2, "0")}-01`,
      v: q.some((x) => x == null) ? null : q.reduce((a, b) => a + b, 0)});
  }
  return out;
}

// Sous 3 %, un écart à la normale ne se dit pas ; sous 5 % sur un an, un mouvement non plus
// (séries brutes, bruitées à cette maille).
const place = (ref) => ref == null ? null : Math.abs(ref) < 3 ? 0 : Math.sign(ref);
const sens = (an, seuil = 5) => an == null ? null : Math.abs(an) < seuil ? 0 : Math.sign(an);
const ecart = (ref) => place(ref) === 0 ? "à leur normale"
  : `${nf(Math.abs(ref))}${NB}% ${ref < 0 ? "sous" : "au-dessus de"} la normale`;

function phraseChantiers(sujet, an, ref) {
  const s = sens(an), p = place(ref);
  if (s == null && p == null) return null;
  if (p == null) return `${sujet} ${s > 0 ? "progressent" : s < 0 ? "reculent" : "sont stables"} sur un an`;
  if (s == null) return `${sujet} sont ${ecart(ref)}`;
  if (s > 0) return p < 0 ? `${sujet} repartent, mais restent ${ecart(ref)}` : `${sujet} progressent, ${ecart(ref)}`;
  if (s < 0) return p > 0 ? `${sujet} reculent, mais restent ${ecart(ref)}` : `${sujet} reculent, ${ecart(ref)}`;
  return `${sujet} sont stables, ${ecart(ref)}`;
}

// Une moyenne 2010-19 ne vaut que si la source couvrait la période : les locaux de Mayotte n'y
// sont comptés que depuis 2015, et leur « normale » serait faussée par des années à zéro.
export function normaleLocaux(dep) {
  const L = dep.locaux, A = L?.annuel;
  if (!L?.com?.[2]) return null;
  return A?.annees.some((a, i) => a >= 2010 && a <= 2019 && !A.com[i]) ? null : L.com[2];
}

const faits = (dep) => ({
  lg: dep.logements?.com?.[0] != null ? dep.logements : null, lo: dep.locaux?.com?.[0] != null ? dep.locaux : null,
  an: evol(dep.logements?.com?.[0], dep.logements?.com?.[1]), ref: evol(dep.logements?.com?.[0], dep.logements?.com?.[2]),
  loAn: evol(dep.locaux?.com?.[0], dep.locaux?.com?.[1]), loRef: evol(dep.locaux?.com?.[0], normaleLocaux(dep)),
  ve: dep.couvert && dep.ventes_an?.n ? dep.ventes_an : null,
});

/** Le titre de la fiche : les chantiers de logements, à défaut (Mayotte) ceux des locaux. */
export function titreFiche(dep) {
  const F = faits(dep);
  const p = F.lg ? phraseChantiers("les chantiers de logements", F.an, F.ref)
    : F.lo ? phraseChantiers("les chantiers de locaux", F.loAn, F.loRef) : null;
  return p ? `${dep.nom}${NB}: ${p}.` : null;
}

const verbe = (v, seuil) => Math.abs(v) < seuil ? "sont stables"
  : `${v > 0 ? "progressent" : "reculent"} de ${sans(v)}`;

/** Le sous-titre : les permis, puis les ventes et les prix, chacun sur un an. */
export function sousTitreFiche(dep) {
  const F = faits(dep), out = [];
  const aut = F.lg ? evol(dep.logements.aut?.[0], dep.logements.aut?.[1]) : null;
  if (aut != null) out.push(`Sur un an, les logements autorisés ${verbe(aut, 0.5)}.`);
  const ve = F.ve ? evol(F.ve.n, F.ve.prec) : null, px = dep.couvert ? dep.evolution?.un_an : null;
  const prix = px == null ? null : Math.abs(px) < 0.05 ? "les prix sont stables" : `les prix ${px > 0 ? "gagnent" : "cèdent"} ${sans(px)}`;
  // Le niveau du prix, dès le sous-titre : c'est ce que cherche qui arrive par Google.
  const m2 = dep.couvert ? dep.dernier?.Ensemble?.prix_m2 : null;
  const niveau = m2 == null ? "" : `, à ${nf(m2)}${NB}€ le${NB}m² (prix médian)`;
  if (ve != null) out.push(`Les ventes de logements anciens ${verbe(ve, 0.5)}${prix ? ` et ${prix}${niveau}` : ""}.`);
  else if (prix) out.push(`Dans l'ancien, ${prix} sur un an${niveau}.`);
  if (!out.length && F.lo) {
    const a = evol(F.lo.aut?.[0], F.lo.aut?.[1]);
    if (a != null) out.push(`Sur un an, les surfaces de locaux autorisées ${verbe(a, 0.5)}.`);
  }
  return out.join(" ") || null;
}

/** Les cases de tête : {nom, valeur, note, phrase}. Une donnée absente n'a pas de case. */
export function casesFiche(dep, reperes = {}) {
  const F = faits(dep), cases = [];
  const suite = (an, second) => [an == null ? null : `${signe(an)} sur un an`, second].filter(Boolean).join(`${NB}; `);
  const norme = (r) => r == null ? null : place(r) === 0 ? `au niveau de ${NORMALE}` : `${ecart(r)} ${NORMALE}`;
  if (F.lg) {
    cases.push({nom: "Logements mis en chantier", valeur: nf(F.lg.com[0]), note: `sur douze mois, ${mois(F.lg.date)}`,
      phrase: suite(F.an, reperes.log_evol == null ? null : `France${NB}: ${signe(reperes.log_evol)}`)});
    if (F.lg.aut?.[0] != null) cases.push({nom: "Logements autorisés", valeur: nf(F.lg.aut[0]), note: `sur douze mois, ${mois(F.lg.date)}`,
      phrase: suite(evol(F.lg.aut[0], F.lg.aut[1]), norme(evol(F.lg.aut[0], F.lg.aut[2])))});
  }
  if (F.ve) cases.push({nom: "Ventes de logements anciens", valeur: nf(F.ve.n),
    note: `sur quatre trimestres, au ${trimestre(dep.dernier.Ensemble.date)}`,
    phrase: suite(evol(F.ve.n, F.ve.prec), reperes.evol_ventes == null ? null : `département médian${NB}: ${signe(reperes.evol_ventes)}`)});
  if (F.lo) cases.push({nom: "Locaux non résidentiels", valeur: surface(F.lo.com[0]), note: `commencés sur douze mois, ${mois(F.lo.date)}`,
    phrase: suite(F.loAn, norme(F.loRef))});
  return cases;
}

/** Les quatre écrans : {titre, texte} chacun, ou null quand la donnée manque. */
export function ecransFiche(dep, annuaire = {}) {
  const F = faits(dep), R = annuaire.reperes ?? {}, out = {logements: null, ventes: null, locaux: null, prix: null};
  if (F.lg) {
    const s = sens(F.an), p = place(F.ref), L = F.lg;
    const titre = s == null || p == null ? "Les logements qui se construisent ici."
      : s > 0 ? (p < 0 ? (F.ref > -10 ? "Une reprise sur un an, tout près de la normale." : F.an >= 20 ? "La reprise est nette sur un an, le niveau reste bas." : "Une reprise sur un an, un niveau encore bas.")
          : p > 0 ? "Les chantiers progressent, à un niveau élevé." : "Les chantiers progressent et retrouvent leur normale.")
      : s < 0 ? (p < 0 ? "Les chantiers reculent, à un niveau déjà bas." : p > 0 ? "Les chantiers reculent, d'un niveau encore élevé."
          : "Les chantiers reculent et reviennent à leur normale.")
      : p < 0 ? "Les chantiers sont stables, à un niveau bas." : p > 0 ? "Les chantiers sont stables, à un niveau élevé." : "Les chantiers sont stables, à leur normale.";
    let t = `${nf(L.com[0])} logements commencés en douze mois`;
    if (L.com[1]) t += `, contre ${nf(L.com[1])} un an plus tôt`;
    if (L.com[2]) t += `${L.com[1] ? " et" : ", contre"} ${nf(L.com[2])} par an en moyenne sur ${NORMALE}`;
    t += ".";
    const fr = annuaire.logements_france?.ind;
    if (L.ind != null && L.com[0] > 0) t += ` Les maisons individuelles en font ${nf(100 * L.ind / L.com[0])}${NB}%${fr != null ? ` (France${NB}: ${nf(fr)}${NB}%)` : ""}.`;
    out.logements = {titre, texte: t};
  }
  if (F.ve) {
    const an = evol(F.ve.n, F.ve.prec), pts = cumulVentes(dep.ensemble).filter((d) => d.v != null);
    const haut = pts.reduce((a, b) => (b.v > a.v ? b : a), pts[0]), sous = haut ? evol(F.ve.n, haut.v) : null;
    const s = sens(an, 2), v = s > 0 ? "remontent" : s < 0 ? "reculent" : s === 0 ? "sont stables" : "se comptent sur un an";
    const loin = sous == null ? "" : sous > -1 ? ", au plus haut de la série" : sous > -10 ? `, près de leur sommet de ${haut.date.slice(0, 4)}`
      : `, ${nf(-sous)}${NB}% sous leur sommet de ${haut.date.slice(0, 4)}`;
    let t = `${nf(F.ve.n)} ventes sur quatre trimestres`;
    if (an != null) t += Math.abs(an) < 0.5 ? ", autant qu'un an plus tôt" : `, ${sans(an)} de ${an > 0 ? "plus" : "moins"} qu'un an plus tôt`;
    t += ".";
    if (F.ve.hab != null) t += ` Rapporté à la population, c'est ${nf(F.ve.hab, 1)} ventes pour 1${NB}000 habitants${R.ventes_hab != null ? `, contre ${nf(R.ventes_hab, 1)} dans le département médian` : ""}.`;
    out.ventes = {titre: `Les ventes anciennes ${v}${loin}.`, texte: t};
  }
  if (F.lo) {
    const p = phraseChantiers("Les locaux non résidentiels", F.loAn, F.loRef), a = evol(F.lo.aut?.[0], F.lo.aut?.[1]);
    let t = `${surface(F.lo.com[0])} commencés en douze mois${F.loRef != null ? `, contre ${surface(F.lo.com[2])} par an sur ${NORMALE}` : ""}.`;
    if (a != null) t += ` Les surfaces autorisées, ${surface(F.lo.aut[0])}, ${verbe(a, 0.5)} sur un an${NB}: c'est le signal à suivre, avant les ouvertures de chantier.`;
    out.locaux = {titre: p ? `${p}.` : "Ce qui se construit hors logement.", texte: t};
  }
  const e = dep.couvert ? dep.dernier?.Ensemble : null;
  if (e?.prix_m2 != null) {
    const un = dep.evolution?.un_an, cinq = dep.evolution?.cinq_ans, c = dep.capacite;
    const m2 = `${nf(e.prix_m2)}${NB}€ le${NB}m²`;
    const evo = [un != null && `${signe(un)} sur un an`, cinq != null && `${signe(cinq)} sur cinq ans`].filter(Boolean).join(", ");
    let t = evo ? `${evo}.` : "";
    if (c?.m2_aujourdhui != null) t += ` ${nf(c.mensualite)}${NB}€ par mois sur ${c.duree_ans} ans, au taux de crédit actuel, y achètent ${nf(c.m2_aujourdhui)}${NB}m²${R.m2_accessibles != null ? `, contre ${nf(R.m2_accessibles)}${NB}m² dans le département médian` : ""}.`;
    if (e.prix != null) t += ` Une vente médiane${NB}: ${nf(e.prix)}${NB}€.`;
    out.prix = {titre: un == null ? `Le prix médian${NB}: ${m2}.` : Math.abs(un) < 1 ? `Le prix a peu bougé en un an${NB}: ${m2}.`
      : `Le prix ${un > 0 ? "monte" : "baisse"} de ${sans(un)} en un an${NB}: ${m2}.`, texte: t.trim()};
  }
  return out;
}
