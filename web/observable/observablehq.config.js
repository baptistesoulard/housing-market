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
// Source Serif 4 (ajoutée le 2026-12-13, maquette validée) : même famille, même licence
// (OFL), mêmes fichiers que Google servait, en graisses 400 à 700. Elle ne sert que les
// titres de l'accueil et de la page Méthode et leurs grands chiffres (`--hm-font-serif`).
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
  --fs-titre: 2.25rem; --fs-chiffre: 1.75rem; --fs-section: 1.375rem; --fs-texte: 1rem; --fs-note: 0.875rem;
}
/* --- Échelle typographique (charte du 2026-12-07) ---------------------------------
   Six crans : 36 / 26 / 20 / 16 / 14 / 12 px. Le texte courant est à l'encre ; le texte
   SECONDAIRE (sources, métadonnées, sous-lignes de cartes, « par exemple ») passe en
   --hm-muted (#4A5568, 7,5:1), pour que la phrase principale se lise d'abord. Les titres
   sont en 700, sans filet : la hiérarchie tient à la taille et à l'espace. */
body { font-family: var(--sans-serif); font-size: 16px; line-height: 1.6;
  color: var(--hm-ink); background: var(--hm-bg); }
h1, h2, h3, h4 { font-family: var(--sans-serif); color: var(--hm-ink); }
h1 { font-size: var(--fs-titre); font-weight: 700; line-height: 1.15; letter-spacing: -0.4px;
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
/* --- Pages à encarts : titre à gauche, texte à droite (maquette B validée le 2026-12-13) ---
   Sur les pages qui portent un marqueur .hm-edito, la colonne de 64 rem se coupe en deux : le
   texte occupe la colonne de droite (42 rem, la mesure de lecture), dont le bord droit tombe
   exactement sur celui des encarts ; un titre de section suivi de texte se place à sa gauche.
   Graphiques, grilles et tableaux restent sur toute la largeur. Sous 1280 px (la colonne de
   gauche serait trop étroite) et sur téléphone, rien ne change : tout s'empile. */
@media (min-width: 1280px) {
  #observablehq-main:has(> .hm-edito) { display: grid; column-gap: 2rem;
    grid-template-columns: minmax(10rem, 1fr) minmax(0, var(--hm-prose)); }
  #observablehq-main:has(> .hm-edito) > * { grid-column: 1 / -1; }
  #observablehq-main:has(> .hm-edito) > :is(p, ul, ol, blockquote, details, .hm-caption, .hm-meta,
      .hm-note, .hm-enbref, .hm-takeaways, .hm-lead, .hm-legende-etat, .hm-privacy, .hm-absence,
      .observablehq:has(> :is(.hm-resume, .hm-caption, .hm-meta, p, ul))) { grid-column: 2; }
  #observablehq-main:has(> .hm-edito) > :is(h2, h3):has(+ :is(p, .hm-caption, .hm-meta, .hm-enbref,
      .observablehq:has(> :is(.hm-resume, .hm-caption, .hm-meta, p)))) { grid-column: 1; }
  #observablehq-main:has(> .hm-edito) > :is(h2, h3):has(+ :is(p, .hm-caption, .hm-meta, .hm-enbref,
      .observablehq:has(> :is(.hm-resume, .hm-caption, .hm-meta, p)))),
  #observablehq-main:has(> .hm-edito) > :is(h2, h3) + :is(p, .hm-caption, .hm-meta, .hm-enbref,
      .observablehq:has(> :is(.hm-resume, .hm-caption, .hm-meta, p))) { align-self: baseline; }
}
main h2 { font-size: var(--fs-section); font-weight: 700; line-height: 1.25; margin-top: 2.8rem; margin-bottom: 0.5rem; }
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
   que DEUX pages l'emploient (Actualités, Prévision). Une classe partagée qui vit dans une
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
/* Cartouches type st.metric (pages Marché / Actualités), via .hm-card--metric.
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
/* Synthese par marche final (2026-12-11, maquette validee) : le signal du mois dans
   l'encadre « Attention » (fond brique pale, sans liseré), les tuiles des marchés avec
   leur mini-courbe, les barres du mix et les trois horizons. */
.hm-signal { background: var(--hm-etat-down-bg); border-radius: 10px; padding: 1rem 1.2rem;
  margin: 1rem 0 0.6rem; display: grid; gap: 0.4rem 1.4rem;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); align-items: center; }
.hm-signal--up { background: var(--hm-etat-up-bg); }
.hm-signal-titre { font-size: var(--fs-texte); font-weight: 700; line-height: 1.3; margin: 0.15rem 0 0.4rem; }
.hm-signal-texte { font-size: var(--fs-note); line-height: 1.55; }
.hm-signal-courbe { background: var(--hm-bg); border-radius: 6px; padding: 0.3rem; }
.hm-tuiles { display: grid; gap: 1rem; margin: 0.6rem 0 0.4rem;
  grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); }
.hm-tuile { border: 1px solid var(--hm-border); border-radius: 4px; padding: 0.8rem 0.9rem;
  display: flex; flex-direction: column; gap: 0.2rem; min-width: 0; }
.hm-tuile .hm-card-title { font-size: var(--fs-note); font-weight: 400; }
.hm-tuile .hm-card-value { font-size: var(--fs-chiffre); font-weight: 700; margin: 0.1rem 0; }
.hm-tuile-rythme { font-size: var(--fs-note); }
.hm-tuile-niveau { font-size: var(--fs-note); color: var(--hm-muted); line-height: 1.4; }
.hm-tuile a { font-size: var(--fs-note); margin-top: auto; }
.hm-mix { max-width: 48rem; margin: 0.4rem 0; }
.hm-mix-ligne { display: grid; grid-template-columns: minmax(0, 13rem) minmax(0, 1fr) 4.2rem;
  gap: 0.6rem; align-items: center; font-size: var(--fs-note); padding: 0.15rem 0; }
.hm-mix-rail { position: relative; height: 14px; background: var(--hm-surface); }
.hm-mix-rail span { position: absolute; top: 0; height: 14px; }
.hm-mix-rail i { position: absolute; left: 50%; top: -3px; width: 1px; height: 20px; background: var(--hm-ink); }
.hm-horizons { display: grid; gap: 1.2rem; margin: 0.6rem 0;
  grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); }
.hm-horizon { border-top: 3px solid var(--hm-ink); padding-top: 0.5rem; font-size: var(--fs-note); line-height: 1.5; }
.hm-horizon b { display: block; font-size: var(--fs-texte); margin-bottom: 0.2rem; }
@media (max-width: 600px) { .hm-mix-ligne { grid-template-columns: minmax(0, 8rem) minmax(0, 1fr) 3.6rem; } }
/* Synthèse (2026-12-13) : cadrans par marché, prévision de l'ancien, carte de chaleur.
   Les couleurs des cadrans et des cases sont posées en JS depuis le thème. */
.hm-resume { font-size: var(--fs-section); font-weight: 500; line-height: 1.5; margin: 0.6rem 0; }
#observablehq-main .hm-resume { max-width: var(--hm-prose); }
.hm-cadrans { display: grid; gap: 1rem; margin: 0.6rem 0 0.4rem;
  grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); }
.hm-cadran { border: 1px solid var(--hm-border); border-radius: 4px; padding: 0.8rem 0.9rem;
  display: flex; flex-direction: column; gap: 0.15rem; min-width: 0; }
.hm-cadran-nom { font-size: var(--fs-texte); font-weight: 700; }
.hm-cadran-note { font-size: var(--fs-note); color: var(--hm-muted); }
.hm-cadran-valeur { font-size: var(--fs-chiffre); font-weight: 700; text-align: center; }
.hm-cadran-ligne { font-size: var(--fs-note); text-align: center; line-height: 1.35; font-weight: 600; }
.hm-cadran-ligne--discret { font-size: var(--fs-note); color: var(--hm-muted); font-weight: 400; }
.hm-cadran svg { max-width: 100%; height: auto; }
.hm-cadran a { font-size: var(--fs-note); text-align: center; margin-top: auto; padding-top: 0.3rem; }
.hm-jauge { width: 100%; max-width: 240px; height: auto; display: block; margin: 0 auto; }
.hm-prevision { display: flex; flex-wrap: wrap; gap: 1.2rem; align-items: stretch; margin: 0.6rem 0; }
.hm-prevision-cadran { flex: 1 1 280px; max-width: 360px; border: 1px solid var(--hm-border);
  border-radius: 4px; padding: 0.9rem 1rem; display: flex; flex-direction: column; gap: 0.25rem; }
.hm-prevision-cadran .hm-cadran-valeur { color: var(--hm-accent); }
.hm-prevision-courbe { flex: 3 1 420px; min-width: 0; }
.hm-chaleur-defil { overflow-x: auto; border: 1px solid var(--hm-border); border-radius: 4px; }
.hm-chaleur-grille { min-width: 800px; padding: 0.6rem; display: flex; flex-direction: column; gap: 2px; }
.hm-chaleur-ligne { display: grid; gap: 3px; align-items: stretch;
  grid-template-columns: 170px 90px repeat(12, minmax(0, 1fr)); }
.hm-chaleur-tete { font-size: var(--fs-note); color: var(--hm-muted); align-items: end; padding-bottom: 0.3rem; }
.hm-chaleur-tete div:nth-child(2) { text-align: right; padding-right: 0.4rem; }
.hm-chaleur-mois { text-align: center; }
.hm-chaleur-groupe { font-size: var(--fs-note); font-weight: 700; letter-spacing: 0.04em; text-transform: uppercase;
  padding: 0.6rem 0 0.2rem; border-top: 1px solid var(--hm-border); margin-top: 0.3rem; }
.hm-chaleur-nom, .hm-chaleur-dernier { display: flex; flex-direction: column; justify-content: center; }
.hm-chaleur-nom span, .hm-chaleur-dernier span { font-size: var(--fs-note); color: var(--hm-muted); }
.hm-chaleur-dernier { text-align: right; padding-right: 0.4rem; }
.hm-chaleur-case { display: flex; align-items: center; justify-content: center; min-height: 40px;
  border-radius: 3px; font-size: var(--fs-note); font-weight: 600; background: var(--hm-surface); }
.hm-chaleur-legende { display: flex; flex-wrap: wrap; gap: 0.8rem; align-items: center; margin-top: 0.6rem;
  padding-top: 0.6rem; border-top: 1px solid var(--hm-border); font-size: var(--fs-note); color: var(--hm-muted); }
.hm-chaleur-rampe { display: inline-flex; }
.hm-chaleur-rampe i { display: block; width: 34px; height: 14px; }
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
/* --- Le sommaire de page ne doit RIEN coûter au contenu ----------------------------
   Le framework l'affiche dès 1216 px quand la barre latérale est ouverte, en réservant
   208 px de gouttière sur « main ». Mesuré à 1250 px : la colonne de contenu tombe de
   817 px à 659 px, et les .hm-panels — dont le minmax est à 340 px — passent de deux
   colonnes à une. Or ces panneaux sont APPARIÉS pour être comparés (encours vs délai
   d'écoulement, capacité d'emprunt vs accessibilité) : les empiler défait leur raison
   d'être. 1280x800 et 1366x768 tombent en plein dans cette bande.
   On retarde donc l'apparition du sommaire jusqu'à 1320 px, largeur à partir de laquelle
   le contenu garde ses 702 px (2 x 340 + gouttière). En dessous, la navigation par
   section reste assurée par les renvois entre sections jumelles.
   La règle ne vise que le cas « barre latérale ouverte » — sidebar fermée, la place ne
   manque pas — et reprend pour cela les sélecteurs du framework, sinon la sienne
   l'emporterait en spécificité.
   Deux règles à défaire, pas une : le framework masque le sommaire d'un côté et réserve
   sa gouttière de l'autre (#observablehq-toc ~ #observablehq-main). Cacher le sommaire
   seul laisserait 208 px de vide à droite du contenu — la colonne resterait étroite pour
   rien. */
@media (max-width: 1319px) {
  #observablehq-sidebar-toggle:checked ~ #observablehq-center #observablehq-toc,
  #observablehq-sidebar-toggle:indeterminate ~ #observablehq-center #observablehq-toc { display: none; }
  #observablehq-sidebar-toggle:checked ~ #observablehq-center #observablehq-toc ~ #observablehq-main,
  #observablehq-sidebar-toggle:indeterminate ~ #observablehq-center #observablehq-toc ~ #observablehq-main { padding-right: 0; }
}
.hm-panels { display: grid; gap: 1rem 1.4rem; grid-template-columns: repeat(auto-fit, minmax(340px, 1fr)); }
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
/* --- Page Méthode, première couche (maquette du 2026-12-13) --------------------------------
   Trois feuilles en perspective (une par étage) à droite, les étapes dépliables à gauche ;
   la fiabilité en barres. Titres de la page en serif. */
#observablehq-main:has(> .hm-methode) :is(h1, h2) { font-family: var(--hm-font-serif); font-weight: 500;
  letter-spacing: -0.01em; }
#observablehq-main:has(> .hm-methode) h1 { font-size: 2.9rem; line-height: 1.06; }
#observablehq-main:has(> .hm-methode) h2 { font-size: 2rem; }
.hm-couches { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.05fr); gap: 1rem 2.4rem;
  align-items: start; margin: 1.2rem 0 1.6rem; }
@media (max-width: 760px) { .hm-couches { grid-template-columns: minmax(0, 1fr); } }
.hm-couches-etapes details { border-top: 1px solid var(--hm-border); padding: 0.9rem 0; }
.hm-couches-etapes details:last-child { border-bottom: 1px solid var(--hm-border); }
.hm-couches-etapes summary { list-style: none; cursor: pointer; display: flex; flex-wrap: wrap;
  justify-content: space-between; align-items: baseline; gap: 0.2rem 1rem; }
.hm-couches-etapes summary::-webkit-details-marker { display: none; }
.hm-etape-titre { font-family: var(--hm-font-serif); font-size: 1.45rem; line-height: 1.2; }
.hm-etape-sous { font-size: var(--fs-note); color: var(--hm-muted); }
.hm-couches-etapes details[open] .hm-etape-titre { color: var(--hm-accent-text); }
.hm-couches-etapes summary:focus-visible { outline: 2px solid var(--hm-accent); outline-offset: 3px; }
.hm-couches-etapes p { margin: 0.6rem 0 0; max-width: 32rem; color: var(--hm-ink); }
.hm-couches-fig { margin: 0; position: sticky; top: 1rem; }
.hm-couches-svg { display: block; width: 100%; height: auto; overflow: visible; }
.hm-feuille { transition: opacity 0.25s; }
.hm-feuille--eteinte { opacity: 0.38; }
.hm-feuille-fond { fill: var(--hm-surface); stroke: var(--hm-border); }
.hm-feuille-nom { font-size: 13px; font-weight: 700; fill: var(--hm-ink); }
@media (prefers-reduced-motion: reduce) { .hm-feuille { transition: none; } }
.hm-barres { display: grid; gap: 1.1rem 2rem; grid-template-columns: repeat(auto-fit, minmax(17rem, 1fr));
  margin: 0.8rem 0 0.6rem; }
.hm-barres-nom { font-weight: 700; margin-bottom: 0.35rem; }
.hm-barres-ligne { display: grid; grid-template-columns: 7.2rem minmax(0, 1fr) 3.4rem; gap: 0.6rem;
  align-items: center; font-size: var(--fs-note); margin: 0.2rem 0; }
.hm-barres-ligne b { text-align: right; }
.hm-barres-piste { display: block; height: 0.8rem; border-radius: 3px; background: var(--hm-surface); }
.hm-barreh { display: block; height: 100%; border-radius: 3px; }
.hm-barreh--modele { background: var(--hm-accent); }
.hm-barreh--naive { background: var(--hm-greyline, #8A94A6); }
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
  border-top: 4px solid var(--hm-border); background: var(--hm-surface); }
.hm-frise-zone--naive { border-top-color: var(--hm-subtle); }
.hm-frise-zone--modele { border-top-color: var(--hm-blue); }
.hm-frise-zone--niveau { border-top-color: var(--hm-border); }
.hm-frise-dates { font-size: var(--fs-note); font-weight: 700; color: var(--hm-subtle); text-transform: uppercase;
  letter-spacing: 0.03em; }
.hm-frise-titre { font-weight: 600; font-size: var(--fs-texte); margin-top: 0.2rem; color: var(--hm-ink); }
.hm-frise-texte { font-size: var(--fs-note); color: var(--hm-muted); margin-top: 0.15rem; }
@media (max-width: 640px) { .hm-frise { flex-direction: column; } }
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
  color: var(--hm-ink); font-size: var(--fs-texte); font-weight: 700; letter-spacing: -0.2px;
  background: none; }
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
  color: var(--hm-ink); font-weight: 700; text-decoration: none; }
.hm-barre a::before { content: ""; width: 22px; height: 22px; background: url("${MARK}") center / contain no-repeat; }
.hm-barre button { font: 600 var(--fs-note) var(--hm-font-sans); color: var(--hm-ink); background: var(--hm-bg);
  border: 1px solid var(--hm-ink); border-radius: 999px; padding: 0.45rem 1rem; cursor: pointer; }
@media (max-width: 1007.98px) {
  #observablehq-sidebar-toggle { display: none; }
}
/* Après la règle de base, sinon celle-ci l'emporte à spécificité égale. */
@media (min-width: 1008px), print { .hm-barre { display: none; } }

/* --- Page d'accueil ----------------------------------------------------------------
   Cette page a un rôle que les sept autres n'ont pas : elle s'adresse à quelqu'un qui
   arrive d'un lien LinkedIn et ne sait pas encore ce qu'il regarde. Elle est donc
   RÉDIGÉE, en HTML rendu au build — les autres pages construisent leur contenu dans le
   navigateur à partir des JSON, ce qu'un robot d'indexation qui n'exécute pas de
   JavaScript ne voit pas. C'est ici que vit le texte indexable du site. */
.hm-hero { margin: 0 0 2.4rem; }
.hm-hero h1 { font-size: var(--fs-titre); line-height: 1.15; border-bottom: none; padding-bottom: 0;
  margin-bottom: 0.6rem; letter-spacing: -0.5px; }
/* --- Le bandeau ---------------------------------------------------------------------
   Les huit pages de données se ressemblent par construction : même colonne, même filet
   sous le titre. L'accueil doit se distinguer AVANT d'être lue, pour quelqu'un qui
   arrive d'un lien et ne sait pas encore où il est — d'où un pavé plein, à contraste
   inversé, qui casse la colonne par la couleur.

   Il ne DÉBORDE PAS de la colonne, volontairement. Un vrai bord-à-bord supposerait des
   marges négatives calculées sur les marges « auto » de #observablehq-main, qui varient
   avec la largeur de la fenêtre et avec la barre latérale : le premier écran étroit
   ferait glisser la page latéralement. Le fond plein suffit à produire la rupture ; le
   dépassement n'y ajouterait rien qu'un risque.

   Un APLAT d'encre depuis la charte du 2026-12-07 : le dégradé encre-brique qui l'avait
   précédé donnait un brun sourd, et l'accent est réservé à la prévision et aux actions. */
/* .hm-btn[href] / .hm-btn--primary[href] (couleur pour le cas <a>, voir la classe de
   base .hm-btn plus bas — même défaut qu'à .hm-shortcut plus haut) DOIVENT précéder le
   bloc « Boutons sur fond sombre » ci-dessous : les deux sont à spécificité égale (deux
   classes, ou classe + attribut), et .hm-hero--band .hm-btn--onband(-primary) doit
   rester déclaré APRÈS pour gagner sur cette égalité — sans quoi les boutons du bandeau
   reperdraient leur blanc pour l'encre de .hm-btn[href]. */
.hm-btn[href] { color: var(--hm-ink); }
.hm-btn--primary[href], .hm-btn--primary[href]:visited { color: var(--hm-bg); }
/* Depuis le 2026-12-13 (maquette « Accueil et méthode, avant et après », validée) : le
   bandeau n'est plus un aplat d'encre mais un fond clair, titre en serif, courbe dans une
   carte. Les noms de classes (.hm-hero--band, --onband) restent ceux d'avant : le HTML
   généré par accueil.py n'a pas changé. */
.hm-hero--band { color: var(--hm-ink); margin: 0 0 1.6rem; padding: 0.4rem 0 0; }
.hm-hero--band h1 { color: var(--hm-ink); font-family: var(--hm-font-serif); font-weight: 500;
  font-size: 2.9rem; line-height: 1.06; letter-spacing: -0.01em; text-wrap: balance;
  margin-bottom: 0.9rem; }
.hm-hero--band .hm-lead { color: var(--hm-ink); max-width: 46rem; }
.hm-eyebrow { text-transform: uppercase; letter-spacing: 1.1px; font-size: var(--fs-note);
  font-weight: 700; margin: 0 0 0.8rem; color: var(--hm-muted); }
/* Boutons sur fond sombre. Le primaire est BLANC, pas brick : blanc sur brick plafonne
   à 3,9:1, sous le seuil de 4,5:1 qu'exige un libellé de cette taille, alors qu'encre
   sur blanc dépasse 11:1. C'est aussi ce qui le fait ressortir — sur un fond déjà teinté
   de brick, un bouton brick se fondrait dedans.

   Ces règles sont préfixées par .hm-hero--band, et pas seulement pour se restreindre au
   bandeau : .hm-btn est déclaré PLUS BAS dans cette même feuille, à spécificité égale
   (une classe). Sans le préfixe, c'est lui qui gagne, à l'ordre — mesuré dans le
   navigateur, les trois boutons ressortaient en fond gris clair et texte bleu de lien
   visité. Le sélecteur :visited est répété pour battre a:visited, comme le fait déjà
   .hm-btn--primary.

   (Pas d'accent grave dans ce commentaire : tout ce bloc CSS vit dans un littéral
   gabarit JS, un backtick le refermerait et le build échouerait sur une erreur de
   syntaxe sans rapport apparent.) */
.hm-hero--band .hm-btn--onband-primary,
.hm-hero--band .hm-btn--onband-primary:visited { background: var(--hm-accent);
  border-color: var(--hm-accent); color: var(--hm-bg); }
.hm-hero--band .hm-btn--onband-primary:hover,
.hm-hero--band .hm-btn--onband-primary:focus-visible {
  background: var(--hm-accent-text); border-color: var(--hm-accent-text); color: var(--hm-bg); }
.hm-hero--band .hm-btn--onband,
.hm-hero--band .hm-btn--onband:visited { background: transparent; color: var(--hm-ink);
  border-color: var(--hm-border); }
.hm-hero--band .hm-btn--onband:hover,
.hm-hero--band .hm-btn--onband:focus-visible {
  background: var(--hm-surface); border-color: var(--hm-ink); color: var(--hm-ink); }
.hm-hero--band .hm-btn:focus-visible { outline-color: var(--hm-accent); }
/* La preuve sous le bandeau : UNE ligne, l'erreur du modèle face à la naïve. */
/* Les sources, puis la preuve : deux bandes sous le bandeau (maquette du 2026-12-13). */
#observablehq-main > p.hm-sources, #observablehq-main > p.hm-preuve { max-width: none; width: auto; box-sizing: border-box; }
.hm-sources { display: flex; flex-wrap: wrap; align-items: baseline; gap: 0.3rem 1.4rem;
  margin: 1.4rem 0 0; padding: 0.8rem 1rem; background: var(--hm-surface);
  border-top: 1px solid var(--hm-border); border-bottom: 1px solid var(--hm-border);
  font-size: var(--fs-note); color: var(--hm-muted); max-width: none; }
.hm-sources b { color: var(--hm-ink); font-size: var(--fs-texte); }
.hm-sources .lead { text-transform: uppercase; letter-spacing: 0.08em; font-weight: 700; }
.hm-preuve { display: flex; flex-wrap: wrap; align-items: baseline; gap: 0.2rem 1.2rem;
  font-size: var(--fs-texte); color: var(--hm-muted); margin: 0 0 2.2rem; padding: 1.2rem 0;
  border-bottom: 1px solid var(--hm-border); max-width: none; }
.hm-preuve .n { font-family: var(--hm-font-serif); font-size: 2.8rem; font-weight: 500;
  line-height: 1; color: var(--hm-accent-text); }
.hm-preuve .d { flex: 1 1 22rem; max-width: 36rem; color: var(--hm-ink); line-height: 1.45; }
@media (max-width: 640px) {
  .hm-hero--band { padding: 1.4rem 1.1rem 1rem; border-radius: 12px; }
  .hm-hero--band h1 { font-size: 2rem; }
}
/* La courbe d'accroche : cadrée comme un panneau pour qu'on la lise comme une figure et
   non comme un fond de page. */
.hm-accroche { border: 1px solid var(--hm-border); border-radius: 12px;
  padding: 0.9rem 1.1rem 0.4rem; background: var(--hm-bg); margin: 0.6rem 0 0.5rem; }
.hm-accroche .hm-panel-title { margin-top: 0; }
.hm-accroche .hm-legend { margin-top: 0.35rem; }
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
/* --- Le formulaire de contact (page À propos) -------------------------------------
   Aucune bibliothèque de formulaire : quatre champs empilés, à la largeur de la colonne.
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
  border-radius: 8px; padding: 0.55rem 0.7rem; width: 100%; }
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
/* Le sommaire des pages : de vrais liens décrits, pas une liste de titres. Ils donnent
   au visiteur le plan du site et aux moteurs le maillage interne qui manquait. */
.hm-pages { display: grid; gap: 0.9rem; margin: 1rem 0 0.6rem;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); }
/* [href] : toujours un anchor, même défaut qu'à .hm-shortcut plus haut. */
.hm-page-card[href] { display: block; text-decoration: none; color: var(--hm-ink);
  border: 1px solid var(--hm-border); border-radius: 10px; padding: 0.85rem 1rem 0.95rem;
  background: var(--hm-surface); }
.hm-page-card:hover, .hm-page-card:focus-visible { border-color: var(--hm-accent); background: var(--hm-bg); }
.hm-page-card .t { font-weight: 600; display: flex; align-items: baseline; gap: 0.45rem; }
.hm-page-card:hover .t, .hm-page-card:focus-visible .t { color: var(--hm-accent-text); }
.hm-taches > .hm-page-card { display: flex; flex-direction: column; border: 1px solid var(--hm-border);
  border-radius: 10px; padding: 0.85rem 1rem 0.95rem; background: var(--hm-surface); color: var(--hm-ink); }
.hm-page-card .go { margin-top: auto; padding-top: 0.6rem; font-size: var(--fs-note); font-weight: 700;
  color: var(--hm-accent-text); display: flex; flex-wrap: wrap; gap: 0.2rem 1rem; }
.hm-page-card .d { font-size: var(--fs-note); line-height: 1.5; margin-top: 0.3rem; color: var(--hm-muted); }
/* Les cartes-tâches de l'accueil : à qui la tâche parle, en pied de carte. */
.hm-page-card .p { display: block; font-size: var(--fs-note); line-height: 1.45; margin-top: 0.55rem;
  color: var(--hm-subtle); }
/* La réponse sous le titre de l'accueil, depuis le 2026-10-20 : UN chiffre en très grand
   (la variation annoncée des ventes), sa légende à côté, puis l'état du marché. Elle
   partage la ligne avec la courbe de la prévision ; la grille repasse sur une colonne
   quand le BANDEAU (et non la fenêtre) devient étroit — d'où la requête de conteneur :
   avec la barre latérale ouverte, une fenêtre de 1 100 px laisse au bandeau moins de
   place qu'un téléphone tenu en largeur. */
.hm-hero--band { container-type: inline-size; }
.hm-hero-grille { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.05fr);
  gap: 1.2rem 2.2rem; align-items: center; margin: 0.6rem 0 0; }
/* Ordre : la réponse, la courbe, puis l'hypothèse repliée sur toute la largeur. */
.hm-hero-grille > .hm-reponse { grid-column: 1; grid-row: 1; }
.hm-hero-grille > .hm-dep { grid-column: 1; grid-row: 2; align-self: start; }
.hm-hero-grille > .hm-hero-courbe { grid-column: 2; grid-row: 1 / span 2; }
.hm-hero-grille > details { grid-column: 1 / -1; grid-row: 3; }
@container (max-width: 760px) {
  .hm-hero-grille { grid-template-columns: minmax(0, 1fr); }
  .hm-hero-grille > .hm-reponse, .hm-hero-grille > .hm-dep, .hm-hero-grille > .hm-hero-courbe,
  .hm-hero-grille > details { grid-column: 1; grid-row: auto; }
  .hm-hero-grille > .hm-hero-courbe { order: 2; }
  .hm-hero-grille > .hm-dep { order: 3; }
  .hm-hero-grille > details { order: 4; }
}
.hm-reponse { margin: 0; max-width: 34rem; }
.hm-reponse p { color: var(--hm-ink); font-size: var(--fs-texte); line-height: 1.5; margin: 0 0 0.6rem; }
.hm-reponse strong { color: var(--hm-ink); }
.hm-reponse .hm-reponse-chiffre { margin: 0 0 1rem; }
.hm-reponse-chiffre .n { display: block; font-family: var(--hm-font-serif); font-style: italic;
  font-size: 4.6rem; font-weight: 500; color: var(--hm-accent-text); line-height: 1;
  letter-spacing: -0.02em; white-space: nowrap; margin: 0 0 0.35rem; }
.hm-reponse-chiffre .l { display: block; font-size: var(--fs-texte); line-height: 1.45; }
.hm-reponse-chiffre .l strong { display: block; font-size: var(--fs-section); line-height: 1.3;
  text-wrap: balance; }
.hm-reponse-chiffre .l .s { display: block; margin-top: 0.15rem; color: var(--hm-muted); }
.hm-reponse .hm-actions { margin: 0; }
.hm-reponse-pourquoi { margin: 0; padding-top: 0.8rem; color: var(--hm-ink);
  border-top: 1px solid var(--hm-border); }
.hm-reponse-pourquoi p { color: var(--hm-ink); margin: 0.6rem 0 0; max-width: 46rem; }
.hm-reponse-pourquoi summary { color: var(--hm-ink); cursor: pointer; text-decoration: underline; font-size: var(--fs-texte); }
.hm-chapeau-chiffre, .hm-chapeau-chiffre p { max-width: 46rem; }
.hm-chiffres-dep { display: grid; grid-template-columns: repeat(auto-fit, minmax(9.5rem, 1fr)); gap: 0.6rem;
  list-style: none; padding: 0; margin: 1rem 0; max-width: none; }
.hm-chiffres-dep li { border: 1px solid var(--hm-border); border-radius: 6px; padding: 0.6rem 0.8rem; margin: 0; }
.hm-chiffres-dep b { display: block; font-size: var(--fs-section); line-height: 1.2; }
.hm-chiffres-dep span { font-size: var(--fs-note); color: var(--hm-muted); }
.hm-reponse-pourquoi p.hm-reponse-maj { font-size: var(--fs-note); color: var(--hm-muted); }
/* La courbe de la prévision, sur le bandeau. Couleurs : jeton bandeau de theme.json. */
.hm-hero-courbe { margin: 0; border: 1px solid var(--hm-border); border-radius: 10px;
  padding: 0.9rem 1.1rem 0.6rem; background: var(--hm-bg);
  box-shadow: 0 8px 28px color-mix(in srgb, var(--hm-ink) 10%, transparent); }
.hm-hero-courbe-titre { font-size: var(--fs-note); font-weight: 700; letter-spacing: 0.6px;
  text-transform: uppercase; color: var(--hm-muted); margin: 0 0 0.2rem; }
.hm-hero-courbe svg { display: block; overflow: visible; }
.hm-hero-courbe-legende { font-size: var(--fs-note); color: var(--hm-ink);
  margin: 0.3rem 0 0; display: flex; flex-wrap: wrap; align-items: center; gap: 0.25rem 1rem; }
.hm-hero-courbe-legende > span { display: inline-flex; align-items: center; gap: 0.45rem; }
.hm-hero-courbe-legende .trait, .hm-hero-courbe-legende .pointille { display: inline-block;
  width: 1.4rem; height: 0; border-top: 2.5px solid var(--hm-bandeau-realise); }
.hm-hero-courbe-legende .pointille { border-top-style: dashed;
  border-top-color: var(--hm-bandeau-prevision); }
.hm-hero--band .hm-hero-courbe-legende a, .hm-hero--band .hm-hero-courbe-legende a:visited {
  color: var(--hm-accent-text); font-weight: 700; }
@media (max-width: 640px) { .hm-reponse-chiffre .n { font-size: 3.6rem; } }
/* La recherche de département, sous la réponse du bandeau (la barre « adresse » de Liais,
   en version département) ; les suggestions sont des liens simples. */
.hm-hero--band .hm-dep { border: 0; background: none; padding: 0; margin: 0; }
.hm-hero--band .hm-dep .hm-dep-titre { font-size: var(--fs-note); color: var(--hm-muted); }
.hm-hero--band .hm-dep-bouton { background: var(--hm-accent); }
.hm-essayez { margin: 0.5rem 0 0; font-size: var(--fs-note); color: var(--hm-muted); display: flex;
  flex-wrap: wrap; align-items: center; gap: 0.3rem 0.6rem; max-width: none; }
.hm-essayez a { padding: 0.1rem 0.6rem; border-radius: 4px; background: var(--hm-surface);
  color: var(--hm-ink); text-decoration: underline; }
/* Titres en serif sur l'accueil (maquette du 2026-12-13). */
#observablehq-main:has(> .hm-hero) > h2 { font-family: var(--hm-font-serif); font-weight: 500;
  font-size: 2rem; letter-spacing: -0.01em; }
.hm-taches .t { font-family: var(--hm-font-serif); font-weight: 500; font-size: 1.45rem; line-height: 1.2; }
.hm-taches .ill { display: block; width: 100%; height: 3rem; margin: 0 0 0.5rem; }
.hm-aussi { font-size: var(--fs-texte); margin: 0.2rem 0 1.6rem; max-width: none; }
/* Le sélecteur de département, sous les cartes. */
.hm-dep { border: 1px solid var(--hm-border); border-radius: 12px; background: var(--hm-surface);
  padding: 0.9rem 1.1rem 0.4rem; margin: 0 0 2rem; }
.hm-dep .hm-dep-titre { margin: 0 0 0.6rem; font-size: var(--fs-texte); }
.hm-dep .hm-dep-memo { margin: 0.3rem 0 0; font-size: var(--fs-note); }
.hm-dep-ligne { display: flex; flex-wrap: wrap; align-items: end; gap: 0.6rem; }
.hm-dep-ligne form { margin: 0; }
.hm-dep-bouton { font: 600 var(--fs-note) var(--hm-font-sans); background: var(--hm-ink); color: var(--hm-bg);
  border: 0; border-radius: 999px; padding: 0.55rem 1.1rem; cursor: pointer; }
/* Le journal des changements de l'accueil. */
.hm-journal { margin: 0.8rem 0 0.4rem; }
.hm-journal-entree { border-left: 2px solid var(--hm-border); padding: 0 0 0.2rem 0.9rem;
  margin: 0 0 0.8rem; }
.hm-journal-date { font-size: var(--fs-note); font-weight: 700; letter-spacing: 0.04em;
  text-transform: uppercase; color: var(--hm-subtle); }
.hm-journal ul { margin: 0.2rem 0 0; padding-left: 1.1rem; font-size: var(--fs-note); }
/* Les trois arguments de crédibilité de l'accueil. Trois colonnes courtes plutôt qu'un
   paragraphe : c'est ce qu'un visiteur de passage lit réellement. */
.hm-proof { display: grid; gap: 1.2rem 1.6rem; margin: 1rem 0 0.4rem;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); }
.hm-proof h3 { margin: 0 0 0.35rem; font-size: var(--fs-texte); border-bottom: none; padding-bottom: 0; }
.hm-proof p { margin: 0; font-size: var(--fs-note); line-height: 1.55; color: var(--hm-muted); }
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
#observablehq-footer p { margin: 0.3rem 0; max-width: none; }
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
/* Champs de formulaire des Inputs d'Observable : 40 px de haut au lieu de ~21 px, une
   cible qu'on atteint au doigt. Cases, boutons radio et curseurs gardent leur taille. */
#observablehq-main form :is(select, input[type="text"], input[type="search"], input[type="number"]) {
  min-height: 40px; box-sizing: border-box; font: inherit; font-size: var(--fs-texte); color: var(--hm-ink);
  padding: 0 0.6rem; border: 1px solid var(--hm-rule); border-radius: 8px; background: var(--hm-bg); }
/* Étiquette de périmètre (page Aides : FR, UE). */
.hm-tag { display: inline-block; padding: 0 6px; margin-right: 0.3rem; border-radius: 4px;
  background: var(--hm-surface); border: 1px solid var(--hm-border); color: var(--hm-muted);
  font-size: var(--fs-note); font-weight: 700; letter-spacing: 0.04em; vertical-align: 0.1em; }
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

/** Un nœud Dataset par page du catalogue des téléchargements. */
function jeuxDeDonnees() {
  const f = join(dirname(fileURLToPath(import.meta.url)), "src", "data", "telechargements.json");
  if (!existsSync(f)) return [];
  return JSON.parse(readFileSync(f, "utf-8")).pages.map((p) => ({
    "@type": "Dataset", name: `${p.page} — ${SITE.name}`,
    description: p.fichiers.map((x) => x.contenu).join(" ").slice(0, 4900),
    url: SITE.url + "/telecharger", license: LICENCE, isAccessibleForFree: true,
    creator: {"@id": SITE.url + AUTHOR.page + "#" + AUTHOR.anchor},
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
      inLanguage: SITE.lang, spatialCoverage: {"@type": "AdministrativeArea", name: dep.nom},
      creator: {"@id": AUTHOR_ID}, license: LICENCE, isAccessibleForFree: true});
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
  <a href="/a-propos#me-contacter">Me contacter</a>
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
