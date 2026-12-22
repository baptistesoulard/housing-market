// Les textes chiffrés écrits dans le HTML APRÈS le build, depuis les JSON que les pages lisent.
//
// Tout ce que les pages montrent est monté par JavaScript : un robot d'aperçu, un moteur de
// réponse ou un Google pressé n'y voit aucun chiffre. Ces fonctions écrivent en dur, à
// chaque build, les mêmes valeurs — jamais une phrase saisie à la main sur les données.
// Toutes rendent du HTML ; `null` quand le JSON manque (la page reste alors telle quelle).
import {existsSync, readFileSync} from "node:fs";
import {join} from "node:path";
import {SITE, NAV} from "../site.config.js";
import {titreFiche, sousTitreFiche, casesFiche} from "../src/components/redaction-departement.js";

const esc = (v) => String(v).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const nf0 = new Intl.NumberFormat("fr-FR", {maximumFractionDigits: 0});
const milliers = (v) => nf0.format(Math.round(v / 1000) * 1000);
/** Les bornes d'une fourchette, partout à la dizaine de milliers (comme sur /previsions). */
const dizaines = (v) => nf0.format(Math.round(v / 10000) * 10000);
const jour = (iso) => new Date(iso).toLocaleDateString("fr-FR",
  {day: "numeric", month: "long", year: "numeric", timeZone: "Europe/Paris"});
// Un sigle (« OAT ») garde sa capitale.
const bas = (s) => /^.[A-Z]/.test(s) ? s : s.charAt(0).toLowerCase() + s.slice(1);

export function lecteur(root) {
  return (nom) => {
    const f = join(root, "src", "data", `${nom}.json`);
    return existsSync(f) ? JSON.parse(readFileSync(f, "utf-8")) : null;
  };
}

const kpi = (k) => `${esc(bas(k.label))} : <strong>${esc(k.value)}</strong>` +
  (k.delta ? ` (${esc(k.delta)})` : "");
const liste = (kpis) => `<ul>${kpis.map((k) => `<li>${kpi(k)}</li>`).join("")}</ul>`;
const jourCourt = (iso) => new Date(iso).toLocaleDateString("fr-FR",
  {day: "numeric", month: "short", year: "numeric", timeZone: "Europe/Paris"});
const pied = (maj, jusqua) => `<p class="hm-caption">${jusqua ? `${jusqua}. ` : ""}Mise à jour du ${jour(maj)}.</p>`;
const dernierMois = (k) => /Dernier mois \(([^)]+)\)/.exec((k.subs ?? []).join(" | "))?.[1];

// Le titre et le sous-titre générés d'une page de marché (synthese_cadrans.json, `pages`),
// pour les robots ; la page les affiche elle-même et retire ce paragraphe ([data-double]).
// Sans eux, la liste des chiffres clés.
const pageUne = (lire, cle, kpis) => {
  const U = lire("synthese_cadrans")?.pages?.[cle];
  return U?.titre ? `<p data-double><strong>${esc(U.titre)}</strong> ${esc(U.sous_titre ?? "")}</p>` : liste(kpis);
};

const CHAPEAUX = {
  "/synthese": (lire) => {
    // Le titre généré de la page (synthese_cadrans.json) et le résumé, pour les robots ;
    // la page, elle, affiche le titre et retire ce paragraphe ([data-double]).
    const S = lire("synthese"), C = lire("synthese_cadrans");
    return S?.resume ? {corps: `<p data-double>${C?.titre ? `<strong>${esc(C.titre)}</strong> ` : ""}${esc(S.resume)}</p>`,
      jusqua: `Dernier mois publié par les sources : ${esc(S.dernier_mois)}`, maj: S.generated_at} : null;
  },
  "/previsions": (lire) => {
    const P = lire("previsions"), V = P?.verdict, A = lire("comparaisons")?.ancien, une = A?.titre_page;
    const F = V?.fin_annee ?? V;
    return V ? {corps: `<p data-double><strong>${esc(une ?? V.sentence)}</strong> ` +
      `${esc(A?.sous_titre_page ?? `Fourchette probable : de ${dizaines(F.lo)} à ${dizaines(F.hi)} ventes.`)}</p>`, jusqua: "", maj: lire("synthese").generated_at} : null;
  },
  "/neuf": (lire) => {
    const d = lire("neuf");
    if (!d?.kpis?.length) return null;
    const m = dernierMois(d.kpis[0]);
    return {corps: pageUne(lire, "neuf", d.kpis), jusqua: m ? `Permis et chantiers connus jusqu'à ${esc(m)}` : "",
      maj: d.generated_at};
  },
  "/ancien": (lire) => {
    const d = lire("ancien");
    if (!d?.kpi) return null;
    const m = dernierMois(d.kpi);
    // Le titre et le sous-titre générés (ancien.json, « une ») pour les robots ; la page les
    // affiche elle-même et retire ce paragraphe ([data-double]).
    const tete = d.une?.titre
      ? `<p data-double><strong>${esc(d.une.titre)}</strong>${d.une.sous_titre ? ` ${esc(d.une.sous_titre)}` : ""}</p>`
      : liste([d.kpi]);
    return {corps: tete, jusqua: m ? `Ventes connues jusqu'à ${esc(m)}` : "", maj: d.generated_at};
  },
  "/macro": (lire) => {
    const d = lire("macro")?.cartes;
    return d?.cartes?.length ? {corps: pageUne(lire, "credit", d.cartes.slice(0, 2))
      .replace(/<\/p>$/, () => `${lire("macro").autres_taux ? ` ${esc(lire("macro").autres_taux.phrase)}` : ""}</p>`), jusqua: "",
      maj: lire("macro").generated_at} : null;
  },
  "/non-residentiel": (lire) => {
    const d = lire("locaux");
    return d?.kpis?.length ? {corps: pageUne(lire, "locaux", d.kpis.slice(0, 2)),
      jusqua: d.last_month ? `Données connues jusqu'à ${esc(d.last_month)}` : "", maj: d.generated_at} : null;
  },
  "/previsions-comparees": (lire) => {
    const C = lire("comparaisons");
    return C?.titre_comparees ? {corps: `<p data-double><strong>${esc(C.titre_comparees)}</strong></p>`, jusqua: "",
      maj: lire("synthese").generated_at} : null;
  },
  "/carte": (lire) => {
    // La même phrase que le titre monté par la page (carte.md), pour les robots.
    const d = lire("carte"), i = d?.indicateurs?.findIndex((m) => m.key === "evol_ventes") ?? -1;
    if (i < 0) return null;
    const v = d.departements.map((x) => x.v[i]).filter((x) => x != null);
    return {corps: `<p data-double><strong>Les ventes progressent sur un an dans ${v.filter((x) => x > 0).length} ` +
      `départements sur ${v.length}.</strong></p>`, jusqua: `Ventes : ${esc(d.indicateurs[i].periode)}`, maj: d.generated_at ?? lire("synthese").generated_at};
  },
  // « /actualites » : chapeau retiré tant que la page est en construction (en-attente/).
};

// Les pages vers lesquelles un lecteur d'une page nationale continue : liens dans le corps,
// que la barre latérale ne remplace pas (audit du 2026-12-13).
const SUITE = ["/synthese", "/previsions", "/macro", "/telecharger", "/fiche"];
const suite = (chemin) => `<p>Voir aussi : ` + SUITE.filter((p) => p !== chemin)
  .map((p) => `<a href="${p}">${esc(NAV.find((n) => n.path === p).name)}</a>`).join(" · ") + `.</p>`;

export const PAGES_CHIFFREES = Object.keys(CHAPEAUX);

// Libellés courts des liens « Voir aussi », en pastilles sous le chapeau (maquette du 2026-12-15).
const SUITE_COURT = {"/synthese": "Synthèse", "/previsions": "Prévision", "/macro": "Crédit",
  "/telecharger": "Données", "/fiche": "Fiche du mois"};

/** Le chapeau d'une page nationale en un seul bloc, sous le titre (pages sans chapeau court). */
export function chapeauNational(chemin, lire) {
  const e = CHAPEAUX[chemin]?.(lire);
  return e ? e.corps + pied(e.maj, e.jusqua) + suite(chemin) : null;
}

/** Le même chapeau en trois pièces, pour les pages au format « titre, sous-titre, chapeau court » :
 *  `donnees` (paragraphe pour les robots, retiré par la page), `fraicheur` (deux étiquettes, avant le
 *  chapeau court) et `suite` (pastilles de liens, après lui). */
export function chapeauEntete(chemin, lire) {
  const e = CHAPEAUX[chemin]?.(lire);
  if (!e) return null;
  const puces = [e.jusqua, `Mis à jour le ${jourCourt(e.maj)}`].filter(Boolean)
    .map((t) => `<span>${t}</span>`).join("");
  const liens = SUITE.filter((p) => p !== chemin)
    .map((p) => `<a href="${p}">${esc(SUITE_COURT[p])}</a>`).join("");
  return {donnees: e.corps, fraicheur: `<p class="hm-fraicheur">${puces}</p>`,
    suite: `<nav class="hm-suite" aria-label="Voir aussi">${liens}</nav>`};
}

/** Le tableau de la page « Prévisions comparées » : les repères de reperes.py (portés par
 *  previsions.json) face à la valeur du modèle pour la même échéance. */
export function tableauComparatif(lire) {
  const P = lire("previsions"), V = P?.verdict?.fin_annee ?? P?.verdict;
  if (!V) return null;
  const reperes = [P.benchmark, P.benchmark_bpce, P.benchmark_safti].filter(Boolean);
  const C = lire("comparaisons")?.chantiers, E = C?.ecart, ffb = C?.reperes?.[0];
  const horizon = P.projection?.informative_months;
  const fourchette = (b) => b.lo === b.hi ? milliers(b.lo) : `${milliers(b.lo)} à ${milliers(b.hi)}`;
  const lignes = reperes.map((b) => `<tr><th scope="row">${b.annee}</th>` +
    `<td><a href="${esc(b.url)}">${esc(b.source)}</a><br><span class="hm-caption">relevé le ${jour(b.releve_le)}</span></td>` +
    `<td>${fourchette(b)}</td><td>${b.notre_prevision ? milliers(b.notre_prevision) : "—"}</td></tr>`);
  const notes = reperes.map((b) => `<h3>${esc(b.source)}, ${b.annee}</h3><p>${esc(b.note)}</p>` +
    (b.scenario ? `<p>Hypothèses de ce scénario : ${esc(b.scenario)}.</p>` : ""));
  const taux = lire("macro")?.cartes?.cartes?.filter((c) => c.projection || c.label === "Taux du crédit habitat") ?? [];
  return [
    `<p><strong>${esc(V.sentence)}</strong> Fourchette probable : de ${dizaines(V.lo)} à ${dizaines(V.hi)} ventes.</p>`,
    ...(ffb ? [`<h2>Mises en chantier de logements</h2>`,
      `<p><a href="${esc(ffb.url)}">${esc(ffb.source)}</a>, année ${ffb.annee}, publié le ${jour(ffb.publie_le)} : ` +
        `<strong>${fourchette(ffb)}</strong>. Baromètre du Logement, douze mois à ${esc(C.fin.label)} : ` +
        `<strong>${milliers(C.fin.v)}</strong>.</p>`,
      ...(E ? [`<p><strong>${esc(E.titre)}</strong> ${esc(E.texte_depart)} ${esc(E.texte_trajectoire)}</p>`] : [])] : []),
    `<h2>Ventes de logements anciens</h2>`,
    `<div style="overflow-x:auto"><table><thead><tr><th>Année</th><th>Qui</th><th>Leur prévision</th>` +
      `<th>Modèle du site, en décembre de l'année</th></tr></thead><tbody>${lignes.join("")}</tbody></table></div>`,
    horizon ? `<p class="hm-caption">Le modèle du site ne dit rien d'informatif au-delà de ${horizon} mois : ` +
      `plus loin, sa dernière valeur est reportée à l'identique. Une année civile (leur chiffre) et douze mois ` +
      `glissants (le nôtre) ne coïncident qu'en décembre.</p>` : "",
    taux.length ? `<h2>Taux de crédit</h2>` + liste(taux) +
      `<p class="hm-caption">La projection de taux applique le modèle du site aux seules OAT déjà publiées ; ` +
      `elle n'entre pas dans la prévision des ventes ci-dessus, qui garde le taux actuel.</p>` : "",
    `<h2>Ce que dit chaque source</h2>`,
    ...notes,
    `<p>Les erreurs passées du modèle sont publiées : <a href="/previsions-passees">le modèle face au réel</a>.</p>`,
    pied(lire("synthese").generated_at),
  ].join("\n");
}

/** Le titre et le sous-titre générés d'une fiche départementale. */
export function enteteDep(dep) {
  const titre = titreFiche(dep), sous = sousTitreFiche(dep);
  return titre ? `<p class="hm-une">${esc(titre).replace("au-dessus", '<span style="white-space:nowrap">au-dessus</span>')}</p>${sous ? `<p class="hm-sous-une">${esc(sous)}</p>` : ""}` : "";
}

/** Les cases de tête d'une fiche : chantiers, permis, ventes, locaux. */
export function casesDep(dep, annuaire) {
  return `<div class="hm-cases">${casesFiche(dep, annuaire?.reperes).map((c) => `<div class="hm-case">` +
    `<h2 class="hm-case-titre">${esc(c.nom)}</h2><p class="hm-case-valeur">${esc(c.valeur)} <small>${esc(c.note)}</small></p>` +
    `<p class="hm-case-phrase">${esc(c.phrase)}</p></div>`).join("")}</div>`;
}

/** Les départements de la même région, comparés au prix : des liens statiques, les seuls
 *  qu'un robot suive d'une fiche à l'autre (le sélecteur est monté en JavaScript). */
export function voisinsDep(dep, annuaire) {
  const autres = (annuaire?.departements ?? []).filter((d) => d.region === dep.region && d.code !== dep.code);
  const items = autres.map((d) => `<li><a href="/departement/${d.code}">${esc(d.nom)} (${d.code})</a>` +
    (d.prix_m2 ? ` : ${nf0.format(d.prix_m2)} €/m²` : "") + `</li>`);
  return `<details class="hm-voisins">\n<summary>Les départements de la même région</summary>` +
    (items.length ? `<p>Prix médian au m² des logements anciens, ${esc(dep.region)} :</p><ul>${items.join("")}</ul>` : "") +
    `<p>À l'échelle de la France : <a href="/synthese">la synthèse du marché</a>, ` +
    `<a href="/macro">le crédit et la conjoncture</a>, <a href="/telecharger">les données à télécharger</a> ` +
    `et <a href="/fiche">la fiche du mois</a>.</p>\n</details>`;
}

/** llms.txt : le plan du site pour les assistants, depuis NAV. */
export function llmsTxt() {
  return [`# ${SITE.name}`, "", `> ${SITE.description}`, "",
    "Tout vient de sources publiques (INSEE, SDES, IGEDD, DGFiP, Banque de France, BCE, OCDE) et les",
    "chiffres sont relus chaque semaine. La prévision porte sur les ventes de logements anciens en France ;",
    "ses erreurs passées sont publiées.", "", "## Pages", "",
    ...NAV.map((p) => `- [${p.name}](${SITE.url}${p.path}): ${p.description}`), "",
    "## Données", "",
    `- [Index des fichiers téléchargeables](${SITE.url}/donnees/index.json)`,
    `- [Une page par département](${SITE.url}/carte): prix au m², ventes, logements et locaux mis en chantier`,
    ""].join("\n");
}
