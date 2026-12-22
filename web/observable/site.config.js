import {existsSync, readFileSync} from "node:fs";
import {fileURLToPath} from "node:url";
import {dirname, join} from "node:path";

const _dir = dirname(fileURLToPath(import.meta.url));

/** Le thème du site — mêmes couleurs pour le CSS, le logo et la vignette de partage. */
export const THEME = JSON.parse(readFileSync(join(_dir, "..", "theme.json"), "utf-8"));

// --- Le logo -------------------------------------------------------------------------
// Dessiné en SVG plutôt que servi en fichier binaire : les deux couleurs viennent de
// theme.json, comme le reste du thème. Motif (depuis le 2026-10-19) : une maison au trait
// dont le toit se prolonge en courbe de tendance, terminée par un point de donnée —
// logement + série temporelle. Au trait et SANS FOND : un carré plein réduisait le dessin
// à quelques pixels dans un onglet, et la maison seule se confondait avec n'importe quel
// site immobilier. Le dessin occupe tout le carré 32×32, ce qui le garde lisible à 16 px.
// Redessiné le 2026-12-14 (variante « A · Affiné », choisie par Baptiste avec le passage
// du nom en serif) : trait plus fin, angles nets, la maison à l'ENCRE et seules la
// tendance et son point en brique — le code des données (réalisé / prévision).
//
// Il vit ici, et non dans observablehq.config.js, parce qu'il a maintenant TROIS
// consommateurs : le bloc de marque de la barre latérale (en CSS, via une data URI), la
// favicon écrite au build, et la vignette de partage. Une seule définition.
const markSvg = (encre, style = "") =>
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">${style}` +
  `<path class="m" d="M17 21V28H4V17L12 9L17 14" fill="none" stroke="${encre}" stroke-width="2.4" ` +
  `stroke-linecap="square" stroke-linejoin="miter"/>` +
  `<path d="M17 14Q22 19 25.4 9.8" fill="none" stroke="${THEME.brand.accent}" stroke-width="2.4"/>` +
  `<circle cx="26.4" cy="7" r="2.3" fill="${THEME.brand.accent}"/>` +
  `</svg>`;
export const MARK_SVG = markSvg(THEME.brand.ink);
/** La favicon : la même, dont l'encre passe au clair sur un onglet sombre (sans quoi la
 *  maison disparaît). Pas dans la barre latérale : le site n'a pas de thème sombre. */
export const FAVICON_SVG = markSvg(THEME.brand.ink,
  `<style>@media (prefers-color-scheme: dark){.m{stroke:#E8EAED}}</style>`);

/** Le même logo en data URI, pour être posé directement dans du CSS (aucune requête). */
export const MARK = "data:image/svg+xml," + encodeURIComponent(MARK_SVG);

// --- Le compteur de visites ------------------------------------------------------------
// Actif depuis le 2026-12-06 (décision de Baptiste ; décrit dans les mentions légales). VIDE =
// aucune mesure, aucune requête, mais alors les mentions légales doivent redire « aucune mesure
// d'audience ». Pour le (ré)activer : créer un site sur goatcounter.com (sans cookie, sans donnée
// personnelle), mettre ici l'adresse de comptage, « https://<code>.goatcounter.com/count »,
// ET réécrire la section « Ce que le site ne fait pas » de src/mentions-legales.md pour
// nommer cet hébergeur. tests/test_web_compteur.py refuse l'un sans l'autre : la promesse
// publique et le code ne peuvent pas diverger. Pas le script de GoatCounter : l'adresse de
// la page vue part dans une image, rien d'autre (voir COMPTEUR_HEAD dans observablehq.config.js).
export const COMPTEUR = "https://barometredulogement.goatcounter.com/count";

// Identité publique du site — source unique, lue par TROIS cibles :
//   1. observablehq.config.js  — <head> (title, description, Open Graph, canonique) et
//      barre latérale (NAV) ;
//   2. scripts/postbuild.mjs   — robots.txt, sitemap.xml, attribut lang ;
//   3. scripts/og-image.mjs    — la vignette partagée sur les réseaux.
//
// Le fichier est volontairement séparé de observablehq.config.js : celui-ci porte déjà
// tout le CSS du site, et une adresse publique n'a pas à être cherchée au milieu de
// 200 lignes de styles.
//
// ── L'ADRESSE DU SITE ──────────────────────────────────────────────────────────────
// `url` sert à écrire des URL ABSOLUES, seule forme que Open Graph accepte : LinkedIn,
// Slack ou WhatsApp récupèrent la page depuis leurs serveurs, où un chemin relatif ne
// veut rien dire. Une valeur fausse ne casse pas le site — elle casse silencieusement
// l'aperçu au partage et la balise canonique.
//
// Elle se règle par la variable d'environnement HM_SITE_URL (Cloudflare Pages :
// Settings → Environment variables), sans toucher au code. Le repli ci-dessous est le
// domaine DÉFINITIF, et non plus l'adresse *.pages.dev de préproduction : un build lancé
// sans la variable produit donc désormais des URL justes, au lieu d'annoncer partout une
// adresse que plus personne ne visite. La variable reste le réglage de référence — c'est
// elle qui permet de construire une préversion sous une autre adresse sans toucher au code.
const DEFAULT_URL = "https://barometre-logement.com";

const url = (process.env.HM_SITE_URL || DEFAULT_URL).replace(/\/+$/, "");

// --- L'auteur ------------------------------------------------------------------------
// Déclaré comme une ENTITÉ, pas comme une chaîne de caractères, et c'est tout l'enjeu.
// Le JSON-LD de l'accueil portait `author: {"@type": "Person", name: "Baptiste Soulard"}` :
// un nom nu, que rien ne relie à quoi que ce soit. Or « Baptiste Soulard » est porté par
// plusieurs personnes — un arbitre de la FFF, un traileur classé à l'UTMB, un dirigeant
// de société — et aucune ne domine les résultats de recherche. Sans `sameAs`, un moteur
// n'a aucun moyen de savoir laquelle publie ce site, ni que l'auteur du dépôt GitHub est
// la même personne : il voit trois homonymes et n'en recoupe aucun.
//
// `sameAs` est précisément le mécanisme prévu pour ça : il déclare « ces profils sont la
// même personne que moi ». C'est ce qui permet à un moteur de fusionner des profils épars
// en UNE entité, et de rattacher ce site à elle.
//
// Les adresses sont NETTOYÉES de leurs paramètres de suivi — le lien LinkedIn partagé
// depuis l'application arrive avec `?utm_source=share_via&utm_content=profile&…`, qui
// identifie le PARTAGE et non le profil. Une URL déclarée canonique doit être stable et
// n'exister qu'en un exemplaire, sinon elle se recoupe avec elle-même.
//
// Ce qui n'y figure PAS est aussi délibéré : aucune adresse électronique. Le dépôt est
// public, et une adresse dans un fichier versionné est moissonnée exactement comme un
// `mailto:` — c'est la raison d'être du formulaire de contact et de `CONTACT_TO` (voir
// web/README.md). Le contact passe par le formulaire, jamais par une balise.
export const AUTHOR = {
  name: "Baptiste Soulard",
  // La page qui parle de lui. Il n'y a PAS de page dédiée — choix assumé : le site parle
  // du marché du logement, pas de son auteur. La section « Qui écrit » d'À propos porte
  // donc l'entité, et cette ancre est son identifiant stable.
  page: "/a-propos",
  anchor: "auteur",
  // Une phrase, à la troisième personne : c'est ce qu'un moteur peut afficher sous le nom.
  description:
    "Auteur du Baromètre du Logement, un observatoire indépendant du marché immobilier " +
    "français construit sur des données publiques, en accès libre et au code ouvert.",
  // Les sujets que le site DÉMONTRE, pas une liste de compétences déclarées : chacun est
  // adossé à des pages publiées. Le logement passe en premier — l'ordre n'a rien
  // d'obligatoire, mais une liste dont les trois premiers termes divergent dit mal de
  // quoi son sujet est l'expert.
  //
  // Pas de `jobTitle`. « Supply chain and tech enthusiast » est une description de soi,
  // pas un intitulé de poste : le champ attend un rôle (« Analyste de données »,
  // « Planificateur »), et le renseigner de travers vaut moins que de le laisser vide.
  // Ce trait est dit dans la PROSE de la page, où il explique quelque chose au lieu de
  // remplir une case — voir la section « Qui écrit » d'a-propos.md.
  knowsAbout: [
    "Marché immobilier français",
    "Marché du logement",
    "Prévision de la demande",
    "Prévision de séries temporelles",
    "Analyse de données",
    "Données publiques ouvertes",
    "Supply chain",
  ],
  // Les profils à recouper. L'ordre n'a pas d'importance pour un moteur ; il suit ici
  // celui du site (code, écrits, professionnel).
  sameAs: [
    "https://github.com/baptistesoulard",
    "https://soulard-baptiste-bs.medium.com/",
    "https://www.linkedin.com/in/baptistesoulard1994",
  ],
};

export const SITE = {
  url,
  name: "Baromètre du Logement",
  // Le sous-titre du bloc de marque, posé en CSS (observablehq.config.js). Il ne répète
  // pas le nom : « Baromètre du Logement » suivi de « Marché du logement en France »
  // disait deux fois la même chose. Il ajoute ce que le nom ne dit pas — d'où viennent
  // les chiffres.
  tagline: "Le marché immobilier en données publiques",
  // Le nom qualifié : ce qui part dans <title> et dans la carte de partage. Le nom seul ne
  // dit pas de quel marché il s'agit ni dans quel pays — or c'est souvent la seule ligne
  // lue avant le clic. La qualification porte « marché immobilier », le terme que le public
  // cherche, là où le reste du site emploie le vocabulaire des sources (« logement »).
  // Tenu sous 60 caractères par tests/test_web_seo.py : au-delà, Google tronque le titre.
  fullName: "Baromètre du Logement : prévision immobilière France",
  // Description par défaut : celle de l'accueil, reprise par toute page qui n'en
  // déclare pas (page 404, page ajoutée sans entrée dans PAGES).
  // ~155 caractères : au-delà, Google tronque et LinkedIn coupe l'aperçu. Le propos
  // long tient dans le corps de la page d'accueil, pas dans la balise.
  description:
    "Où va le marché du logement ? Prévision des ventes et des chantiers, crédit, prix et " +
    "non résidentiel, pour les professionnels du bâtiment. Données publiques.",
  locale: "fr_FR",
  lang: "fr",
  // Le nom vient de AUTHOR : deux copies d'un nom propre finissent par diverger.
  author: AUTHOR.name,
  repo: "https://github.com/baptistesoulard/housing-market",
  // Vignette de partage. 1200×630 est le format que LinkedIn, X et Slack recadrent le
  // moins ; le fichier est COMMITÉ (voir scripts/og-image.mjs pour le régénérer).
  ogImage: {path: "/og-image.png", width: 1200, height: 630,
            alt: "Baromètre du Logement — le marché immobilier français en données"},
};

// Les pages du site, dans l'ordre de la barre latérale.
//
//   name        libellé de navigation ;
//   path        chemin servi, sans extension ;
//   description meta description. UNE phrase, propre
//               à la page : deux pages qui partagent leur description se cannibalisent
//               dans les résultats de recherche.
//   nav: false  page servie et indexée, mais absente de la barre latérale.
//   seoTitle    <title> et og:title, quand le libellé de navigation ne suffit pas. « À
//               propos » est parfait dans une barre latérale, où le contexte est donné
//               par tout ce qui l'entoure, et muet dans une page de résultats, où il
//               n'est entouré de rien. Le libellé reste court, le titre porte le nom.
//   section     le groupe de la barre latérale (une clé de SECTIONS, plus bas).
//
// Les URL ne bougent JAMAIS avec un libellé : « /donnees » s'appelle « Confronter vos
// ventes » depuis le 2026-10-03, « /previsions-passees » « Le modèle face au réel ». Une
// adresse renommée casserait les liens partagés et le référencement acquis.
export const NAV = [
  {name: "Accueil", path: "/", nav: false,
   description: SITE.description},
  {name: "Synthèse", path: "/synthese", section: "france",
   seoTitle: "Marché du logement en France : la synthèse",
   description: "L'état du marché du logement français en un coup d'œil : neuf, ancien " +
     "et financement, avec les chiffres clés du dernier mois publié."},
  // « Logement » neuf / ancien depuis le 2026-10-03 (« Marché du neuf / de l'ancien »
  // avant) : à côté de « Construction non résidentielle », « le neuf » pouvait se lire
  // toute la construction neuve. Le seoTitle garde « marché », le mot que l'on cherche.
  {name: "Logement neuf", path: "/neuf", section: "france",
   seoTitle: "Logements neufs : commercialisation, permis, chantiers",
   description: "Permis et mises en chantier (SIT@DEL), individuel contre collectif, " +
     "commercialisation ECLN : encours, délai d'écoulement, acquéreurs et prix au m²."},
  {name: "Logement ancien", path: "/ancien", section: "france",
   seoTitle: "Logement ancien : ventes, prix et accessibilité",
   description: "Ventes de logements anciens (IGEDD), prix Notaires-INSEE, capacité " +
     "d'emprunt et indice d'accessibilité rapportés au revenu, neuf contre ancien."},
  // L'autre moitié de la construction neuve, en m² : ce que le logement ne dit pas à qui
  // fabrique des matériaux. Après les pages logement, avant le financement.
  {name: "Non résidentiel", path: "/non-residentiel", section: "france",
   seoTitle: "Construction de bureaux, entrepôts et commerces",
   description: "Surfaces de locaux autorisées et mises en chantier (SIT@DEL) : entrepôts, " +
     "industrie, bureaux, commerces, bâtiments agricoles et équipements publics, en m²."},
  // « Environnement & Financement » jusqu'au 2026-10-03 : sur un site de logement,
  // « environnement » se lisait écologie ou DPE.
  {name: "Crédit et conjoncture", path: "/macro", section: "france",
   seoTitle: "Taux de crédit immobilier et conjoncture",
   description: "Taux de crédit, Euribor et OAT, confiance des ménages, intentions " +
     "d'achat, chômage, production de crédits habitat et demande de crédits (enquête BLS)."},
  // « Actualités & Aides » jusqu'au 2026-10-04 : la page est une veille revue À LA MAIN,
  // et « actualités » promettait une fraîcheur qu'un site relu chaque lundi par un
  // automate laisse supposer, mais que cette page-là n'a pas. Le libellé dit ce qu'elle est.
  // Hors menu tant que la page est en construction (en-attente/) : l'adresse, elle, reste.
  {name: "Aides & dispositifs", path: "/actualites", nav: false, section: "france",
   seoTitle: "Aides au logement : MaPrimeRénov', PTZ, DPE",
   description: "Veille des dispositifs d'aide au logement en France et en Europe : " +
     "MaPrimeRénov', PTZ, DPE, CEE — impacts par pilier et échéancier des mesures."},
  // La porte des 101 pages départementales : la carte s'ouvre sur un sélecteur, puis
  // compare les départements. Seule entrée de sa section, et c'est le propos : la
  // section dit au lecteur que le site a un second niveau, local.
  {name: "Carte des départements", path: "/carte", section: "departements",
   seoTitle: "Carte des prix immobiliers par département",
   description: "Carte des 101 départements : prix au m², ventes, logements mis en " +
     "chantier, locaux et profil des habitants (DVF, SIT@DEL, INSEE), à comparer."},
  {name: "Prévision et scénarios", path: "/previsions", section: "prevision",
   // Repli : l'année visée par le verdict est ajoutée au build (titrePrevision, plus bas).
   seoTitle: "Prévision immobilière : ventes et scénarios",
   description: "Prévision des ventes de logements pour les mois à venir : le verdict, sa " +
     "fourchette, jusqu'où s'y fier, et des scénarios à trois leviers."},
  // Les repères extérieurs (FNAIM, BPCE) face au modèle : la requête « prévision
  // immobilière » + année. Tableau écrit au build (scripts/chapeaux.mjs).
  {name: "Prévisions comparées", path: "/previsions-comparees", section: "prevision",
   seoTitle: "Prévisions immobilières comparées : FFB, FNAIM, BPCE",
   description: "Les prévisions publiées de mises en chantier (FFB) et de ventes anciennes (FNAIM, " +
     "BPCE, SAFTI), à côté de celles du site, avec leurs dates et leurs sources."},
  // Le libellé que l'accueil employait déjà pour cette page (« Prévisions passées » avant).
  {name: "Le modèle face au réel", path: "/previsions-passees", section: "prevision",
   seoTitle: "Prévisions passées du marché immobilier, face au réel",
   description: "Toutes les prévisions de transactions produites par le modèle, face au " +
     "réalisé : erreur par horizon et comparaison avec une prévision naïve."},
  // Scindée de /previsions le 2026-10-17 : la page Prévision garde le verdict, la courbe
  // et les scénarios ; celle-ci, la fabrication du chiffre et les idées écartées.
  {name: "Méthode", path: "/methode-prevision", section: "prevision",
   seoTitle: "Méthode de prévision des transactions immobilières",
   description: "Comment la prévision des ventes est fabriquée : modèle à deux étages, " +
     "décalages vérifiables, mise à l'épreuve et idées testées puis écartées."},
  // « ⚙️ Données & Sources » jusqu'au 2026-10-03, alors que la page ne sert qu'à importer
  // ses ventes — les sources sont sur À propos. L'outil le plus utile à un professionnel
  // se cachait derrière un libellé de documentation.
  {name: "Confronter vos ventes", path: "/donnees", nav: false, section: "outils",
   seoTitle: "Confronter vos ventes au marché du logement",
   description: "Importez vos ventes mensuelles et trouvez l'indicateur du marché du " +
     "logement qui les explique le mieux ; le fichier ne quitte pas votre navigateur."},
  // Maquette validée le 2026-12-07 : les séries à adresses stables (/donnees/…), pour
  // qui veut brancher un tableur ou un programme plutôt que recopier des graphiques.
  {name: "Télécharger les données", path: "/telecharger", section: "outils",
   seoTitle: "Télécharger les données du marché du logement (CSV, Excel, JSON)",
   description: "Toutes les séries du baromètre du logement en CSV, JSON et classeur " +
     "Excel, à des adresses stables mises à jour chaque semaine : neuf, ancien, crédit."},
  // La fiche d'une page pour un comité de direction, à imprimer (même maquette).
  {name: "Fiche du mois", path: "/fiche", section: "outils",
   seoTitle: "Fiche mensuelle du marché du logement, à imprimer",
   description: "Le marché du logement en une page, pour un comité de direction : cinq marchés, " +
     "deux scénarios pour les ventes anciennes, trois points à surveiller."},
  {name: "À propos et sources", path: "/a-propos", section: "site",
   seoTitle: "À propos — Baptiste Soulard",
   description: "Baptiste Soulard publie ce baromètre du marché du logement : " +
     "sources publiques, méthode, limites et calculs reproductibles."},
  // Hors barre latérale (nav: false) mais servie et indexée : une page de mentions
  // légales se cherche en pied de page, pas dans une navigation de contenu.
  // Pas de `seoTitle` : le gabarit ajoute déjà « | Baromètre du Logement », et un
  // seoTitle qui répète le nom du site le fait sortir DEUX FOIS dans og:title.
  {name: "Mentions légales", path: "/mentions-legales", nav: false,
   description: "Éditeur, hébergeur, traitement des données du formulaire de contact, " +
     "licences des sources publiques et limites d'usage de ce baromètre."},
];

// Les groupes de la barre latérale, dans leur ordre. Le site a deux ÉCHELLES (la France,
// le département), un modèle et des outils : une liste plate de onze onglets obligeait à
// lire tous les libellés pour le deviner. Les groupes se nomment par l'échelle, jamais
// par un public (« pour les industriels », « pour les installateurs ») : les publics se
// croisent — un industriel national lit la carte pour répartir ses commerciaux, un
// artisan lit les taux qui feront son carnet de commandes — et personne n'a à se
// ranger dans une case pour trouver une page.
//
// Mêmes groupes, mêmes libellés, à deux endroits : la barre latérale et le pied de page
// (sa copie statique, qui sert de menu sur téléphone). L'accueil n'a plus de sommaire
// depuis le 2026-10-04 : il entre par tâches (« Ce que vous pouvez faire ici »).
export const SECTIONS = [
  {key: "france", name: "France entière"},
  {key: "departements", name: "Par département"},
  {key: "prevision", name: "Prévision"},
  {key: "outils", name: "Vos outils"},
  {key: "site", name: "Le site"},
];

// Des raccourcis vers une SECTION d'une page, propres à la barre latérale (le pied de page a
// ses propres liens). Ils ne sont pas des pages : ni sitemap, ni description, donc hors de NAV.
export const RACCOURCIS = {
  departements: {avant: [{name: "Trouver mon département", path: "/carte#votre-departement"}]},
  site: {apres: [{name: "Me contacter", path: "/a-propos#me-contacter"}]},
};

/** Les onglets groupés : [{key, name, pages: [entrée NAV, …]}, …], sans section vide. */
export function navSections() {
  return SECTIONS.map((s) => ({...s, pages: NAV.filter((p) => p.nav !== false && p.section === s.key)}))
    .filter((s) => s.pages.length);
}

// --- Les pages départementales -------------------------------------------------------
// 101 pages générées par UNE route paramétrée (src/departement/[code].md). Elles ne
// figurent pas dans NAV : une barre latérale de 111 entrées serait inutilisable. Elles
// sont en revanche indexables et portent chacune SA description — c'est tout l'intérêt
// de l'opération côté référencement, et deux pages qui partagent leur description se
// cannibalisent dans les résultats de recherche.
//
// La liste est LUE depuis l'index que produit web_export.py, jamais recopiée : un
// département ajouté ou retiré côté données suit tout seul.
const DEP_INDEX = join(_dir, "src", "data", "departements.json");
export const DEPARTEMENTS = existsSync(DEP_INDEX)
  ? JSON.parse(readFileSync(DEP_INDEX, "utf-8")).departements
  : [];

/** Chemins des pages départementales, pour `dynamicPaths` et le sitemap. */
export const DEP_PATHS = DEPARTEMENTS.map((d) => `/departement/${d.code}`);

const titreDep = (d) => `${d.nom} (${d.code}) : ` + (d.couvert ? "prix au m² et mises en chantier"
  : d.code === "976" ? "locaux et habitants" : "logements mis en chantier");

/** Le <title> d'une page : le nom du site s'y ajoute tant que l'ensemble tient sous les
 *  65 caractères que Google affiche ; au-delà, le sujet de la page passe seul. */
export function titreDocument(page) {
  if (page.path === "/") return SITE.fullName;
  if (!page.title) return SITE.name;
  const complet = `${page.title} | ${SITE.name}`;
  return complet.length <= 65 ? complet : page.title;
}

// L'année visée par le verdict, lue dans le JSON publié : un titre qui la porte reste
// juste parce qu'il est réécrit à chaque build.
function titrePrevision(repli) {
  const f = join(_dir, "src", "data", "previsions.json");
  if (!existsSync(f)) return repli;
  const annee = JSON.parse(readFileSync(f, "utf-8")).verdict?.target_date?.slice(0, 4);
  return annee ? `Prévision immobilière ${annee} : ventes et scénarios` : repli;
}

/** Métadonnées d'une page départementale, ou null si le chemin n'en est pas une. */
export function depMeta(path) {
  const m = /^\/departement\/([0-9AB]{2,3})$/.exec(path);
  if (!m) return null;
  const d = DEPARTEMENTS.find((x) => x.code === m[1]);
  if (!d) return null;
  const prix = d.prix_m2 ? `${Math.round(d.prix_m2).toLocaleString("fr-FR")} €/m²` : null;
  return {
    // Sans lui, META() (observablehq.config.js) pose `noindex` : `indexable` n'est vrai
    // par défaut que pour une entrée NAV, dont ces pages ne font pas partie. Un défaut
    // latent de la première version de cette fonctionnalité — jamais vu, parce que
    // l'intermittence a masqué le reste avant qu'on y regarde.
    indexable: true,
    // Le titre porte les DEUX sujets : le prix (le particulier) et les mises en chantier
    // (le professionnel). Mayotte n'a ni l'un ni l'autre.
    title: titreDep(d),
    nom: d.nom,
    // La description porte le CHIFFRE quand il existe : c'est lui qui décide du clic
    // depuis une page de résultats, pas la promesse d'en avoir un.
    // Aucune préposition devant le nom : « en Paris » et « en Rhône » sont fautifs, et
    // les 101 articles français ne se déduisent d'aucune règle mécanique (voir le
    // commentaire dans departements.py). Le nom est donc apposé, jamais accordé.
    // Sous 160 caractères : au-delà, Google tronque.
    description: d.couvert
      ? `${d.nom} (${d.code}) : prix médian au m²${prix ? ` (${prix})` : ""}, ventes et ` +
        `logements mis en chantier. Données DVF et SIT@DEL, relues chaque semaine.`
      : `${d.nom} (${d.code}) : logements et locaux mis en chantier, profil des habitants. ` +
        `Le fichier DVF des prix ne couvre pas ce département.`,
    // Réutilisé par postbuild.mjs pour réécrire le <h1> générique du markdown : lui
    // aussi doit rester du texte statique par page, pas un `${dep.nom}` interpolé qui
    // ne rendrait qu'un <h1> vide tant que le JS n'a pas tourné.
    h1: titreDep(d),
  };
}

// --- Le chapeau chiffré des pages départementales ------------------------------------
// La règle du site est « aucun chiffre dans le texte statique », parce que rien ne le
// régénère. Ces pages sont l'exception LÉGITIME : le paragraphe ci-dessous est écrit par
// scripts/postbuild.mjs à CHAQUE build, depuis le même JSON que la page lit au runtime —
// il est donc exactement aussi frais que les cartes, et il est le seul texte chiffré que
// lisent un robot d'indexation ou un aperçu de partage. Vérifié le 2026-09-19 : le moteur
// de rendu de Google avait indexé, sur une page du site, le message d'erreur d'un
// `import()` abandonné à la place des graphiques. Sur ces 101 pages, dont tout le contenu
// arrive par fetch(), c'est le prix médian lui-même qui aurait manqué — et « prix m²
// + département » est la requête qui amène ici.
//
// Pas de préposition devant le nom (voir depMeta) : le département est apposé, en tête.
const _fr = (v, d = 0) => Number(v).toLocaleString("fr-FR", {minimumFractionDigits: d, maximumFractionDigits: d});
const _evol = (v) => v == null ? null
  : Math.abs(v) < 0.05 ? "stable"
  : `${v > 0 ? "en hausse" : "en baisse"} de ${_fr(Math.abs(v), 1)} %`;
// « 4e trimestre 2025 » plutôt que « T4 2025 » : le chapeau est la phrase qu'un lecteur
// venu de Google lit en premier, pas une cellule de tableau.
const _trim = (iso) => { const q = Math.floor(Number(iso.slice(5, 7)) / 3) + 1;
  return `${q === 1 ? "1er" : q + "e"} trimestre ${iso.slice(0, 4)}`; };

// La phrase du profil INSEE (recensement) : le repère qui porte le plus de sens pour un
// lecteur — la part des résidences principales détenues par un ménage de 65 ans ou plus —
// et le solde migratoire. Indépendante de DVF, donc présente aussi sur les quatre pages
// hors DVF, dont c'était jusqu'ici le seul texte sans aucun chiffre. Le percentile dit la
// part des AUTRES départements strictement en dessous (le département ne se compte pas
// lui-même) ; la phrase bascule à la médiane pour que le nombre cité soit toujours la
// majorité (voir la même règle dans [code].md).
const _position = (p, n) => p >= 50
  ? `plus que dans ${p} % des ${n - 1} autres départements couverts`
  : `moins que dans ${100 - p} % des ${n - 1} autres départements couverts`;
function _profilPhrase(dep) {
  const items = dep.profil?.items;
  if (!Array.isArray(items)) return "";
  const age = items.find((it) => it.key === "part_rp_65");
  const mig = items.find((it) => it.key === "solde_migratoire");
  const parts = [];
  if (age && age.v != null && age.p != null && age.n != null) {
    parts.push(`Au recensement de ${dep.profil.millesime}, ${_fr(age.v, 1)} % des résidences ` +
      `principales appartiennent à un ménage de 65 ans ou plus, ${_position(age.p, age.n)}`);
  }
  if (mig && mig.v != null) {
    const sens = Math.abs(mig.v) < 0.005 ? "un solde migratoire nul"
      : `un solde migratoire ${mig.v > 0 ? "positif" : "négatif"} de ${mig.v > 0 ? "+" : "−"}${_fr(Math.abs(mig.v), 2)} % par an`;
    parts.push(parts.length ? ` ; le département a ${sens}` : `Le département a ${sens}`);
  }
  return parts.length ? ` ${parts.join("")}.` : "";
}

// La phrase des logements neufs (SIT@DEL) : le chiffre que cherche un professionnel du
// bâtiment, indépendant de DVF — présent donc aussi en Alsace-Moselle. Mêmes conventions
// que la page : cumul de douze mois, écart à la moyenne 2010-2019.
const _MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
               "septembre", "octobre", "novembre", "décembre"];
function _logementsPhrase(dep) {
  const lg = dep.logements;
  if (!lg || !Array.isArray(lg.com) || lg.com[0] == null || !lg.date) return "";
  const mois = `${_MOIS[Number(lg.date.slice(5, 7)) - 1]} ${lg.date.slice(0, 4)}`;
  let t = ` Sur les douze mois jusqu'à ${mois}, ${_fr(lg.com[0])} logements y ont été mis en chantier`;
  // La tendance ET le niveau : le niveau seul disait « 30 % en dessous » d'un département où
  // les chantiers venaient de bondir (audit du 2026-12-22).
  const [an, ref] = [lg.com[1], lg.com[2]].map((v) => v ? (lg.com[0] / v - 1) * 100 : null);
  const plat = (e) => Math.abs(e) < 0.5;
  const suite = [];
  if (an != null) suite.push(plat(an) ? "autant que les douze mois précédents"
    : `${_fr(Math.abs(an))} % de ${an > 0 ? "plus" : "moins"} que les douze mois précédents`);
  if (ref != null) suite.push(plat(ref) ? "au niveau de la moyenne 2010-2019"
    : `${_fr(Math.abs(ref))} % ${ref > 0 ? "au-dessus" : "en dessous"} de la moyenne 2010-2019`);
  if (suite.length) t += ` : ${suite.join(an != null && ref != null && !plat(an) && !plat(ref) && an > 0 !== ref > 0 ? ", mais " : " et ")}`;
  if (lg.ind != null && lg.com[0] > 0) t += `. Les maisons individuelles en font ${_fr(100 * lg.ind / lg.com[0])} %`;
  return t + ".";
}

/** Le paragraphe statique d'une page départementale, depuis son JSON (`dep`), ou null. */
export function depChapeau(dep) {
  if (!dep || typeof dep !== "object") return null;
  const tete = `${dep.nom} (${dep.code})`;
  if (dep.couvert !== true) {
    if (!dep.absence) return null;
    return `${tete} : ${dep.absence.charAt(0).toLowerCase()}${dep.absence.slice(1)}` +
      _logementsPhrase(dep) + _profilPhrase(dep);
  }
  const e = dep.dernier?.Ensemble;
  if (!e?.date || e.prix_m2 == null) return null;
  const parts = [`${tete} : au ${_trim(e.date)}, le prix médian est de ${_fr(e.prix_m2)} €/m²`];
  const un = dep.evolution?.un_an, cinq = dep.evolution?.cinq_ans;
  const evo = [un != null && `${_evol(un)} sur un an`, cinq != null && `${_evol(cinq)} sur cinq ans`]
    .filter(Boolean);
  // Même sens sur les deux horizons : « en hausse de 2,1 % sur un an et de 20,2 % sur
  // cinq ans » plutôt que de répéter « en hausse ».
  if (evo.length === 2 && un != null && cinq != null && Math.sign(un) === Math.sign(cinq)
      && Math.abs(un) >= 0.05 && Math.abs(cinq) >= 0.05) {
    evo[1] = `de ${_fr(Math.abs(cinq), 1)} % sur cinq ans`;
  }
  if (evo.length) parts.push(`, ${evo.join(" et ")}`);
  if (e.ventes != null) parts.push(`, pour ${_fr(e.ventes)} ventes enregistrées dans le trimestre`);
  let texte = parts.join("");
  if (e.prix != null) texte += ` ; un logement s'y vend ${_fr(e.prix)} € en médiane, toutes surfaces confondues`;
  texte += ".";
  const c = dep.capacite;
  if (c?.m2_aujourdhui != null && c.mensualite != null && c.duree_ans != null) {
    texte += ` Avec ${_fr(c.mensualite)} € par mois sur ${_fr(c.duree_ans)} ans, cette mensualité y achète environ ${_fr(c.m2_aujourdhui)} m².`;
  }
  const n = dep.national_dernier;
  if (n?.prix_m2 != null && n.date === e.date) {
    // Le département MÉDIAN, pas la France : `queries.dvf_national_median` le précise (« le
    // libellé affiché doit le dire »), et le chapeau écrivait « France entière » sur 97 pages.
    texte += ` Département médian au même trimestre : ${_fr(n.prix_m2)} €/m².`;
  }
  return texte + _logementsPhrase(dep) + _profilPhrase(dep);
}

// --- Le tableau statique de la page « Carte des départements » -----------------------
// Même exception légitime que le chapeau chiffré ci-dessus, et pour la même raison : la
// carte est dessinée dans le navigateur, donc invisible à un robot. Ce tableau, écrit par
// scripts/postbuild.mjs à CHAQUE build depuis carte.json, est ce qu'il lit — et c'est aussi
// le seul endroit du site qui relie, en HTML simple, les 101 pages départementales entre
// elles et à une page de navigation (maillage interne). Il sert enfin de vue en tableau de
// la carte, pour qui ne distingue pas les couleurs.
const _html = (v) => String(v).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const _variation = (v) => v == null ? "—"
  : Math.round(Math.abs(v) * 10) === 0 ? "0,0 %"
  : `${v > 0 ? "+" : "−"}${_fr(Math.abs(v), 1)} %`;

/** Le <table> des départements de la page carte, depuis carte.json, ou null. */
export function carteTableau(carte) {
  if (!carte || !Array.isArray(carte.indicateurs) || !Array.isArray(carte.departements)) return null;
  const i = (key) => carte.indicateurs.findIndex((m) => m.key === key);
  const iPrix = i("prix_m2"), iEvol = i("evol_1an");
  if (iPrix < 0 || iEvol < 0) return null;
  const periode = carte.periode_dvf ? ` au ${_html(carte.periode_dvf)}` : "";
  const lignes = carte.departements.map((d) => {
    const lien = `<a href="/departement/${_html(d.code)}">${_html(d.code)} — ${_html(d.nom)}</a>`;
    const prix = d.v[iPrix];
    if (prix == null) {
      const raison = d.couvert === false ? "hors DVF (Livre foncier ou non couvert)" : "non renseigné";
      return `<tr><td>${lien}</td><td colspan="2">${raison}</td></tr>`;
    }
    return `<tr><td>${lien}</td><td>${_fr(prix)} €</td><td>${_variation(d.v[iEvol])}</td></tr>`;
  });
  return `<table class="hm-table hm-table-deps">\n` +
    `<caption>Prix médian au m²${periode} et évolution sur un an — ventes enregistrées (DVF)</caption>\n` +
    `<thead><tr><th>Département</th><th>Prix médian au m²</th><th>Sur un an</th></tr></thead>\n` +
    `<tbody>\n${lignes.join("\n")}\n</tbody>\n</table>`;
}

/** Titre, grand titre et description de « Prévisions comparées » : ils portent l'année la
 *  plus lointaine que les repères publient (« prévisions immobilier 2027 », la recherche de
 *  saison), lue dans le JSON à chaque build. Sans JSON, rien n'est remplacé. */
export function metaComparees() {
  const f = join(_dir, "src", "data", "comparaisons.json");
  if (!existsSync(f)) return null;
  const C = JSON.parse(readFileSync(f, "utf-8"));
  const reperes = [...(C.comparables ?? []), ...(C.chantiers?.reperes ?? [])];
  if (!reperes.length) return null;
  const annee = Math.max(...reperes.map((r) => r.annee));
  return {
    title: `Prévisions immobilier ${annee} : ventes et chantiers comparés`,
    h1: `Prévisions immobilier ${annee} comparées`,
    description: `Prévisions immobilier ${annee} : ventes de logements anciens et mises en chantier ` +
      `vues par ${[...new Set(reperes.map((r) => r.court))].join(", ")}, à côté de celles du Baromètre, ` +
      "avec dates et sources.",
  };
}

/** Les pages indexables, dans l'ordre du sitemap. */
export const INDEXABLE = [...NAV.map(({path}) => path), ...DEP_PATHS];

/**
 * Métadonnées de la page servie à `path`.
 *
 * Observable Framework passe à `head()` le chemin INTERNE de la page, où l'accueil
 * s'appelle « /index » ; c'est aussi lui qui sert la page 404. On normalise les deux
 * ici pour que le reste du code ne connaisse qu'un seul vocabulaire de chemins.
 */
export function pageMeta(path) {
  const clean = path === "/index" ? "/" : path;
  // Les pages départementales ne sont pas dans NAV : leurs métadonnées sont dérivées du
  // code présent dans l'URL. Sans ça, les 101 pages partageraient la description par
  // défaut du site et se cannibaliseraient dans les résultats de recherche.
  const dep = depMeta(clean);
  if (dep) return {path: clean, ...dep, ogImage: SITE.ogImage, url: SITE.url + clean};
  const entry = NAV.find((p) => p.path === clean);
  const comparees = clean === "/previsions-comparees" ? metaComparees() : null;
  return {
    path: clean,
    // La 404 ne doit pas être indexée : elle répond pour n'importe quelle URL fausse,
    // et une adresse canonique n'aurait aucun sens.
    indexable: Boolean(entry),
    // Le libellé de navigation par défaut ; `seoTitle` prend le dessus quand la page
    // en déclare un (voir l'en-tête de NAV).
    title: !entry ? null : clean === "/previsions" ? titrePrevision(entry.seoTitle)
      : comparees?.title ?? (entry.seoTitle || entry.name),
    description: comparees?.description ?? (entry ? entry.description : SITE.description),
    url: SITE.url + (clean === "/" ? "/" : clean),
  };
}
