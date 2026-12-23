// Ce que `observable build` ne sait pas faire, et qu'un site public doit avoir.
//
// Lancé par `npm run build`, juste après le build du framework, sur dist/ :
//
//   1. lang="fr" sur <html> — Observable Framework écrit un <html> NU, sans attribut de
//      langue, et n'offre pas d'option pour le changer. Sans lui, un lecteur d'écran
//      prononce le français avec la voix par défaut (souvent l'anglais) et les moteurs
//      doivent deviner la langue de la page. C'est le critère WCAG 3.1.1.
//   2. Un lien d'évitement en tête de <body> — sinon, atteindre le contenu au clavier
//      suppose de traverser les huit liens de la barre latérale, sur CHAQUE page.
//   3. Une favicon — le framework n'en pose aucune, et un onglet sans icône dans une
//      barre d'onglets pleine est un onglet qu'on ne retrouve pas. Elle est ÉCRITE ici
//      plutôt que déclarée dans le <head> du framework : celui-ci réécrit les chemins de
//      <link href>, ce qui donnerait une adresse hachée impossible à annoncer, alors
//      qu'un robot d'indexation attend /favicon.svg à la racine.
//   4. La vignette de partage, copiée à une adresse STABLE — les fichiers de src/ que le
//      framework copie reçoivent un nom haché, incompatible avec l'URL absolue que les
//      balises Open Graph doivent annoncer. Elle vit donc dans assets/, hors de src/.
//   5. robots.txt et sitemap.xml — absents du framework, et c'est par le second qu'un
//      moteur découvre les pages qu'aucun lien externe ne pointe encore.
//   6. Les données départementales, copiées à une adresse STABLE — FileAttachment ne
//      délivre pas les bonnes données à une page paramétrée (vérifié : chaque page
//      enregistrerait la même référence littérale « [code].json », donc le même
//      fichier générique vide, voir le commentaire de dynamicPaths dans
//      observablehq.config.js). La page charge donc par fetch(), qui a besoin d'une
//      adresse prévisible que le framework ne produit pas tout seul pour un fichier
//      dont le nom dépend d'un paramètre de route.
//   7. Le <title> ET le <h1> des pages départementales — une route paramétrée n'a
//      qu'UN front-matter et qu'UN titre de niveau 1 en markdown pour ses 101 pages ;
//      sans ce correctif les 101 partagent le même texte statique, ce qui est
//      exactement la cannibalisation que des descriptions distinctes cherchent à
//      éviter. Le <h1> compte double : un titre interpolé (# ${dep.nom}) ne rendrait
//      qu'un <h1> vide tant que le JS n'a pas tourné (le défaut déjà corrigé ailleurs
//      sur le site, voir « Texte statique » dans CLAUDE.md) — la page écrit donc un
//      texte générique statique, réécrit ici avec le nom réel du département. Et le TITRE
//      GÉNÉRÉ, les cases de tête et un CHAPEAU CHIFFRÉ (replié sous « Aller plus loin »), depuis
//      le JSON du département : sans lui, ces 101 pages n'ont AUCUN chiffre dans leur
//      HTML — tout arrive par fetch() — et un moteur de rendu qui abandonne un import
//      n'indexe qu'un titre et un message d'erreur (constaté le 2026-09-19).
//   8. Le flux RSS /flux.xml, depuis le journal des changements (src/data/changements.json),
//      et son annonce <link rel="alternate"> dans le <head> de chaque page.
//   9. La police, copiée de assets/fonts/ à l'adresse stable /fonts/ (le site ne charge
//      plus rien chez Google Fonts).
//  10. Les téléchargements à adresses stables /donnees/… (catalogue, CSV, JSON, ZIP,
//      classeur Excel), voir scripts/telechargements.mjs.
//
// Réécrire du HTML après coup n'est pas élégant ; c'est la seule prise disponible pour
// les points 1, 2 et 7 tant que le framework n'expose pas ces réglages. Le traitement
// est idempotent : relancé sur un dist/ déjà traité, il ne double rien.
import {copyFile, mkdir, readdir, readFile, writeFile} from "node:fs/promises";
import {existsSync} from "node:fs";
import {fileURLToPath} from "node:url";
import {dirname, join, resolve} from "node:path";
import {ecrireTelechargements} from "./telechargements.mjs";
import {lecteur, chapeauNational, chapeauEntete, tableauComparatif, enteteDep, casesDep, voisinsDep, llmsTxt,
        PAGES_CHIFFREES} from "./chapeaux.mjs";
import {SITE, NAV, INDEXABLE, FAVICON_SVG, depMeta, depChapeau, carteTableau, pageMeta, titreDocument, metaComparees, navSections} from "../site.config.js";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
// Le répertoire de sortie est paramétrable pour que les tests puissent faire tourner ce
// script sur un dist/ jetable plutôt que sur celui du dépôt.
const DIST = process.argv[2] ? resolve(process.argv[2]) : join(ROOT, "dist");
// « Aides & dispositifs », retirée le 2026-12-22.
const REDIRECTIONS = [["/actualites", "/synthese"], ["/actualites/", "/synthese"]];
const SKIP = `<a class="hm-skip" href="#observablehq-main">Aller au contenu</a>`;
// La barre du haut sur téléphone (masquée dès 1008 px) : le nom du site et le bouton qui
// ouvre la barre latérale du framework.
const BARRE = `<div class="hm-barre"><a href="/">${SITE.name}</a>` +
  `<button type="button" onclick="document.getElementById('observablehq-sidebar-toggle')?.click()">Menu</button></div>`;
// Sur téléphone, le menu ouvert ne suit pas le lecteur d'une page à l'autre (le framework retient
// son état : on l'oublie avant qu'il le relise), et Échap le ferme depuis le bouton « Menu ».
const FERMER = `<script>if(innerWidth<1008){try{sessionStorage.removeItem("observablehq-sidebar")}catch{}}` +
  `addEventListener("keydown",(e)=>{const t=document.getElementById("observablehq-sidebar-toggle");` +
  `if(e.key==="Escape"&&t?.checked&&e.target.closest?.(".hm-barre"))t.click()})</script>`;
// Pas de barre latérale sur ordinateur (maquettes des 2026-12-22 et 23) : un menu horizontal porte
// les pages les plus lues, et « Plus » toutes les autres. Une fiche départementale se range sous
// « Départements ».
const MENU = [["/synthese", "Synthèse"], ["/ancien", "Ancien"], ["/neuf", "Neuf"], ["/non-residentiel", "Non résidentiel"],
  ["/macro", "Crédit"], ["/previsions", "Prévision"], ["/carte", "Départements"]];
const menu = (rel) => {
  const reste = NAV.filter((p) => p.nav !== false && !MENU.some(([path]) => path === p.path));
  const lien = ([path, nom]) => `<a href="${path}"${`${path}.html` === rel || (path === "/carte" && rel.startsWith("/departement/")) ? ' aria-current="page"' : ""}>${nom}</a>`;
  // Dans « Plus », les mêmes groupes que la barre latérale du téléphone.
  const groupes = navSections().map((s) => ({nom: s.name, pages: s.pages.filter((p) => reste.includes(p))}))
    .filter((s) => s.pages.length);
  const hors = reste.filter((p) => !groupes.some((g) => g.pages.includes(p)));
  return `<header class="hm-menu"><a href="/">${SITE.name}</a><nav aria-label="Pages principales">${MENU.map(lien).join("")}` +
    `<button type="button" popovertarget="hm-menu-plus">Plus</button><div id="hm-menu-plus" popover>` +
    groupes.map((g) => `<span class="hm-menu-groupe">${g.nom}</span>` + g.pages.map((p) => lien([p.path, p.name])).join("")).join("") +
    `${hors.map((p) => lien([p.path, p.name])).join("")}</div></nav></header>`;
};
// Le PNG pour Google (qui aplatit le SVG sur du blanc, voir og-image.mjs), le SVG ensuite
// pour les navigateurs, qui le préfèrent.
const ICON = `<link rel="icon" href="/favicon-96.png" sizes="96x96" type="image/png">\n` +
  `<link rel="icon" href="/favicon.svg" type="image/svg+xml">`;
// Le flux RSS, annoncé dans le <head> de chaque page (un lecteur de flux le découvre ainsi
// depuis n'importe quelle adresse du site). Posé ici pour la même raison que la favicon :
// le framework réécrirait le chemin d'un <link href> déclaré dans sa config.
const FLUX = `<link rel="alternate" type="application/rss+xml" title="${SITE.name} — ce qui a changé" href="/flux.xml">`;

/** Tous les .html de dist/, à n'importe quelle profondeur. */
async function htmlFiles(dir) {
  const out = [];
  for (const entry of await readdir(dir, {withFileTypes: true})) {
    const full = join(dir, entry.name);
    if (entry.isDirectory()) out.push(...await htmlFiles(full));
    else if (entry.name.endsWith(".html")) out.push(full);
  }
  return out;
}

const pages = await htmlFiles(DIST);
if (pages.length === 0) throw new Error(`Aucun HTML dans ${DIST} — le build a-t-il tourné ?`);

let patched = 0;
for (const file of pages) {
  const before = await readFile(file, "utf-8");
  let after = before;
  // `<html>` nu uniquement : si un attribut lang est déjà là, on ne le touche pas.
  after = after.replace(/<html>/i, `<html lang="${SITE.lang}">`);
  // Le framework interdit l'agrandissement au doigt (maximum-scale=1) : on le rend.
  after = after.replace(/(<meta name="viewport" content="[^"]*?),\s*maximum-scale=1/i, "$1");
  const rel = file.slice(DIST.length).replace(/\\/g, "/");
  if (!after.includes('class="hm-menu"')) after = after.replace(/<body>/i, `<body>${menu(rel)}`);
  if (!after.includes('class="hm-barre"')) after = after.replace(/<body>/i, `<body>${BARRE}${FERMER}`);
  if (!after.includes('class="hm-skip"')) after = after.replace(/<body>/i, `<body>${SKIP}`);
  after = after.replace(/<body>/i, `<body class="hm-large">`);
  // Le grand titre n'est pas un lien : le permalien du framework n'y mène nulle part et, cliqué,
  // il l'entoure d'un cadre (remarque de Baptiste, 2026-12-23). L'identifiant, lui, reste.
  after = after.replace(/(<h1\b[^>]*?) tabindex="-1"><a class="observablehq-header-anchor"[^>]*>([\s\S]*?)<\/a><\/h1>/, "$1>$2</h1>");
  if (!after.includes('rel="icon"')) after = after.replace(/<meta charset="utf-8">/i, `$&\n${ICON}`);
  if (!after.includes('type="application/rss+xml"')) after = after.replace(/<meta charset="utf-8">/i, `$&\n${FLUX}`);
  if (after !== before) { await writeFile(file, after); patched++; }
}

await writeFile(join(DIST, "favicon.svg"), FAVICON_SVG + "\n");
// Les adresses retirées (lues par Cloudflare Pages) : une URL publiée ne finit jamais en 404.
await writeFile(join(DIST, "_redirects"),
  REDIRECTIONS.map(([de, vers]) => `${de} ${vers} 301\n`).join(""));
// Les favicons matricielles sont COMMITÉES, comme la vignette ci-dessous (og-image.mjs).
for (const f of ["favicon-96.png", "favicon.ico"]) {
  const src = join(ROOT, "assets", f);
  if (existsSync(src)) await copyFile(src, join(DIST, f));
  else console.warn(`postbuild: ATTENTION — ${src} est absent. Régénérer avec \`npm run og-image\`.`);
}

// La vignette de partage est un fichier COMMITÉ (scripts/og-image.mjs la régénère), pas
// un artefact de build : Cloudflare Pages ne construit que du Node, et la produire
// demanderait un navigateur. Son absence n'arrête donc pas le build — elle dégrade
// l'aperçu au partage, ce que ce message signale.
// Les images de la lettre mensuelle (pictogrammes en PNG : les messageries n'affichent pas
// le SVG), à une adresse STABLE puisque des e-mails déjà envoyés les citent.
const lettreSrc = join(ROOT, "assets", "lettre");
await mkdir(join(DIST, "lettre"), {recursive: true});
for (const f of await readdir(lettreSrc)) await copyFile(join(lettreSrc, f), join(DIST, "lettre", f));

const og = join(ROOT, "assets", "og-image.png");
if (existsSync(og)) await copyFile(og, join(DIST, "og-image.png"));
else console.warn(
  `postbuild: ATTENTION — ${og} est absent. Les balises og:image pointent vers une image ` +
  "qui n'existe pas : un lien partagé s'affichera sans vignette. Régénérer avec `npm run og-image`.");

// Le flux RSS « ce qui a changé », écrit depuis le journal que web_export.py tient à jour
// (src/data/changements.json) : une entrée par publication qui a changé quelque chose.
// C'est le rendez-vous du lecteur qui ne revient pas de lui-même — un lecteur de flux, ou
// un canal d'équipe, le relève pour lui. Sans journal, pas de flux, et le build continue.
const journalSrc = join(ROOT, "src", "data", "changements.json");
if (existsSync(journalSrc)) {
  const {entrees = []} = JSON.parse(await readFile(journalSrc, "utf-8"));
  const xml = (t) => String(t).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  const jourFr = (iso) => new Date(`${iso}T12:00:00Z`).toLocaleDateString("fr-FR",
    {day: "numeric", month: "long", year: "numeric", timeZone: "UTC"});
  const items = entrees.map((e) => [
    "  <item>",
    `    <title>${xml(`${SITE.name} — ${jourFr(e.date)}`)}</title>`,
    `    <link>${SITE.url}/#revenir</link>`,
    `    <guid isPermaLink="false">${xml(`${SITE.url}/changements/${e.date}`)}</guid>`,
    `    <pubDate>${new Date(`${e.date}T06:00:00Z`).toUTCString()}</pubDate>`,
    `    <description>${xml(e.items.join(" "))}</description>`,
    "  </item>"].join("\n"));
  await writeFile(join(DIST, "flux.xml"), [
    `<?xml version="1.0" encoding="UTF-8"?>`,
    `<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">`,
    "<channel>",
    `  <title>${xml(SITE.name)} — ce qui a changé</title>`,
    `  <link>${SITE.url}/</link>`,
    `  <atom:link href="${SITE.url}/flux.xml" rel="self" type="application/rss+xml"/>`,
    "  <description>Chaque publication qui change quelque chose : nouveau mois de données, " +
      "prévision mise à jour, pastille qui change de couleur.</description>",
    "  <language>fr-fr</language>",
    ...items,
    "</channel>",
    "</rss>", ""].join("\n"));
}

// La police, servie par le site (les @font-face de observablehq.config.js visent
// /fonts/). Copiée à une adresse STABLE pour la même raison que la vignette. Une police
// absente fait échouer le build : le site retomberait sans bruit sur la pile système.
const fontsSrc = join(ROOT, "assets", "fonts");
const fonts = existsSync(fontsSrc) ? (await readdir(fontsSrc)).filter((f) => f.endsWith(".woff2")) : [];
if (fonts.length < 4) throw new Error(`postbuild: polices manquantes dans ${fontsSrc}`);
await mkdir(join(DIST, "fonts"), {recursive: true});
for (const f of [...fonts, "LICENSE.md"]) await copyFile(join(fontsSrc, f), join(DIST, "fonts", f));

// 6. Les données départementales, copiées à une adresse STABLE (voir le point 6 en tête
//    de fichier). Le format colonnaire de web_export.py tient déjà le budget de 10 Ko
//    par département ; ce n'est qu'une copie, aucune transformation ici.
const depSrc = join(ROOT, "src", "data", "departements");
if (existsSync(depSrc)) {
  const cible = join(DIST, "data", "departements");
  await mkdir(cible, {recursive: true});
  const fichiers = (await readdir(depSrc)).filter((f) => f.endsWith(".json"));
  for (const f of fichiers) await copyFile(join(depSrc, f), join(cible, f));
  const index = join(ROOT, "src", "data", "departements.json");
  if (existsSync(index)) await copyFile(index, join(DIST, "data", "departements.json"));
  console.log(`postbuild: ${fichiers.length} fichier(s) départemental(aux) copié(s) vers /data/departements/`);
} else {
  console.warn(
    "postbuild: ATTENTION — src/data/departements/ est absent. Les pages départementales " +
    "se construiront mais ne trouveront aucune donnée. Lancer `python web/export/web_export.py`.");
}

// 7. Le <title>, le <h1> ET le chapeau chiffré des pages départementales (voir le point
//    7 en tête de fichier). `depMeta` fournit `title` et `h1`, calculés depuis les mêmes
//    données que la description ; `depChapeau` écrit le paragraphe statique depuis le
//    JSON du département — le seul texte chiffré de ces pages qu'un robot puisse lire,
//    puisque tout le reste arrive par fetch(). Il est REMPLACÉ s'il existe déjà (rebuild
//    partiel sur un dist/ traité), jamais empilé.
const esc = (v) => String(v).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const H1_GENERIQUE = "Prix de l'immobilier par département";
let titresDep = 0, chapeauxDep = 0;
const annuaireDep = lecteur(ROOT)("departements");
for (const file of pages) {
  const rel = file.slice(DIST.length).replace(/\\/g, "/").replace(/\.html$/, "");
  const meta = depMeta(rel);
  if (!meta) continue;
  const html = await readFile(file, "utf-8");
  let patchedDep = html.replace(
    /<title>[\s\S]*?<\/title>/i, () => `<title>${esc(titreDocument(meta))}</title>`);
  // Le framework enveloppe le texte du <h1> dans un <a class="observablehq-header-
  // anchor"> (permalien de section) : le motif doit le traverser sans le perdre.
  patchedDep = patchedDep.replace(
    new RegExp(`(<h1[^>]*>(?:<a[^>]*>)?)${H1_GENERIQUE}((?:</a>)?</h1>)`),
    `$1${esc(meta.h1)}$2`);
  // Le titre généré, les cases, le paragraphe chiffré et les voisins, chacun dans l'emplacement
  // que la page lui réserve : REMPLACÉS à chaque passe, jamais empilés. Sans JSON (export non
  // lancé), rien n'est écrit : la page reste ce qu'elle était.
  const jsonDep = join(depSrc, `${rel.split("/").pop()}.json`);
  if (existsSync(jsonDep)) {
    const dep = JSON.parse(await readFile(jsonDep, "utf-8"));
    const poser = (motif, contenu, quoi) => {
      if (!motif.test(patchedDep)) return console.warn(`postbuild: ${rel} — emplacement introuvable : ${quoi}`);
      patchedDep = patchedDep.replace(motif, () => contenu);
    };
    poser(/<section class="hm-dep-entete">[\s\S]*?<\/section>/, `<section class="hm-dep-entete">${enteteDep(dep)}</section>`, "titre");
    poser(/<section class="hm-dep-cases">[\s\S]*?<\/section>/, `<section class="hm-dep-cases">${casesDep(dep, annuaireDep)}</section>`, "cases");
    const texte = depChapeau(dep);
    if (texte) { poser(/<p class="hm-chapeau-dep">[\s\S]*?<\/p>/, `<p class="hm-chapeau-dep">${esc(texte)}</p>`, "chapeau chiffré"); chapeauxDep++; }
    if (annuaireDep) poser(/<details class="hm-voisins">[\s\S]*?<\/details>/, voisinsDep(dep, annuaireDep), "voisins");
  }
  if (patchedDep !== html) { await writeFile(file, patchedDep); titresDep++; }
}
if (titresDep) console.log(`postbuild: ${titresDep} titre(s) départemental(aux) personnalisé(s), ${chapeauxDep} chapeau(x) chiffré(s)`);

// 8. Le tableau statique de la page « Carte des départements », entre ses deux marqueurs
//    (voir carteTableau dans site.config.js). Même régime que le chapeau chiffré : écrit
//    à chaque build depuis le JSON que la page lit, REMPLACÉ s'il existe déjà — jamais
//    empilé. Sans carte.json (export non lancé), la page garde ses marqueurs vides.
const carteJson = join(ROOT, "src", "data", "carte.json");
const cartePage = join(DIST, "carte.html");
const TABLEAU_RE = /(<!-- hm:tableau-departements[^>]*-->)[\s\S]*?(<!-- hm:tableau-departements:fin -->)/;
if (existsSync(carteJson) && existsSync(cartePage)) {
  const tableau = carteTableau(JSON.parse(await readFile(carteJson, "utf-8")));
  const html = await readFile(cartePage, "utf-8");
  if (tableau && TABLEAU_RE.test(html)) {
    const complete = html.replace(TABLEAU_RE, (_, debut, fin) => `${debut}\n${tableau}\n${fin}`);
    if (complete !== html) await writeFile(cartePage, complete);
    console.log(`postbuild: carte.html — tableau des départements écrit`);
  } else {
    console.warn("postbuild: carte.html — marqueurs hm:tableau-departements introuvables, tableau non posé");
  }
}

// 11. Les chapeaux chiffrés des pages nationales, le tableau des prévisions comparées et
//     le retrait des commentaires de travail (voir scripts/chapeaux.mjs).
const lire = lecteur(ROOT);
const BLOC_RE = /\s*<div class="hm-chapeau-chiffre">[\s\S]*?<!-- hm:chapeau:fin --><\/div>/g;
const FRAICHEUR_RE = /\s*<p class="hm-fraicheur">[\s\S]*?<\/p><!-- hm:fraicheur:fin -->/g;
const SUITE_RE = /\s*<nav class="hm-suite"[^>]*>[\s\S]*?<\/nav><!-- hm:suite:fin -->/g;
const LEAD_RE = /<p class="hm-lead-court"[^>]*>[\s\S]*?<\/p>/;
const H1_RE = /<h1[^>]*>[\s\S]*?<\/h1>/;
let nationaux = 0;
for (const chemin of PAGES_CHIFFREES) {
  const file = join(DIST, `${chemin.slice(1)}.html`);
  if (!existsSync(file)) continue;
  const html = await readFile(file, "utf-8");
  const net = html.replace(BLOC_RE, "").replace(FRAICHEUR_RE, "").replace(SUITE_RE, "");
  // Le code des cellules est recopié dans le HTML (un `<p class="hm-lead-court">` peut s'y trouver,
  // avant `<main>`) : le chapeau court se cherche dans `<main>` seulement.
  const debutMain = net.search(/<main[\s>]/);
  const dansMain = debutMain >= 0 && LEAD_RE.test(net.slice(debutMain));
  const entete = dansMain ? chapeauEntete(chemin, lire) : null;
  let apres;
  if (entete) {
    // Format « titre, sous-titre, chapeau court » : les étiquettes de fraîcheur avant le chapeau,
    // les liens « Voir aussi » après ; le paragraphe pour les robots reste sous le surtitre.
    const tete = net.slice(0, debutMain);
    const main = net.slice(debutMain)
      .replace(H1_RE, (h1) => `${h1}\n<div class="hm-chapeau-chiffre">${entete.donnees}<!-- hm:chapeau:fin --></div>`)
      .replace(LEAD_RE, (lead) => `${entete.fraicheur}<!-- hm:fraicheur:fin -->\n${lead}\n${entete.suite}<!-- hm:suite:fin -->`);
    apres = tete + main;
  } else {
    const corps = chapeauNational(chemin, lire);
    if (!corps) continue;
    apres = net.replace(H1_RE, (h1) => `${h1}\n<div class="hm-chapeau-chiffre">${corps}<!-- hm:chapeau:fin --></div>`);
  }
  if (apres !== html) { await writeFile(file, apres); nationaux++; }
}
console.log(`postbuild: ${nationaux} chapeau(x) chiffré(s) sur les pages nationales`);

const comparees = join(DIST, "previsions-comparees.html");
const tableauPrev = tableauComparatif(lire);
if (tableauPrev && existsSync(comparees)) {
  const html = await readFile(comparees, "utf-8");
  const apres = html.replace(/(<!-- hm:comparatif -->)[\s\S]*?(<!-- hm:comparatif:fin -->)/,
    (_, debut, fin) => `${debut}\n${tableauPrev}\n${fin}`);
  if (apres !== html) await writeFile(comparees, apres);
  else console.warn("postbuild: previsions-comparees.html — marqueurs hm:comparatif introuvables");
}

// Le grand titre de la même page porte l'année, comme son <title> (metaComparees).
const enTete = metaComparees();
if (enTete && existsSync(comparees)) {
  const html = await readFile(comparees, "utf-8");
  // Le framework enveloppe le texte du <h1> dans un permalien : le motif le traverse.
  const h1 = /(<h1[^>]*>(?:<a[^>]*>)?)Prévisions immobilières comparées((?:<\/a>)?<\/h1>)/;
  if (h1.test(html)) await writeFile(comparees, html.replace(h1, (_, a, b) => `${a}${esc(enTete.h1)}${b}`));
  else if (!html.includes(esc(enTete.h1))) console.warn("postbuild: previsions-comparees.html — <h1> introuvable");
}

// Les commentaires de travail des sources .md partent dans le HTML : on les retire du
// contenu (les marqueurs hm:* restent). ATTENTION : le framework repère l'emplacement de
// chaque cellule par un commentaire « <!--:empreinte:--> » ; le retirer vide la page.
for (const file of pages) {
  const html = await readFile(file, "utf-8");
  const apres = html.replace(/<main[\s\S]*<\/main>/, (main) => main.replace(/<!--(?! hm:|:)[\s\S]*?-->\n?/g, ""));
  if (apres !== html) await writeFile(file, apres);
}

// Le framework suffixe chaque <title> du nom LONG du site (60 à 80 caractères en tout,
// tronqués par Google) : il est réécrit depuis la même règle que og:title.
for (const file of pages) {
  const rel = file.slice(DIST.length).replace(/\\/g, "/").replace(/\.html$/, "");
  const chemin = rel === "/index" ? "/" : rel;
  if (depMeta(chemin)) continue;
  const meta = pageMeta(chemin);
  if (!meta.title && chemin !== "/" && chemin !== "/404") continue;
  const titre = chemin === "/404" ? `Page introuvable | ${SITE.name}` : titreDocument(meta);
  const html = await readFile(file, "utf-8");
  const apres = html.replace(/<title>[\s\S]*?<\/title>/i, () => `<title>${esc(titre)}</title>`);
  if (apres !== html) await writeFile(file, apres);
}

await writeFile(join(DIST, "llms.txt"), llmsTxt());

const nTele = await ecrireTelechargements({root: ROOT, repo: join(ROOT, "..", ".."), dist: DIST, siteUrl: SITE.url});
if (nTele === null) console.warn("postbuild: src/data/telechargements.json absent — /donnees/ non écrit");
else console.log(`postbuild: /donnees/ — ${nTele} fichier(s), index.json, ZIP et classeur`);

// Le sitemap ne liste QUE les pages voulues (site.config.js), jamais le contenu de
// dist/ : celui-ci contient aussi la 404 et les modules internes du framework, qui n'ont
// rien à faire dans un index de moteur de recherche.
const sitemap = `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${INDEXABLE.map((p) => `  <url><loc>${SITE.url}${p === "/" ? "/" : p}</loc></url>`).join("\n")}
</urlset>
`;
await writeFile(join(DIST, "sitemap.xml"), sitemap);

const robots = `User-agent: *
Allow: /

Sitemap: ${SITE.url}/sitemap.xml
`;
await writeFile(join(DIST, "robots.txt"), robots);

console.log(
  `postbuild: ${patched}/${pages.length} page(s) complétée(s) (lang="${SITE.lang}", lien d'évitement, favicon), ` +
  `sitemap de ${INDEXABLE.length} URL, robots.txt → ${SITE.url}`
);
// L'avertissement guettait autrefois une adresse *.pages.dev, signe que le domaine
// définitif n'avait pas été réglé. Le repli EST maintenant le domaine de production, donc
// un build sans la variable est correct et n'a plus à alarmer. Ce qui reste utile à dire,
// c'est d'OÙ vient l'adresse : une préversion construite sans HM_SITE_URL annoncerait des
// URL de production, et c'est la seule confusion qui subsiste.
if (!process.env.HM_SITE_URL) {
  console.warn(
    "postbuild: HM_SITE_URL n'est pas défini — le repli de site.config.js a été utilisé. " +
    "Les URL canoniques, le sitemap et l'aperçu de partage pointent vers " + SITE.url + "."
  );
}
