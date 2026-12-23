// Configuration Observable Framework — Baromètre du Logement (site statique).
// `npm run build` produit web/observable/dist/, déployé sur Cloudflare Pages (Node-only).
//
// Les couleurs ET les polices viennent de web/theme.json (source unique de vérité,
// partagée avec le Python d'export et le module src/components/theme.js), lu par
// site.config.js et réexporté ici. Elles sont projetées en variables CSS --hm-* : aucune
// valeur hexadécimale, aucun nom de police n'est écrit en dur dans ce fichier.
//
// L'IDENTITÉ du site (adresse publique, descriptions de pages, navigation, logo) vit
// dans site.config.js — ce fichier-ci ne porte que le rendu.
import {SITE, NAV, MARK, THEME as T, AUTHOR, COMPTEUR, pageMeta, DEP_PATHS, navSections, RACCOURCIS, depMeta, titreDocument} from "./site.config.js";
import {existsSync, readFileSync} from "node:fs";
import {fileURLToPath} from "node:url";
import {dirname, join} from "node:path";

// {--hm-xxx: valeur} à plat, à partir des groupes du thème.
const VARS = Object.entries({
  "font-sans": T.font.sans,
  "font-serif": T.font.serif,
  bg: T.brand.bg,
  surface: T.brand.surface,
  ink: T.brand.ink,
  // L'accent de la charte du 2026-12-07 : brique assombrie, 5,2:1 sur blanc, donc bon en
  // texte comme en fond sous du blanc. `accent-text`, plus sombre (6,8:1), sert au petit
  // texte coloré (libellés, survols) et aux aplats sous un libellé blanc de petite taille.
  accent: T.brand.accent,
  "accent-text": T.status.down.fg,
  blue: T.brand.blue,
  green: T.brand.green,
  // Assombri depuis #1E88E5 (3,68:1 sur blanc, sous les 4,5:1 requis pour du texte) : les
  // liens ne sont soulignés qu'au survol (`a[href]:hover{text-decoration:underline}` du
  // thème Observable), donc la couleur seule doit suffire à distinguer un lien au repos.
  link: T.ui.link,
  subtle: T.ui.subtle,
  muted: T.ui.muted,
  rule: T.ui.rule,
  border: T.ui.border,
  "border-light": T.ui.borderLight,
  // Le papier des zones illustrées (charte d'illustration du 2026-12-14).
  papier: T.ui.papier,
  "papier-bord": T.ui.papierBord,
  "verdict-repli": T.verdict.repli,
  "delta-pos": T.delta.positive,
  "delta-neg": T.delta.negative,
  "delta-neutre": T.delta.neutral,
  // Pastilles et étiquettes d'état : fond teinté, texte foncé, rond plein (status.*).
  ...Object.fromEntries(["up", "flat", "down"].flatMap((k) => [
    [`etat-${k}-bg`, T.status[k].bg], [`etat-${k}-fg`, T.status[k].fg], [`etat-${k}-dot`, T.status[k].dot]])),
  // La courbe tracée sur le bandeau de l'accueil, et la légende qui l'accompagne.
  "bandeau-realise": T.bandeau.realise,
  "bandeau-prevision": T.bandeau.prevision,
}).map(([k, v]) => `  --hm-${k}: ${v};`).join("\n");

// La barre latérale ne montre pas TOUTES les pages : l'accueil en est retiré (`nav:
// false` dans site.config.js). Il reste atteignable par le bloc de marque en haut de la
// barre, qui pointe déjà sur « / » — l'y répéter en huitième onglet ferait deux entrées
// pour une seule page.
//
// Les onglets sont GROUPÉS (site.config.js, SECTIONS) : une section du framework sans
// `open` n'est pas repliable, elle est rendue en <section><summary>titre</summary><ol>…
// — toujours ouverte, ce qu'on veut pour onze onglets.
const PAGES = navSections().map(({key, name, pages}) => ({
  name, pages: [...(RACCOURCIS[key]?.avant ?? []), ...pages, ...(RACCOURCIS[key]?.apres ?? [])]
    .map(({name, path}) => ({name, path}))}));
const ONGLETS = PAGES.flatMap((s) => s.pages);

// Source Sans 3, servie par le site lui-même (2026-10-04) : chargée depuis Google Fonts,
// chaque visite transmettait l'adresse IP du visiteur à Google, ce que la promesse des
// mentions légales (« aucun tiers ») ne disait pas. Mêmes fichiers que Google servait
// (sous-ensembles latin et latin-ext, droite et italique, graisses 300 à 900 en un seul
// fichier variable), même découpage par unicode-range : le rendu est identique. Les
// fichiers vivent dans assets/fonts/ et postbuild.mjs les copie à l'adresse STABLE
// /fonts/ — une url() dans ce <style> n'est pas réécrite par le framework, qui hacherait
// le nom. Conséquence : la préversion (`npm run dev`) ne sert pas /fonts/ et retombe sur
// la pile système, comme elle ne sert pas /data/departements/.
const LATIN = "U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, " +
  "U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, " +
  "U+FEFF, U+FFFD";
const LATIN_EXT = "U+0100-02BA, U+02BD-02C5, U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, " +
  "U+0304, U+0308, U+0329, U+1D00-1DBF, U+1E00-1E9F, U+1EF2-1EFF, U+2020, U+20A0-20AB, " +
  "U+20AD-20C0, U+2113, U+2C60-2C7F, U+A720-A7FF";
// Source Serif 4 (charte du 2026-12-14, maquette « Quatre pages plus directes ») : même
// famille, même licence (OFL), en graisses 400 à 700. Elle sert les titres (h1, h2) et les
// grands chiffres (`--hm-font-serif`) ; le texte courant reste en Source Sans 3.
const FONT_FILES = [
  {family: "Source Sans 3", weights: "300 900", file: "source-sans-3-latin-ext.woff2", style: "normal", range: LATIN_EXT},
  {family: "Source Sans 3", weights: "300 900", file: "source-sans-3-latin.woff2", style: "normal", range: LATIN},
  {family: "Source Sans 3", weights: "300 900", file: "source-sans-3-italic-latin-ext.woff2", style: "italic", range: LATIN_EXT},
  {family: "Source Sans 3", weights: "300 900", file: "source-sans-3-italic-latin.woff2", style: "italic", range: LATIN},
  {family: "Source Serif 4", weights: "400 700", file: "source-serif-4-latin-ext.woff2", style: "normal", range: LATIN_EXT},
  {family: "Source Serif 4", weights: "400 700", file: "source-serif-4-latin.woff2", style: "normal", range: LATIN},
  {family: "Source Serif 4", weights: "400 700", file: "source-serif-4-italic-latin-ext.woff2", style: "italic", range: LATIN_EXT},
  {family: "Source Serif 4", weights: "400 700", file: "source-serif-4-italic-latin.woff2", style: "italic", range: LATIN},
];
const FONT_FACES = FONT_FILES.map(({family, weights, file, style, range}) => `@font-face {
  font-family: "${family}"; font-style: ${style}; font-weight: ${weights};
  font-display: swap; src: url("/fonts/${file}") format("woff2");
  unicode-range: ${range};
}`).join("\n");

const STYLE = `
<style>
${FONT_FACES}
:root {
${VARS}
  --sans-serif: var(--hm-font-sans);
  --serif: var(--hm-font-sans);
  /* Largeur de la colonne de contenu — cadre commun à l'en-tête et à « main ». */
  --hm-measure: 64rem;
  /* Largeur de la prose : ~70 caractères par ligne. */
  --hm-prose: 42rem;
  --fs-titre: 2.6rem; --fs-chiffre: 1.75rem; --fs-section: 1.375rem; --fs-texte: 1rem; --fs-note: 0.875rem;
}
/* --- Échelle typographique (charte du 2026-12-07) ---------------------------------
   Six crans : 36 / 26 / 20 / 16 / 14 / 12 px. Le texte courant est à l'encre ; le texte
   SECONDAIRE (sources, métadonnées, sous-lignes de cartes, « par exemple ») passe en
   --hm-muted (#4A5568, 7,5:1), pour que la phrase principale se lise d'abord. Les titres
   sont en 700, sans filet : la hiérarchie tient à la taille et à l'espace. */
body { font-family: var(--sans-serif); font-size: 16px; line-height: 1.6;
  color: var(--hm-ink); background: var(--hm-bg); }
/* Le site en crème (essai du 2026-12-14) : le fond du framework, des graphiques Plot et de
   la barre latérale suit --hm-bg ; « Aller plus loin » se lit sur une bande plus claire. */
:root { --theme-background: var(--hm-bg); --theme-background-alt: var(--hm-surface);
  --plot-background: transparent; }
#observablehq-sidebar { background: var(--hm-surface); }
#aller-plus-loin, #aller-plus-loin ~ * { background: var(--hm-papier); box-shadow: 0 0 0 100vmax var(--hm-papier);
  clip-path: inset(0 -100vmax); margin-top: 0; margin-bottom: 0; }
#aller-plus-loin { padding-top: 2.4rem; margin-top: 2.4rem; }
#aller-plus-loin ~ *:last-child { padding-bottom: 2.4rem; }
h1, h2, h3, h4 { font-family: var(--sans-serif); color: var(--hm-ink); }
/* Titres en serif (charte du 2026-12-14) : h1 et h2 seulement, graisse 500 ; h3 et le
   texte restent en sans-serif. */
h1, h2 { font-family: var(--hm-font-serif); }
h1 { font-size: var(--fs-titre); font-weight: 500; line-height: 1.1; letter-spacing: -0.01em;
  text-wrap: balance;
  margin-bottom: 0.6rem; }

/* --- Deux largeurs, un seul bord gauche (charte du 2026-12-07) ----------------------
   La colonne fait 64 rem (--hm-measure) : graphiques, grilles de cartes, tableaux et
   bandeau l'occupent toute. La PROSE, elle, s'arrête à 42 rem (--hm-prose), soit ~70
   caractères par ligne : mesuré avant, un paragraphe de /carte tenait 151 caractères par
   ligne, et l'œil perdait la ligne suivante au retour. Les deux partagent le bord gauche ;
   le bord droit de la prose est plus court, et c'est voulu. Seuls les enfants DIRECTS de
   « main » sont plafonnés : un paragraphe dans une carte ou une grille garde sa boîte. */
#observablehq-main { max-width: var(--hm-measure); }
#observablehq-main :is(p, ul, ol, blockquote, h1, h2, h3, h4, h5, h6,
                       table, figure, figcaption, .note, .tip, .warning, .caution) { max-width: none; }
#observablehq-main > :is(p, ul, ol, blockquote, details, .hm-caption, .hm-meta, .hm-enbref,
                         .hm-takeaways, .hm-note, .hm-privacy, .hm-api-offline, .hm-absence,
                         .hm-legende-etat, .hm-lead) { max-width: var(--hm-prose); }
main h2 { font-size: 1.75rem; font-weight: 500; line-height: 1.2; letter-spacing: -0.01em; margin-top: 2.8rem; margin-bottom: 0.5rem; }
main h3 { font-size: var(--fs-texte); font-weight: 600; line-height: 1.3; color: var(--hm-ink); margin-top: 2.2rem; margin-bottom: 0.4rem; }
/* Sélecteur [href], pas juste l'élément : le thème Observable pose déjà une règle sur ce
   même motif pour donner sa couleur de lien par défaut, à spécificité égale à un simple
   élément seul augmenté d'un attribut. Un simple élément seul, sans l'attribut, se fait
   donc battre en silence pour tout lien jamais cliqué. Vérifié dans le navigateur : sans
   ce correctif, un lien non visité rendait la couleur du thème Observable, jamais
   --hm-link — seul un lien VISITÉ, à spécificité déjà suffisante pour gagner, prenait la
   bonne teinte. Deux bleus différents selon l'état de clic n'a jamais été voulu.

   Exclu si l'élément porte une classe (boutons .hm-btn, pastilles .hm-shortcut,
   .hm-page-card) : sans ce filtre, un de ces liens une fois VISITÉ — cas réel pour un
   lien externe (GitHub, LinkedIn) qu'un visiteur a déjà ouvert — repasserait au bleu de
   lien au lieu de sa couleur de composant, l'état visité l'emportant sur la spécificité
   de ces classes. Ces composants annoncent déjà leur nature par leur forme ; ce n'est pas
   à la couleur de lien de la leur reprendre. */
a[href]:not([class]), a[href]:visited:not([class]) { color: var(--hm-link); }
/* Un lien de PROSE (citation de source, renvoi interne dans un paragraphe) reste
   soulignable en permanence : sans ça, sa seule distinction au repos est la couleur, et
   même assombri à 4,5:1 ça ne suffit pas à qui ne perçoit pas cette teinte. Restreint aux
   liens SANS classe pour ne toucher ni les boutons (.hm-btn), ni les pastilles
   (.hm-shortcut, .hm-page-card) : ceux-là annoncent déjà leur nature par leur forme, et
   remettraient un soulignement que leur propre règle retire exprès. Cantonné au contenu
   de page : la barre latérale et le sommaire ont leurs propres liens sans classe
   (ancres de titres) que le thème Observable stylise déjà à sa façon. */
#observablehq-main a:not([class]) { text-decoration: underline; text-underline-offset: 2px; }
/* Glossaire au fil du texte : un sigle (SIT@DEL, OAT…) porte un <abbr title> sur sa
   première occurrence par page — soulignement pointillé au survol/focus, infobulle
   native du navigateur. Pas de JS : ce sont des chapeaux statiques (voir CLAUDE.md,
   « Texte statique »), le glossaire complet vit dans le repli d'À propos. */
abbr[title] { text-decoration: underline dotted; text-decoration-color: var(--hm-subtle);
  text-underline-offset: 2px; cursor: help; }
.hm-caption { color: var(--hm-muted); font-size: var(--fs-note); margin: 0.2rem 0 1rem; }
/* Trois encadrés, pas sept (charte du 2026-12-07) : « À retenir » sur fond bleu pâle,
   « Note » sur la surface grise, « Attention » sur fond brique pâle. Plus de liseré
   coloré à gauche : la couleur du fond suffit, et elle porte un sens stable. */
.hm-takeaways > strong:first-child { display: block; font-size: var(--fs-note); font-weight: 700;
  letter-spacing: 0.06em; text-transform: uppercase; color: var(--hm-etat-up-fg); }
.hm-takeaways { background: var(--hm-etat-up-bg);
  border-radius: 10px; padding: 0.9rem 1.1rem; margin: 0.6rem 0 1rem; }
.hm-takeaways ul { margin: 0.3rem 0 0; padding-left: 1.1rem; }
.hm-takeaways li { margin: 0.35rem 0; line-height: 1.5; }
.hm-meta { color: var(--hm-muted); font-size: var(--fs-note); margin: 0.4rem 0 0.2rem; }
.hm-meta-inline { color: var(--hm-muted); font-size: var(--fs-note); }
/* Tableau de données simple, partagé — declaré ici et non dans un <style> de page depuis
   que DEUX pages l'emploient (Prévision). Une classe partagée qui vit dans une
   seule page se casse silencieusement le jour où la seconde l'utilise : elle s'affiche
   sans style, et le build ne dit rien. */
.hm-table { border-collapse: collapse; width: 100%; font-size: var(--fs-note); }
.hm-table th, .hm-table td { text-align: left; padding: 0.45rem 0.7rem;
  border-bottom: 1px solid var(--hm-border-light); }
.hm-table th { font-weight: 700; color: var(--hm-ink); }

.hm-grid { display: grid; gap: 1.8rem 1.6rem; margin: 0.8rem 0 0.4rem;
  grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); }
.hm-card { padding: 0.15rem 0; background: transparent; border: none; }
.hm-card-title { font-weight: 600; font-size: var(--fs-texte); color: var(--hm-muted); }
.hm-card-value { font-size: var(--fs-chiffre); font-weight: 600; color: var(--hm-ink); margin: 0.5rem 0 0.4rem; line-height: 1.2; }
.hm-card-sub { font-size: var(--fs-note); color: var(--hm-muted); line-height: 1.6; }
/* Cartes à sous-lignes multiples (Synthèse : momentum + niveau) — une <li> par ligne
   logique, pas une <div> nue, sinon deux paragraphes qui wrappent tous deux deviennent
   indiscernables. Puce discrète (::marker en couleur atténuée) : elle marque la
   frontière entre les lignes sans concurrencer le chiffre au-dessus. */
.hm-card-subs { margin: 0.15rem 0 0; padding-left: 1.05rem; }
.hm-card-subs .hm-card-sub { margin: 0.2rem 0; }
.hm-card-subs li::marker { color: var(--hm-subtle); }
/* Cartouches type st.metric (pages Marché), via .hm-card--metric.
   Relevé sur st.metric : libellé 14px/400, valeur 24px/700, delta en pastille de 14px à
   rayon plein sur un fond teinté à ~10 %, SUR SA PROPRE LIGNE. C'est ce dernier point qui
   fait la lisibilité : collé derrière la valeur, le delta concurrençait le chiffre. */
.hm-card--metric .hm-card-title { font-size: var(--fs-note); font-weight: 400; }
.hm-card--metric .hm-card-value { font-size: var(--fs-chiffre); font-weight: 700; margin: 0.1rem 0 0.25rem; }
.hm-card-delta { margin: 0 0 0.4rem; }
/* Variation (charte du 2026-12-07) : la FLÈCHE dit le sens du chiffre, la COULEUR son
   effet sur l'activité (hm.js, fonction etiquetteVariation). Étiquette à coins de 4 px : elle se lit, elle
   ne se clique pas — les pilules sont réservées aux actions. */
.hm-delta { display: inline-flex; align-items: center; gap: 0.25rem; font-size: var(--fs-note);
  font-weight: 600; border-radius: 4px; padding: 1px 8px; line-height: 1.5; }
.hm-delta.pos { color: var(--hm-delta-pos); background: var(--hm-etat-up-bg); }
.hm-delta.neg { color: var(--hm-delta-neg); background: var(--hm-etat-down-bg); }
.hm-delta.neutre { color: var(--hm-delta-neutre); background: var(--hm-etat-flat-bg); }
/* Pastille d'état : un rond plein, le SIGNE en blanc dedans (+ = −) — lisible sans la
   couleur. Remplace les emoji 🟢 🟠 🔴, dont le dessin changeait d'un système à l'autre. */
.hm-pastille { display: inline-flex; align-items: center; justify-content: center; flex: none;
  width: 1.15em; height: 1.15em; border-radius: 50%; color: var(--hm-bg); font-size: 0.85em;
  font-weight: 700; line-height: 1; vertical-align: 0.05em; margin-right: 0.4em; }
.hm-pastille--up { background: var(--hm-etat-up-dot); }
.hm-pastille--flat { background: var(--hm-etat-flat-dot); }
.hm-pastille--down { background: var(--hm-etat-down-dot); }
.hm-card-value .hm-pastille { font-size: 0.6em; vertical-align: 0.3em; }
/* Étiquette d'état d'un pilier (Synthèse, accueil). */
.hm-etat { display: inline-flex; align-items: center; padding: 4px 10px; margin: 0 8px 6px 0;
  border-radius: 4px; font-weight: 600; font-size: var(--fs-texte); }
.hm-etat--up { background: var(--hm-etat-up-bg); color: var(--hm-etat-up-fg); }
.hm-etat--flat { background: var(--hm-etat-flat-bg); color: var(--hm-etat-flat-fg); }
.hm-etat--down { background: var(--hm-etat-down-bg); color: var(--hm-etat-down-fg); }
.hm-etat--unknown { background: var(--hm-surface); color: var(--hm-muted); }
.hm-legende-etat { font-size: var(--fs-note); color: var(--hm-muted); margin: 0 0 1.2rem; }
/* Synthèse (maquette « Quatre pages plus directes », 2026-12-14) : le titre statique en
   surtitre, la phrase générée en titre, une ligne par marché, le signal du mois, la carte
   de la prévision. */
#observablehq-main:has(> .hm-page-une) > h1 { font-family: var(--hm-font-sans); font-size: 0.78rem;
  font-weight: 600; letter-spacing: 0.06em; text-transform: uppercase; color: var(--hm-muted);
  margin: 0 0 0.8rem; min-height: 32px; line-height: 1.35; padding-top: 0.35rem; }
/* Entête (maquette du 2026-12-15) : le pictogramme réduit à côté du surtitre, qui dit l'échelle. */
#observablehq-main:has(.hm-picto-tete:not(.hm-picto-page)) > h1::after { content: " · France entière"; white-space: nowrap; }
#observablehq-main:has(> .hm-page-une) .observablehq:has(> .hm-picto-tete) { float: left; margin: 0 0.6rem 0 0; }
#observablehq-main:has(> .hm-page-une) .hm-picto-tete { width: 32px; height: 32px; }
/* La Prévision seule : son pictogramme (cinq volumes) ne se lisait pas à 32 px. */
#observablehq-main:has(> .hm-page-une) .hm-picto-tete.hm-picto-grand { width: 64px; height: 64px; }
#observablehq-main:has(.hm-picto-grand) > h1 { padding-top: 22px; min-height: 64px; box-sizing: border-box; }
.hm-une { clear: both; }
.hm-une { font-family: var(--hm-font-serif); font-size: 2.75rem; font-weight: 500; line-height: 1.1;
  letter-spacing: -0.01em; text-wrap: balance; margin: 0 0 0.9rem; max-width: 52rem; }
#observablehq-main .hm-une { max-width: 52rem; }
/* Un titre généré long (le verdict de la prévision) : un cran plus petit, surtout sur téléphone. */
.hm-une--long { font-size: 2.2rem; }
@media (max-width: 640px) { .hm-une { font-size: 1.7rem; } .hm-une--long { font-size: 1.55rem; } }
.hm-lead-court { font-size: var(--fs-note); color: var(--hm-muted); line-height: 1.55; }
/* Fraîcheur (deux étiquettes à coins de 4 px) avant le chapeau, « Voir aussi » en pastilles après. */
.hm-fraicheur { display: flex; flex-wrap: wrap; gap: 0.4rem; margin: 0 0 1rem; }
.hm-fraicheur span { font-size: 0.78rem; line-height: 1.3; color: var(--hm-muted); background: var(--hm-surface);
  border-radius: 4px; padding: 0.15rem 0.5rem; }
.hm-suite { display: flex; flex-wrap: wrap; gap: 0.4rem; margin: 0.8rem 0 1.2rem; }
#observablehq-main .hm-suite a { font-size: 0.85rem; border: 1px solid var(--hm-border); border-radius: 999px;
  padding: 0.15rem 0.7rem; text-decoration: none; }
#observablehq-main .hm-suite a:hover, #observablehq-main .hm-suite a:focus-visible { text-decoration: underline; }
.hm-surtitre { font-size: var(--fs-note); font-weight: 700; letter-spacing: 0.06em; text-transform: uppercase;
  color: var(--hm-accent-text); margin: 0 0 0.4rem; }
.hm-picto { display: block; flex: none; }
.hm-case-tete { display: flex; align-items: center; gap: 0.6rem; }
.hm-case .hm-picto { width: 40px; height: 40px; margin: 0 0 0.35rem -3px; }
.hm-picto-tete { margin: 0 0 0.2rem -4px; }
/* L'unité sous le chiffre (« ventes sur un an ») : sans elle, « 947 000 » ne dit pas quoi. */
.hm-case-valeur small, .hm-grand-valeur small { display: block; font-family: var(--hm-font-sans);
  font-size: var(--fs-note); color: var(--hm-subtle); white-space: normal; margin-top: 0.3rem; line-height: 1.3; }
/* Notre prévision face à celles des autres (maquette du 2026-12-22) : cartes en vis-à-vis de la
   Synthèse et de la Prévision, comparaison en points, écart avec la FFB, légende commune. */
.hm-face { margin: 0 0 2.4rem; }
.hm-face-grille { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 1.4rem; margin: 0 0 1rem; }
.hm-face-carte { background: var(--hm-papier); border: 1px solid var(--hm-papier-bord); border-radius: 6px; padding: 1.3rem 1.4rem; }
#observablehq-main .hm-face-carte h2, #observablehq-main .hm-face-carte h3 { font-family: var(--hm-font-serif);
  font-size: 1.35rem; font-weight: 500; line-height: 1.25; margin: 0 0 0.6rem; }
.hm-face-carte p { font-size: var(--fs-texte); line-height: 1.55; margin: 0 0 0.7rem; }
#observablehq-main .hm-face-sur { font-size: var(--fs-note); color: var(--hm-muted); margin: 0 0 0.35rem; }
.hm-legende-comparee { display: flex; flex-wrap: wrap; gap: 0.3rem 1.3rem; font-size: var(--fs-note); color: var(--hm-muted);
  margin: 0.4rem 0 1rem; max-width: none; }
.hm-legende-comparee span { display: inline-flex; align-items: center; gap: 0.45rem; }
#observablehq-main .hm-face-carte .hm-legende-comparee { font-size: var(--fs-note); margin: 0.4rem 0 0; }
.hm-cle { display: inline-block; width: 1.5rem; height: 0; border-top: 2.5px solid var(--hm-bandeau-realise); }
.hm-cle--prevision { border-top-style: dashed; border-top-color: var(--hm-bandeau-prevision); }
.hm-cle--scenario { border-top: 3px dotted var(--hm-bandeau-prevision); }
.hm-cle--autre { border-top-color: var(--hm-grey-line, #8A94A6); }
.hm-chiffres-scenario .n { font-family: var(--hm-font-serif); font-size: 2.1rem; line-height: 1.1; color: var(--hm-accent-text);
  margin: 0 0 0.2rem; white-space: nowrap; }
.hm-chiffres-scenario p { margin: 0; }
.hm-deux-notes { display: grid; grid-template-columns: 1fr 1fr; gap: 1rem 2rem; align-items: start; margin: 1rem 0 2rem; }
#observablehq-main .hm-deux-notes h3 { font-family: var(--hm-font-serif); font-size: 1.25rem; font-weight: 600; margin: 0 0 0.4rem; }
.hm-deux-notes > p, .hm-deux-notes > div > p, .hm-deux-notes .hm-note, .hm-deux-notes .hm-note p { margin: 0; }
.hm-comparaison { margin: 0 0 2.4rem; }
@media (max-width: 900px) { .hm-face-grille, .hm-deux-notes { grid-template-columns: minmax(0, 1fr); } }
/* Carte des départements : la mesure et la recherche côte à côte, la France à droite de la carte. */
.hm-carte-choix { display: flex; flex-wrap: wrap; align-items: end; gap: 0.8rem 1.6rem; margin: 0.6rem 0 1.4rem; scroll-margin-top: 5rem; }
.hm-carte-choix form { margin: 0; flex-direction: column; align-items: stretch; gap: 0.3rem; }
.hm-carte-choix > form { flex: 0 1 20rem; }
.hm-carte-choix > form[hidden] { display: none; }
.hm-carte-choix > form > * { width: 100%; }
.hm-carte-choix label, .hm-dep-ligne label { width: auto; white-space: nowrap; }
.hm-carte-choix label { font-weight: 700; font-size: var(--fs-texte); }
.hm-carte-choix .hm-dep-ligne { flex: 1 1 22rem; max-width: 30rem; }
/* Les mesures les plus lues en un geste, le catalogue complet derrière le dernier bouton. */
.hm-montrer { display: flex; flex-wrap: wrap; align-items: center; gap: 0.5rem; margin: 1rem 0 0; font-weight: 700; }
.hm-montrer button { font: inherit; font-weight: 400; color: var(--hm-ink); background: var(--hm-papier); border: 1px solid var(--hm-papier-bord);
  border-radius: 999px; padding: 0.45rem 1.05rem; cursor: pointer; }
.hm-montrer button:hover, .hm-montrer button:focus-visible { border-color: var(--hm-accent); }
.hm-montrer button[aria-pressed="true"] { background: var(--hm-ink); border-color: var(--hm-ink); color: var(--hm-bg); }
.hm-carte-duo { display: flex; flex-wrap: wrap; gap: 1.5rem 2rem; align-items: flex-start; }
/* Cibles tactiles (critique du 2026-12-23) : 44 px au doigt. */
@media (pointer: coarse) {
  .hm-chart-export, .hm-shortcut[href], #observablehq-main .hm-suite a, .hm-replis summary,
  .hm-tb-nom h2 a, .hm-lien-fort[href] { display: inline-flex; align-items: center; min-height: 44px; }
  #observablehq-footer nav.hm-footer-plan a { display: flex; align-items: center; min-height: 44px; }
}
/* Des lignes lisibles : la largeur de prose de la charte. */
#observablehq-main .hm-lead-court, #observablehq-main .hm-tb-regle, #observablehq-footer p { max-width: 42rem; }
#observablehq-main .hm-dep-etat { flex-basis: 100%; margin: 0.2rem 0 0; font-size: var(--fs-note); }
.hm-dep-etat:empty { display: none; }
.hm-carte-repere { flex: 1 1 13rem; max-width: 18rem; font-size: var(--fs-note); color: var(--hm-muted); }
#observablehq-main .hm-carte-repere h2 { font-family: var(--hm-font-serif); font-size: 1.25rem; margin: 0 0 0.3rem; color: var(--hm-ink); }
.hm-carte-repere .n { font-family: var(--hm-font-serif); font-size: 1.9rem; line-height: 1.1; margin: 0; color: var(--hm-ink); }
/* Ancien et Méthode (maquette « Quatre pages plus directes », 2026-12-14) : le sous-titre
   généré, des écrans texte + figure, les lignes de prix, les replis « Aller plus loin »,
   les étapes du modèle, son schéma, les barres de fiabilité et le détail replié. */
.hm-sous-une { font-size: 1.15rem; line-height: 1.5; color: var(--hm-muted); max-width: 46rem; margin: 0 0 1.2rem; }
.hm-lien-sous { margin: 0.4rem 0 2.2rem; }
.hm-ecran { display: grid; grid-template-columns: minmax(0, 0.85fr) minmax(0, 1.15fr); gap: 1.2rem 3rem;
  align-items: center; margin: 0 0 2.6rem; max-width: var(--hm-measure); }
.hm-ecran--haut { align-items: start; }
.hm-ecran--bordure { border-top: 1px solid var(--hm-border); padding-top: 1.8rem; }
.hm-ecran > div > p { font-size: var(--fs-texte); line-height: 1.55; margin: 0 0 0.8rem; }
.hm-ecran figure { margin: 0; }
.hm-ecran figure svg { max-width: 100%; height: auto; }
.hm-ecran figcaption { font-size: 0.75rem; color: var(--hm-muted); margin-top: 0.3rem; }
#observablehq-main .hm-ecran-titre { font-family: var(--hm-font-serif); font-size: 1.85rem; font-weight: 500;
  line-height: 1.15; margin: 0 0 0.7rem; text-wrap: balance; }
.hm-ecran-texte { font-size: var(--fs-texte); line-height: 1.6; margin: 0; }
@media (max-width: 900px) { .hm-ecran { grid-template-columns: minmax(0, 1fr); } }
/* Trois blocs courts sous un graphique (page Neuf, maquette du 2026-12-22). */
.hm-trois { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 1.2rem 2.4rem; margin: 0.6rem 0 2.4rem; }
#observablehq-main .hm-trois h2 { font-family: var(--hm-font-serif); font-size: 1.25rem; font-weight: 600; margin: 0 0 0.4rem; padding: 0; border: 0; }
.hm-trois p { font-size: var(--fs-texte); line-height: 1.5; margin: 0 0 0.4rem; }
@media (max-width: 900px) { .hm-trois { grid-template-columns: minmax(0, 1fr); } }
/* Le tableau des régions : un nombre par colonne, une barre pour l'évolution. */
.hm-regions { width: 100%; max-width: none; border-collapse: collapse; margin: 0; font-size: var(--fs-note); }
.hm-regions th, .hm-regions td { padding: 0.5rem 0 0.5rem 0.8rem; text-align: right; border-bottom: 1px solid var(--hm-border); white-space: nowrap; }
.hm-regions th:first-child { padding-left: 0; text-align: left; font-weight: 400; white-space: normal; }
.hm-regions thead th { font-weight: 600; color: var(--hm-muted); white-space: normal; vertical-align: bottom; }
.hm-regions td.evol { font-weight: 700; }
.hm-regions svg { display: block; margin-left: auto; }
.hm-ecran details { margin-top: 0.8rem; }
@media (max-width: 640px) { .hm-regions .barre { display: none; }
  .hm-prix-ligne > span:last-child { text-align: right; } .hm-prix-ligne small { display: block; } }
.hm-prix-lignes { border-top: 1px solid var(--hm-ink); }
.hm-prix-ligne { display: flex; justify-content: space-between; align-items: baseline; gap: 1rem;
  padding: 0.75rem 0; border-bottom: 1px solid var(--hm-border); }
.hm-prix-ligne b { font-family: var(--hm-font-serif); font-size: 1.5rem; font-weight: 500; }
.hm-prix-ligne small { white-space: nowrap; font-size: 0.75rem; color: var(--hm-muted); }
.hm-replis { border-top: 1px solid var(--hm-border); margin: 0 0 2rem; max-width: var(--hm-measure); }
.hm-replis > details { border-bottom: 1px solid var(--hm-border); padding: 0.85rem 0; }
.hm-replis > details > summary { cursor: pointer; font-weight: 600; color: var(--hm-ink); }
.hm-replis > details[open] > summary { margin-bottom: 0.8rem; }
/* Confronter vos ventes (maquette du 2026-12-22) : la boîte d'import, l'épreuve, le pont. */
.hm-import { background: var(--hm-papier, #fff); border: 1px solid var(--hm-border); border-radius: 4px;
  padding: 1.2rem 1.4rem; max-width: var(--hm-measure); margin: 0 0 0.8rem; }
.hm-import-ligne { display: flex; flex-wrap: wrap; gap: 0.6rem; align-items: center; margin: 0 0 0.8rem; }
.hm-import p { font-size: var(--fs-note); line-height: 1.5; color: var(--hm-muted); margin: 0; max-width: none; }
.hm-fichier { position: relative; cursor: pointer; }
.hm-fichier input { position: absolute; width: 1px; height: 1px; opacity: 0; }
.hm-fichier:focus-within { outline: 2px solid var(--hm-ink); outline-offset: 2px; }
.hm-import button.hm-btn { font: inherit; font-size: var(--fs-note); font-weight: 600; cursor: pointer; }
.hm-garder { display: flex; align-items: center; gap: 0.45rem; min-height: 44px; font-size: var(--fs-note); }
.hm-epreuve { width: 100%; max-width: none; border-collapse: collapse; margin: 0 0 0.9rem; font-size: var(--fs-note); }
.hm-epreuve th, .hm-epreuve td { padding: 0.8rem 0.5rem; border-bottom: 1px solid var(--hm-border); text-align: left; vertical-align: top; }
.hm-epreuve thead th { color: var(--hm-muted); border-bottom-color: var(--hm-ink); }
.hm-epreuve small { display: block; font-weight: 400; color: var(--hm-muted); font-size: 0.8rem; }
.hm-epreuve td[data-titre] { font-family: var(--hm-font-serif); font-size: 1.35rem; white-space: nowrap; }
.hm-epreuve tr.repere { background: var(--hm-surface); }
.hm-epreuve-oui, .hm-epreuve-non { display: inline-block; font-weight: 600; border-radius: 4px; padding: 0.15rem 0.55rem; white-space: nowrap; }
.hm-epreuve-oui { color: #155A8A; background: #E8F1F9; }
.hm-epreuve-non { color: #3D4757; background: #EEF0F3; }
.hm-pont { border: 1px dashed var(--hm-accent); border-radius: 4px; background: var(--hm-papier, #fff); padding: 1.2rem 1.4rem; }
.hm-pont .titre { font-size: var(--fs-note); color: var(--hm-muted); }
.hm-pont .valeur { font-family: var(--hm-font-serif); font-size: 2.8rem; line-height: 1.2; color: var(--hm-accent); }
.hm-pont p { font-size: var(--fs-note); color: var(--hm-muted); margin: 0.3rem 0 0; }
@media (max-width: 640px) {
  .hm-epreuve, .hm-epreuve tbody { display: block; }
  .hm-epreuve thead { display: none; }
  .hm-epreuve tr { display: flex; flex-wrap: wrap; gap: 0.3rem 1rem; padding: 0.8rem 0.4rem; border-bottom: 1px solid var(--hm-border); }
  .hm-epreuve th, .hm-epreuve td { border: 0; padding: 0; }
  .hm-epreuve th { flex: 1 0 100%; }
  .hm-epreuve td[data-titre] { font-size: 1.1rem; }
  .hm-epreuve td[data-titre]::before { content: attr(data-titre) " : "; font: 0.8rem var(--hm-font-sans, sans-serif); color: var(--hm-muted); }
  .hm-epreuve td.verdict { flex: 1 0 100%; }
}
.hm-methode-tete { display: grid; grid-template-columns: minmax(0, 0.9fr) minmax(0, 1.1fr); gap: 1.6rem 3rem;
  align-items: start; margin: 1.4rem 0 2.6rem; max-width: var(--hm-measure); }
@media (max-width: 900px) { .hm-methode-tete { grid-template-columns: minmax(0, 1fr); } }
.hm-etapes { border-top: 1px solid var(--hm-ink); }
details.hm-etape { border-bottom: 1px solid var(--hm-border); padding: 0.85rem 0; }
details.hm-etape > summary { cursor: pointer; list-style: none; display: flex; flex-direction: column; gap: 0.1rem; }
details.hm-etape > summary::-webkit-details-marker { display: none; }
.hm-etape-titre { font-family: var(--hm-font-serif); font-size: 1.35rem; line-height: 1.2; }
.hm-etape-sous { font-size: var(--fs-note); color: var(--hm-muted); }
details.hm-etape > p { margin: 0.6rem 0 0.1rem; font-size: 0.95rem; line-height: 1.55; }
.hm-schema-flux { margin: 0; }
.hm-schema-flux svg { display: block; width: 100%; height: auto; font-family: var(--hm-font-sans); }
.hm-schema-flux figcaption { font-size: 0.75rem; color: var(--hm-muted); margin-top: 0.4rem; }
.hm-serif-svg { font-family: var(--hm-font-serif); }
.hm-fiab { display: grid; gap: 0.7rem; }
.hm-fiab-ligne { display: grid; grid-template-columns: 6rem minmax(0, 1fr) 3.4rem; gap: 0.15rem 0.7rem; align-items: center; }
.hm-fiab-nom { grid-row: span 2; font-size: var(--fs-note); font-weight: 600; }
.hm-fiab-piste { display: block; height: 9px; background: var(--hm-border-light, #EEF0F3); border-radius: 2px; }
.hm-fiab-piste > span { display: block; height: 100%; border-radius: 2px; }
.hm-fiab-ligne b { font-family: var(--hm-font-serif); font-weight: 500; font-size: 1.05rem; }
.hm-fiab-naive { font-size: var(--fs-note); color: var(--hm-muted); }
.hm-liste-sobre { list-style: none; padding: 0; margin: 0 0 0.9rem; border-top: 1px solid var(--hm-border); }
.hm-liste-sobre li { padding: 0.55rem 0; border-bottom: 1px solid var(--hm-border); font-size: 0.95rem; }
details.hm-detail { background: var(--hm-surface); border-radius: 8px; padding: 1.2rem 1.5rem; margin: 1rem 0 2rem;
  max-width: var(--hm-measure); }
details.hm-detail > summary { cursor: pointer; display: flex; flex-direction: column; gap: 0.15rem; }
details.hm-detail > summary .t { font-family: var(--hm-font-serif); font-size: 1.5rem; line-height: 1.2; }
details.hm-detail > summary .d { font-size: var(--fs-note); color: var(--hm-muted); }
details.hm-detail[open] > summary { margin-bottom: 1.2rem; }
#hm-period-slot:has(.hm-period--barre) { max-width: var(--hm-measure); }
.hm-period--barre { display: flex; align-items: center; flex-wrap: wrap; gap: 0.8rem 2rem;
  padding: 0.7rem 0; border-top: 1px solid var(--hm-border); border-bottom: 1px solid var(--hm-border); }
.hm-period--barre .hm-period-label { margin: 0; font-weight: 600; font-size: 0.72rem; letter-spacing: 0.1em;
  text-transform: uppercase; color: var(--hm-muted); }
.hm-period--barre .hm-period-ligne { flex: 1; min-width: 17rem; display: flex; align-items: center; gap: 1rem; }
.hm-period--barre .hm-period-track { flex: 1; }
.hm-period--barre .hm-period-val { position: static; transform: none; color: var(--hm-ink);
  font-family: var(--hm-font-serif); font-size: 1.15rem; font-weight: 600; font-variant-numeric: tabular-nums; }
.hm-period--barre .hm-period-rail { height: 2px; top: 9px; }
.hm-period--barre .hm-period-fill { background: var(--hm-ink); height: 2px; top: 9px; }
.hm-period--barre .hm-period-track input[type="range"]::-webkit-slider-thumb { width: 14px; height: 14px; background: var(--hm-ink); border: 3px solid var(--hm-bg); box-shadow: 0 0 0 1px var(--hm-ink); }
.hm-period--barre .hm-period-track input[type="range"]::-moz-range-thumb { width: 14px; height: 14px; background: var(--hm-ink); border: 3px solid var(--hm-bg); box-shadow: 0 0 0 1px var(--hm-ink); }
.hm-legende-annees { display: flex; align-items: center; gap: 0.45rem; font-size: var(--fs-note); color: var(--hm-muted);
  margin: 0.2rem 0 0.4rem; }
.hm-legende-annees .hm-rampe { display: inline-block; width: 9rem; height: 10px; border-radius: 2px; }
.hm-legende-annees .hm-carre { display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-left: 0.6rem; }
.hm-period-presets { display: flex; flex-wrap: wrap; gap: 0 1.3rem; }
.hm-period-presets button { font: inherit; font-size: 0.95rem; padding: 0.35rem 0; min-height: 2.2rem; border: 0;
  border-bottom: 2px solid transparent; border-radius: 0; background: none; color: var(--hm-muted); cursor: pointer; }
.hm-period-presets button:hover { color: var(--hm-ink); }
.hm-period-presets button[aria-pressed="true"] { color: var(--hm-ink); font-weight: 700; border-bottom-color: var(--hm-ink); }
.hm-chips { margin: 0.4rem 0 0.3rem; }
/* Renvois de bas de bloc (page Synthèse) : de vrais liens vers les pages de détail,
   présentés en pastilles pour qu'ils se voient comme cliquables — le texte simple
   qu'ils remplacent nommait les onglets sans y mener. */
.hm-shortcuts { display: flex; flex-wrap: wrap; align-items: center; gap: 0.45rem;
  font-size: var(--fs-note); margin: 0.5rem 0 2rem; }
.hm-shortcuts .lead { color: var(--hm-subtle); }
/* [href] dans le sélecteur, pas juste la classe : troisième rencontre de ce fichier avec
   le même défaut (voir plus bas « L'onglet courant » et « Boutons sur fond sombre » pour
   les deux précédentes). Le thème Observable pose un a[href] qui vaut UN ÉLÉMENT PLUS UN
   ATTRIBUT — plus spécifique qu'une classe seule. Sans qualifier nos propres classes de
   la même façon, un lien réel s'affichait dans le bleu de focus du thème au lieu de sa
   couleur de composant, silencieusement (mesuré ici sur .hm-page-card : un lien interne
   jamais visité rendait ce bleu-là, pas l'encre attendue). Toujours un anchor pour cette
   classe précise, donc pas de risque à le rendre obligatoire dans le sélecteur. */
.hm-shortcut[href] { display: inline-flex; align-items: center; gap: 0.3rem;
  padding: 0.15rem 0.65rem; border: 1px solid var(--hm-border); border-radius: 9999px;
  background: var(--hm-surface); color: var(--hm-ink); text-decoration: none; }
.hm-shortcut:hover, .hm-shortcut:focus-visible { border-color: var(--hm-accent);
  color: var(--hm-accent-text); background: var(--hm-bg); }
/* Renvoi entre sections JUMELLES (neuf <-> ancien). Les deux pages partagent trois
   sections de même nom, dans le même ordre et avec la même ancre ; ce renvoi est ce qui
   le fait savoir à quelqu'un qui n'a ouvert qu'une des deux. Il est posé sous le chapô de
   section, pas en bas de bloc comme ceux de la Synthèse — d'où la marge réduite : il
   introduit ce qui suit au lieu de le clore. */
.hm-shortcuts--twin { margin: 0.1rem 0 0.9rem; }
/* Le sommaire « Sur cette page » (Méthode et mentions légales, les deux pages longues) : à partir
   de 1320 px, sous le menu horizontal et au bord droit du contenu. En dessous il se cache ET rend
   sa gouttière : le framework gère les deux séparément, d'où deux règles. */
body.hm-large #observablehq-center #observablehq-toc { top: 4.2rem; right: var(--hm-bord); }
body.hm-large #observablehq-center #observablehq-toc ~ #observablehq-main { padding-right: calc(var(--hm-bord) + 192px + 2rem) !important; }
@media (max-width: 1319.98px) {
  body.hm-large #observablehq-center #observablehq-toc { display: none; }
  body.hm-large #observablehq-center #observablehq-toc ~ #observablehq-main { padding-right: var(--hm-bord) !important; }
}
.hm-panels { display: grid; gap: 1rem 1.4rem; grid-template-columns: repeat(auto-fit, minmax(min(340px, 100%), 1fr)); }
.hm-panel-title { font-weight: 600; font-size: var(--fs-texte); color: var(--hm-ink); margin: 0.4rem 0 0.1rem; }
.hm-panel-sub { color: var(--hm-muted); font-size: var(--fs-note); margin-bottom: 0.2rem; }
/* Graphique autonome (Synthèse) : titre, légende, courbe et source dans un même bloc,
   pour qu'une capture ou une copie emporte tout ce qu'il faut pour le lire. */
.hm-figure { margin: 0; min-width: 0; }
.hm-figure .hm-chart-title { margin-top: 0.4rem; }
.hm-figure .hm-legend { margin: 0.45rem 0 0.2rem; gap: 0.3rem 0.9rem; }
.hm-figure .hm-legend-item { font-size: var(--fs-note); gap: 0.35rem; }
.hm-nowrap { white-space: nowrap; }
.hm-figure-source { color: var(--hm-muted); font-size: var(--fs-note); margin-top: 0.15rem; }
/* Schéma du modèle (page Méthode) : des boîtes et des flèches en HTML, pas en SVG, pour
   qu'il se réorganise seul sur téléphone (les lignes passent à la ligne). */
.hm-schema { margin: 0.8rem 0 1.1rem; padding: 0.9rem 1rem 0.6rem; border: 1px solid var(--hm-border);
  border-radius: 10px; display: grid; gap: 0.45rem; max-width: 46rem; }
.hm-schema-etage { font-size: var(--fs-note); font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em;
  color: var(--hm-subtle); margin-top: 0.35rem; }
.hm-schema-ligne { display: flex; align-items: center; gap: 0.5rem 0.7rem; flex-wrap: wrap; }
.hm-schema-sources { display: grid; gap: 0.4rem; }
.hm-schema-entree { display: flex; align-items: center; gap: 0.5rem 0.7rem; flex-wrap: wrap; }
.hm-schema-boite { border: 1px solid var(--hm-border); border-radius: 8px; padding: 0.4rem 0.7rem;
  background: var(--hm-surface); color: var(--hm-ink); font-size: var(--fs-note); min-width: 12rem; }
.hm-schema-boite--pivot { border-color: var(--hm-blue); }
.hm-schema-boite--cible { border: 2px solid var(--hm-accent); font-weight: 600; }
.hm-schema-boite small { font-weight: 400; color: var(--hm-subtle); }
.hm-schema-fleche { font-size: var(--fs-note); font-weight: 600; color: var(--hm-subtle); white-space: nowrap; min-width: 5.5rem; }
.hm-schema-note { font-size: var(--fs-note); color: var(--hm-ink); }
/* Phrase-clé en tête de section (pages de prévision) : ce qu'un lecteur pressé doit
   retenir, avant le détail. */
.hm-enbref { font-size: var(--fs-texte); font-weight: 600; color: var(--hm-ink); line-height: 1.5;
  margin: 0.4rem 0 0.8rem; }
/* Frise « Peut-on s'y fier ? » : la projection en zones, largeur proportionnelle au nombre
   de mois. Empilée sur téléphone, où trois colonnes étroites ne se liraient pas. */
.hm-frise { display: flex; gap: 4px; margin: 0.8rem 0 0.5rem; }
.hm-frise-zone { flex-basis: 0; min-width: 0; padding: 0.6rem 0.75rem; border-radius: 6px;
  background: var(--hm-surface); }
.hm-frise-dates { font-size: var(--fs-note); font-weight: 700; color: var(--hm-subtle); text-transform: uppercase;
  letter-spacing: 0.03em; }
.hm-frise-titre { font-weight: 600; font-size: var(--fs-texte); margin-top: 0.2rem; color: var(--hm-ink); }
.hm-frise-texte { font-size: var(--fs-note); color: var(--hm-muted); margin-top: 0.15rem; }
@media (max-width: 640px) { .hm-frise { flex-direction: column; } }
/* La frise posée dans un écran (colonne de droite) : les zones s'empilent. */
.hm-frise--colonne { flex-direction: column; gap: 6px; margin-top: 0; }
.hm-frise--colonne .hm-frise-zone { flex-basis: auto; }
/* Scénarios prêts : un bouton par scénario, avec sa description visible (elle n'était
   qu'en infobulle, invisible sur téléphone). */
.hm-scenarios { display: grid; gap: 0.5rem; grid-template-columns: repeat(auto-fit, minmax(13rem, 1fr));
  margin: 0.6rem 0 1rem; }
.hm-scenario { display: flex; flex-direction: column; gap: 0.2rem; text-align: left; font: inherit;
  padding: 0.6rem 0.8rem; border: 1px solid var(--hm-border); border-radius: 8px;
  background: var(--hm-bg); color: var(--hm-ink); cursor: pointer; min-height: 44px; }
.hm-scenario:hover, .hm-scenario:focus-visible { border-color: var(--hm-accent); }
.hm-scenario-nom { font-weight: 700; font-size: var(--fs-texte); }
.hm-scenario-aide { font-size: var(--fs-note); color: var(--hm-muted); line-height: 1.4; }
.hm-legend { display: flex; flex-wrap: wrap; gap: 0.4rem 1.3rem; margin: 0.6rem 0 0.1rem; }
.hm-legend-item { display: inline-flex; align-items: center; gap: 0.45rem; cursor: pointer; font-size: var(--fs-note); user-select: none; }
.hm-legend-item.off { opacity: 0.4; text-decoration: line-through; }
/* Légende NON interactive (page « Prévisions passées ») : mêmes pastilles, mais rien à
   cliquer. Sans ce modificateur, le curseur en main promet une interaction qui n'existe
   pas — un contrôle qui ment sur ce qu'il fait est pire qu'un texte inerte. */
.hm-legend--static .hm-legend-item { cursor: default; }
/* Carte des départements : la légende (rampe ou classes de Plot) et le témoin hachuré
   « non renseigné » sur une même ligne, au-dessus de la carte. Le curseur en main sur les
   départements dit qu'un clic ouvre leur page — c'est vrai, le lien est dans le SVG. */
.hm-carte { margin: 0.4rem 0 0.6rem; }
.hm-carte-legende { display: flex; flex-wrap: wrap; align-items: flex-end; gap: 0.4rem 1.2rem; }
.hm-carte-nd { display: inline-flex; align-items: center; gap: 0.4rem; font-size: var(--fs-note); color: var(--hm-ink); padding-bottom: 0.9rem; }
.hm-carte svg a path { cursor: pointer; }
.hm-carte svg a:hover path, .hm-carte svg a:focus path { stroke: var(--hm-ink); stroke-width: 1.4; }
.hm-choix { display: flex; flex-wrap: wrap; gap: 0.2rem 1.5rem; }
/* Tableau large replié dans un « details » : c'est le conteneur qui défile, jamais la
   page — un site qui glisse latéralement sur mobile a l'air cassé. */
.hm-scroller { overflow-x: auto; }
.hm-swatch { width: 16px; height: 3px; border-radius: 2px; display: inline-block; }
.hm-chart-title { font-weight: 600; margin: 1rem 0 0; }
/* Le sous-titre passe en BLOC : la classe existait sans aucun utilisateur, et son .sub
   inline collait un sous-titre d'une ligne et demie derrière le titre. Même forme que
   .hm-panel-sub, qui est un élément séparé. */
.hm-chart-title .sub { display: block; color: var(--hm-subtle); font-weight: 400;
  font-size: var(--fs-note); line-height: 1.5; margin-top: 0.15rem; }
/* --- Export CSV au survol d'un graphique -------------------------------------------
   Le bouton reste invisible tant qu'on n'a pas amené le pointeur (ou le focus clavier)
   sur le graphique : un site de lecture n'a pas à afficher des commandes en permanence.
   :focus-within couvre le clavier, qui n'a pas de survol. */
.hm-chart-card { position: relative; }
.hm-chart-exports { position: absolute; top: 0.5rem; right: 0.5rem; z-index: 2; display: flex; gap: 0.4rem; }
.hm-chart-export { display: inline-flex; text-decoration: none; align-items: center; gap: 0.3rem; font: inherit; font-size: var(--fs-note);
  font-weight: 600; line-height: 1; padding: 0.32rem 0.6rem; border-radius: 6px;
  border: 1px solid var(--hm-border); background: var(--hm-bg); color: var(--hm-ink);
  cursor: pointer; opacity: 0; transition: opacity 0.15s ease; }
.hm-chart-card:hover .hm-chart-export,
.hm-chart-card:focus-within .hm-chart-export { opacity: 1; }
.hm-chart-export:hover, .hm-chart-export:focus-visible { border-color: var(--hm-accent); color: var(--hm-accent-text); }
.hm-chart-export[href], .hm-chart-export[href]:visited { color: var(--hm-ink); }
/* Au doigt, pas de survol : les boutons d'export se montrent, sous leur graphique. */
@media (hover: none) {
  .hm-chart-exports { position: static; justify-content: flex-end; margin-top: 0.4rem; }
  .hm-chart-export { opacity: 1; }
}
details.hm-howto { margin: 0.2rem 0 0.8rem; }
details.hm-howto summary { cursor: pointer; color: var(--hm-ink); }
details.hm-howto .hm-caption p { margin: 0.5rem 0 0; }

/* --- Frise de période (barre latérale) : miroir du curseur « Période (années) »
   de la barre latérale Streamlit. Deux <input type=range> superposés sur un rail
   commun ; seules les poignées captent les clics, pour que les deux cohabitent. */
#hm-period-slot { max-width: 20rem; margin: 1.2rem 0 0; }
.hm-period-label { font-size: var(--fs-note); font-weight: 600; color: var(--hm-ink); margin-bottom: 0.15rem; }
.hm-period-values { position: relative; height: 1.05rem; }
.hm-period-val { position: absolute; transform: translateX(-50%); white-space: nowrap;
  font-size: var(--fs-note); font-weight: 700; color: var(--hm-accent-text); }
.hm-period-track { position: relative; height: 20px; }
.hm-period-rail { position: absolute; top: 8px; left: 0; right: 0; height: 4px; border-radius: 2px; background: var(--hm-border); }
.hm-period-fill { position: absolute; top: 8px; height: 4px; border-radius: 2px; background: var(--hm-accent); }
.hm-period-track input[type="range"] { position: absolute; top: 0; left: 0; width: 100%; height: 20px;
  margin: 0; background: none; pointer-events: none; -webkit-appearance: none; appearance: none; }
.hm-period-track input[type="range"]:focus { outline: none; }
.hm-period-track input[type="range"]::-webkit-slider-thumb { -webkit-appearance: none; pointer-events: auto;
  width: 14px; height: 14px; border-radius: 50%; background: var(--hm-accent); border: 2px solid var(--hm-surface);
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.35); cursor: grab; }
.hm-period-track input[type="range"]::-moz-range-thumb { pointer-events: auto; box-sizing: border-box;
  width: 14px; height: 14px; border-radius: 50%; background: var(--hm-accent); border: 2px solid var(--hm-surface);
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.35); cursor: grab; }
.hm-period-track input[type="range"]::-moz-range-track { background: transparent; height: 4px; }
.hm-period-track input[type="range"]:focus-visible::-webkit-slider-thumb { outline: 2px solid var(--hm-blue); outline-offset: 1px; }
.hm-period-track input[type="range"]:focus-visible::-moz-range-thumb { outline: 2px solid var(--hm-blue); outline-offset: 1px; }
.hm-period-bounds { display: flex; justify-content: space-between; font-size: var(--fs-note); color: var(--theme-foreground-muted); }
.hm-dep-head h1 { margin-bottom: 0.2rem; }
.hm-absence { border-radius: 10px; padding: 0.9rem 1.1rem; margin: 1rem 0;
  background: var(--hm-etat-down-bg); }
.hm-absence-titre { font-weight: 600; color: var(--hm-ink); margin-bottom: 0.4rem; }
.hm-absence p { margin: 0.35rem 0; font-size: var(--fs-note); }
/* Le chiffre personnel de la page départementale : il doit se lire d'un coup d'oeil et
   se retenir, c'est lui qu'on partage. */
.hm-capacite { display: flex; align-items: baseline; gap: 1rem; flex-wrap: wrap;
  border-radius: 10px; padding: 1rem 1.2rem; margin: 0.6rem 0 0.4rem;
  background: var(--hm-surface); }
.hm-capacite-chiffre { font-size: var(--fs-chiffre); font-weight: 700; color: var(--hm-ink);
  line-height: 1.1; }
.hm-capacite-legende { font-size: var(--fs-note); color: var(--hm-ink); }
/* [href] dans le sélecteur, MÊME DÉFAUT qu'à .hm-shortcut et .hm-btn : le thème
   Observable pose « a[href] { color: var(--theme-foreground-focus) } », à spécificité
   0,1,1 — la simple classe .hm-cta (0,1,0) se faisait battre en silence, et le bouton
   rendait en BLEU DE LIEN sur son fond brick, dès le premier affichage et pas seulement
   une fois visité. .hm-cta[href] passe à 0,2,0 et l'emporte ; :visited est répété par
   dessus pour l'état visité, comme le fait déjà .hm-btn--primary[href].

   Le FOND est --hm-accent-text, pas --hm-accent : mesuré dans le navigateur, blanc sur
   brick plafonne à 3,92:1, sous les 4,5:1 qu'exige ce libellé (16 px / 600, trop petit
   pour le seuil « grand texte »). Le même jeton assombri sert déjà de fond à .hm-skip,
   pour cette raison exacte, et donne 5,99:1. C'est aussi ce que dit le commentaire de
   --hm-accent en tête de fichier : bon pour un fond derrière rien, pas derrière du
   texte.

   RAYON en pilule (9999px) et PADDING de .hm-btn, dont ce bouton voisine les exemplaires
   sur l'accueil : il était le seul du site à garder un rayon de 6px, et 0.9rem de
   padding horizontal le rendait plus étroit que ses voisins une fois arrondi. Ne pas le
   ramener à une valeur en pixels. */
.hm-cta[href], .hm-cta[href]:visited { display: inline-flex; align-items: center; min-height: 44px;
  box-sizing: border-box; margin: 0.5rem 0 1rem;
  padding: 0.5rem 1.1rem;
  border-radius: 9999px; background: var(--hm-accent-text); color: var(--hm-bg);
  font-weight: 600; text-decoration: none; }
.hm-cta:hover { filter: brightness(1.08); }
.hm-api-offline { border-radius: 10px; padding: 0.9rem 1.1rem; margin: 1rem 0;
  background: var(--hm-etat-down-bg); }
.hm-api-offline-title { font-weight: 600; color: var(--hm-ink); margin-bottom: 0.4rem; }
.hm-api-offline p { margin: 0.35rem 0; font-size: var(--fs-note); }
.hm-privacy { border-radius: 10px; padding: 0.75rem 1.1rem; margin: 1rem 0; font-size: var(--fs-note);
  background: var(--hm-surface); }
.hm-period-note { font-size: var(--fs-note); color: var(--theme-foreground-muted); margin-top: 0.3rem; line-height: 1.35; }

/* --- Barre latérale : bloc de marque et onglets -----------------------------------
   Deux défauts du rendu par défaut d'Observable Framework, tous deux visibles d'un coup
   d'œil sur la page Synthèse :

   1. Le nom du site est un LIEN DE NAVIGATION comme les autres. Sur la page d'accueil il
      reçoit « observablehq-link-active » — donc le liseré vertical ET la couleur de lien de
      l'onglet courant. L'écran montrait ainsi DEUX éléments actifs, dont un qui ne l'est
      pas, et le nom du produit se lisait comme un huitième onglet. On lui redonne le
      statut d'en-tête : logo, encre pleine, pas de liseré, une accroche en dessous.
   2. Plus d'icône devant les onglets (charte du 2026-12-07) : des libellés seuls, l'onglet
      courant marqué par un fond teinté d'accent. */
#observablehq-sidebar > ol:first-child { padding-bottom: 0.75rem; }
/* Le liseré « actif » du titre — c'est le ::before du <li>, pas celui du <a>. */
#observablehq-sidebar > ol:first-child > li::before { display: none; }
#observablehq-sidebar > ol:first-child > li > a {
  height: auto; align-items: center; gap: 0.55rem;
  padding: 0.1rem 2rem 0.1rem 1.5rem;
  color: var(--hm-ink); font-family: var(--hm-font-serif); font-size: 0.95rem; font-weight: 600;
  letter-spacing: -0.2px; white-space: nowrap; background: none; }
#observablehq-sidebar > ol:first-child > li > a:hover { background: none; color: var(--hm-accent-text); }
#observablehq-sidebar > ol:first-child > li > a::before {
  content: ""; flex: none; width: 26px; height: 26px;
  background: url("${MARK}") center / contain no-repeat; }
/* L'accroche : posée sur le <li> et non dans le lien, pour rester hors de la zone
   cliquable et hors du nom accessible de celui-ci. */
#observablehq-sidebar > ol:first-child > li::after {
  content: "${SITE.tagline}";
  display: block; padding: 0.1rem 1rem 0 calc(1.5rem + 26px + 0.55rem);
  font-size: var(--fs-note); font-weight: 500; line-height: 1.25; color: var(--hm-subtle); }
/* L'onglet courant : liseré à la couleur de marque (il était au bleu de focus du thème,
   la seule teinte de l'écran qui ne vienne pas de theme.json) et libellé à l'encre. */
#observablehq-sidebar > section li.observablehq-link-active::before { background: var(--hm-accent); }
#observablehq-sidebar > section li.observablehq-link-active > a { color: var(--hm-accent-text); font-weight: 600;
  background: var(--hm-etat-down-bg); border-radius: 6px; }
/* Titre de section : une étiquette, pas un onglet — petites capitales discrètes, au ras
   des onglets. Le framework le rend en gras à la taille des liens, ce qui le faisait
   passer pour une douzième entrée cliquable. */
#observablehq-sidebar > section { margin: 0.2rem 0; padding-bottom: 0.3rem; }
#observablehq-sidebar > section > summary {
  padding: 0.55rem 1rem 0.15rem 1.5rem; font-size: var(--fs-note); font-weight: 700;
  letter-spacing: 0.08em; text-transform: uppercase; color: var(--hm-subtle); }

/* Les liens au texte foncé (le gris du thème tombait vers 4:1 sur le fond de la barre) et,
   sur ordinateur, des lignes resserrées pour que le menu tienne dans 768 px de haut. */
#observablehq-sidebar > section .observablehq-link a { color: var(--hm-muted); }
#observablehq-sidebar > section li.observablehq-link-active > a { color: var(--hm-accent-text); }
/* Un raccourci vers une SECTION (RACCOURCIS) n'est pas l'onglet courant : le framework compare les
   adresses sans leur ancre et en allumait deux sur la page Carte. */
#observablehq-sidebar > section li.observablehq-link-active:has(> a[href*="#"])::before { background: none; }
#observablehq-sidebar > section li.observablehq-link-active > a[href*="#"] { color: var(--hm-muted);
  font-weight: inherit; background: none; }
@media (min-width: 1008px) {
  #observablehq-sidebar > section .observablehq-link a { padding-top: 0.2rem; padding-bottom: 0.2rem; }
  #observablehq-sidebar > section { margin: 0; padding-bottom: 0.15rem; }
  #observablehq-sidebar > section > summary { padding-top: 0.4rem; }
}

/* --- Le menu sur téléphone ------------------------------------------------------------
   Sous 1008 px, la barre latérale est fermée. Une barre fine en haut de page porte le nom du
   site et un bouton « Menu » (posée au build par scripts/postbuild.mjs) : avant elle, le
   visiteur d'un téléphone ne voyait ni sur quel site il était ni de vrai menu (audit du
   2026-12-13). Le bouton actionne l'interrupteur du framework, qui reste caché. */
.hm-barre { position: sticky; top: 0; z-index: 2; display: flex; align-items: center;
  justify-content: space-between; gap: 0.8rem; background: var(--hm-bg);
  border-bottom: 1px solid var(--hm-border); padding: 0.5rem 1rem; }
.hm-barre a[href], .hm-barre a[href]:visited { display: flex; align-items: center; gap: 0.5rem;
  color: var(--hm-ink); font-family: var(--hm-font-serif); font-weight: 600; text-decoration: none; }
.hm-barre a::before { content: ""; width: 22px; height: 22px; background: url("${MARK}") center / contain no-repeat; }
/* Le bloc d'inscription à la lettre (components/lettre.js). */
.hm-lettre { max-width: 42rem; box-sizing: border-box; background: var(--hm-papier); border: 1px solid var(--hm-papier-bord);
  border-radius: 6px; padding: 1.4rem 1.5rem; margin: 2rem 0; }
.hm-lettre[hidden] { display: none; }
.hm-lettre-pictos { display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 0.4rem; }
#observablehq-main .hm-lettre p { margin: 0.4rem 0; }
#observablehq-main .hm-lettre .hm-lettre-titre { font-family: var(--hm-font-serif); font-size: 1.45rem; font-weight: 600; line-height: 1.25; }
.hm-lettre form { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 0.8rem; }
.hm-lettre input[type="email"] { flex: 1 1 220px; box-sizing: border-box; min-height: 44px; font: inherit; padding: 0.5rem 0.75rem;
  border: 1px solid var(--hm-border); border-radius: 4px; background: var(--hm-bg); color: var(--hm-ink); }
.hm-lettre button { font: inherit; font-weight: 700; cursor: pointer; min-height: 44px; }
.hm-lettre .hm-pot { position: absolute; left: -9999px; }
#observablehq-main .hm-lettre .hm-lettre-etat:empty { display: none; }
#observablehq-main .hm-lettre .hm-lettre-note { font-size: var(--fs-note); color: var(--hm-muted); }
/* Le logo en tête de la fiche du mois ; il doit aussi sortir à l'impression. */
.hm-fiche-marque::before { content: ""; flex: none; width: 30px; height: 30px; background: url("${MARK}") center / contain no-repeat;
  print-color-adjust: exact; -webkit-print-color-adjust: exact; }
.hm-barre button { font: 600 var(--fs-note) var(--hm-font-sans); color: var(--hm-ink); background: var(--hm-bg);
  border: 1px solid var(--hm-ink); border-radius: 999px; padding: 0.45rem 1rem; cursor: pointer; }
@media (max-width: 1007.98px) {
  #observablehq-sidebar-toggle { display: none; }
}
/* Après la règle de base, sinon celle-ci l'emporte à spécificité égale. */
@media (min-width: 1008px), print { .hm-barre { display: none; } }

/* --- Le menu horizontal, à la place de la barre latérale (accueil et Synthèse le 2026-12-22,
   tout le site le 2026-12-23) ------------------------------------------------------------
   postbuild.mjs pose à chaque page la classe hm-large et le menu horizontal .hm-menu ; à partir de
   1008 px la barre latérale du framework s'efface, le menu porte ses liens. En dessous, rien
   ne change : la barre fine et son bouton ouvrent la barre latérale. */
:root { --hm-bord: 0px; }
body.hm-large { --hm-measure: 80rem; --hm-bord: max(clamp(20px, 5vw, 64px), (100vw - 1280px) / 2); }
.hm-large #observablehq-center { margin: 0; padding-left: 0; padding-right: 0; }
.hm-large #observablehq-main { max-width: none; margin: 0; padding: 1.6rem var(--hm-bord) 0; }
.hm-large #observablehq-footer { max-width: none; margin: 4rem var(--hm-bord) 0; border-top-color: var(--hm-ink); }
#observablehq-main:has(.hm-tb) .hm-une { font-size: clamp(1.6rem, 2.9vw, 2.15rem); line-height: 1.18; max-width: none; margin-bottom: 0; }
.hm-menu { display: none; }
@media (min-width: 1008px) {
  body.hm-large #observablehq-sidebar, body.hm-large #observablehq-sidebar-toggle, body.hm-large #observablehq-sidebar-backdrop { display: none; }
  body.hm-large #observablehq-sidebar-toggle ~ #observablehq-center { padding-left: 0; padding-right: 0; }
  .hm-menu { display: flex; align-items: center; justify-content: space-between; gap: 1.5rem;
    padding: 0.55rem var(--hm-bord); border-bottom: 1px solid var(--hm-ink); font-size: 1rem; }
}
/* À l'impression, les marges sont celles de la feuille (la fiche du mois tient sur une page A4). */
@media print { .hm-menu { display: none; } body.hm-large { --hm-bord: 0px; } .hm-large #observablehq-main { padding: 0; } }
.hm-menu a[href], .hm-menu a[href]:visited { color: var(--hm-ink); text-decoration: none; }
.hm-menu > a[href] { display: flex; align-items: center; gap: 0.6rem; font-family: var(--hm-font-serif); font-size: 1.35rem; font-weight: 600; white-space: nowrap; }
.hm-menu > a::before { content: ""; width: 28px; height: 28px; background: url("${MARK}") center / contain no-repeat; }
.hm-menu nav { display: flex; align-items: center; gap: clamp(0.8rem, 1.7vw, 1.6rem); white-space: nowrap; }
.hm-menu nav > :is(a[href], button) { display: inline-flex; align-items: center; min-height: 44px; }
.hm-menu nav a:hover { text-decoration: underline; text-underline-offset: 4px; }
.hm-menu nav > a[aria-current="page"] { font-weight: 600; box-shadow: inset 0 -2px 0 var(--hm-ink); }
.hm-menu button { font: inherit; color: inherit; background: none; border: 0; padding: 0; cursor: pointer; }
.hm-menu button::after { content: ""; width: 7px; height: 7px; margin: -4px 0 0 8px; border: solid var(--hm-ink); border-width: 0 1.5px 1.5px 0; transform: rotate(45deg); }
.hm-menu :focus-visible { outline: 2px solid var(--hm-accent); outline-offset: 2px; }
#hm-menu-plus { position: absolute; inset: 3.6rem var(--hm-bord) auto auto; margin: 0; background: var(--hm-papier); color: var(--hm-ink);
  border: 1px solid var(--hm-ink); border-radius: 6px; padding: 0.6rem 1.2rem; }
#hm-menu-plus a { display: block; padding: 0.55rem 0; }
.hm-menu-groupe { display: block; font-size: 0.75rem; font-weight: 700; letter-spacing: 0.08em;
  text-transform: uppercase; color: var(--hm-muted); padding: 0.6rem 0 0.1rem; }

/* --- Page d'accueil ----------------------------------------------------------------
   Cette page a un rôle que les sept autres n'ont pas : elle s'adresse à quelqu'un qui
   arrive d'un lien LinkedIn et ne sait pas encore ce qu'il regarde. Elle est donc
   RÉDIGÉE, en HTML rendu au build — les autres pages construisent leur contenu dans le
   navigateur à partir des JSON, ce qu'un robot d'indexation qui n'exécute pas de
   JavaScript ne voit pas. C'est ici que vit le texte indexable du site. */
/* .hm-btn[href] / .hm-btn--primary[href] : couleur pour le cas <a>, voir la classe de base
   .hm-btn plus bas (même défaut qu'à .hm-shortcut plus haut). */
.hm-btn[href] { color: var(--hm-ink); }
.hm-btn--primary[href], .hm-btn--primary[href]:visited { color: var(--hm-bg); }
/* [href] : sans lui le thème bat la classe, et un lien était bleu ou brique selon qu'on l'avait ouvert. */
.hm-lien-fort[href], .hm-lien-fort[href]:visited { font-weight: 700; color: var(--hm-accent-text); }
/* Le chapô sert aussi hors du bandeau (page À propos), et markdown y insère un <p> :
   les deux sélecteurs sont donc nécessaires pour que la taille ne retombe pas. */
.hm-lead, .hm-lead p { font-size: var(--fs-section); line-height: 1.5; color: var(--hm-ink); }
.hm-lead { margin: 0 0 1.4rem; }
.hm-rule { width: 88px; height: 4px; border-radius: 2px; background: var(--hm-accent); margin: 0 0 1.3rem; }
.hm-actions { display: flex; flex-wrap: wrap; gap: 0.7rem; margin: 0 0 0.4rem; }
/* .hm-btn décore aussi le bouton <button> du formulaire de contact, sans href : le
   qualifier ici casserait ce cas. Le correctif de couleur pour le cas <a> est plus haut
   (.hm-btn[href], avant le bandeau — voir son commentaire pour la contrainte d'ordre). */
.hm-btn { display: inline-flex; align-items: center; gap: 0.4rem; text-decoration: none;
  min-height: 44px; box-sizing: border-box;
  padding: 0.5rem 1.1rem; border-radius: 9999px; font-weight: 600; font-size: var(--fs-texte);
  border: 1px solid var(--hm-border); background: var(--hm-surface); color: var(--hm-ink); }
/* Fond --hm-accent-text et non --hm-accent, même raison qu'à .hm-cta plus haut : blanc sur
   brick mesure 3,92:1, sous les 4,5:1 requis pour ce libellé (15,2 px / 600). Le jeton
   assombri donne 5,99:1. Les deux boutons pleins du site restent ainsi identiques. */
.hm-btn--primary, .hm-btn--primary:visited { background: var(--hm-accent-text); border-color: var(--hm-accent-text);
  color: var(--hm-bg); }
.hm-btn:hover, .hm-btn:focus-visible { border-color: var(--hm-accent); color: var(--hm-accent-text); background: var(--hm-bg); }
.hm-btn--primary:hover, .hm-btn--primary:focus-visible { background: var(--hm-ink); border-color: var(--hm-ink);
  color: var(--hm-bg); }
/* --- Le formulaire de contact (page Me contacter) -----------------------------------
   Aucune bibliothèque de formulaire : trois champs empilés, à la largeur de la colonne.
   Trois points qui ne sont pas cosmétiques :
   1. .hm-hp est le pot de miel. Il est caché par position absolue et non par
      display:none ni visibility:hidden — les robots à moitié sérieux sautent ces deux
      propriétés, alors qu'un décalage hors écran leur ressemble à un champ ordinaire.
      aria-hidden et tabindex=-1 le retirent des lecteurs d'écran et du parcours clavier.
   2. font: inherit sur les champs : sans lui le navigateur impose sa police système à
      13 px, seul endroit du site qui ne serait pas en Source Sans.
   3. La bordure passe au brick au focus ET garde un contour visible : la couleur seule
      ne suffit pas (WCAG 1.4.1). */
.hm-form { display: flex; flex-direction: column; gap: 1rem; margin: 1.2rem 0 0.6rem;
  max-width: 44rem; }
.hm-field { display: flex; flex-direction: column; gap: 0.3rem; }
.hm-field label { font-size: var(--fs-note); font-weight: 600; color: var(--hm-ink); }
.hm-field-note { font-weight: 400; color: var(--hm-ink); }
.hm-form input, .hm-form select, .hm-form textarea { font: inherit; font-size: var(--fs-texte);
  color: var(--hm-ink); background: var(--hm-surface); border: 1px solid var(--hm-border);
  border-radius: 8px; padding: 0.55rem 0.7rem; width: 100%; box-sizing: border-box; }
.hm-form textarea { resize: vertical; min-height: 7rem; line-height: 1.55; }
.hm-form input:focus-visible, .hm-form select:focus-visible, .hm-form textarea:focus-visible {
  border-color: var(--hm-accent); outline: 2px solid var(--hm-blue); outline-offset: 1px; }
.hm-hp { position: absolute; left: -9999px; width: 1px; height: 1px; overflow: hidden; }
.hm-form-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 0.9rem; }
.hm-form button[type="submit"] { cursor: pointer; }
.hm-form button[disabled] { opacity: 0.6; cursor: progress; }
.hm-form-status { margin: 0; font-size: var(--fs-note); color: var(--hm-ink); }
.hm-form-status--ok { color: var(--hm-green); font-weight: 600; }
.hm-form-status--ko { color: var(--hm-accent-text); font-weight: 600; }
.hm-form-legal { font-size: var(--fs-note); line-height: 1.5; color: var(--hm-ink);
  margin: 0.2rem 0 0; }
/* L'accueil éditorial (maquette du 2026-12-22) : deux bandes pleine largeur, un très grand
   chiffre posé sur sa courbe, puis les notes. Sur ordinateur, titre et chiffre se lisent
   par-dessus le haut du dessin, laissé libre par components/courbe-pleine.js. */
#observablehq-main:has(> .hm-page-une):not(:has(.hm-dep-entete)) > h1 { font-family: var(--hm-font-serif); font-size: 1.7rem; font-weight: 600; text-transform: none; letter-spacing: 0; color: var(--hm-ink); }
#observablehq-main:has(> .hm-page-une):not(:has(.hm-dep-entete)) > h1::after { content: none; }
#observablehq-main:has(> .hm-page-une):not(:has(.hm-dep-entete)) .hm-picto-tete { width: 64px; height: 64px; }
.hm-hero.hm-tete-marche { margin-top: 0; margin-bottom: 1rem; }
.hm-tete-marche .hm-reponse { padding-top: 0.6rem; }
.hm-marche { display: flex; align-items: center; gap: 0.6rem; margin: 0 0 0.6rem; font-family: var(--hm-font-serif); font-size: 1.15rem; font-weight: 600; }
.hm-hero { position: relative; color: var(--hm-ink); margin: 0 calc(-1 * var(--hm-bord)); }
.hm-hero h1 { font-size: 1.4rem; line-height: 1.25; letter-spacing: 0; margin: 0; padding: 1.6rem var(--hm-bord) 0; }
.hm-reponse { margin: 0; min-width: 0; display: grid; grid-template-columns: minmax(0, 1fr); gap: 1.4rem 4rem; padding: 1.2rem var(--hm-bord) 2.4rem; }
.hm-reponse--neuf { background: var(--hm-ink); color: var(--hm-bg); padding-top: 2.6rem; }
.hm-reponse .hm-reponse-chiffre { margin: 0; font-family: var(--hm-font-serif); font-weight: 500; }
.hm-reponse-chiffre .s { display: block; font-size: clamp(1.35rem, 2vw, 1.7rem); line-height: 1.2; margin-bottom: 0.5rem; font-weight: 600; }
#observablehq-main .hm-reponse-chiffre .s a, #observablehq-main .hm-reponse-chiffre .s a:visited { color: inherit;
  text-decoration: underline; text-decoration-thickness: 1px; text-underline-offset: 0.2em; }
.hm-reponse-chiffre .s:has(.hm-picto) { display: flex; align-items: center; gap: 0.7rem; margin-left: -6px; }
.hm-reponse--neuf .hm-reponse-chiffre .s .hm-picto :is(polygon, line) { stroke: var(--hm-bg); stroke-width: 1.5px; }
.hm-reponse--neuf .hm-reponse-chiffre .s .hm-picto polygon { fill: var(--hm-ink); }
.hm-reponse-chiffre .n { display: block; font-size: clamp(3.6rem, 8.6vw, 7rem); line-height: 1; letter-spacing: -0.03em;
  color: var(--hm-accent-text); white-space: nowrap; }
.hm-reponse--neuf .n { color: #F7A684; }
.hm-reponse-chiffre .l { display: block; font-size: clamp(1.6rem, 2.7vw, 2.15rem); line-height: 1.15; letter-spacing: -0.01em;
  margin-top: 0.4rem; text-wrap: balance; }
.hm-tete-courbe { min-width: 0; }
.hm-duo + h2, .hm-duo ~ .hm-comparaison:first-of-type { margin-top: 2.5rem; }
.hm-duo { margin-bottom: 2.5rem; }
.hm-ecart-ouvert { margin-top: 2.4rem; }
.hm-ecart-ouvert h3 { font-size: 1.5rem; margin: 0 0 1.2rem; color: inherit; }
.hm-ecart-ouvert .parts { display: grid; grid-template-columns: repeat(auto-fit, minmax(17rem, 1fr)); gap: 1.6rem 4rem; }
.hm-ecart-ouvert b { display: block; font-family: var(--hm-font-serif); font-size: 2.6rem; font-weight: 500; line-height: 1.1; color: #F7A684; font-variant-numeric: tabular-nums; }
#observablehq-main .hm-ecart-ouvert p { margin: 0.5rem 0 0; max-width: 34rem; }
.hm-ecart-ouvert .fourchette { color: #C5CCD7; }
.hm-reponse--neuf .hm-ecart-ouvert a:not(.hm-lien-fort) { color: inherit; text-decoration: underline; }
.hm-qui { width: 100%; border-collapse: collapse; font-size: 1rem; margin: 0; }
.hm-reponse .hm-qui th, .hm-reponse .hm-qui td { text-align: left; padding: 0.55rem 0.8rem 0.55rem 0; border-bottom: 1px solid var(--hm-muted); color: inherit; vertical-align: baseline; }
.hm-reponse .hm-qui th { font-size: var(--fs-note); font-weight: 600; }
.hm-reponse .hm-qui td.v { font-size: 1.25rem; font-weight: 700; font-variant-numeric: tabular-nums; white-space: nowrap; }
.hm-reponse .hm-qui tr.nous td.v { color: var(--hm-accent-text); }
.hm-reponse--neuf .hm-qui tr.nous td.v { color: #F7A684; }
.hm-reponse--neuf .hm-qui a, .hm-reponse--neuf .hm-qui a:visited, .hm-reponse--neuf .hm-reponse-pourquoi a { color: inherit; text-decoration: underline; }
.hm-reponse--neuf .hm-reponse-pourquoi { color: #C5CCD7; }
@media (max-width: 40rem) {
  .hm-qui thead { display: none; }
  .hm-qui tr { display: grid; grid-template-columns: 1fr auto; padding: 0.5rem 0; border-bottom: 1px solid var(--hm-muted); }
  .hm-reponse .hm-qui td { border: 0; padding: 0; }
  .hm-qui td:nth-child(1) { grid-area: 1 / 1; } .hm-qui td:nth-child(3) { grid-area: 1 / 2; }
  .hm-qui td:nth-child(2) { display: none; } .hm-qui td:nth-child(4) { grid-area: 2 / 1 / 3 / 3; font-size: var(--fs-note); }
}
.hm-pleine-cadre { margin: 0; }
.hm-pleine-cadre figcaption { font-size: 1rem; font-weight: 600; color: inherit; margin: 0 0 0.5rem; }
.hm-pleine-cadre figcaption span { font-weight: 400; font-size: var(--fs-note); color: var(--hm-muted); }
.hm-reponse--neuf figcaption span { color: #C5CCD7; }
.hm-pleine-cadre figcaption .hm-pleine-cles { display: block; margin-top: 0.3rem; }
.hm-pleine-cles i { display: inline-block; width: 1.4rem; border-top: 3px solid; vertical-align: middle; margin: 0 0.4rem 0 0; }
.hm-pleine-cles i + i { margin-left: 1rem; }
.hm-pleine-cles i.hm-cle-normale { border-top: 2px dotted; }
.hm-pleine { display: block; overflow: visible; touch-action: pan-y; font-family: var(--hm-font-sans); }
.hm-serif-svg { font-family: var(--hm-font-serif); }
@media (prefers-reduced-motion: no-preference) {
  .hm-apparait { animation: hm-apparait 0.6s 0.2s ease-out both; }
  @keyframes hm-apparait { from { opacity: 0; } }
}
.hm-tete-notes { font-size: 1.125rem; line-height: 1.5; display: grid; gap: 0.8rem; align-content: end; }
#observablehq-main :is(.hm-tete-notes, .hm-tete-suite) :is(p, details) { margin: 0; }
.hm-tete-suite { display: grid; gap: 0.4rem; }
.hm-reponse-pourquoi { font-size: var(--fs-note); color: var(--hm-muted); }
.hm-reponse--neuf .hm-lien-fort[href], .hm-reponse--neuf .hm-lien-fort[href]:visited { color: #F7A684; }
#observablehq-main .hm-reponse--neuf a:focus-visible { outline-color: #F7A684; }
.hm-reponse-pourquoi summary { cursor: pointer; }
#observablehq-main .hm-reponse-pourquoi p { margin-top: 0.6rem; max-width: 46rem; }
/* Sur une colonne, la fourchette de l'ancien se lit sous le chiffre, avant la courbe. */
@media (max-width: 899px) {
  .hm-reponse--ancien > .hm-tete-notes { display: contents; }
  .hm-reponse--ancien > .hm-reponse-chiffre { order: -2; }
  .hm-reponse--ancien > .hm-tete-notes > p:has(> strong) { order: -1; }
}
@media (min-width: 900px) {
  .hm-hero h1 { font-size: 1.75rem; }
  .hm-reponse { grid-template-columns: minmax(0, 1.1fr) minmax(0, 1fr); padding-bottom: 3rem; }
  .hm-reponse > .hm-tete-notes { grid-area: 1 / 2; }
  .hm-reponse > .hm-tete-courbe { grid-area: 2 / 1 / 3 / 3; }
  .hm-reponse > .hm-tete-suite { grid-area: 3 / 1 / 4 / 3; }
}
.hm-chapeau-chiffre, .hm-chapeau-chiffre p { max-width: 46rem; }
.hm-dep-entete, .hm-dep-cases { margin: 0; }
.hm-dep-cases .hm-cases { margin-top: 1.4rem; }
/* La recherche de département, sous la réponse : un champ large, un bouton, une aide. */
.hm-dep { margin: 0; max-width: 40rem; }
/* La carte des ventes de l'accueil, à côté du constat et de la recherche. */
.hm-dep-panneau { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.2fr); gap: 2rem 3rem;
  align-items: center; margin: 0 0 4.5rem; }
.hm-dep-constat { font-family: var(--hm-font-serif); font-size: clamp(2.1rem, 4.7vw, 3.75rem); line-height: 1.08;
  letter-spacing: -0.02em; text-wrap: balance; margin: 0 0 1.6rem; }
.hm-dep .hm-dep-source { font-size: var(--fs-note); color: var(--hm-muted); margin: 0.5rem 0 1.6rem; }
.hm-dep-carte { margin: 0; max-width: none; }
.hm-dep-carte .hm-carte { margin: 0; }
.hm-dep-carte .hm-carte-legende { display: none; }
@media (max-width: 900px) { .hm-dep-panneau { grid-template-columns: minmax(0, 1fr); } }
.hm-dep .hm-dep-aide { margin: 0.4rem 0 0; font-size: var(--fs-note); color: var(--hm-muted); }
.hm-dep-ligne { display: flex; flex-wrap: wrap; align-items: end; gap: 0.6rem; }
.hm-dep-ligne form { margin: 0; flex: 1 1 14rem; flex-direction: column; align-items: stretch; gap: 0.3rem; }
.hm-dep-ligne form > * { width: 100%; max-width: none; }
.hm-dep-ligne form label { font-weight: 700; font-size: var(--fs-texte); color: var(--hm-ink); }
.hm-dep-ligne input { font-size: var(--fs-texte); padding: 0.55rem 0.7rem; border-radius: 8px; }
.hm-dep-bouton { font: 600 var(--fs-texte) var(--hm-font-sans); background: var(--hm-accent-text); color: var(--hm-bg);
  border: 0; border-radius: 999px; padding: 0.6rem 1.3rem; cursor: pointer; }
.hm-dep-bouton:hover, .hm-dep-bouton:focus-visible { background: var(--hm-ink); }
/* Quatre grands chiffres (accueil) : le prix de l'ancien et trois marchés, un filet d'encre chacun. */
.hm-grands { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); column-gap: 4rem; margin: 4.5rem 0 3rem; }
.hm-grand { display: grid; grid-template-columns: 132px minmax(0, 1fr); gap: 1.75rem; align-items: start;
  border-top: 1px solid var(--hm-ink); padding: 1.75rem 0 2.5rem; }
.hm-grand .hm-picto { width: 100%; height: auto; }
#observablehq-main .hm-grand h2 { font-family: var(--hm-font-sans); font-size: 1.125rem; font-weight: 600; letter-spacing: 0; line-height: 1.3; margin: 0; }
#observablehq-main .hm-grand p { margin: 0; }
/* Toute la case mène à la page du marché : le seul nom faisait une cible trop petite, que le grand
   chiffre recouvrait en partie. */
.hm-grand { position: relative; }
.hm-grand h2 a::after { content: ""; position: absolute; inset: 0; z-index: 1; }
.hm-grand:hover h2 a { text-decoration: underline; }
.hm-grand .hm-grand-valeur { font-family: var(--hm-font-serif); font-size: clamp(3.2rem, 6.9vw, 5.5rem); line-height: 1.02;
  letter-spacing: -0.03em; white-space: nowrap; }
.hm-grand-valeur small { letter-spacing: 0; }
#observablehq-main .hm-grand .hm-grand-phrase { font-size: 1.125rem; line-height: 1.45; margin-top: 0.8rem; max-width: 26rem; }
@media (max-width: 900px) { .hm-grands { grid-template-columns: minmax(0, 1fr); margin: 3rem 0 2rem; }
  .hm-grand { grid-template-columns: 76px minmax(0, 1fr); gap: 1rem; padding: 1.25rem 0 1.5rem; } }
/* Quatre cases (fiches départementales), un filet d'encre chacune ; deux par deux sur téléphone. */
.hm-cases { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 1.2rem 1.8rem; margin: 0 0 2.4rem; }
.hm-case { display: flex; flex-direction: column; gap: 0.35rem; padding: 0.9rem 0 0.4rem; border-top: 1px solid var(--hm-ink); }
.hm-case p { margin: 0; }
#observablehq-main .hm-case-titre { margin: 0; }
.hm-case-titre { font-size: var(--fs-note); font-weight: 700; letter-spacing: 0.05em; text-transform: uppercase;
  color: var(--hm-muted); }
.hm-case-valeur { font-family: var(--hm-font-serif); font-size: 2.1rem; line-height: 1.05; }
.hm-case-phrase { font-size: var(--fs-note); line-height: 1.45; min-height: 2.9em; }
.hm-case svg { display: block; max-width: 100%; height: auto; }
.hm-case a { font-size: var(--fs-note); font-weight: 700; margin-top: auto; }
@media (max-width: 900px) { .hm-cases { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .hm-case-valeur { font-size: 1.7rem; } }
/* Pourquoi s'y fier / Ce qui a changé : deux colonnes. */
.hm-deux { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 2.5rem 4rem;
  border-top: 1px solid var(--hm-ink); padding-top: 4rem; }
#observablehq-main .hm-deux h2 { font-size: clamp(1.9rem, 3.1vw, 2.5rem); line-height: 1.08; letter-spacing: -0.02em; margin: 0 0 1.2rem; }
.hm-deux p { font-size: var(--fs-texte); line-height: 1.55; }
.hm-preuve .n { display: block; font-family: var(--hm-font-serif); font-size: clamp(3.2rem, 6.9vw, 5.5rem); line-height: 1; letter-spacing: -0.03em;
  margin-bottom: 0.2rem; }
.hm-preuve .c { display: block; font-family: var(--hm-font-serif); font-size: clamp(1.15rem, 1.9vw, 1.6rem); line-height: 1.3; color: var(--hm-muted); margin-bottom: 0.6rem; }
.hm-deux .hm-sources-courtes { font-size: var(--fs-note); color: var(--hm-muted); }
@media (max-width: 900px) { .hm-deux { grid-template-columns: minmax(0, 1fr); padding-top: 2.5rem; } }
/* Le journal des changements de l'accueil. */
.hm-journal { margin: 0 0 1rem; }
.hm-journal-entree { display: grid; grid-template-columns: 9rem minmax(0, 1fr); gap: 0.2rem 1.2rem; border-top: 1px solid var(--hm-border);
  padding: 0.8rem 0; }
.hm-journal-date { font-weight: 600; }
.hm-journal ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 0.5rem; }
@media (max-width: 640px) { .hm-journal-entree { grid-template-columns: minmax(0, 1fr); } }
/* --- Le tableau de bord de la Synthèse (maquette du 2026-12-22, components/tableau-marches.js) --- */
.hm-tb { margin: 1.4rem 0 1.2rem; }
.hm-tb-commandes { display: flex; flex-wrap: wrap; align-items: center; gap: 0.8rem 1.4rem; margin: 0 0 0.9rem; font-size: 0.95rem; }
.hm-tb-choix { display: flex; flex-wrap: wrap; align-items: center; gap: 0.4rem 0.7rem; }
.hm-tb-choix > [role="group"] { display: inline-flex; border: 1px solid var(--hm-ink); border-radius: 6px; overflow: hidden; }
.hm-tb-choix [role="group"] button { font: inherit; color: var(--hm-ink); background: var(--hm-papier); border: 0;
  border-left: 1px solid var(--hm-ink); padding: 0 0.85rem; min-height: 40px; cursor: pointer; }
.hm-tb-choix [role="group"] button:first-child { border-left: 0; }
.hm-tb-choix [role="group"] button:hover { background: var(--hm-surface); }
.hm-tb-choix [role="group"] button[aria-pressed="true"] { background: var(--hm-ink); color: var(--hm-bg); }
#observablehq-main .hm-tb-choix [role="group"] button:focus-visible { outline-offset: -4px; }
.hm-tb-curseur { margin-left: auto; }
.hm-tb-curseur label { min-width: 10.4rem; text-align: right; }
.hm-tb-curseur input { width: 8rem; accent-color: var(--hm-ink); min-height: 40px; }
.hm-tb-retour { font: inherit; background: none; border: 0; padding: 0.4rem 0; color: var(--hm-link); text-decoration: underline;
  text-underline-offset: 2px; cursor: pointer; }
#observablehq-main .hm-tb-note { font-size: var(--fs-note); color: var(--hm-muted); margin: 0 0 0.8rem; }
.hm-tb-table { background: var(--hm-papier); border: 1px solid var(--hm-ink); border-radius: 6px; font-variant-numeric: tabular-nums; }
.hm-tb-ligne { display: grid; grid-template-columns: 12.4rem 9rem 7.6rem 7.8rem minmax(0, 1fr) 14.2rem; align-items: center;
  gap: 0 0.9rem; padding: 0.35rem 1.1rem; border-top: 1px solid var(--hm-border); }
.hm-tb-tete { border-top: 0; font-size: var(--fs-note); color: var(--hm-muted); padding-top: 0.7rem; padding-bottom: 0.7rem; }
.hm-tb-tete .hm-tb-mois { text-align: right; color: var(--hm-ink); font-weight: 600; }
.hm-tb-tete .d, .hm-tb-var { text-align: right; }
.hm-tb-nom { display: flex; align-items: center; gap: 0.7rem; }
#observablehq-main .hm-tb-nom h2 { font-family: var(--hm-font-sans); font-size: 1.05rem; font-weight: 600; letter-spacing: 0; line-height: 1.25; margin: 0; }
.hm-tb-nom small { display: block; font-size: 0.8rem; line-height: 1.3; color: var(--hm-muted); }
.hm-tb-val { font-size: 1.55rem; font-weight: 600; letter-spacing: -0.01em; text-align: right; white-space: nowrap; }
.hm-tb-var { font-size: 1.05rem; white-space: nowrap; }
.hm-tb-var > div + div { margin-top: 0.35rem; }
.hm-tb-var small, .hm-tb-verdict small { display: block; font-size: 0.8rem; line-height: 1.3; color: var(--hm-muted); }
.hm-tb-verdict small { margin-top: 0.3rem; }
/* Le verdict : le mot d'abord. Ni la brique (nos prévisions) ni le vert et le rouge. */
.hm-verdict { display: inline-block; font-weight: 600; font-size: 0.95rem; line-height: 1.3; border-radius: 4px; padding: 0.2rem 0.55rem;
  color: #fff; white-space: nowrap; }
.hm-verdict i { font-style: normal; }
.hm-verdict--porteur { background: var(--hm-etat-up-fg); }
.hm-verdict--reprise { background: var(--hm-etat-up-bg); color: var(--hm-etat-up-fg); box-shadow: inset 0 0 0 1px var(--hm-etat-up-fg); }
.hm-verdict--stable { background: var(--hm-etat-flat-dot); }
.hm-verdict--repli { background: var(--hm-verdict-repli); }
.hm-verdict--aucun { background: none; color: var(--hm-muted); font-weight: 400; padding-left: 0; }
#observablehq-main .hm-tb-regle { font-size: var(--fs-note); color: var(--hm-muted); margin: 0.8rem 0 0; }
#observablehq-main .hm-tb-regle ul { margin: 0.3rem 0 0; padding-left: 1.1rem; }
#observablehq-main .hm-tb-regle li { margin: 0.1rem 0; }
#observablehq-main .hm-tb-devant { font-size: var(--fs-note); color: var(--hm-ink); margin: 0.6rem 0 0; }
.hm-tb-regle b { color: var(--hm-ink); }
.hm-tb-carte-tete { display: flex; justify-content: space-between; align-items: flex-start; gap: 1rem; }
.hm-tb-carte-tete .hm-verdict { flex: none; margin-top: 0.15rem; }
#observablehq-main .hm-tb-carte .hm-tb-colonne { text-align: right; font-size: 0.8rem; color: var(--hm-muted); margin: 0; }
#observablehq-main .hm-tb-face .hm-tb-legende { font-size: var(--fs-note); color: var(--hm-muted); max-width: 60rem; }
.hm-tb-courbe { min-width: 0; cursor: crosshair; touch-action: pan-y; }
.hm-tb-courbe svg { display: block; }
.hm-tb-fil { stroke: var(--hm-ink); stroke-width: 1; }
.hm-tb-suite { font-size: 0.875rem; line-height: 1.4; }
.hm-tb-suite strong { display: block; color: var(--hm-accent-text); font-weight: 600; }
.hm-tb-suite--sans strong { color: var(--hm-muted); font-weight: 400; }
.hm-tb-suite span { display: block; color: var(--hm-muted); }
@media (max-width: 1180px) {
  .hm-tb-tete { display: none; }
  .hm-tb-ligne { grid-template-columns: minmax(0, 1fr) auto; padding: 1rem 1.1rem; gap: 0.35rem 1.4rem; align-items: baseline; }
  .hm-tb-ligne:nth-child(2) { border-top: 0; }
  .hm-tb-courbe, .hm-tb-suite, .hm-tb-var { grid-column: 1 / -1; }
  .hm-tb-verdict { text-align: right; max-width: 8.5rem; }
  .hm-tb-val { grid-column: 1 / -1; }
  .hm-tb-var { display: flex; gap: 0.35rem 1.8rem; }
  .hm-tb-var > div + div { margin-top: 0; }
  .hm-tb-val { font-size: 1.9rem; text-align: left; }
  .hm-tb-var { font-size: 1rem; text-align: left; white-space: normal; }
  .hm-tb-curseur { margin-left: 0; }
  .hm-tb-curseur label { text-align: left; }
}
@media (max-width: 640px) {
  .hm-tb-choix, .hm-tb-choix > [role="group"] { width: 100%; }
  .hm-tb-choix [role="group"] button { flex: 1; min-height: 44px; padding: 0 0.4rem; }
  .hm-tb-curseur input { flex: 1; }
  .hm-tb-retour { display: none; }
}
#observablehq-main .hm-tb-face h2 { font-size: 1.75rem; margin: 2.8rem 0 1.2rem; }
.hm-tb-face > div { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 2.4rem 3.5rem; margin: 0 0 2.4rem; }
.hm-tb-carte { border-top: 1px solid var(--hm-ink); padding-top: 0.9rem; }
#observablehq-main .hm-tb-carte h3 { font-family: var(--hm-font-serif); font-size: 1.35rem; font-weight: 500; line-height: 1.25; margin: 0 0 0.6rem; }
.hm-tb-carte svg { display: block; max-width: 100%; }
#observablehq-main .hm-tb-carte p { margin: 0 0 0.7rem; }
@media (max-width: 900px) { .hm-tb-face > div { grid-template-columns: minmax(0, 1fr); } }
.hm-note { border-radius: 10px; padding: 0.75rem 1.1rem; margin: 1.2rem 0; font-size: var(--fs-note);
  background: var(--hm-surface); }
.hm-note p { margin: 0.3rem 0; }
/* Formule affichee. Une definition de calcul se lit comme une equation, pas comme une
   phrase : fond neutre, centre, et une graisse sur le nom de la grandeur. Volontairement
   en texte et non en notation mathematique -- la page s'adresse d'abord a un lecteur qui
   veut savoir CE QU'ON DIVISE PAR QUOI, pas a qui lit du LaTeX. */
.hm-formula { background: var(--hm-surface); border: 1px solid var(--hm-border);
  border-radius: 6px; padding: 0.7rem 1rem; margin: 1rem 0; text-align: center;
  font-size: var(--fs-texte); color: var(--hm-ink); }
.hm-formula b { font-weight: 700; }
/* L'equation reste centree, ses explications non : un paragraphe de cinq lignes centre se
   lit mal, chaque ligne commencant a un endroit different. */
.hm-formula .hm-caption { text-align: left; }
/* Hypotheses testees puis ecartees. Presentees en cartes et non en liste a puces : chacune
   porte trois temps -- l'idee, le chiffre, la lecon -- et une puce les aplatirait. Le
   chiffre est la seule ligne mise en avant, parce que c'est lui qui tranche ; il est en
   brique et non en vert, l'issue etant un refus. La bordure gauche reprend le motif des
   encarts .hm-note pour que la parente visuelle se voie. */
.hm-refutations { display: grid; gap: 0.6rem; margin: 0.8rem 0 1.4rem; }
.hm-refutation { border: 1px solid var(--hm-border);
  border-radius: 10px; padding: 0.7rem 1.1rem; background: var(--hm-surface); }
.hm-refutation summary { cursor: pointer; display: flex; flex-direction: column; gap: 0.15rem; }
.hm-refutation[open] summary { margin-bottom: 0.4rem; }
.hm-refutation__titre { font-weight: 700; font-size: var(--fs-texte); color: var(--hm-ink); }
.hm-refutation p { margin: 0.4rem 0; font-size: var(--fs-note); }
.hm-refutation__mesure { font-weight: 600; font-size: var(--fs-note); color: var(--hm-accent-text); }
.hm-refutation .hm-caption { margin-top: 0.6rem; }
/* Tableau des sources (page À propos) : lisible sans être un tableau de données.
   Quatre colonnes ne tiennent plus sur un téléphone : le tableau défile DANS son
   conteneur plutôt que de pousser la page entière de côté. La colonne de date est
   insécable — « juin 2026 » coupé en deux lignes ne se lit plus comme une date. */
.hm-sources-wrap { overflow-x: auto; }
.hm-sources { width: 100%; border-collapse: collapse; font-size: var(--fs-note); margin: 0.6rem 0 1rem; }
.hm-sources th, .hm-sources td { text-align: left; padding: 0.45rem 0.7rem 0.45rem 0;
  border-bottom: 1px solid var(--hm-border-light); vertical-align: top; }
.hm-sources th { font-weight: 600; }
.hm-sources td.hm-when { white-space: nowrap; color: var(--hm-muted); }

/* --- Pied de page ------------------------------------------------------------------
   Le pied par défaut d'Observable (« Built with Observable on <date> ») ne disait rien
   d'utile et avait été coupé. Un site public en a pourtant besoin : c'est là que se
   rangent la provenance des données, le code source et le lien « À propos » — les trois
   choses qu'un visiteur cherche avant de citer un graphique. */
#observablehq-footer { max-width: var(--hm-measure); margin-top: 3rem; padding-top: 1.1rem;
  border-top: 1px solid var(--hm-border); font-size: var(--fs-note); color: var(--hm-muted); }
#observablehq-footer nav { display: flex; flex-wrap: wrap; gap: 0.35rem 1.1rem; margin-bottom: 0.4rem; }
#observablehq-footer p { margin: 0.3rem 0; }
#observablehq-footer nav:not(.hm-footer-plan) a { border: 0; padding: 0; background: none; text-decoration: underline; }
@media (pointer: coarse) {
  #observablehq-footer nav:not(.hm-footer-plan) a { display: flex; align-items: center; min-height: 44px; }
}
/* Le plan du site : une colonne par section de la barre latérale. */
#observablehq-footer nav.hm-footer-plan {
  display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: 0.9rem 1.2rem; margin-bottom: 1rem; }
.hm-footer-groupe { display: flex; flex-direction: column; gap: 0.25rem; }
/* Le thème encadre tout lien de pied de page (il est pensé pour les boutons « page
   précédente / suivante ») : douze cadres empilés écrasaient le plan. Des liens simples. */
#observablehq-footer nav.hm-footer-plan a {
  display: block; border: none; padding: 0.1rem 0; line-height: 1.45; }
.hm-footer-titre { font-size: var(--fs-note); font-weight: 700; letter-spacing: 0.08em;
  text-transform: uppercase; color: var(--hm-subtle); }
/* Le plan n'est montré que là où la barre latérale ne l'est pas (2026-10-04). À partir
   de 1008 px, elle reste affichée à côté de la page et porte les mêmes liens : le plan en
   faisait une seconde copie sous les yeux. Il reste dans le HTML (masqué, pas retiré) et
   s'affiche sur téléphone, où il sert de « où aller ensuite » en bas de page. La rangée
   de boutons dessous (contact, mentions légales, code source) reste partout : ces liens
   ne sont pas dans la barre latérale. */
@media (min-width: 1008px) {
  #observablehq-footer nav.hm-footer-plan { display: none; }
}

/* --- Accessibilité ------------------------------------------------------------------
   La légende cliquable était un <span onclick>. Elle se voyait comme un contrôle, se
   comportait comme un contrôle, mais n'était atteignable ni au clavier ni au lecteur
   d'écran : pas de rôle, pas d'ordre de tabulation, pas d'état annoncé. C'est un
   <button aria-pressed> depuis (voir components/hm.js) ; ces règles lui retirent
   l'apparence par défaut d'un bouton pour que le rendu, lui, ne change pas. */
button.hm-legend-item { font: inherit; color: inherit; background: none; border: none;
  padding: 0; margin: 0; text-align: left; }
/* Un seul anneau de focus, visible partout (celui du navigateur fait un pixel). */
#observablehq-sidebar a:focus-visible, #observablehq-main :is(a, button, summary, select, input):focus-visible {
  outline: 2px solid var(--hm-accent); outline-offset: 2px; }
#observablehq-main .hm-period-track input[type="range"]:focus-visible { outline: none; }
.hm-legend-item:focus-visible, .hm-page-card:focus-visible, .hm-btn:focus-visible,
.hm-shortcut:focus-visible, .hm-skip:focus { outline: 2px solid var(--hm-accent); outline-offset: 2px; }
/* Lien d'évitement, injecté au build (scripts/postbuild.mjs) : sans lui, atteindre le
   contenu au clavier suppose de traverser toute la barre latérale, sur chaque page. */
/* Blanc sur brick retombe dans le même défaut que brick en couleur de texte (voir VARS) :
   le rapport est symétrique, donc un aplat brick avec du texte blanc dessus est tout
   autant sous les 4,5:1. Ce lien n'est visible qu'au focus clavier — c'est exactement le
   public qui doit pouvoir le lire. [href] dans le sélecteur : toujours un anchor
   (postbuild.mjs), même défaut de spécificité qu'à .hm-shortcut plus haut. */
.hm-skip[href] { position: absolute; left: -9999px; top: 0; z-index: 100;
  background: var(--hm-accent-text); color: var(--hm-bg); padding: 0.55rem 1rem;
  border-radius: 0 0 6px 0; text-decoration: none; font-weight: 600; }
.hm-skip:focus { left: 0; }

/* --- Graphiques et contrôles (charte du 2026-12-07) --------------------------------
   Graduations à 12 px au lieu des 10 px de Plot (un attribut de présentation, que la
   moindre règle CSS surpasse), dans la police du site. */
#observablehq-main svg[class^="plot"] { font-family: var(--sans-serif); font-size: 14px; }
/* Allègement des graphiques (maquette validée le 2026-12-15) : plus de tirets devant les
   graduations ni sous les années, chiffres d'axe en gris et un cran plus petits, quadrillage
   plus clair. Visé sur les attributs aria-label de Plot, valable pour tous les graphiques. */
#observablehq-main svg[class^="plot"] g[aria-label$="-axis tick"] { display: none; }
#observablehq-main svg[class^="plot"] g[aria-label$="-axis tick label"] { fill: #6B7280; font-size: 13px; }
#observablehq-main svg[class^="plot"] g[aria-label$="-grid"] { stroke: #ECE8DF; stroke-opacity: 1; }
/* Champs de formulaire des Inputs d'Observable : 40 px de haut au lieu de ~21 px, une
   cible qu'on atteint au doigt. Cases, boutons radio et curseurs gardent leur taille. */
#observablehq-main form:not(.hm-form) :is(select, input[type="text"], input[type="search"], input[type="number"]) {
  min-height: 40px; box-sizing: border-box; font: inherit; font-size: var(--fs-texte); color: var(--hm-ink);
  padding: 0 0.6rem; border: 1px solid var(--hm-rule); border-radius: 8px; background: var(--hm-bg); }
#observablehq-main form input::placeholder { color: var(--hm-muted); opacity: 1; }
/* « Évolution du prix au m² sur cinq ans » était coupé dans sa liste. */
#observablehq-main .hm-choix form { width: 27rem; max-width: 100%; }
#observablehq-main form:has(select) > label { align-self: center; }
</style>`;


// --- Les métadonnées de <head> -------------------------------------------------------
// Observable Framework écrit lui-même <title> ; tout le reste de ce qu'un moteur de
// recherche ou un aperçu de partage lit doit être fourni ici. Trois familles :
//
//   description  ce que Google affiche sous le titre ;
//   og:* / twitter:*  la CARTE de partage. LinkedIn, Slack et WhatsApp récupèrent la page
//                depuis leurs serveurs et n'exécutent PAS de JavaScript : sans ces
//                balises, un lien partagé s'affiche en URL nue, sans titre ni vignette.
//                Leurs URL doivent être ABSOLUES (d'où SITE.url) ;
//   canonical    une seule adresse de référence par page, pour que « /synthese » et
//                « /synthese.html » ne se comptent pas comme deux pages concurrentes.
//
// `head` est ici une FONCTION : le framework l'appelle par page en lui passant son
// chemin, ce qui est la seule façon de donner à chacune sa propre description. Le CSS,
// lui, est identique partout et suit derrière.
const esc = (v) => String(v).replace(/&/g, "&amp;").replace(/"/g, "&quot;")
  .replace(/</g, "&lt;").replace(/>/g, "&gt;");
const tag = (attr, name, content) => `<meta ${attr}="${esc(name)}" content="${esc(content)}">`;

const LICENCE = "https://www.etalab.gouv.fr/licence-ouverte-open-licence/";

/** Le créateur d'un Dataset : Google exige un objet Person ou Organization avec nom et
 *  adresse, pas une simple référence `@id` (« Invalid object type for field creator »). On
 *  garde l'`@id` pour que les moteurs le relient à l'auteur déclaré dans À propos. */
function createur() {
  return {"@type": "Person", "@id": SITE.url + AUTHOR.page + "#" + AUTHOR.anchor,
    name: AUTHOR.name, url: SITE.url + AUTHOR.page};
}

/** Un nœud Dataset par page du catalogue des téléchargements. */
function jeuxDeDonnees() {
  const f = join(dirname(fileURLToPath(import.meta.url)), "src", "data", "telechargements.json");
  if (!existsSync(f)) return [];
  return JSON.parse(readFileSync(f, "utf-8")).pages.map((p) => ({
    "@type": "Dataset", name: `${p.page} — ${SITE.name}`,
    description: p.fichiers.map((x) => x.contenu).join(" ").slice(0, 4900),
    url: SITE.url + "/telecharger", license: LICENCE, isAccessibleForFree: true,
    creator: createur(), spatialCoverage: {"@type": "Place", name: "France"},
    distribution: p.fichiers.map((x) => ({"@type": "DataDownload",
      encodingFormat: x.format === "csv" ? "text/csv" : x.format === "json" ? "application/json" : x.format,
      contentUrl: `${SITE.url}/donnees/${x.nom}`})),
  }));
}

function META({path}) {
  const page = pageMeta(path);
  const title = titreDocument(page);
  const image = SITE.url + SITE.ogImage.path;
  const out = [tag("name", "description", page.description)];

  if (!page.indexable) {
    // La page 404 répond pour n'importe quelle URL fausse : l'indexer reviendrait à
    // publier autant de pages vides que d'adresses erronées.
    out.push(tag("name", "robots", "noindex, follow"));
    return "\n" + out.join("\n") + "\n";
  }

  out.push(`<link rel="canonical" href="${esc(page.url)}">`);
  out.push(tag("name", "author", SITE.author));
  out.push(
    // « website » partout : « article » annoncerait un contenu daté et signé, avec des
    // balises article:* que ces pages n'ont pas — ce sont des tableaux de bord tenus à
    // jour, pas des publications.
    tag("property", "og:type", "website"),
    tag("property", "og:site_name", SITE.name),
    tag("property", "og:locale", SITE.locale),
    tag("property", "og:title", title),
    tag("property", "og:description", page.description),
    tag("property", "og:url", page.url),
    tag("property", "og:image", image),
    tag("property", "og:image:width", SITE.ogImage.width),
    tag("property", "og:image:height", SITE.ogImage.height),
    tag("property", "og:image:alt", SITE.ogImage.alt),
    // « summary_large_image » demande la grande vignette plutôt que la miniature carrée.
    // La famille twitter:* est lue au-delà de X (Slack, Discord, Teams s'en servent en
    // repli quand une balise og: leur manque).
    tag("name", "twitter:card", "summary_large_image"),
    tag("name", "twitter:title", title),
    tag("name", "twitter:description", page.description),
    tag("name", "twitter:image", image),
  );

  // --- Données structurées ------------------------------------------------------------
  // DEUX pages en portent, et une seule chacune : l'accueil décrit le SITE, « À propos »
  // décrit son AUTEUR. Les répéter partout n'ajouterait rien et multiplierait les
  // occasions de divergence — mais les mettre au même endroit serait pire : un nœud
  // Person n'a de poids que sur la page dont il est le sujet, et le sujet de l'accueil
  // est le marché du logement.
  //
  // Les deux nœuds sont RELIÉS par `@id`, et c'est ce qui fait le travail. L'accueil ne
  // recopie pas l'auteur, elle le RÉFÉRENCE par son identifiant ; « À propos » définit
  // cet identifiant. Un moteur voit donc un seul auteur déclaré à un seul endroit, et
  // sait quelle page lire pour le connaître. Recopier le nom des deux côtés en aurait
  // fait deux entités homonymes de plus — exactement le problème qu'on cherche à régler.
  const AUTHOR_ID = SITE.url + AUTHOR.page + "#" + AUTHOR.anchor;
  const ld = (data) =>
    out.push(`<script type="application/ld+json">${JSON.stringify(
      {"@context": "https://schema.org", ...data})}</script>`);

  // Les séries téléchargeables, décrites comme des jeux de données (Google Dataset
  // Search) depuis le catalogue que l'export tient.
  if (page.path === "/telecharger") {
    for (const d of jeuxDeDonnees()) ld(d);
  }
  const dep = depMeta(page.path);
  if (dep) {
    ld({"@type": "BreadcrumbList", itemListElement: [
      ["Accueil", "/"], ["Carte des départements", "/carte"], [dep.nom, page.path],
    ].map(([name, p], i) => ({"@type": "ListItem", position: i + 1, name, item: SITE.url + p}))});
    ld({"@type": "Dataset", name: dep.title, description: dep.description, url: page.url,
      inLanguage: SITE.lang, spatialCoverage: {"@type": "Place", name: dep.nom},
      creator: createur(), license: LICENCE, isAccessibleForFree: true});
  }

  if (page.path === "/") {
    ld({"@type": "Organization", name: SITE.name, url: SITE.url + "/",
      logo: SITE.url + "/favicon-96.png", founder: {"@id": AUTHOR_ID}});
    ld({
      "@type": "WebSite",
      name: SITE.fullName,
      alternateName: SITE.name,
      url: SITE.url + "/",
      inLanguage: SITE.lang,
      description: SITE.description,
      author: {"@id": AUTHOR_ID},
      license: LICENCE,
    });
  }

  if (page.path === AUTHOR.page) {
    // `mainEntity` dit que cette page a pour SUJET la personne — sans quoi elle n'est
    // qu'une page qui la mentionne, ce qu'était la situation d'avant. Le type reste
    // `ProfilePage` bien qu'À propos parle aussi de méthode et de sources : c'est la
    // seule page du site qui présente l'auteur, et Google n'offre pas de demi-mesure.
    ld({
      "@type": "ProfilePage",
      url: page.url,
      inLanguage: SITE.lang,
      mainEntity: {
        "@type": "Person",
        "@id": AUTHOR_ID,
        name: AUTHOR.name,
        url: page.url,
        description: AUTHOR.description,
        knowsAbout: AUTHOR.knowsAbout,
        // Le recoupement des homonymes (voir site.config.js).
        sameAs: AUTHOR.sameAs,
      },
    });
  }
  return "\n" + out.join("\n") + "\n";
}

// --- La garde de rechargement --------------------------------------------------------
// Le runtime attrape LUI-MÊME l'échec d'un import() de module (client/main.js : reject →
// inspectError) : aucune promesse ne remonte à la page, l'erreur est ÉCRITE dans le DOM,
// en .observablehq--error, à la place du graphique. C'est ce que voit un visiteur dont le
// navigateur tient un HTML d'avant un déploiement : les modules y sont nommés par hachage
// de contenu, l'ancien nom n'est plus servi, et « Failed to fetch dynamically imported
// module » remplace le contenu. Cette garde observe ces nœuds et recharge la page UNE
// fois par onglet et par chemin (sessionStorage, avec une fenêtre de dix minutes pour
// qu'un second déploiement plus tard dans la session soit couvert aussi) : le HTML revient
// frais, avec les noms de modules du jour. Une fois seulement — si le module manque pour
// de bon, on ne boucle pas, et l'erreur reste visible. Elle n'aide PAS un moteur
// d'indexation, qui ne recharge jamais : de ce côté-là, la réponse est le chapeau chiffré
// que scripts/postbuild.mjs écrit dans le HTML. Pas d'accent grave dans ce littéral.
const RELOAD_GUARD = `
<script>
(function () {
  var KEY = "hm-reload:" + location.pathname, FENETRE = 10 * 60 * 1000;
  var RE = /(Failed to fetch dynamically imported module|error loading dynamically imported module|Importing a module script failed)/;
  function touche(node) {
    if (!node || node.nodeType !== 1) return false;
    var hit = node.classList.contains("observablehq--error") ? node : node.querySelector(".observablehq--error");
    return !!(hit && RE.test(hit.textContent || ""));
  }
  function recharge() {
    try {
      var deja = Number(sessionStorage.getItem(KEY) || 0);
      if (Date.now() - deja < FENETRE) return;
      sessionStorage.setItem(KEY, String(Date.now()));
    } catch (e) { return; }
    location.reload();
  }
  new MutationObserver(function (records) {
    for (var i = 0; i < records.length; i++) {
      var ajoutes = records[i].addedNodes;
      for (var j = 0; j < ajoutes.length; j++) if (touche(ajoutes[j])) { recharge(); return; }
    }
  }).observe(document.documentElement, {childList: true, subtree: true});
})();
</script>`;

// --- Compteur de visites ---------------------------------------------------------------
// Rien tant que COMPTEUR (site.config.js) est vide. Sinon : une image vers l'adresse de
// comptage, avec la page, son titre, le site d'origine et la largeur d'écran — ni cookie ni
// identifiant. Ne compte que sur le domaine du site (ni la préversion ni un poste local),
// ni les navigateurs automatisés, et une page préchargée seulement une fois vue. Pas
// d'accent grave dans ce littéral, ni de ${...} : il est interpolé tel quel dans le <head>.
const COMPTEUR_HEAD = COMPTEUR
  ? "<script>(function(){var H=" + JSON.stringify(new URL(SITE.url).hostname) + ",U=" + JSON.stringify(COMPTEUR) + ";" +
    "function env(o){if(location.hostname!==H||navigator.webdriver)return;" +
    "o.rnd=Math.random().toString(36).slice(2);try{new Image().src=U+'?'+new URLSearchParams(o)}catch(e){}}" +
    // Une action : son nom seul, jamais un contenu saisi ni un nom de fichier du visiteur.
    "function ev(n){env({p:n,e:'true'})}" +
    "document.addEventListener('click',function(x){var a=x.target.closest&&x.target.closest('a,button');if(!a)return;" +
    "var h=a.getAttribute('href')||'',d=a.getAttribute('download');" +
    "if(h.indexOf('/donnees/')===0)ev('telechargement/'+h.slice(9));" +
    "else if(d!==null)ev('export-csv'+location.pathname);" +
    "else if(a.closest('.hm-fiche-ecran'))ev('impression-fiche')},true);" +
    "document.addEventListener('change',function(x){var t=x.target;if(!t||!t.closest)return;" +
    "if(t.type==='file')ev('import-ventes');else if(t.closest('[data-hm-scenario]'))ev('scenario')},true);" +
    "document.addEventListener('submit',function(){ev('message-contact')},true);" +
    "function vu(){" +
    "var r=document.referrer&&document.referrer.indexOf(location.origin)!==0?document.referrer:'';" +
    // Seuls les paramètres de campagne (utm_*) de l'adresse sont transmis.
    "var c=new URLSearchParams();new URLSearchParams(location.search).forEach(function(v,k){if(k.indexOf('utm_')===0)c.append(k,v)});" +
    "env({p:location.pathname,t:document.title,r:r,s:String(screen.width),q:c.toString()?'?'+c:''})}" +
    "if(document.prerendering){document.addEventListener('prerenderingchange',vu,{once:true})}else{vu()}})();</script>"
  : "";

// --- Pied de page --------------------------------------------------------------------
// Rendu au build sur toutes les pages (donc indexable, contrairement à ce que les pages
// construisent en JavaScript). Les liens relatifs sont réécrits par le framework.
//
// Il porte TOUS les onglets, groupés comme la barre latérale : sur téléphone, c'est le
// seul menu qui ne dépende pas d'un interrupteur, et pour un robot le maillage interne
// de chaque page vers toutes les autres. « Sources & fraîcheur » pointe sur le tableau
// des sources d'À propos — il menait jusqu'au 2026-10-03 à la page d'import des ventes,
// qui renvoyait elle-même vers ce tableau.
const FOOTER_PLAN = navSections().map((s) => `<div class="hm-footer-groupe">
    <span class="hm-footer-titre">${esc(s.name)}</span>
    ${s.pages.map((p) => `<a href="${p.path}">${esc(p.name)}</a>`).join("\n    ")}
  </div>`).join("\n  ");
const FOOTER = `<nav class="hm-footer-plan" aria-label="Toutes les pages">
  ${FOOTER_PLAN}
</nav>
<nav>
  <a href="/">Accueil</a>
  <a href="/a-propos#d-ou-viennent-les-donnees">Sources & fraîcheur</a>
  <a href="/contact">Me contacter</a>
  <a href="/mentions-legales">Mentions légales</a>
  <a href="${SITE.repo}">Code source</a>
</nav>
<p>Données publiques : INSEE, SDES (SIT@DEL, ECLN), IGEDD, DGFiP, Banque de France, BCE,
OCDE — les séries françaises sous Licence ouverte / Etalab, celles de la BCE sous ses
propres conditions, celles de l'OCDE sous licence CC BY 4.0. ${esc(SITE.name)} est un travail d'analyse indépendant, sans lien avec ces
organismes.</p>
<p>Les chiffres publiés ici sont des estimations et des projections : ils ne constituent
pas un conseil en investissement.</p>`;

export default {
  // `title` complète le <title> de CHAQUE page (« Synthèse | Baromètre du Logement — marché
  // logement en France ») : c'est la seule ligne que voit quelqu'un qui découvre le site
  // dans une page de résultats, d'où le titre qualifié plutôt que le nom seul. `home`
  // reste le nom court, parce que c'est lui qui s'affiche dans la barre latérale.
  title: SITE.fullName,
  home: SITE.name,
  root: "src",
  theme: ["air", "wide"],
  head: (page) => META(page) + STYLE + RELOAD_GUARD + COMPTEUR_HEAD,
  // Vide, et c'est voulu : le défaut du framework charge Source Serif 4 depuis Google
  // Fonts (jamais rendue ici, --serif est réécrit sur la pile de theme.json). Source
  // Sans 3, la police du texte, est servie par le site (FONT_FACES, plus haut) : aucune
  // requête ne part vers Google.
  globalStylesheets: [],
  pages: PAGES,
  // Les 101 pages départementales, générées par src/departement/[code].md.
  // La liste vient des données (site.config.js), pas d'une énumération à la main.
  //
  // Note pour une reprise future : un data loader paramétré (src/departement/
  // [code].json.js avec FileAttachment("./[code].json") côté page) a été essayé ET
  // VÉRIFIÉ NE PAS MARCHER pour ce cas précis. Le build produit bien 101 fichiers
  // distincts, mais chaque page enregistre côté client la même référence LITTÉRALE
  // "./[code].json" (le framework ne substitue pas les paramètres de route avant
  // d'analyser les FileAttachment) — donc les 101 pages reçoivent au runtime le même
  // fichier générique vide, jamais leurs propres données. Vérifié en inspectant
  // dist/departement/75.html : son registerFile("./[code].json", ...) pointe vers un
  // fichier de 2 octets ("{}"), pas vers le Paris à 9 730 €/m². D'où le fetch() vers
  // l'adresse stable ci-dessous (voir scripts/postbuild.mjs) dans la page elle-même.
  dynamicPaths: DEP_PATHS,
  // Sommaire de page, à DROITE. La barre latérale répond à « où suis-je dans le
  // site » ; mêler les sections d'une page à cette liste de dix entrées lui ferait
  // perdre sa lecture d'ensemble. Le défaut reste `false` — l'accueil n'en a pas —
  // et chaque page l'active dans son front-matter.
  //
  // Le sommaire est construit AU BUILD, en relisant les <h2> du HTML rendu : un
  // titre posé par `display(html`<h2>…`)` n'y figure jamais. C'est pourquoi les
  // sections conditionnelles de macro.md portent un titre Markdown statique.
  toc: {show: false, label: "Sur cette page"},
  pager: false,
  footer: FOOTER,
};
