# Le site public : pages, Synthèse, marchés, référencement

> **Journal daté — ne pas réécrire.** Ce fichier est l'ancien contenu de `CLAUDE.md`,
> déplacé tel quel le 2026-09-23. Chaque paragraphe reflète l'état du dépôt À SA DATE :
> les chiffres, les noms de fichiers (`app.py`, `web_export.py` d'un seul tenant…) et les
> décomptes ont pu changer depuis. L'état courant et les règles en vigueur sont dans
> `CLAUDE.md` ; ce journal garde le POURQUOI et les mesures. On y ajoute des entrées
> datées, on ne corrige pas les anciennes.

## Le site public — ce qui doit rester vrai

Le front est passé de tableau de bord déployé à **site destiné à être partagé** (LinkedIn
et consorts). Dix pages : `/` est désormais une page d'accueil RÉDIGÉE, la Synthèse a
glissé à `/synthese`, `/a-propos` porte méthode, sources et limites, et
`/previsions-passees` publie l'archive des prévisions (voir la section suivante).

**`site.config.js` est la source unique d'identité.** Adresse publique, titre et
description de chaque page, ordre de la navigation, logo. Il est lu par le `<head>`
(`observablehq.config.js`), par `scripts/postbuild.mjs` et par `tests/test_web_seo.py` :
ajouter une page là la fait apparaître d'un coup dans la barre latérale, dans le sitemap et
dans les tests. `observablehq.config.js` ne porte plus que le RENDU — ne pas y redéclarer
de navigation.

**L'accueil et À propos doivent rester en HTML rendu au build.** C'est leur seule raison
d'être : les sept pages de données construisent leur contenu dans le navigateur à partir
des JSON, et **aucun aperçu de partage n'exécute de JavaScript** (LinkedIn, Slack et
WhatsApp récupèrent la page depuis leurs serveurs). Ces deux pages sont donc le seul texte
du site que ces robots lisent. Le bloc dynamique de l'accueil (pastilles, fraîcheur) est un
aperçu : s'il ne s'affiche pas, la page doit encore dire ce qu'elle a à dire. Déplacer son
propos dans un bloc ```js le rendrait invisible là où il compte.

**Le chapeau des pages de données est STATIQUE — titre compris.** Les huit pages de
données montent leur contenu dans le navigateur à partir des JSON ; le titre valait
`# ${neuf.title}`, ce qui livrait littéralement `<h1></h1>` dans le HTML construit. Toutes
les pages du site sauf l'accueil et À propos étaient donc, pour un moteur de recherche ou
un aperçu de partage, des pages **sans titre** — et l'accroche située juste dessous,
`<div class="hm-caption">${neuf.caption}</div>`, était vide pour les mêmes raisons. Chaque
page porte désormais un titre écrit en clair, suivi de deux paragraphes rendus au build,
avant la première section.

Trois conséquences à tenir :

- **Le chapeau doit rester PÉRENNE : aucun chiffre.** Rien ne le régénère — ni
  `web_export.py`, ni le workflow hebdo. Un nombre écrit là se figerait au jour où il a
  été tapé, et vieillirait en silence sur la seule partie de la page que les robots
  lisent. C'est l'inverse du tableau des sources d'À propos, qui porte des dates
  précisément parce qu'une chaîne Python les y réécrit.
- **Les champs `title` et `caption` des JSON du front ne sont plus lus par le site.** Ils
  restent produits par `web_export.py` : les retirer ferait diffuser un diff sur les sept
  fichiers, alors que le compteur « n/7 fichier(s) modifié(s) » ne vaut que par son
  pouvoir d'alerte. À nettoyer dans une passe qui régénère les JSON délibérément, pas au
  détour d'une édition de texte. `how_to_read` reste, lui, bel et bien consommé — il
  remplit le repli « Comment lire cette page », qui reste dynamique.
- **Ne jamais reconvertir un titre ou un chapeau en interpolation.**
  `tests/test_web_structure.py` refuse un `# ${…}` et exige au moins quarante mots de
  texte réellement statique avant la première section (les `${…}` sont retirés du compte,
  puisqu'ils sont vides dans le HTML livré). Le seuil est bas exprès : il attrape la page
  muette, pas la page brève.

**La bande de chiffres de l'accueil est écrite en dur, et c'est le corollaire du point
précédent.** Les quatre nombres du bandeau (`<ul class="hm-stats">` dans `index.md`) sont
l'équivalent honnête des « logos clients » d'un site commercial : ils doivent rassurer en
deux secondes, donc être lus par les robots de partage, donc rester statiques. Trois sont
des constantes de fait ; le quatrième — l'erreur moyenne à 6 mois — bouge à chaque
publication et est **verrouillé par `tests/test_web_links.py`**, qui le compare au KPI
d'`archive.json` et échoue s'il dérive. Le même test exige que l'erreur naïve soit citée à
côté : publier le chiffre du modèle seul laisserait croire qu'il bat la référence à tous
les horizons, ce qu'il ne fait pas en deçà de 4 mois.

**Le tableau des sources d'À propos est ÉCRIT dans le Markdown par Python.** Même
contrainte que la bande de chiffres, résolue dans l'autre sens. La page doit rester
statique, mais ses treize lignes portent le dernier point publié de chaque série, qui bouge
à chaque rafraîchissement — trop souvent pour être reporté à la main, et invisible aux
robots s'il était rempli par un bloc ```js. `web/export/sources_table.py` déclare les
sources (intitulé, page du producteur, voie d'accès, dataset, colonnes, périodicité) et
réécrit les `<tr>` entre les marqueurs `hm:sources` d'`a-propos.md` ; `web_export.py`
l'appelle en fin de `main()`, **hors du compteur « n/7 »** (ce n'est pas un JSON du front,
et le compteur vaut par son pouvoir d'alerte). Trois conséquences : ne jamais éditer ces
lignes à la main ; `a-propos.md` figure dans le `git add` du workflow hebdo, sans quoi la
page de provenance figerait ses dates à la dernière publication manuelle ;
`tests/test_web_sources.py` échoue si les dates dérivent, si un lien ne suit plus `SOURCES`
ou si une colonne renommée fait afficher « — » — le mode de panne silencieux de ce tableau.

Une ligne = **une page source et une périodicité**. C'est ce qui a fait éclater les lignes
groupées d'origine : « confiance, intentions d'achat, chômage BIT » n'a ni un lien (trois
pages INSEE) ni une date (les deux premières sont mensuelles, le chômage BIT trimestriel).
Quand une ligne garde plusieurs colonnes, la date affichée est la **plus ancienne** des
dernières observations : c'est la borne jusqu'à laquelle la ligne est vraiment complète.

**Le bandeau ne déborde PAS de la colonne, volontairement.** Un vrai bord-à-bord
supposerait des marges négatives calculées sur les marges « auto » de
`#observablehq-main`, qui varient avec la largeur de fenêtre et avec la barre latérale :
le premier écran étroit ferait glisser la page latéralement. Le fond plein suffit à
produire la rupture. Ses couleurs sont DÉRIVÉES des jetons (`color-mix` sur `--hm-ink` et
`--hm-brick`) — aucune valeur hexadécimale n'entre dans `observablehq.config.js`. Le
bouton principal du bandeau est BLANC et non brick : blanc sur brick plafonne à 3,9:1,
sous le seuil de 4,5:1.

**Le CSS du thème vit dans un littéral gabarit JS.** Un accent grave dans un commentaire
CSS referme la chaîne et fait échouer le build sur une erreur de syntaxe sans rapport
apparent (`Unexpected token ':'`, pointant une ligne de prose). Ne jamais citer un
sélecteur entre accents graves dans ce fichier.

**Le `<head>` porte une garde de rechargement (`RELOAD_GUARD`, 2026-09-19).** Le runtime
d'Observable attrape LUI-MÊME l'échec d'un `import()` de module (`client/main.js` :
`reject` → `inspectError`) : aucune `unhandledrejection` ne sort, l'erreur est écrite
dans le DOM en `.observablehq--error` à la place du graphique. La garde est donc un
`MutationObserver` sur ces nœuds, pas un écouteur de promesse — la première version
envisagée n'aurait jamais tiré. Elle recharge la page **une fois** par onglet et par
chemin (`sessionStorage`, fenêtre de dix minutes) quand le texte est « Failed to fetch
dynamically imported module » ou ses variantes Firefox/Safari : le HTML revient avec les
noms de modules du jour. Vérifié sur une page volontairement cassée servie en local :
deux requêtes exactement (charge + un rechargement), puis 20 s sans nouvelle navigation
alors que l'erreur persiste — pas de boucle. **Elle n'aide pas Google**, qui ne recharge
jamais : elle protège un visiteur dont le navigateur tient un HTML d'avant un déploiement.
Côté indexation, la réponse est le chapeau chiffré de `postbuild.mjs` (voir les pages
départementales). Le script est du JS sans accent grave, pour la raison du paragraphe
précédent ; `test_chaque_page_porte_la_garde_de_rechargement` le vérifie sur chaque page.

**Aucune URL d'hébergement en dur.** Les balises Open Graph et l'URL canonique exigent des
adresses ABSOLUES ; elles viennent de `HM_SITE_URL` (variable d'environnement Cloudflare
Pages), avec pour repli le domaine de production lui-même. Un test injecte une
adresse différente du repli et vérifie que tout suit — c'est ce qui empêche une URL de se
figer dans le code. Une adresse fausse ne casse aucune page : elle casse silencieusement
l'aperçu au partage et le référencement.

**La page `/mentions-legales` existe depuis le 2026-09-03, et elle est hors barre
latérale.** `nav: false` dans `site.config.js` : servie, indexée, présente au sitemap, mais
absente de la navigation de contenu — on cherche des mentions légales en pied de page, et
`FOOTER` (dans `observablehq.config.js`) porte le lien. Comme l'accueil et À propos, elle
est **entièrement statique** : une page qui engage l'éditeur ne doit pas dépendre d'un
runtime pour exister.

Ce qu'elle a corrigé au passage, et qui comptait plus que la page elle-même :

* **L'encart du formulaire affirmait que les messages n'étaient « ni transmis à qui que ce
  soit ».** Faux : ils transitent par Cloudflare (qui exécute la fonction) et par Resend
  (qui achemine le courriel), tous deux aux États-Unis. Sur un site dont tout l'argument est
  « je dis exactement ce que je fais », c'était la phrase la plus coûteuse du dépôt. Les
  deux sous-traitants sont désormais nommés, sur la page ET sous le formulaire.
* **Toutes les sources n'étaient pas sous Licence ouverte / Etalab.** Les séries de la BCE
  relèvent de ses propres conditions. Corrigé dans le pied de page, sur À propos et sur la
  page de mentions légales.
* **Le chapeau de « Données & Sources » promettait un état de fraîcheur série par série que
  la page n'a jamais porté** — le tableau vit sur À propos, où `sources_table.py` réécrit
  ses dates. Le chapeau y renvoie maintenant. On ne duplique PAS le tableau : deux tableaux
  de fraîcheur finiraient par ne plus dire la même date.

⚠️ **Les coordonnées de l'hébergeur sont la seule information de ce dépôt que rien ne peut
vérifier automatiquement.** Elles sont recopiées à la main depuis Cloudflare et signalées
comme telles par un commentaire en tête de la page. À revérifier si Cloudflare déménage.

**Pas de `seoTitle` sur cette page, et c'est mesuré :** le gabarit ajoute déjà
« | Baromètre du Logement » à `og:title`, si bien qu'un `seoTitle` reprenant le nom du site
le sortait DEUX FOIS. Un `seoTitle` ne se justifie que quand le libellé de navigation est
muet hors contexte — c'est le cas d'« À propos », pas de « Mentions légales ».

**Le dépôt porte un `LICENSE` MIT depuis le 2026-09-03.** Il n'en avait aucun, alors que la
vignette de partage et la description de l'auteur annonçaient « code ouvert » : un dépôt
public sans licence est juridiquement « tous droits réservés », donc la mention était
inexacte sur la surface vue par le plus de monde. La licence couvre le **code** ; les
données restent sous les conditions de leurs producteurs, et les textes rédigés du site
restent à leur auteur — la page de mentions légales le dit explicitement.

**Le formulaire de contact est le SEUL code serveur du site.**
`web/observable/functions/api/contact.js` est une Cloudflare Pages Function, exécutée
parce qu'elle est dans `functions/` à la racine du projet Pages — tout le reste de `dist/`
est servi par un CDN, sans processus derrière. Ce n'est pas l'API Flask de `api/` (qui
expose des calculs et n'est pas hébergée) : cette fonction ne calcule rien, elle valide
quatre champs et relaie vers Resend. Ne pas fusionner les deux.

**L'adresse de destination ne doit JAMAIS entrer dans le dépôt.** Il est public : une
adresse personnelle dans un fichier versionné est moissonnée exactement comme un
`mailto:`. Elle vient de `CONTACT_TO` (variable d'environnement Cloudflare), avec
`RESEND_API_KEY` ; sans l'une des deux la route répond **503** et la page le dit, plutôt
que de remercier sans rien envoyer. C'est aussi pourquoi la page porte un formulaire et
non un lien courriel. Les trois variables sont documentées dans `web/README.md`.

**Le formulaire est du HTML statique, le bloc ```js ne fait que le brancher.** Même
raison que pour le reste de la page — les robots d'aperçu ne l'exécutent pas — mais
surtout : si ce script échoue, le visiteur voit encore les champs et la mention
`<noscript>` au lieu d'un trou. La route n'existe pas sous `npm run dev` (les Pages
Functions ne tournent que chez Cloudflare ou sous `wrangler pages dev`), donc un envoi
depuis la préversion affiche « l'envoi a échoué en route » : c'est attendu.

**L'anti-spam est un pot de miel plus un délai, sans service tiers ni énigme imposée** (un
test que l'humain doit résoudre écarte aussi des humains). Le champ caché l'est **hors
écran**, jamais par `display:none` que les robots savent sauter ; et la page transmet la
**durée** écoulée depuis son chargement, pas l'heure de celui-ci — confronter l'horloge du
visiteur à celle du serveur jetterait en silence les messages de toute machine mal réglée.

**`scripts/postbuild.mjs` pose ce qu'`observable build` ne pose pas** : `lang="fr"` sur un
`<html>` que le framework écrit NU (WCAG 3.1.1, aucun réglage offert), un lien d'évitement,
`favicon.svg`, `sitemap.xml` et `robots.txt`. Il est **idempotent** et prend son répertoire
de sortie en argument (les tests le lancent sur un `dist/` jetable). Réécrire du HTML après
coup n'est pas élégant : c'est la seule prise disponible tant que le framework n'expose pas
ces réglages.

**La vignette `assets/og-image.png` est committée, pas construite.** Cloudflare ne
construit que du Node et la produire demande un navigateur ; `npm run og-image` la
régénère à la main (Playwright, hors dépendances du site). Elle vit hors de `src/` parce
que les fichiers que le framework copie reçoivent un nom haché, incompatible avec l'URL
absolue qu'annonce `og:image`.

**La fenêtre du momentum dépend de la SÉRIE, pas du goût (2026-08-26).** La Synthèse
publiait pour ses trois séries le même « X % sur les 3 derniers mois vs les mêmes mois
n-1 ». C'est le bon outil sur une série brute et le mauvais sur les deux autres.

SIT@DEL est chargée en `NAT_SERIES == "CVS-CJO"` ([data_manager.py:289](data_manager.py:289)) :
elle est DÉJÀ corrigée des variations saisonnières et des jours ouvrables. Or comparer aux
mêmes mois de l'an dernier n'a qu'une raison d'être — neutraliser la saisonnalité. Sur une
série déjà corrigée, la comparaison ne neutralise rien et importe gratuitement une base
vieille de douze mois, dont le bruit devient tout le signal. Mesuré sur les mises en
chantier à juin 2026 : l'indicateur affichait **+28,4 %** (dont ~8 points dus au seul creux
d'avril-juin 2025, base 6 % sous la moyenne de l'année) et venait de perdre **13,8 points
en un mois** — la sortie du pic de mars 2026 de la fenêtre — pendant que la tendance
12 mois bougeait de 0,3 point. La même série lue **séquentiellement** disait **−2,0 %** :
le rythme avait cessé de monter. La page publiait un gros chiffre vert au moment exact où
la dynamique se retournait.

L'IGEDD est l'inverse : reconstruite en différenciant un cumul 12 mois, ses flux mensuels
sont très bruités — le séquentiel y saute de **10 points par mois** en moyenne (contre 1,6
pour le cumul 12 mois). Sa lecture honnête reste le niveau 12 mois, complété par
`ana.plateau_months`, qui dit depuis quand ce niveau ne bouge plus : « +5,2 % sur un an »
décrivait une croissance **arrêtée depuis décembre 2025**, ce qu'un taux annuel à base
basse ne peut pas dire.

D'où deux régimes, portés par `ana.ADJUSTED_SEQUENTIAL` / `ana.RAW_TWELVE_MONTHS` et
`ana.headline_momentum`. **Le choix vit dans `analysis.py` et non dans les surfaces**,
précisément pour qu'`app.py` et `web_export.py` ne puissent pas en retenir un chacune.
`momentum_metrics` renvoie désormais aussi `last3_seq` ; `last3_yoy` reste calculée (les
onglets Neuf/Ancien l'affichent encore dans `_yoy_kpi`) mais n'est plus publiée par la
Synthèse. Chaque carte porte les DEUX horizons — momentum, puis tendance 12 mois : publier
l'un sans l'autre laisse croire qu'un retournement de trimestre efface une année.

**Le pilier « Neuf » ne moyenne plus ses deux étages, et c'est le point porteur.** La règle
précédente faisait `(permis + chantiers) / 2` sur deux taux de croissance de séries
d'ampleurs différentes. Au-delà de l'objection arithmétique, elle DÉTRUISAIT l'information
utile : les permis sont l'amont (ce qui alimente les chantiers 12 à 18 mois plus tard), les
mises en chantier l'aval (ce qui consomme des matériaux aujourd'hui). En juin 2026 la
moyenne rendait « +9,7 % → 🟢 en reprise » là où les permis reculaient de 9,8 % et les
chantiers de 2,0 %. `ana.pillar_neuf` nomme la divergence (« amont en repli ») et la
`kind` alimente la puce « à retenir », seul endroit où le mécanisme — l'aval tourne sur le
stock d'autorisations déjà délivrées — peut être écrit en toutes lettres. Corollaire tenu
dans la foulée : la puce « Demande second œuvre » lit l'**amont** pour son horizon 12-18
mois, plus le statut agrégé — sinon l'aval, qui décrit le présent, masque le signal du
futur.

`ana.SEQ_TOL = 2.0` est plus large que le ±1 des taux annuels, et pour une raison mesurée :
le 3 mois séquentiel saute de 5,2 pt par mois sur les permis et de 3,5 pt sur les chantiers.
À ±1 la pastille changerait de couleur au bruit. Cinq tests de `tests/test_logic.py`
verrouillent l'ensemble, dont une **contre-épreuve** explicite : amont −10, aval +30 (la
moyenne dirait « up ») doit rendre `amont_repli` et jamais `up`.

**Le chapeau statique de la Synthèse porte la méthode, donc il devait bouger aussi.** Il
annonçait « les trois derniers mois comparés à la même période un an plus tôt » — devenu
faux. Comme tout chapeau du site il reste sans aucun chiffre (rien ne le régénère) ; il
décrit les deux horizons, les deux régimes et le refus de moyenner, en toutes lettres.

**Une carte porte le momentum ET l'altitude, sur deux lignes séparées (2026-08-26).**
Corriger la fenêtre du momentum a rendu la pente juste et laissé le niveau muet — or les
deux mènent à des décisions différentes. `ana.level_context` situe le cumul 12 mois par
rapport à une décennie de marché ordinaire et par rapport à toute son histoire. Mesuré :
les mises en chantier sont **23 % sous la normale 2010-19** et **plus basses que 91 % des
mois depuis 2000** (9ᵉ percentile — 29 mois sur 307 seulement ont fait moins bien ;
annualisé, ce serait la 3ᵉ pire année sur 26). La même carte annonce « tendance 12 mois
+16,7 % ». Les deux sont vrais : c'est un rebond de creux, pas une reprise, et seul le
second fait dimensionne un outil industriel. À l'inverse, les ventes anciennes sont **17 %
AU-DESSUS** de cette normale alors que leur pastille est orange — le code couleur porte le
momentum, la seconde ligne porte le niveau, et il fallait les deux.

`ana.LEVEL_REF_YEARS = ("2010", "2019")` est **choisi, pas trouvé** : exclut 2004-2007 (la
bulle de crédit, dont le pic mettrait une barre que le marché n'a jamais retrouvée) et
l'après-2020 (Covid puis choc de taux, c'est-à-dire l'anomalie qu'on veut mesurer). Les
deux lignes restent SÉPARÉES à l'affichage (`sub` et `level` dans le JSON, deux
`.hm-card-sub` sur le front, deux `st.caption` dans `app.py`) : les fondre les mettrait
sur le même plan alors qu'elles répondent à deux questions.

**Le bloc « Perspective » publie la prévision DU SITE, plus la cible d'un tiers.** Il
affichait « ventes 12 m vs cible BPCE 2026 » : le même 954 k que la carte d'activité, en
**vert** parce qu'il dépasse la cible d'une banque, à un écran de la même valeur en
**orange**. Un seul nombre, deux jugements. Et « infléchissement attendu » était une chaîne
codée en dur, déclenchée par le simple dépassement du seuil, adossée à aucune prévision —
elle coïncidait avec le modèle par hasard. La carte porte désormais la projection à six
mois, sa fourchette et son taux de bon sens mesuré ; le titre du bloc est construit depuis
les CHAMPS du verdict, jamais par découpe de sa phrase (`sentence` est faite pour être lue,
sa forme peut changer). Repli sur la comparaison BPCE si le modèle n'est pas calibrable :
le bloc ne reste jamais vide.

`_shared_verdict` mémoïse `_verdict` pour la durée du process, parce que **deux pages en
ont maintenant besoin** — la Synthèse et « Prévision & Scénarios ». Le recalculer de chaque
côté rejouerait l'ajustement complet pour aboutir au même nombre, et surtout rien ne
garantirait qu'il le reste. Preuve que la mémoïsation est neutre : `previsions.json` est
resté **inchangé** au passage de `_verdict(payload["projection"], con)` à
`_shared_verdict(con)`.

**L'ECLN aussi est CVS-CJO, et elle a suivi.** Le premier correctif n'avait traité que
SIT@DEL et laissé la carte ECLN en « vs même trimestre un an plus tôt » — le défaut exact
qu'on venait de retirer, sur une série de même nature. Elle se lit maintenant d'un
trimestre au précédent (−4,8 % contre −2,1 % publié), avec la tendance sur quatre
trimestres dans le rôle du cumul 12 mois. **Trois séries corrigées des variations
saisonnières sur le site : permis, mises en chantier, ECLN. Aucune ne doit être comparée à
n-1.**

**Ce qui n'a délibérément PAS été mirroré dans `app.py` : le verdict du modèle.** Les
points « niveau » et « ECLN » y sont (helpers purs, aucun risque) ; la carte de projection
non, et la Synthèse d'`app.py` garde sa carte BPCE. Raison : `app.py` n'importe pas
`api.engine`, et l'y importer ajouterait un second moteur de prévision dans un process
Streamlit multi-sessions — exactement la surface de concurrence que l'invariant « une
requête = un curseur » documente comme ayant déjà produit un bug de production. **Défaut
préexistant découvert au passage, à traiter à part** : l'onglet Prévision d'`app.py` appelle
`fc.forecast_path(...)` **sans `anchor` ni `band`**, là où `api.engine.projection()` passe
les deux. `app.py` publie donc déjà une projection non recalée et à bande constante, c'est-
à-dire des chiffres différents de ceux du site. Ce n'est pas une régression introduite ici,
mais c'est la vraie raison pour laquelle brancher le verdict sur `app.py` demande une passe
dédiée : il faudrait d'abord aligner son moteur.

**Les blocs de la Synthèse sont rangés par HORIZON, plus par source (2026-08-26).**
« Activité / Financement / Perspective » regroupait ce qui vient du même fichier — le plan
mental du producteur. Un lecteur qui décide va du présent vers l'avenir, d'où quatre blocs
dans cet ordre, sur les deux surfaces :

| Bloc | Ce qu'il répond | Cartes |
|---|---|---|
| Aujourd'hui — ce qui se construit et se vend | ce qui consomme des matériaux maintenant | chantiers, ventes anciennes, **stock neuf à vendre** |
| Le carnet — ce qui est déjà autorisé, 12-18 mois | ce qui est engagé | permis, **taux de transformation**, réservations ECLN |
| Ce qui pilote la suite | les entrées du modèle | taux, demande de crédit, accessibilité |
| Où va le marché | la sortie du modèle | projection, rénovation, échéance aides |

Les conditions de financement passent **juste avant** la projection : ce sont ses entrées,
on lit les causes avant le résultat.

**Les deux cartes ajoutées sont les deux ponts qui manquaient**, et toutes deux existaient
déjà ailleurs sur le site :

* **Taux de transformation permis → chantiers**, 78,0 % contre 84,8 % de moyenne depuis
  2000. Sans lui, « 376 k permis » se lit comme 376 k chantiers à venir. À taux habituel
  les permis des douze derniers mois donneraient **319 k chantiers, soit 25 794 logements
  de plus qu'aujourd'hui**. Il ne prévoit rien (voir `NEUF_GATE` : permis → chantiers a été
  mesuré puis réfuté), il décrit ce que les promoteurs font de leurs autorisations.
  `_taux_transformation` est **partagée** par `build_synthese` et `_transformation` : deux
  calculs séparés du même pont finiraient par ne plus tomber sur la même valeur.
* **Stock de logements neufs à vendre**, 124 027, et surtout **22 mois pour l'écouler
  contre 15 en moyenne — 53 % de temps de plus**. ⚠️ `DelaiEcoulement` est publié en
  **TRIMESTRES** : 7,5 se lit 22 mois, pas 7,5. J'ai fait l'erreur en cours de session et
  elle change tout le diagnostic (sept mois de stock est sain, vingt-deux ne l'est pas) —
  les deux surfaces multiplient donc explicitement par 3, avec le commentaire qui le dit.
  Cette carte se lit **à l'envers des autres** : un stock qui s'écoule lentement est ce qui
  FAIT reculer les mises en vente, donc les chantiers de demain. Son statut vient du délai
  comparé à sa moyenne longue, jamais de la variation du stock.

**Le chapeau de la Synthèse est passé de ~350 à ~95 mots.** Il avait absorbé, correctif
après correctif, toute la justification méthodologique — deux régimes de momentum, le refus
de moyenner, le niveau, la projection. C'est le bon contenu au mauvais endroit : un
dirigeant ne lit pas quatre paragraphes de méthode avant de voir un chiffre. Tout est
conservé dans `how_to_read`, derrière le repli « Comment lire cette page ». Le seuil de
`test_web_structure.py` (≥ 40 mots statiques) reste largement tenu. Conséquence à ne pas
oublier : `how_to_read` est une interpolation depuis le JSON, donc **invisible aux robots**
— raccourcir le chapeau réduit réellement le texte indexé, et c'est un arbitrage assumé en
faveur du lecteur.

**Les puces « à retenir » sont le niveau de lecture le plus CHER de la page, et elles
avaient pris du retard.** Trois pastilles pour un coup d'œil, quatre puces pour trente
secondes, douze cartes pour le détail : un dirigeant lit les deux premiers niveaux et ne
descend au troisième que si quelque chose l'accroche. Or le générateur de puces ne lisait
que neuf variables, toutes antérieures aux correctifs — **quatre familles de faits
n'atteignaient pas le niveau 2** : le stock (22 mois), le taux de transformation
(25 794 chantiers manquants), les niveaux (23 % sous la normale) et la projection (−4 %).
La puce vedette disait « la maison individuelle pure : +8,3 % », vrai mais secondaire, et
taisait les deux ans de stock invendu.

Les puces suivent désormais les quatre blocs. Deux points de méthode à tenir :

* **La puce 1 sépare l'ancien du neuf** au lieu de les fondre : ils n'alimentent pas les
  mêmes lignes de produits, et ils ne disent pas la même chose — l'ancien est haut mais
  figé, le neuf est bas et sous stock. Son statut vient des deux VOLUMES du présent, pas
  du stock : celui-ci est un avertissement à l'intérieur de la puce, pas de quoi peindre
  tout le présent en rouge.
* **Chaque moitié tient en une phrase.** Les puces sont passées de 133 à 169 mots pour
  quatre familles de faits en plus ; une première version en faisait 209 et annulait la
  marche entre le résumé et le détail. Ce qui reste sur les cartes : le taux annuel, le
  percentile, l'explication du plateau, la fourchette de la projection.

**Un chiffre juste peut dire l'inverse de ce qu'il veut dire.** La carte du taux de
transformation annonçait « les permis donneraient 319 k chantiers, soit 25 794 logements
**de plus** qu'aujourd'hui ». Arithmétiquement exact, et lu comme une bonne nouvelle :
l'œil accroche « de plus » et comprend croissance, alors que le fait est un MANQUE causé
par un taux de conversion dégradé. Elle énonce maintenant le déficit dans le bon ordre —
« au taux habituel, les permis auraient donné 319 k chantiers **au lieu de** 293 k :
25 794 manquent à l'appel ». À vérifier sur tout écart publié : le signe arithmétique et
le signe ressenti doivent pointer dans le même sens.

**Un contrefactuel n'a pas sa place dans une puce, et la référence du taux de conversion
était contaminée (2026-08-26).** La puce 2 portait « 25 794 manquent à l'appel ». Trois
défauts, à ce niveau de lecture :

1. c'est **la seule quantité des puces qui ne s'est jamais produite** — tout le reste est
   observé, et le lecteur ne fait pas la différence à la vitesse d'une puce ;
2. **précision fantaisiste** : l'écart-type du taux de conversion vaut 4,9 points, ce qui
   déplace l'écart de **±18 328 logements**. Cinq chiffres significatifs sur une grandeur
   connue au millier près ;
3. **le nombre dépend de la fenêtre de référence** — 25 794 / 27 684 / 29 963 selon
   qu'on prend 2000-2026, 2010-19 ou 2001-2022 — et ça ne se voit pas.

La puce ne porte donc plus que **les deux taux** (« seulement 78 % des permis deviennent
des chantiers, contre 85 % dans les années 2010 »). C'est la RUPTURE qui parle, et elle
est franche : le taux tenait entre **85,0 et 87,7 %** sur les quatre sous-périodes de 2001
à 2022, crise de 2008 comprise, avant de tomber à **77,8 %** sur 2023-2026. Le contrefactuel
reste sur la CARTE, où un lecteur descendu jusque-là a le temps de le lire comme tel —
arrondi au millier (`_arrondi_millier`) et avec sa fenêtre nommée.

**Correctif de fond dans la foulée : la référence du taux de conversion est passée de
« moyenne depuis 2000 » (84,8 %) à `ana.LEVEL_REF_YEARS` (85,3 %).** L'ancienne englobait
la rupture de 2023-2026 qu'on cherche précisément à mesurer : **l'anomalie diluait sa
propre référence** et se faisait paraître plus petite. C'est exactement la faute que
`LEVEL_REF_YEARS` a été écrite pour éviter côté niveaux. J'avais d'abord classé cette
double convention « cosmétique, 0,5 point » — vrai sur le nombre, faux sur la méthode.

⚠️ La page « Marché du neuf » garde, elle, `TR.moyenne` = moyenne sur tout l'historique :
c'est légitime là-bas (une ligne de moyenne tracée sur le graphique de toute la série,
labellisée comme telle) et ce n'est pas la même question qu'un contrefactuel. **Les deux
chiffres coexistent donc, mais chacun NOMME sa fenêtre** — « en moyenne sur 2010-19 » d'un
côté, « moyenne de long terme » de l'autre. Ne jamais publier l'un des deux sans sa
fenêtre : c'est ce qui rend la coexistence honnête plutôt qu'incohérente.

**Règle générale sortie de là : le signe arithmétique et le signe RESSENTI doivent pointer
dans le même sens.** Aucun test ne l'attrape. Et sa contrepartie : ne pas retourner une
formulation juste pour frapper plus fort — dire « 22 % des permis ne sortent pas de terre
contre 14 % avant » (+57 % en relatif) plutôt que « 78 % contre 85 % » (−9 %) décrit le
même fait et double l'impression. C'est un choix rhétorique, il revient à l'auteur du
site, pas au générateur.

**Divergence assumée sur la puce 4.** Le site y publie la projection (« ventes anciennes
projetées en recul d'environ 4 % d'ici décembre 2026 ») ; `app.py` retombe sur l'état des
transactions, faute de verdict — même raison que pour sa carte de Perspective, documentée
plus haut. Le code a **une seule forme** (le second membre prend le verdict s'il existe,
sinon le repli), c'est la donnée qui manque d'un côté, pas la logique.

**La SURFACE est dans l'entrepôt depuis le 2026-08-31, pas encore publiée (lot A).**
`data_manager.py` ne parsait que `LOG_AUT` / `LOG_COM` ; il rend désormais aussi
`SurfacePermis` / `SurfaceChantiers` (ex-`SDP_AUT` / `SDP_COM`, surface de plancher en m²).
Or les matériaux suivent les m², pas le nombre de logements : à juin 2026, 293 412 logements
commencés pour **22,3 M m²**, soit **−31 % vs la moyenne 2010-19 en surface contre −23 % en
logements**.

**L'explication écrite ici était FAUSSE, et la mesure l'a corrigée.** Ce fichier attribuait
les huit points d'écart au logement moyen qui rétrécit (85,2 → 76,1 m²). C'est marginal.
Décomposition de la baisse des surfaces commencées : **−23,3 pt de VOLUME, −5,5 pt de MIX,
−2,8 pt de TAILLE**. Les deux tiers de l'écart invisible sont un effet de COMPOSITION —
l'individuel pur (121 m²/logt) est passé de 33,1 % à 25,0 % des chantiers pendant que les
résidences (47 m²/logt) passaient de 6,7 % à 14,7 %. La preuve tient en un contraste : à
type figé l'écart m²/logements ne dépasse jamais 3,8 pt (individuel pur −42,2 % en logements
contre −45,7 % en m²), alors qu'agrégé il atteint 7,9 pt. **Un écart agrégé plus grand que
tous ses écarts par composante EST la signature d'un effet de mix** — le vérifier coûte une
ligne et évite d'écrire la mauvaise cause.

⚠️ **Les séries CVS-CJO de surface ne sont PAS additives ; celles de compte le sont.** Sur
les 318 mois communs, la somme des 4 types reproduit exactement le « Tous Logements » publié
pour `LOG_AUT`/`LOG_COM` (0,00 %), mais s'en écarte de −0,16 % (`SDP_AUT`) et **−0,81 %**
(`SDP_COM`) en cumul 12 mois, et jusqu'à **11 % sur un mois isolé** : le SDES désaisonnalise
l'agrégat de surface indépendamment de ses composantes. L'entrepôt garde la SOMME DES 4
TYPES, comme pour les comptes — c'est ce qui rend le total cohérent avec les ventilations
individuel/collectif publiées à côté. Conséquence : nos m² sont ~0,8 % sous le chiffre que le
SDES affiche pour la France entière, et ce n'est pas un bug. Documenté au point de parse.

**Ce que le lot A n'a PAS coûté, et pourquoi.** `queries.py` n'a pas bougé d'une ligne :
`q.monthly()` prend des colonnes arbitraires, donc `q.monthly(con, "sitadel",
["SurfaceChantiers"], (12,))` a marché dès que le Parquet a porté la colonne. `read_frames()`
rend toujours SIX frames — aucun déballage positionnel touché. Les seuls fichiers modifiés
sont le parse, le contrat pandera, `analysis.aggregate_sitadel` (qui somme désormais les
colonnes PRÉSENTES et non une liste figée, puisqu'elle est l'implémentation de référence des
tests de parité), et deux fixtures de test — dont `tests/test_housing_data.py`, qui casse dès
qu'une colonne déclarée manque, ce qui est précisément le rôle du contrat.

**Preuve que le lot est inerte côté publication** : `python web/export/web_export.py` annonce
toujours `0/7` et `0/102`. Aucune surface ne lit encore les m² — les publier est le lot B, qui
doit porter l'effet de mix et non le seul total de m².

**Reste au backlog : le TERTIAIRE (lot C).** `Données mensuelles nationales - Locaux` (DiDo
`375988c5-9886-4cdc-9c09-1594d4ec27c4`, licence ouverte, **CVS-CJO**, 2013-01 → 2026-07) est
le jumeau exact du fichier logements, même API que `build_sitadel`. Il n'est pas marginal :
**20,98 M m² commencés sur 12 mois contre 22,50 pour les logements — 51 % de la surface
adressable, que le site ne voit pas**. Il ne bouge pas comme le logement (−15,5 % vs 2013-19
contre −31 %) et il se scinde : entrepôt **+12,0 %**, bureau **−33,1 %**, industrie −13,3 %
en chantiers mais **+34,5 % en autorisations**. Deux pièges : ne PAS l'ajouter au tuple de
`read_frames()` (le piège du retrait de `revenue` — `web_export.py` déballe par position,
`forecast_archive.py` lit l'index `[2]`), le lire par SQL uniquement ; et la série démarre en
**2013**, donc `ana.LEVEL_REF_YEARS = ("2010","2019")` ne s'y applique pas — chaque chiffre
doit nommer sa fenêtre, comme le taux de transformation le fait déjà.

**Les correctifs de la Synthèse ont été propagés aux deux pages de marché (2026-08-27).**
Ils y étaient restés absents, et c'était le pire endroit pour ça : le **+28,4 %** qui a
motivé toute la révision de la Synthèse était **toujours publié en carte de tête de
« Marché du neuf »**, c'est-à-dire sur la page qu'on ouvre pour zoomer. Trois choses ont
changé sur les deux pages, via `_yoy_kpi` :

* **momentum selon le régime** (`ana.headline_momentum`) — séquentiel sur SIT@DEL et ECLN,
  12 mois sur l'IGEDD, complété par le plateau ;
* **le sous-titre « Mensuel : X (Y % YoY) » perd son YoY.** Sur ces séries CVS il saute de
  **11,2 points par mois** sur les permis et **9,0** sur les chantiers — six dernières
  valeurs des chantiers : `+21 +19 +49 +32 +46 +12`. Du bruit en carte de tête. Le NIVEAU
  du dernier mois reste, c'est un fait ;
* **une ligne de NIVEAU** sur chaque KPI, y compris les 15 sous-ensembles de
  `kpis_by_type`.

**La section « Individuel vs Collectif » est celle où la correction change le plus une
décision.** Son chapeau désigne l'individuel comme « le driver de volume le plus direct »
d'un fabricant de second œuvre, et la page l'affichait à **+40,0 %**. Les deux lectures
s'inversent :

| Mises en chantier | ancien affichage (3 m vs n-1) | séquentiel | niveau vs 2010-19 |
|---|---|---|---|
| Maison individuelle pure | +40,0 % | +8,3 % | **−42 % · 7ᵉ centile** |
| Individuel total | +32,9 % | +7,1 % | −37 % · 8ᵉ centile |
| Collectif | +25,8 % | **−6,9 %** | −12 % · 36ᵉ centile |

La croissance la plus forte est sur le segment le plus effondré (rebond de plancher), et
le segment le moins dégradé est celui qui vient de se retourner. Chaque carte porte donc
ses deux lignes, et le chapeau de la section dit que c'est l'écart entre elles qui décide
d'un arbitrage de lignes de produits.

**« 📅 Comparaison Mensuelle par Année » a quitté le socle des jumelles et la page du
neuf.** Elle ne voulait pas dire la même chose des deux côtés — mesuré sur 2015-2026 :

| série | amplitude saisonnière résiduelle |
|---|---|
| Permis (CVS-CJO) | 6,9 % |
| Chantiers (CVS-CJO) | 7,8 % |
| Ventes anciennes (brut) | **38,6 %** |

Sur l'ancien, comparer juin à juin neutralise une vraie saisonnalité : le graphique fait
son travail. Sur le neuf, il comparait des mois **déjà désaisonnalisés** — donc du bruit,
en invitant à lire une saisonnalité que la source a déjà retirée. `SOCLE` dans
`tests/test_web_structure.py` passe donc à **deux** sections, le renvoi jumeau
correspondant disparaît des deux côtés, et le chapeau de la section côté ancien explique
pourquoi elle n'a pas de jumelle. **Le socle garantit la symétrie de FORME, pas celle du
sens : quand les deux divergent, c'est le sens qui gagne.** Le payload `monthly` de
`neuf.json` est parti avec la section (318 lignes de données mortes), ainsi que les
imports `monthlyByYear` / `MONTHS_FULL` / `MONTHS_SHORT` de `neuf.md`.

**La page de DÉTAIL ne doit jamais en dire moins que la page de survol.** Le délai
d'écoulement ECLN était affiché « 22 mois » tout court sur « Marché du neuf » pendant que
la Synthèse disait déjà « 22 mois · 15 en moyenne — 53 % de temps de plus ». Les quatre
KPI ECLN portent désormais leur momentum séquentiel, et le délai sa référence longue.

**`kpiCard` (`components/hm.js`) rend ses sous-lignes en `<ul>` dès qu'il y en a DEUX**,
comme les cartes de la Synthèse — empilées en `<div>` nues, deux phrases longues qui
wrappent toutes les deux deviennent indiscernables. Une seule sous-ligne reste une `<div>` :
une puce isolée ne sépare rien.

**Ce que l'ancien reste incapable de dire, et c'est structurel.** Pour un industriel des
matériaux, le marché de l'ancien n'est pas un débouché : c'est censé être le signal amont
de la **rénovation**, qui n'a pas de page (elle est un bloc de « Environnement &
Financement »). Or le pont a été mesuré le 2026-08-27 et il ne tient pas : la corrélation
entre la croissance 12 mois des transactions et le solde d'opinion rénovation monte de
+0,16 à +0,25 entre 0 et 18 mois de décalage puis redescend — **plate, faible, sans pic**,
le profil même qui a fait réfuter permis → chantiers. ⚠️ Caveat qui interdit d'en faire une
réfutation publiée : la série rénovation est un **solde d'opinion**, pas un volume, donc le
test est faible par construction. Il ne montre pas que le lien n'existe pas, il montre
qu'on ne sait pas le voir avec ce qu'on a.

**Le texte statique ne doit porter ni chiffre NI ÉTAT (2026-08-27).** La règle « aucun
chiffre dans un chapeau » était connue ; il lui manquait sa moitié. Un chapeau peut geler
le présent **sans écrire un seul nombre** — et c'est plus difficile à repérer, puisqu'il n'y
a rien à `grep`. Deux cas trouvés en auditant les trois onglets, tous deux sur `neuf.md` :

* le chapeau de « Individuel vs Collectif » disait « l'individuel pur remonte vite depuis un
  plancher historique ; le collectif [...] son rythme des trois derniers mois s'est
  retourné ». Vrai en août 2026, faux dès que le collectif repart — et la page aurait alors
  affirmé le contraire de ses propres cartes, qui sont régénérées ;
* le chapeau ECLN disait « le délai d'écoulement — **proche de deux ans** — » : un chiffre
  écrit en toutes lettres, donc figé au jour où il a été tapé.

Les deux énoncent désormais le **mécanisme** (« une croissance forte sur douze mois décrit
parfois un rebond depuis un plancher », « le temps qu'il faudrait pour vendre le stock au
rythme actuel ») et laissent la valeur aux cartes. **Test à faire avant d'écrire une phrase
statique : serait-elle encore vraie dans un an ?** Si la réponse dépend des données, la
phrase appartient au générateur, pas au Markdown.

**Ce qui est régénéré, et ce qui ne l'est pas.** Le workflow hebdo enchaîne
`fetch_new_sources.py` → `forecast_archive.py --record` → `web_export.py` → commit. Donc :

| | régénéré chaque semaine | à maintenir à la main |
|---|---|---|
| Valeurs, momentum, niveaux, plateau, pastilles, puces « à retenir », titres de blocs (verdict compris), cartes ECLN, taux de transformation, graphiques | ✅ | |
| Chapeaux de page et de section, `how_to_read` (chaînes littérales dans `web_export.py`) | | ⚠️ |
| `NEUF_GATE`, `REFUTATIONS`, `BENCHMARK_FNAIM`, `BENCHMARK_TAUX`, `BPCE_*`, `actualites.NEWS_ITEMS` + `MAJ` | | ⚠️ **datés exprès** |

La troisième ligne est un choix documenté (résultats de méthode, relevés externes), pas un
oubli — mais elle vieillit : `actualites.MAJ` avait **six semaines de retard** au moment de
cet audit, et sept au 2026-09-02. La deuxième ligne, elle, n'a toujours aucune garde.

**La troisième en a une depuis le 2026-09-03**, dans `tests/test_actualites.py` :
`test_la_veille_n_est_pas_perimee` échoue au-delà de `MAJ_MAX_JOURS = 120`, et
`test_il_reste_une_echeance_a_venir` refuse une veille dont tous les jalons sont passés.
Ces deux tests échouent **par le seul passage du temps** — inhabituel, et assumé : c'est
précisément le mode de panne qu'on veut attraper, et rien d'autre ne peut le signaler. Le
second est la contrepartie du correctif du filtre : depuis qu'il se compare au jour courant,
une veille entièrement échue ne produit plus de carte du tout, sans erreur ni trou visible.

**`MAJ` n'est plus l'horloge des échéances (corrigé le 2026-09-02).** Le filtre des jalons
comparait à `actu.MAJ` — la date de dernière RELECTURE de la veille — et non au jour de la
publication. Conséquence mécanique : toute échéance tombant entre les deux restait annoncée
comme « prochaine » alors qu'elle était passée. Constaté en publiant le 2026-09-02, avec
« Prochaine échéance : 09/2026 — suppression des forfaits monogestes », datée du 1ᵉʳ. Le
site publiait donc du passé au futur, sur la seule carte de la Synthèse qui regarde devant.

`web_export._jalons_a_venir` porte désormais le filtre pour les deux surfaces qu'il
alimente (Synthèse et Actualités), et `app.py` a le même dans `_AUJOURDHUI` — les deux
doivent dire la même date, c'est la règle habituelle des surfaces jumelles. **`MAJ` reste
inchangée et reste affichée** : elle dit quand un humain a relu la veille, ce qui est une
information réelle et distincte ; elle n'avait simplement pas à servir d'horloge. Dans la
foulée, le chronogramme d'`app.py` traçait sa ligne sur `MAJ` en l'annotant
« Aujourd'hui », pendant que sa propre légende disait « date de la dernière revue » — la
ligne reste où elle est, l'annotation dit maintenant « Dernière revue ».

**Neuf et ancien sont des pages JUMELLES : trois sections communes, même intitulé, même
ordre.** « 🔑 Chiffres Clés », « 📊 Courbes d'évolution du marché », « 📅 Comparaison
Mensuelle par Année » ouvrent les deux pages ; chacune ajoute ensuite ce qui lui est propre
(individuel/collectif et ECLN d'un côté, prix et accessibilité de l'autre). C'est ce socle
qui permet d'apprendre la page une fois et de la relire de l'autre côté — « Dynamique
Individuel vs Collectif » s'intercalait au milieu et a été déplacé APRÈS pour le rétablir.
Chaque section du socle porte un renvoi vers sa jumelle (`.hm-shortcuts--twin`), et les
deux ancres coïncident parce que les deux titres coïncident.

Rien dans le build ne protège cette symétrie : renommer une section d'un seul côté casse
l'ancre visée d'en face **sans faire échouer le build** — la validation de liens
d'Observable Framework ne regarde pas les fragments. D'où `tests/test_web_structure.py`,
qui vérifie le socle, son ordre, les renvois et l'existence des ancres visées, en pur
Python (ni Node ni build requis).

**Le sommaire de page (`toc`) est construit AU BUILD à partir des `<h2>` du Markdown.** Un
titre posé par ``display(html`<h2>…`)`` n'y figure JAMAIS : c'est pourquoi les sections
conditionnelles de `macro.md` portent un titre Markdown statique et affichent un encart
« série absente » plutôt que rien — un titre suivi de vide se lit comme une panne. Le
défaut reste `toc: false` dans la config, chaque page l'active dans son front-matter, et
l'accueil s'en abstient délibérément (page d'atterrissage, dont « Les huit pages » EST déjà
la navigation). Un test refuse qu'une page ait des sections sans sommaire, ou l'inverse.

**Le sommaire ne s'affiche qu'à partir de 1320 px, et c'est un correctif, pas un réglage.**
Le framework le montre dès 1216 px en réservant 208 px de gouttière sur `main` : mesuré à
1250 px, la colonne de contenu tombait de 817 à 659 px et les `.hm-panels` (minmax 340 px)
passaient de deux colonnes à une. Or ces panneaux sont **appariés pour être comparés**
(encours vs délai d'écoulement, capacité d'emprunt vs accessibilité) — et 1280×800 comme
1366×768 tombent en plein dans cette bande. Deux règles sont donc à défaire, pas une : le
sommaire ET sa gouttière (`#observablehq-toc ~ #observablehq-main`), faute de quoi la
colonne reste étroite pour rien. En dessous du seuil, ce sont les renvois entre jumelles
qui assurent la navigation par section.

**Une légende cliquable est un `<button aria-pressed>`, jamais un `<span onclick>`.** Le
barré et l'opacité ne disent l'état qu'à ceux qui les voient ; un `span` n'est atteignable
ni au clavier ni au lecteur d'écran. Les deux légendes du site (`components/hm.js` et
`synthese.md`) sont des boutons dont le CSS neutralise l'apparence — le rendu n'a pas
changé.

**L'encart `.hm-api-offline` a changé de sens le 2026-08-23.** Prévision et Données ne
dépendent plus d'un serveur HTTP (voir « L'API HTTP » plus haut) : un visiteur externe
les voit désormais fonctionner, comme les six autres pages. L'encart subsiste, mais pour
un cas bien plus rare — `available: false` dans `previsions.json`, c'est-à-dire un
modèle non calibrable à la dernière publication hebdomadaire (macro incomplète), pas un
serveur injoignable. `python -m api` reste utile pour explorer les mêmes routes en
local, mais plus aucune page n'en a besoin pour s'afficher.

**« À qui ça sert » met le particulier AVANT le professionnel, depuis le 2026-08-23.**
L'ordre inverse — « il s'adresse à qui doit anticiper une activité liée au logement »
en premier, « et à qui veut simplement suivre le marché » en second — était un cadrage
B2B pour un site dont la bande de chiffres, la courbe d'accroche et depuis le retour des
pages départementales le sélecteur « Et chez vous ? » parlent tous à un particulier.
Le paragraphe professionnel n'a pas été supprimé, seulement rétrogradé en second. Le
même changement a retiré l'encart « Deux pages ont besoin d'un serveur » : il décrivait
une limite que le passage de Prévision/Données au statique (voir « L'API HTTP ») a fait
disparaître — le laisser aurait été une régression documentaire, pas juste une
imprécision.

**Un sigle porte un `<abbr title>` sur sa PREMIÈRE occurrence par page, jamais toutes.**
`SIT@DEL`, `ECLN`, `IGEDD`, `DVF`, `OAT`, `Euribor`, `BLS`, `BIT`, `backtest` sont ainsi
annotés dans le chapeau statique de chaque page où ils apparaissent en premier — un
soulignement pointillé (`abbr[title]` dans `observablehq.config.js`), pas un composant
JS : les chapeaux sont du texte statique (voir plus bas), et `<abbr>` est du HTML brut,
valide directement dans le markdown. Annoter CHAQUE occurrence aurait criblé le texte de
pointillés pour un gain marginal — la définition complète, plus longue, vit dans le
repli « Le vocabulaire » d'À propos, entre « D'où viennent les données » et « Comment le
site est fabriqué ». Un terme qui apparaît seulement dans du contenu JS-rendu (les
libellés de cartes KPI, par exemple `R²`) n'est PAS annoté : le composant `dfn()`
envisagé au départ a été abandonné une fois vérifié que la quasi-totalité du jargon vit
dans des chapeaux statiques, où un `<abbr>` brut suffit sans dépendance JS.

## Les m² — logements (lot B) et locaux non résidentiels (lot C), 2026-09-26

**Pourquoi.** Un des publics du site fabrique des matériaux : il vend au m², pas au
logement ni à la transaction. Demande de l'auteur, avec le tertiaire en priorité. Deux lots
restés au backlog depuis le 2026-08-31 (plus haut) ont donc été livrés ensemble. Chiffres
ci-dessous : données SIT@DEL à juillet 2026, millésime DiDo 2026-08.

**Ce qui a été écarté d'abord : les m² dans l'ancien.** Mesuré sur DVF (surface
approchée par prix médian ÷ prix médian au m², pondérée par les ventes, par type) : la
surface moyenne d'une vente reste entre 70,3 et 73,5 m² de 2014 à 2025. Des « m² vendus »
vaudraient donc les ventes × ~72 à ±2 % près — une courbe qui recopierait celle des
ventes. Et des m² VENDUS ne sont pas des m² RÉNOVÉS : le signal rénovation du site reste
l'enquête INSEE second œuvre (page Environnement). Pas de m² sur la page de l'ancien.

**Lot B — les m² de logements, section « En m² : ce que voient les matériaux » du neuf.**
Sur 12 mois contre 2010-19 : −30,7 % en m² commencés contre −22,8 % en logements ; en
permis −27,7 % contre −18,0 %. `mesures.decomposition_surface` factorise EXACTEMENT
M1/M0 = volume × mix × taille, convertis en points enchaînés : chantiers −22,8 / −5,3 /
−2,6 pt, permis −18,0 / −4,1 / −5,5 pt. Deux lectures à retenir : sur les chantiers,
l'écart invisible (≈ 8 pt) est aux deux tiers un effet de MIX — l'individuel pur passe de
32,9 % à 25,1 % des logements commencés, les résidences de 6,8 % à 14,6 % — ce qui
confirme la correction du 2026-08-31 ; sur les PERMIS, en revanche, la TAILLE domine
(l'individuel pur autorisé passe de 121 à 106 m² par logement). La phrase publiée est
rédigée par l'export, dans le sens de la donnée : « recule de 30,7 % » et non « recule
de -30,7 % » (double négation relevée au premier rendu), la glose sur la maison
individuelle n'est dite que si ce type porte la contribution la plus négative au mix
(vérifié, pas supposé), et les libellés des barres sont neutres (« Mix — répartition
entre les types ») pour ne pas mentir le jour où un effet change de signe. La section
ignore le sélecteur de types, exprès : elle mesure leur mélange. Les indices (base 100 =
2015) sont exportés en colonnes : une ligne par point faisait passer neuf.json de 602 à
766 Ko, 639 Ko en colonnes.

**Lot C — les locaux, page dédiée « Construction non résidentielle » (`/non-residentiel`).**
Page et non section du neuf : le neuf parle du logement, et ni son taux de transformation
ni l'ECLN ne s'appliquent aux locaux. Source : DiDo `375988c5-…`, même API que les
logements (`fetch_new_sources.build_locaux`), dataset `locaux`, SQL seulement, hors du
tuple de `read_frames()`. Ce qu'elle dit à juillet 2026 : 21,0 M m² de locaux commencés
sur 12 mois contre 22,6 pour les logements, soit **48 % de la surface neuve** (45 % en
moyenne 2013-19) ; −16 % sous la normale 2013-19 ; entrepôts **+12 %**, bureaux −33 %,
agricole −33 %, industrie −13 % en chantiers mais **+34,5 % en autorisations**.

Les choix, tous mesurés sur la source avant d'écrire une ligne :

* **Date de prise en compte**, pas date réelle estimée (description DiDo). La note
  méthodologique Sitadel : les déclarations d'ouverture de chantier remontent « généralement
  dans les dix-huit mois ». Les m² commencés d'un mois sont donc des chantiers de l'année
  écoulée, un signal en retard et lissé ; les m² autorisés sont le signal frais. La page
  compare logements et locaux en cumul 12 mois seulement, et le dit.
* **Régime 12 mois contre 12 précédents**, pas le séquentiel des pages logement : écart-type
  mensuel des m² commencés 19,2 % (8,5 % pour les m² de logements), séquentiel à 3 mois
  ±12,5 pt. `ana.RAW_TWELVE_MONTHS` réutilisé, son commentaire élargi aux séries CVS trop
  bruitées.
* **Référence 2013-19** (`page_locaux.REF_LOCAUX`) : la série démarre en 2013.
* **Additivité — l'inverse des logements.** La somme des 4 destinations reproduit
  l'ensemble publié à 0,00 %, CVS-CJO compris (vérifié à chaque parse : un écart > 0,1 %
  casse la reconstruction et garde l'ancien dérivé). Les sous-destinations, elles, ne
  s'additionnent pas exactement à leur destination en CVS-CJO (jusqu'à 5 % sur un mois,
  0,7 % en cumul 12 mois) : zoom seulement. Le dataset porte `Niveau` ; un total se lit sur
  `Niveau = 'Destination'`, jamais en sommant toutes les lignes (tests/test_locaux.py).
* **Pas de taux de transformation** : m² commencés / m² autorisés = 66 % en 2013-19 pour
  les locaux, contre 87 % pour les m² de logements. Projets abandonnés ou ouvertures jamais
  déclarées : ces données ne séparent pas les deux. Non publié, et la page dit pourquoi.
* **Pas de prévision.** Corrélation des taux de croissance 12 mois, chantiers(t) ~
  autorisations(t−k) : pic à k = 0-3 mois sur l'ensemble (0,66), 6 mois sur les
  entrepôts (0,53), 9 mois sur l'agricole (0,53). Suggestif, sur ~12 années
  indépendantes, et JAMAIS passé par la porte d'entrée (erreur évitée hors échantillon) :
  une piste, pas un résultat. À mesurer avant toute phrase qui parle d'avance.

**Deux modes de panne rencontrés au rendu, tous deux silencieux au build :**

1. Une entrée réactive (`Generators.input`, `view`) lue dans la cellule qui la définit y
   vaut le GÉNÉRATEUR : `filterYears(rows, rangeL)` comparait des années à NaN, deux
   graphiques sur trois sortaient sans une courbe. Garde ajoutée :
   `test_une_entree_reactive_n_est_pas_lue_dans_sa_propre_cellule`.
2. Le framework RETIRE « ² » des ancres (« En m² » → `en-m-…`), là où le `_ancre` des
   tests, en NFKD, écrivait `en-m2`. Et contrairement à ce que ce fichier et le README
   disaient, le build VALIDE les fragments des liens internes — par un simple
   avertissement (« 1 broken link »), sans échouer. `_ancre` passe en NFD, la valeur
   observée est figée dans `test_l_ancre_reproduit_le_build`.

**Compteur.** Neuf JSON nationaux désormais : l'export doit annoncer `0/9`. La première
régénération a touché `previsions.json` — attendu : il porte la liste des datasets de
l'entrepôt (diagnostic), où `locaux` est apparu.

## Les locaux par région et par département, 2026-09-26 (suite)

**Ce qui a été branché.** Les deux autres fichiers DiDo du jeu « Locaux non
résidentiels » : départemental (`a301bf87-…`, 9 Mo, **brut seulement**) et régional
(`b4da5bf2-…`, brut et CVS-CJO). Section « Par région » sur la page non résidentielle,
trois mesures sur la carte (m² commencés pour 1 000 habitants, écart à 2013-19,
entrepôts pour 1 000 habitants), un bloc sur les 101 pages départementales.

**Les mesures qui ont décidé de l'architecture :**

* Les régions valent EXACTEMENT la somme de leurs départements : 26 406 cellules (mois ×
  région × destination), zéro écart ; et les 101 départements redonnent le national brut
  au m² près, chaque année. D'où un seul dataset stocké, `locaux_departements`, les régions
  recalculées en SQL, et le fichier régional utilisé comme CONTRÔLE à la collecte : un
  écart d'un m² arrête `build_locaux_territoires`, le fichier précédent reste en place.
  (Une première comparaison avait trouvé −12 % à +24 % d'écart au national : elle
  cumulait sur un fichier national trié du plus récent au plus ancien. Trier avant de
  cumuler.)
* Le brut ne s'écarte du CVS-CJO national, en cumul 12 mois, que de 1,5 % au plus
  (0,2 % aujourd'hui) : lire le local en cumul 12 mois brut est cohérent avec les cartes
  nationales. La page ne pose pas de ligne « France » dans le tableau régional, qui
  répéterait à un dixième près un chiffre déjà affiché plus haut.
* Le niveau de référence doit avoir la définition de `ana.level_context` (moyenne des
  cumuls 12 mois finissant en 2013-2019). La moyenne des années civiles, plus simple,
  donnait −16,4 % quand la carte de tête dit −15,5 % : deux chiffres pour une même série.
  Avec la bonne définition, la somme des régions (brut) dit −15,6 %. Test de parité.
* Un département est BRUITÉ : sur 12 mois contre les 12 précédents, déciles à −35 % et
  +80 % (médiane +9 %) ; Loire-Atlantique +67 % sur un an pour −5,5 % face à 2013-19. Le
  coefficient de variation annuel médian d'un département vaut 26 %. Les pages mettent donc
  le NIVEAU (vs 2013-19, et les années civiles en barres) devant la variation annuelle, et
  la carte porte une note sur l'écart à 2013-19.
* Le fichier départemental réduit (une ligne par mois × département, une colonne par
  destination et par mesure) pèse 1,6 Mo au lieu de 9 ; trié par date, un mois nouveau
  s'ajoute en fin de fichier. Une valeur mensuelle négative existe (−433 m² autorisés,
  mai 2026 : une annulation) — le contrat n'a pas de borne basse.
* Repères par habitant : rapport de SOMMES (France 308 m² commencés pour 1 000 habitants
  sur 12 mois), Mayotte sans recensement dans ces jeux, donc hachurée sur ces mesures.

## La navigation par échelle, 2026-10-03

**Le diagnostic** (vérifié sur le site en ligne et dans le code, avant toute modification) :
une barre latérale plate de onze onglets qui mêlait quatre natures de pages — le marché
national, le territoire (la carte, glissée en 4e position), le modèle, les outils — sans
rien qui dise que le site a deux échelles. Les 101 fiches départementales (101 des 114 URL
du sitemap) n'étaient reliées depuis aucune page nationale : Synthèse, neuf, ancien,
financement et aides n'avaient aucun lien vers `/carte` ou `/departement/…`. « ⚙️ Données
& Sources » était en fait l'outil d'import des ventes, la page le disait elle-même et
renvoyait vers À propos — vers lequel le lien « Sources & fraîcheur » du pied de page
aurait dû mener directement. Sur téléphone (vérifié à 375 px), la barre latérale ne
s'ouvrait que par une bande grise sans mot au bord gauche.

**Ce qui a changé.**

* Quatre sections, nommées par l'ÉCHELLE et non par un public : France entière, Par
  département, Prévision, Outils & méthode (`SECTIONS` et `navSections()` dans
  `site.config.js`). Un découpage « acteurs nationaux / petits installateurs » a été
  écarté : les publics se croisent (un industriel lit la carte pour répartir ses
  commerciaux, un artisan lit les taux qui feront son carnet de commandes).
* Le framework rend une section sans `open` en `<section>` non repliable : les règles CSS
  des icônes et de l'onglet actif visent `#observablehq-sidebar > section` (elles visaient
  `ol:nth-of-type(2)`). Le titre de section est une étiquette en petites capitales, pour ne
  pas passer pour un douzième onglet.
* Sous 1008 px, l'interrupteur du framework devient un bouton « Menu » flottant en bas à
  gauche ; le pied de page porte le plan complet du site en HTML statique (menu qui ne
  dépend de rien, maillage interne pour les robots). Le thème encadrait chaque lien de pied
  de page (style des boutons précédent/suivant) : neutralisé pour le plan.
* Libellés : « Confronter vos ventes » (`/donnees`), « Crédit & conjoncture » (`/macro`,
  « environnement » se lisait écologie), « Le modèle face au réel » (`/previsions-passees`,
  le libellé que l'accueil employait déjà). **Aucune URL n'a changé.**
* Du national vers le local : un renvoi « dans votre département » sur la Synthèse, le neuf
  et l'ancien (dans le bloc des renvois jumeaux, après le lien jumeau, que le test des
  jumelles lit seul), et la carte s'ouvre sur un sélecteur de département.

Tests : `test_la_barre_laterale_est_groupee_par_echelle`,
`test_le_pied_de_page_porte_tous_les_onglets` ; le test des icônes lit les onglets à plat.

**Complément, même jour : « Logement neuf » et « Logement ancien ».** Placé au-dessus de
« Construction non résidentielle », « Marché du neuf » pouvait se lire toute la construction
neuve — exactement la confusion du public matériaux. Les deux jumelles prennent le mot du
site (libellés, titres de page, renvois de la Synthèse) ; leur `seoTitle` garde « marché du
logement neuf / ancien », la requête des moteurs. URL `/neuf` et `/ancien` inchangées.

## L'accueil par les questions du visiteur, et de quoi revenir, 2026-10-04

**Le diagnostic** (site en ligne mesuré à 1366×768 et 375 px, avant toute modification).
Le titre posait une question — « Où en est le marché du logement en France ? » — à
laquelle la page ne répondait pas : la réponse (« ventes anciennes projetées en recul
d'environ 6 % d'ici avril 2027 ») vivait dans les puces de la Synthèse, et l'accueil n'en
montrait que trois pastilles en jargon (« Neuf · amont en repli ») au deuxième écran.
La page parlait d'elle-même (méthode, références, catalogue de onze cartes — la même
navigation que la barre latérale et le pied de page), « À qui ça sert » arrivait au 4e
écran sur 5 (6e sur 7 sur téléphone), le sélecteur s'ouvrait sur « 01 — Ain », et la
fraîcheur s'écrivait en sigles (« SIT@DEL : juillet 2026 »), qu'un non-initié lisait
« périmé » sous un bandeau « rafraîchies chaque semaine ». Rien n'invitait à revenir —
pour un « baromètre », lecture périodique par nature. Aucune page n'avait la prévision
elle-même dans son HTML (vérifié sur `/`, `/synthese`, `/previsions`, `/ancien`).

**Le public, tranché par l'auteur.** Le cœur de cible est le professionnel dont
l'activité suit les volumes du logement ; les particuliers sont un bonus d'audience. Le
site a deux portes : Google mène aux fiches départementales (la requête « prix m² +
département », journal 07), les liens — LinkedIn d'abord — mènent à l'accueil. Revient
donc sur le choix du 2026-08-23 (« À qui ça sert » mettait le particulier d'abord, par
cohérence avec les éléments de la page plutôt que d'après qui la visite). Pas de lettre
d'information pour l'instant : elle obligerait à collecter des adresses.

**Ce qui a changé.**

* **La réponse sous le titre**, générée par `accueil.py` (marqueurs `hm:reponse`) : la
  projection du verdict, l'état du marché en une phrase (`resume`, écrit par
  `page_synthese.rediger`) et le dernier mois publié (`dernier_mois`). Une date de passage
  aurait fait un diff chaque lundi ; le dernier mois publié ne bouge qu'avec les données.
* **Des tâches au lieu du catalogue** : « Ce que vous pouvez faire ici », cinq cartes
  (anticiper, tester ses ventes, compter en m², lire un marché local, citer un chiffre),
  chacune avec des profils « par exemple ». La navigation reste par échelle ; la règle
  « mêmes groupes à trois endroits » passe à deux (barre latérale, pied de page).
* **Le département** : saisie libre avec suggestions (nom ou numéro), Entrée valide, et le
  dernier département consulté — ici ou en ouvrant sa fiche — est retenu dans le
  navigateur et proposé au retour.
* **« Revenir »** : le journal des changements (`changements.py` → `changements.json`,
  écrit seulement quand une source publie, que la projection bouge au point près ou
  qu'une pastille change de couleur), le prochain passage, le flux RSS `/flux.xml`
  (écrit par `postbuild.mjs`, annoncé dans chaque `<head>`), LinkedIn et le contact.
* **Mots simples** : pastilles « permis en recul » (et non « amont en repli »), « Crédit ·
  plus cher » (et non « Financement · en durcissement »), fraîcheur nommée par ce que la
  source compte. Régénère `synthese.json` (1/9, délibéré).
* **Fiches départementales** : un bloc « Et à l'échelle de la France ? » porte la
  projection NATIONALE, dite telle (pas de prévision régionalisée), avec les liens vers la
  Synthèse et la prévision ; la phrase vient de `departements.json` plutôt que de
  `previsions.json` (236 Ko pour 101 pages).
* **« Confronter vos ventes »** : le chapeau parlait d'autre chose (le tableau des sources,
  `python fetch_new_sources.py`) ; il dit maintenant ce que fait l'outil, avec un modèle
  de fichier et une série d'exemple fabriquée (les ventes anciennes décalées de cinq mois,
  que l'outil retrouve). Le fichier importé restait dans `localStorage` sans limite alors
  que la page affirmait que « rien n'en est conservé » : le garder est désormais une case
  à cocher, et la page comme les mentions légales le disent.
* **« Actualités & Aides » devient « Aides & dispositifs »** (URL inchangée) : la veille
  est revue à la main — dernière revue le 2026-07-16 — et « actualités » promettait une
  fraîcheur qu'elle n'a pas.
* **La police est servie par le site** : Source Sans 3 chargée chez Google Fonts
  transmettait l'IP de chaque visiteur à Google. Mêmes fichiers (latin et latin-ext,
  droite et italique, variables 300-900), même découpage `unicode-range`, copiés par
  `postbuild.mjs` à `/fonts/` ; le build échoue s'ils manquent. Vérifié sur `dist/` :
  aucune requête hors du site.
* « Me contacter » dans le pied de page.

Tests : `test_changements.py` (se taire quand rien ne bouge, nouveau mois, prévision,
pastille, premier passage, borne du journal), le résumé et la fraîcheur dans
`test_redaction.py`, la réponse sous le titre et la phrase de projection dans
`test_web_links.py`.


## 2026-10-17 — /previsions scindée : une page synthétique, une page Méthode

**Constat.** Avant la première courbe, le lecteur traversait le chapeau, la méthode, le
verdict, la note de régime et le tableau des horizons ; la courbe venait encore après deux
cartes, la formule du recalage et le tableau des entrées figées. Et la carte de tête
montrait la FIN d'horizon (le mois le moins informatif : au-delà de `informative_months`
la courbe répète son niveau) alors que le verdict, juste au-dessus, visait six mois.

**Décision.** /previsions garde le verdict, deux cartes (le mois du verdict, puis le
« niveau d'atterrissage »), la courbe, UNE note « jusqu'où s'y fier » et les scénarios.
Tout le reste part sur /methode-prevision, cellules et commentaires compris : ces
commentaires sont la mémoire du projet, ils changent de page, pas de statut. Les liens
vers `#ce-qu-on-a-essaye-et-qui-ne-marche-pas` suivent, le test des hypothèses écartées
aussi.

**Comparaison des modèles** sur « Le modèle face au réel » : tableau par plage d'horizon,
départ au choix (idée reprise de la démonstration de Timestral : on choisit une date et
on voit les dix-huit mois annoncés par chaque méthode), vue d'ensemble à six mois. Choix
de publication (« option 1 ») : la combinaison fait mieux en rétro-simulation, mais la
prévision publiée reste celle du modèle tant que la combinaison n'a pas fait ses preuves
en conditions réelles ; la page le dit, par une phrase générée. Mesures : journal 06.

**Vérification du rendu sans navigateur** : `apercu-rendu.yml` + `scripts/apercu.mjs`
(captures bureau/téléphone, compte des cellules en erreur). Premier passage : 0 erreur sur
l'accueil, /previsions, /methode-prevision et /previsions-passees.

## 2026-10-20 — Locaux par destination : des courbes, et le détail des équipements publics mesuré

**Le graphique.** Les quatre destinations étaient des aires empilées pleines, seul graphique
du site en aplats saturés : la couche du bas et le total s'y lisaient, les deux du milieu
flottaient. Remplacées par les courbes standard (`multiLine`) ; la part de chaque
destination reste dans le tableau. Les barres empilées (régions, pages départementales)
gardent leur forme — un empilement y est exact et se lit barre par barre — avec 2 px de
blanc entre segments au lieu d'aplats qui se touchent.

**Les étiquettes de fin.** `multiLine` posait les valeurs finales l'une sur l'autre quand
les courbes finissent au même niveau (« 4 544 € » sur « 4 455 € », trois destinations
autour de 4 M m²). Second tracé à domaine figé, seulement en cas de collision, avec les
étiquettes écartées (`separerEtiquettes`) et un trait vers le bout de leur courbe.

**Écoles, santé, bureaux : ce que les sources permettent** (exploration sur la branche
`explore/locaux-detail`, jamais fusionnée, sur le fichier détaillé « Liste des
autorisations d'urbanisme créant des locaux non résidentiels », 335 Mo, 797 690 lignes) :

- Les séries mensuelles du SDES s'arrêtent aux quatre destinations et à quatre
  sous-destinations (hôtels, industrie, entrepôts, bureaux). Le code de l'urbanisme
  lui-même range « établissements d'enseignement, de santé et d'action sociale » dans UNE
  sous-destination.
- Le fichier par permis porte `TYPE_SERVICE_PUBLIC` (1 transport, 2 enseignement et
  recherche, 3 santé, 4 action sociale, 5 ouvrage spécial, 6 culture et loisir,
  7 non rempli, 8 plusieurs), un par permis, rempli dans le cadre « Informations
  complémentaires ». Jusqu'en 2025, « non rempli » pèse 1 à 4 % des m² publics autorisés.
  Pour les permis pris en compte depuis janvier 2026 (produits par Sitadel3, en service
  depuis mars 2026), 23 à 55 % selon le mois : une série par type montrerait une chute de
  toutes les catégories qui n'est qu'un trou de saisie.
- Ordres de grandeur, m² autorisés par année de l'autorisation (milliers) : enseignement
  et recherche 1 480 en 2019, 1 213 en 2025 ; santé 1 164 puis 1 184 ; culture et loisir
  1 206 puis 1 187 ; action sociale 664 puis 561.

Rien n'est publié tant que la saisie de 2026 reste trouée ; la question est posée.

## 2026-10-20 — L'accueil : la réponse en un chiffre, la prévision en courbe

Le premier écran répondait à sa question par une phrase de soixante mots, dont le chiffre
(« reculer d'environ 5 % ») était un fragment en gras ; sur téléphone, elle remplissait
l'écran. Elle s'ouvre désormais sur la variation annoncée en très grand (« −5 % », vrai
signe moins), sa légende sur deux lignes (le mois visé, puis « dans six mois : de … à … »),
et partage la ligne avec la courbe de la prévision : ventes réalisées depuis 2023, puis le
chemin du modèle jusqu'au mois du verdict, fourchette comprise. Depuis 2019, les huit mois
de prévision ne faisaient pas un dixième de la largeur et la baisse ne se voyait pas.

- Le chiffre et sa légende restent du HTML généré (`accueil.chiffre_projection`, entre les
  marqueurs `hm:reponse`) : c'est ce que lisent les robots. La courbe est un aperçu.
- La trajectoire vient de `synthese.json` (`trajectoire`, recopiée du verdict, qui gagne
  `trajet`) : la page d'entrée ne charge pas `previsions.json`.
- Couleurs de la courbe : jeton `bandeau` de `theme.json` (la rampe des séries passe sous
  3:1 sur le fond teinté de brick). Étiquettes à l'encre claire : en orangé, celle de la
  cible disparaissait dans la fourchette.
- Grille réponse/courbe par requête de CONTENEUR, pas de fenêtre : avec la barre latérale,
  le bandeau d'une fenêtre de 1 100 px est plus étroit qu'un téléphone en largeur.
- Une sixième carte-tâche (« Suivre les aides publiques ») : cinq laissaient une case vide.

## 2026-12-06 — Revue critique du site, et ses dix chantiers appliqués

Revue complète du site en ligne, des JSON publiés et du modèle relancé (rapport : Claude Doc
« Baromètre du Logement — analyse critique du site »), puis feu vert de Baptiste : « applique
toutes tes recos et pousse sur main ». Ce qui relève du site public :

- **Contradictions corrigées.** La Synthèse annonçait un « signal neuf à 12-18 mois » et la
  bio d'À propos des permis « qui deviennent les chantiers de l'an prochain », alors que le
  site a mesuré que les permis ne précèdent pas les chantiers. « Le carnet » devient « Les
  autorisations » ; le taux de transformation, rapport de deux flux de 12 mois et non suivi
  de cohorte, s'appelle « chantiers rapportés aux permis » avec une seule référence (2010-19 ;
  la page neuf affichait 84,4 % sur toute la série, la Synthèse 85,0 % sur 2010-19).
- **Le chiffre de tête dit ce qui le porte.** Sur −79 000 ventes, 31 000 viennent des
  indicateurs et 47 000 d'un écart qu'on suppose se résorber : l'accueil dit maintenant
  « les indicateurs en expliquent −3 % ; le reste suppose que le marché s'en rapproche »
  (`accueil.part_expliquee`), et signale un épisode en cours perdant à côté de la moyenne
  (`episode_perdant`). La bande se dit « taillée pour contenir le réel 8 fois sur 10 » : sa
  couverture rétro vaut 0,79-0,80 à chaque horizon, par construction.
- **Repères manuels.** « Aucun chiffre n'est saisi à la main » était faux (FNAIM, BPCE,
  veille, comparaison des modèles) : reformulé. La veille relue il y a plus de 45 jours ne
  nourrit plus la carte d'échéance de la Synthèse ; elle datait du 4 octobre, la carte est
  tombée le jour même. **À faire par Baptiste : relire la veille (loi Relance logement, PLF
  2027) et remonter `actualites.MAJ`.**
- **Journal des changements.** L'entrée du 6 décembre ne disait que le glissement du mois
  visé (mai → juin 2027) ; celles du 16 et du 30 novembre bougeaient d'un point par
  arrondi. Seuil d'un point ou changement de sens, moteur cité depuis la décomposition.
- **Confronter vos ventes, refondu.** L'outil retenait le meilleur R² en niveau sur 19
  décalages (8 mois communs suffisaient), et sa série d'exemple fabriquée retrouvait
  5 mois et 97 %. Il compare désormais des glissements annuels de cumuls 12 mois, choisit
  le décalage sur deux tiers de l'historique et le juge sur le dernier, publie le profil et
  le R² du hasard (décalages circulaires d'au moins 30 mois). Exemple réel : production de
  crédits hors renégociations (Banque de France, depuis 2019-09) contre les ventes
  anciennes : 1 mois, 92 % de ressemblance sur 2021-24… 96 % pour le hasard, et un R² hors
  échantillon de −1,05 sur 2025-26 (le crédit a rebondi de 35 %, les ventes de 12 %). C'est
  exactement la leçon que l'exemple doit donner. Pont vers la prévision nationale ajouté,
  affiché seulement si le lien tient.
- **Accessibilité « à mensualité inchangée ».** La mensualité de référence est en euros
  courants depuis 2015 : sans indexation sur les revenus, la perte est surestimée. Dit sur
  la Synthèse, l'ancien et les 101 fiches ; l'indexation attend une série de revenu INSEE
  (`docs/idees.md`).

Rendu vérifié par `apercu-rendu.yml` (bureau et téléphone, 0 cellule en échec) sur /,
/previsions, /previsions-passees, /donnees, /methode-prevision, /synthese.

## 2026-12-07 — L'accessibilité indexée sur le revenu

Baptiste pensait l'indice déjà indexé sur les revenus ; il ne l'était pas (mensualité
constante en euros courants depuis 2015, d'où l'étiquette « à mensualité inchangée » posée
la veille). Il est désormais indexé.

- **La série.** Revenu disponible brut des ménages, comptes trimestriels base 2020
  (idbank 011794746, CVS-CJO, M€), divisé par la population au 1er janvier (001641586)
  interpolée au milieu du trimestre, reportée à plat après le dernier 1er janvier
  (`fetch_new_sources.build_revenu`). Le fichier garde RDB et population à côté du ratio.
  Collectée depuis la session cloud par le navigateur (INSEE injoignable du conteneur),
  somme de contrôle des 311 trimestres identique à la source.
- **Écartées.** L'indice du salaire mensuel de base (base T2 2017, ne couvre pas 2015 sans
  raccord) ; le salaire moyen par tête (pas de masse salariale brute dans les comptes
  trimestriels de la BDM, et la rémunération y inclut les cotisations employeur, cassées
  par la bascule du CICE en 2019) ; le RDB par ménage (pas de nombre de ménages
  trimestriel). Limite connue : par habitant, le revenu croît un peu plus vite que par
  ménage (les ménages se multiplient plus vite que la population), d'où un indice
  légèrement flatté, de l'ordre de quelques points sur dix ans.
- **Le calcul.** capidx = facteur de capacité (taux, durée) × revenu, chacun en base 100 =
  moyenne 2015 (`queries.capacity_accessibility`, `REVENU_COL`) ; `revenu_col=None` rend
  l'ancienne mesure, référence de la parité pandas. Fiches départementales : 1 000 € par
  mois aujourd'hui, et en 2015 la même part du revenu national par habitant
  (`mensualite_2015`, 719 € au T3 2026).
- **Ce que ça change.** Prêt 25 ans, T3 2026 : 72 à mensualité constante, 101 indexé (le
  revenu par habitant a pris 39 % depuis 2015, les prix 25 %, la hausse des taux a ôté
  9 % à la capacité). La courbe indexée culmine à 111 fin 2019 et touche 91 mi-2023. Gironde :
  −32 % de m² contre 2015 à mensualité constante, −6 % à effort égal. Le graphique de
  l'ancien trace le revenu à côté de la capacité et des prix.

## 2026-12-07 (suite) — Par ménage, et le repère de l'OCDE à côté

Baptiste a demandé le revenu par ménage plutôt que par habitant, et un indicateur
officiel sur le même graphique.

- **Par ménage.** Les comptes nationaux annuels publient l'évolution du nombre de ménages
  et de la population moyenne (INSEE, chiffres-clés 2830244, classeur xlsx, 1960-2025).
  Le ratio ménages/habitant en est chaîné (base 100 = 2015, daté du 1er juillet),
  interpolé au milieu du trimestre et reporté à plat après la dernière année publiée ;
  le revenu par habitant trimestriel est divisé par ce ratio (`_revenu_par_menage`).
  Le classeur est lu en bibliothèque standard (`_lire_xlsx`) : pas d'openpyxl dans le job
  du lundi. Relevé par le navigateur, évolutions 1982-2025 recopiées.
- **L'indicateur officiel.** L'INSEE ne publie pas d'indice d'accessibilité ; la courbe de
  Friggit (IGEDD) n'existe qu'en PDF. Le seul repère publié en données est le rapport
  prix/revenu de l'OCDE pour la France (`HPI_YDH`, trimestriel, base 100 = 2015 : prix
  ÷ revenu disponible net par habitant), collecté par `build_ocde_prix_revenu` (195
  trimestres, somme de contrôle identique à la source) et tracé INVERSÉ (revenu ÷ prix)
  sur le graphique de l'accessibilité de l'ancien.
- **Chiffres, prêt 25 ans, T3 2026.** Indice du site 96 (101 par habitant, 72 à
  mensualité constante) ; plus haut 109 fin 2019, plus bas 87 mi-2023. Repère OCDE 110 :
  l'écart tient aux taux (−9 % de capacité depuis 2015, que l'OCDE ignore) et à la mesure
  du revenu (par habitant chez l'OCDE). Fiches : 753 € par mois en 2015 pour 1 000 €
  aujourd'hui ; Gironde −10 % de m², Paris stable.

## 2026-12-07 — Nouvelle charte graphique

Audit du design (Claude Doc « Charte graphique — audit et plan ») puis maquette validée par
Baptiste avant toute implémentation (canvas Claude Design « maquette de la nouvelle
charte » : accueil, page Prévision, planche de charte).

- **Constats mesurés sur le site en ligne.** La brique faisait trois métiers (marque, signal
  « baisse », première série) : le réalisé était blanc sur l'accueil et brique sur
  /previsions, la prévision orange puis bleue. 33 emoji sur la seule Synthèse, dont les
  pastilles 🟢 🟠 🔴 (dessin et teinte propres à chaque système, vert-rouge). 151 caractères
  par ligne sur /carte. 12 tailles de texte sur la Synthèse, presque tout à la même encre ;
  graduations Plot à 10 px. Champs de formulaire de 21 px. Sept encadrés à liseré coloré
  sans sens stable. Bandeau en dégradé encre-brique, d'un brun sourd.
- **Ce qui a été fait.** Palette ramenée à l'encre #1F2A3C et à un accent #C2410C (5,2:1,
  utilisable en texte) ; groupe `donnees` (réalisé, prévision, fourchette, comparaison)
  appliqué aux graphiques de prévision, d'archive, de méthode et aux fiches
  départementales ; rampe `series` ouverte par l'encre. Pastilles « + = − » en rond plein,
  variations flèche + couleur selon l'effet sur l'activité (bleu porte, brique freine, gris
  neutre ; les prix sont neutres). Emoji retirés de la navigation, des titres, des renvois,
  de la page Aides (flèches ▲ ▼ =). Prose à 42 rem, titres 700 sans filet, texte secondaire
  en #4A5568, trois encadrés sans liseré, bandeau en aplat d'encre, boutons à 44 px,
  champs à 40 px, graduations à 12 px.
- **Choix d'auteur validé.** La flèche dit le sens du chiffre, la couleur son effet : un taux
  qui monte s'affiche ▲ en brique. Le pour qui (« vent favorable à l'activité ») est celui
  du cœur de cible, les professionnels dont l'activité suit les volumes.
- **Laissé de côté.** Les champs `title` des JSON (non lus par le site) gardent leurs emoji :
  à retirer dans une régénération délibérée. La vignette de partage (`og-image.png`) et les
  favicons, commitées, n'ont pas été régénérées (voir `docs/idees.md`).

## 2026-12-07 (soir) — Suites du second audit

- **Accueil.** « 7 institutions » (l'OCDE fournit le repère prix/revenu), aussi dans
  « Pourquoi s'y fier ». « Prochain passage » dit « aujourd'hui, en cours de journée » le
  lundi tant que la Synthèse n'a pas été réécrite ce jour-là : le job part à 6 h UTC mais
  GitHub le lance en pratique entre 12 h et 18 h UTC. Le journal des changements perd ses
  pastilles émoji (réécrites + = −) et l'entrée du 6 décembre (seul le mois visé glissait).
- **Charte.** Vignette de partage et favicons régénérées (playwright du conteneur) ; les
  barres de la vignette passent à encre, bleu, brique (le vert est hors charte), la ligne
  des sources nomme la DGFiP et l'OCDE.
- **Palette au validateur** (skill dataviz, `validate_palette.js`, fond blanc). Rampe
  `series` et code `donnees` : séparations PASS (pire paire vert/bleu ΔE 19,8 en
  deutéranopie ; gris de comparaison/brique 17,5). L'encre et le gris échouent aux bornes de
  clarté et de saturation, voulu : ce sont des neutres, pas des teintes de catégorie.
  Pastilles d'état : le point gris de « stable » (`status.flat.dot`, #5B6576) n'est qu'à
  ΔE 10,6 du bleu en vision normale (plancher 15) ; #3D4757 (déjà la couleur de son texte)
  passerait à 18,2. Le signe « + = − » compense, mais la correction est un changement
  visuel : proposée à Baptiste, pas appliquée.

## 2026-12-07 (soir, suite) — Télécharger les données, et la fiche du mois

Maquette validée par Baptiste (points 8 et 9 du second audit,
https://claude.ai/artifact/QyrwbK1CCZEaLv8VMC2c3J).

- **/telecharger.** Par page, les CSV versionnés de l'entrepôt et les JSON du front, avec
  ce qu'ils contiennent, leurs producteurs, leur dernière date et leur taille ; un
  classeur Excel (un onglet par CSV national) et un ZIP de tous les CSV. Le catalogue est
  écrit par `telechargements.py` ; les fichiers sont copiés au build à `/donnees/<nom>`,
  avec `/donnees/index.json`. ZIP et XLSX sont écrits à la main dans
  `scripts/telechargements.mjs` (un XLSX est un ZIP de XML ; Cloudflare ne construit que du
  Node sans dépendance) : rien de binaire n'entre dans le dépôt. Les codes de département
  restent du texte dans le classeur (« 01 »). Sous chaque graphique, « Toutes les séries »
  rejoint le bouton CSV.
- **/fiche.** Une page A4 imprimable : quatre chiffres clés, la prévision avec ses deux
  lectures et sa fiabilité, la courbe, ce qui a changé depuis quatre semaines, le résumé de la
  Synthèse. Tout est relu dans `synthese.json` (qui gagne `deux_lectures` et
  `reliability` dans sa trajectoire) et `changements.json` ; feuille de style d'impression
  propre à la page.

## 2026-12-09 — « Ancien : en reprise » alors que le cumul 12 mois plafonne

Constat (Baptiste) : la Synthèse disait « en reprise » et l'accueil « les ventes anciennes
progressent » à côté de −6 %. Cause : `plateau_months` mesurait la bande de ±1 % autour du
DERNIER point ; en octobre 2026 le cumul (947 k) venait de passer sous son plateau
(956-959 k), il ne restait que 2 mois dans la bande, donc `None`, et la pastille retombait
sur le +1,3 % sur un an — un effet de base (la hausse date d'octobre-décembre 2025 ; −0,1 %
sur six mois). Corrections : (1) le plateau se mesure sur l'amplitude de toute la plage
parcourue (2 × `tol_pct`) et publie `haut`, `haut_date`, `recul_pct` ; un recul d'au moins
1 % sous le haut se dit (« en léger recul depuis juillet 2026 ») ; (2) un taux annuel ne
fait « reprise » ou « repli » que si `ana.evolution_cumul` (cumul sur 6 mois) le confirme à
0,5 % ; (3) quand le verdict va à l'inverse de la pastille, la phrase de l'accueil le dit
(« Le modèle prévoit pourtant un repli d'ici … »). Le −6 % n'a pas changé : c'est la
projection du modèle, pas l'état des ventes.

## 2026-12-11 — Les onglets marché vus par un industriel des matériaux

Audit demandé par Baptiste du point de vue d'un comité de direction d'industriel des
matériaux et d'un responsable de la planification de la demande ; audit et maquette :
https://claude.ai/artifact/UocJ5fXfnUxDeNXfPsbhms, lots A à D validés.

- Constat central : le crédit est déjà engagé à la hausse par l'OAT (étage 1 du modèle de
  taux), mais ce n'était visible que sur /methode-prevision ; la prévision centrale, elle,
  reporte le dernier taux à plat. Le signal est maintenant en tête de Synthèse et de la page
  Crédit, avec le mois où son effet arrive sur les ventes (décalage de l'étage 2), et la
  phrase dit qu'il est hors de la prévision centrale.
- Un industriel compte en m² et par marché final : la Synthèse ouvre sur quatre tuiles
  (m² de logements, m² de locaux, ventes anciennes, second œuvre) avec mini-courbe et
  bande de normale, puis le mélange des types en m² (barres d'écart à la normale). Les
  résidences gérées sortent du collectif : leur envolée masquait le creux du collectif
  classique.
- Les réservations du neuf se comptent tous acquéreurs (particuliers, bailleurs sociaux,
  institutionnels) : les seuls particuliers sous-estimaient la demande qui lance les
  chantiers.
- « Ce que le site sait de chaque horizon » : la fiabilité par plage, en mois nommés, et
  le verdict placé dans sa plage ; répond à la question du planificateur (sur quel horizon
  s'appuyer).
- La courbe de l'ancien porte la prévision et sa fourchette ; neuf et ancien portent la
  bande de normale 2010-19.
- Aperçu relu avant fusion : barre +79 % contre phrase 78 % (double arrondi), corrigé par un
  entier unique (`ecart_entier`).

## 2026-12-11 (suite) — Mesures E de l'audit industriel : ce qui précède les matériaux

Script : `bench/mesure_materiaux.py`. Cible : IPI de l'INSEE, division NAF 23 (ciment,
béton, plâtre, terre cuite, verre), CVS-CJO, relevé à la main (`bench/results/`, somme de
contrôle dans le script). Évolutions sur un an de moyennes 3 mois ; décalage choisi sur
2003-2016, jugé sur 2017-2026, crise sanitaire retirée.

| Indicateur → IPI NAF 23 | Décalage | R² choix | R² jugé | Même sens |
|---|---|---|---|---|
| m² de logements commencés | 4 | 0,69 | 0,34 | 72 % |
| m² de logements autorisés | 4 | 0,46 | 0,32 | 74 % |
| m² de locaux commencés (12 mois) | 0 | 0,20 | 0,36 | 64 % |
| Activité engagée, logements + locaux étalés sur 9 mois | 0 | 0,69 | 0,50 | 69 % |
| Idem sur 12 mois | 0 | 0,61 | 0,53 | 68 % |
| Ventes anciennes (12 mois) | 0 | 0,56 | 0,59 | 69 % |

- **E2.** Étaler les mises en chantier sur la durée d'un chantier (9 à 12 mois) explique
  nettement mieux la production de matériaux que les mises en chantier du mois ; mais c'est
  une mesure CONTEMPORAINE, pas avancée (décalage 0) : sa valeur est de paraître avant l'IPI
  et de traduire les m² du site dans l'unité d'un industriel. Durée retenue sur la période de
  choix (9 mois) ; 12 mois fait aussi bien hors période, au-delà de 18 mois le lien disparaît.
- **Constat du jour.** L'activité engagée est à +13 % sur un an en octobre 2026, l'IPI NAF
  23 à −6 % : un écart de plus de 12 points, vu une seule autre fois depuis 2002 (février-
  avril 2012). Explications possibles, non mesurées : travaux publics (gros consommateur de
  ciment et de granulats, absent de SIT@DEL), importations, verre industriel dans la
  division, révisions de SIT@DEL. À publier seulement avec la maquette (idées).
- **E3.** Les ventes anciennes ne précèdent pas mesurablement le solde d'activité du second
  œuvre de l'INSEE (R² jugé 0,15 à 7 mois) ; les m² de logements commencés le font mieux
  (0,32 à 12 mois). La phrase « l'ancien entraîne la rénovation » reste une intuition :
  la page Ancien ne la chiffre pas, et ne doit pas le faire.
- **E1** (crédit projeté par l'étage 1 dans la prévision centrale) n'a pas été rejouée :
  mesurée et refusée le 2026-12-06 (journal 06, `reperes.REFUTATIONS`), y compris après les
  chocs d'OAT ; le scénario « Ce que l'OAT publiée implique déjà » la publie à côté.


## 2026-12-12 — Locaux : la normale passe de 2013-19 à 2010-19

Décision de Baptiste. Recherche préalable : aucune autorité n'a de « normale » commune.
L'INSEE (enquêtes de conjoncture) compare à la moyenne depuis le début de la série
(promoteurs : depuis juillet 1991) ; la Banque de France trace la « moyenne depuis janv.
2003 » (début de série) ; une note régionale INSEE/DREAL sur Sit@del parle de la moyenne
des dix dernières années ; les Notaires de France (note n° 63) ne chiffrent aucune moyenne
et comparent à des dates. SDES et FFB : rien d'explicite trouvé. 2010-19 est conservée pour
le logement ; les locaux (série remontée à 2002 en novembre 2026) s'y alignent
(`queries.LOCAUX_REF`, `page_locaux.REF_LOCAUX`). Tous les écarts « vs moyenne » des locaux
changent (page Non résidentiel, carte, 101 fiches) ; régénération délibérée.

## 2026-12-12 — Synthèse V2 : jauges et carte de chaleur (variante à comparer)

Maquette validée par Baptiste (inspirée d'un baromètre de l'inflation : cadrans type boussole
et carte de chaleur), publiée comme onglet SÉPARÉ `/synthese-v2` pour choisir ensuite les
meilleurs éléments de chaque version. Rien n'est retiré de `/synthese`.

- **Cadrans** : ventes anciennes aujourd'hui et au mois du verdict (`verdict.MOIS_DEVANT`,
  pas 12 mois : allonger l'horizon flatte la fiabilité). L'aiguille et les couleurs se lisent
  en écarts-types de la normale 2010-19 (moyenne et écart-type mensuels de la série), bornes
  `page_synthese_v2.BORNES_Z`, rampe `carte.divergente`. Le cumul 12 mois n'étant pas une
  série d'observations indépendantes, l'écart-type est une échelle de lecture, pas une probabilité.
- **Carte de chaleur** : 8 indicateurs × 12 mois, plus une ligne « matériaux » hachurée (aucune
  série publiée ; l'IPI NAF 23 reste une décision ouverte de `docs/idees.md`). Bouton : couleur
  = effet sur l'activité (un taux au-dessus de sa normale freine, défaut) ou écart brut.
- **Dérivation** : `synthese_v2.json` ne lit pas l'entrepôt, il est calculé à partir des
  payloads `synthese` et `macro`, hors compteur « n/9 ». La page est en `noindex`.
- Écart connu : la case « logements commencés » peut s'arrondir à 27 % là où la tuile de
  /synthese dit 26 % (écart de 26,5 % ; arrondis différents). À aligner si la V2 est gardée.

## 2026-12-13 — Synthèse : fusion avec la V2 (cadrans par marché), onglet V2 retiré

Baptiste a retenu la V2 comme base et demandé de la mêler à la Synthèse d'origine. Il a fait
remarquer que les deux jauges de la V2 ne couvraient que les ventes anciennes. Décisions :

- **Un cadran par grand segment** (neuf, locaux, ancien, crédit), plutôt qu'un indice
  composite : additionner des m², des ventes et un taux imposerait des pondérations
  arbitraires, soit un score, ce que le site s'interdit de publier. Chaque cadran porte sa
  tendance sur 24 mois (normale en pointillé), parce qu'une jauge dit le niveau, pas le sens.
- **Prévision : l'ancien seulement**, expliquée sur la page (permis qui ne précèdent pas les
  chantiers, pas de modèle pour les locaux). Les cadrans disent « dernier chiffre publié » :
  le site ne produit pas de nowcast.
- **Carte de chaleur réduite à ce que les cadrans ne montrent pas** (mises en chantier,
  permis, OAT, second œuvre) : la version à huit lignes répétait les cadrans. Sans bouton
  (couleur = effet sur l'activité), sans ligne « matériaux » hachurée tant qu'aucune série
  n'est publiée (IPI NAF 23 : `docs/idees.md`).
- La page `/synthese-v2` et l'option de page `noindex` sont retirées ; `synthese_v2.json`
  devient `synthese_cadrans.json` (dérivé de `synthese` et `macro`, hors compteur « n/9 »).
- Le crédit se lit en effet : son aiguille penche à gauche quand le taux est haut. Écart connu
  conservé : la tuile affiche un arrondi (26 %) que la carte, calculée à part, peut écrire 27 %.

## 2026-12-13 — Audit SEO / marketing et ses douze points

Audit demandé par Baptiste (skills marketing de Corey Haines), avec l'export Search Console
du 22 août au 11 décembre 2026 : 26 clics pour 2 549 impressions, position moyenne 51,7 ;
/neuf (224 impressions, position 14,7, 0 clic) et /ancien les plus près de la première page ;
les fiches font le gros des impressions, vers la position 60.

- **Le HTML ne portait aucun chiffre** hors accueil, carte et fiches : `scripts/chapeaux.mjs`
  les écrit au build depuis les JSON. Sur Synthèse et Prévision, la page retire la phrase
  écrite en dur une fois sa propre version affichée.
- **Toute adresse fausse répondait 200** avec l'accueil : 404 ajoutée.
- **Titres de 61 à 83 caractères** : le framework suffixe le nom long, réécrit au build.
- **Premier écran de l'accueil** : public nommé, boutons sous le chiffre, l'explication des
  deux lectures repliée.
- **Fiches** : titre « prix au m² et mises en chantier », chiffres de construction en tête,
  pédagogie repliée, liens vers les départements de la région.
- **Page /previsions-comparees** : FNAIM et BPCE (`reperes.py`) face au modèle.
- JSON-LD `Dataset`, `BreadcrumbList`, `Organization` ; `llms.txt` ; fiche du mois dédoublonnée.

Non mesuré : l'effet sur le trafic. À relire dans Search Console vers février 2027.

## 2026-12-13 — Accueil et menu : audit, maquette validée, réalisation

Audit du site en ligne (Chrome sans écran). Sur téléphone (375 px) : ni nom du site à
l'écran, premier bouton à 1 419 px, accueil de 7 385 px. Menu : liens à environ 4:1 de
contraste, plus haut que 768 px sur les pages à frise, frise cachée dans le tiroir.

Fait après validation de la maquette : barre du haut sur téléphone ; menu resserré et
foncé, groupes « Vos outils » et « Le site », raccourcis « Trouver mon département » et
« Me contacter » ; frise sortie du menu ; accueil réordonné (chiffre, deux boutons, courbe,
hypothèse repliée), bande de quatre chiffres réduite à la ligne de preuve, cartes avec
libellé d'action, champ département après elles avec un bouton. Mesuré après, sur le site
construit : premier bouton à 458 px sur téléphone, menu à 768 px de haut.

Écarté : un bandeau de navigation horizontal (trop de liens sans menus déroulants). Aucune
mesure du comportement des visiteurs : ce sont des choix de conception, pas des gains
constatés.

## 2026-12-14 — Quatre pages plus directes : accueil, Synthèse, Ancien, Méthode

Demande de Baptiste : trop de fioritures, pas assez direct, trop dense. Une première version
inspirée d'un site tiers (forme seulement) avait été codée le 2026-12-13 puis annulée. Une
maquette de quatre pages, commentée point par point puis validée, a été codée ce jour.

- **Charte** : titres et grands chiffres en Source Serif 4 (servie par le site), bandeau
  clair, une couleur d'accent ; les règles du code des données ne changent pas.
- **Titres générés, jamais figés** : la Synthèse (`synthese_cadrans.titre`) et l'Ancien
  (`redaction_ancien`) titrent sur la conclusion du mois ; un fait manquant donne un titre
  générique plutôt qu'un titre à moitié vrai.
- **Synthèse** : lignes dans l'ordre crédit, ancien, neuf, non résidentiel (choix de
  Baptiste), projection sur la jauge pour l'ancien et le crédit seuls (« pas de prévision
  publiée » ailleurs). Carte de chaleur, mélange des types et horizons retirés de l'affichage.
- **Ancien** : le titre d'accessibilité dit le RAPPORT capacité ÷ prix (−4 %), pas l'écart en
  points entre les deux courbes (−5) : la question de Baptiste l'a montré, l'accolade du
  graphique porte le même chiffre. Prix : trimestre face au même trimestre un an plus tôt,
  dit en toutes lettres. Frise gardée (demande), avec raccourcis.
- **Méthode** : pas de formule dans les étapes (« restons simple ») ; les équations restent
  dans le détail replié.

Neuf et ancien ne sont plus jumelles : le neuf attend sa maquette. Aucune mesure d'usage :
choix de conception.

## 2026-12-14 — Le format de l'Ancien étendu aux autres onglets

À la demande de Baptiste (« aligne les autres onglets avec ce nouveau format »), Neuf, Non
résidentiel, Crédit, Prévision, Le modèle face au réel et Prévisions comparées passent au
format de l'Ancien : titre généré, écrans par conclusion, replis. Validation sur captures
d'`apercu-rendu.yml` plutôt que par une maquette, Baptiste ayant demandé l'alignement sur un
format déjà validé. Les titres d'écran du neuf, des locaux et du crédit viennent de trois
modules de rédaction purs (seuils de stabilité : ±3 pt pour le taux de transformation, ±10 %
pour le délai d'écoulement, ±2 % pour les destinations). Le socle commun neuf/ancien et son
test sont retirés : les deux pages ne sont plus jumelles. Au passage : la zone « le modèle
fait moins bien » de « Le modèle face au réel » se dessinait à l'horizon 1 alors que le
modèle bat la naïve dès le premier mois, et le chapeau statique y affirmait encore qu'il ne
la battait pas partout ; les deux sont corrigés (le titre d'écran est généré). Le nom du site
passe en serif, comme les titres, à la question de Baptiste ; le sous-titre reste en sans.

## 2026-12-14 — Synthèse : le neuf en ventes, l'unité sous chaque chiffre ; nouveau logo

Baptiste préfère lire le neuf de la Synthèse en ventes, comme l'ancien, plutôt qu'en m²
commencés. Les seules ventes du neuf publiées sont les réservations de l'ECLN ; le site ne
les a que depuis 2017, et tous acquéreurs (bailleurs sociaux, institutionnels) depuis 2018.
Une normale 2010-19 y est impossible : la ligne se situe face à la moyenne 2018-19 (cumuls
de quatre trimestres de 2018 T4 à 2019 T4), en écarts-types de toute la série disponible,
cinq points de référence n'en donnant pas un d'eux-mêmes. Le choix entre cette normale, une
ligne sans jauge et les logements commencés en nombre a été posé à Baptiste ; la normale
2018-19 était l'option recommandée et a été retenue. « 947 k » devient « 947 000 », avec
« ventes sur un an » dessous : le « k » et l'absence d'unité gênaient la lecture.
Le logo est redessiné (maquette de trois variantes, « A · Affiné » choisie) : même idée,
trait plus fin, angles nets, maison à l'encre et seule la tendance en brique ; la favicon
passe l'encre au clair sur un onglet sombre.


## 2026-12-14 — Charte d'illustration : pictogrammes, carte de l'accueil, schéma, escalier

Baptiste trouvait que Liais comble ses pages avec des illustrations de qualité ; une charte
d'illustration a été maquettée puis validée (https://claude.ai/artifact/EPSZrZDyMHqaK9qTLbrpUd).
Principe : des images faites de nos données, ou de purs repères dessinés, jamais d'image
d'ambiance. Encre et brique suffisent aux dessins, avec les neutres chauds du papier
(`ui.papier`) ; le bleu ne sert qu'aux données (une hausse, la moitié d'une carte d'écart),
et la palette divergente de la carte reste la nôtre (validée le 2026-12-07, pas celle de
Liais ; sa teinte la plus foncée côté baisse est voisine de la brique, réserve notée).
- Quatre pictogrammes isométriques (immeuble mansardé, chantier et grue, entrepôt à sheds,
  piles de pièces), dessinés en Python (`web/export/pictos.py`) et écrits dans
  `components/pictos.js` (généré, testé à jour). Ils marquent les lignes de la Synthèse, les
  cases de l'accueil et le haut des quatre pages de marché. Une première version au trait a
  été jugée trop simple : Baptiste voulait « plus design et premium ».
- La carte de l'accueil : évolution des ventes sur un an par département, sur un panneau
  papier à côté de la recherche, en classes à SEUILS FIXES (1, 5 et 12 %) plutôt qu'en
  échelle continue au 95e centile : 44 départements tombaient sinon dans le gris, lu comme
  « pas de données ». Le gris ne dit que « stable ». Baptiste a demandé si une légende non
  linéaire était acceptable : oui, ce sont des classes, convention des cartes à classes.
  Toutes les cartes de départements prennent le socle décalé et des hachures plus claires.
- Méthode : une vue éclatée en couches a été proposée puis retirée (trop proche de Liais),
  ainsi que deux autres illustrations (« décalage », « machine ») ; Baptiste a préféré garder
  le schéma existant, affiné (cartes papier à liseré, étapes en serif dans un anneau, délais
  en italique, traits fins).
- Prévision : « d'où vient ce mouvement » devient un escalier, du dernier chiffre au mois
  visé, une marche par cause. Il rend visible qu'un indicateur dont le délai est plus court
  que l'horizon (intentions, chômage) n'apporte « rien » au mouvement : reporté à plat au-delà
  de son dernier point, il fixe le niveau mais ne bouge pas la projection. La légende le dit.

## 2026-12-14 — Tout le site sur fond crème

Baptiste a relevé que Liais est en crème partout, alors que la charte d'illustration ne
réservait le crème qu'aux encarts (recommandation de prudence : contraste des teintes pâles,
crème comme signal d'illustration, fonds blancs en dur). Essai sur la branche `site/creme`,
jugé sur captures en trois passes : un premier crème (#F6F3EC) jugé trop soutenu, un second
(#FAF8F3), puis le retenu, #FCFBF7, à la demande de Baptiste (« plus clair »). Trois tons :
le fond, la barre latérale un cran plus soutenue (#F5F2EB), « Aller plus loin » sur une bande
blanche pleine largeur, à la façon des bandes alternées de Liais (idée de Baptiste). Les gris
froids (filets, jauges, bande de normale 2010-19) passent en gris chauds, validé. Les cadres
autour de la carte de l'accueil et du schéma de la Méthode sont retirés à sa demande : posées
sur le fond, l'une et l'autre se lisent sans encart.

## 2026-12-15 — Entête de page plus direct

Sur téléphone (capture de Baptiste), la phrase-réponse ne commençait qu'après un surtitre, une
phrase de date et cinq liens soulignés : près de la moitié de l'écran. Maquette validée
(« go ») : le pictogramme réduit (32 px) à côté d'un surtitre en petites capitales qui dit
l'échelle (« · France entière », ajouté en CSS aux seules pages de marché) ; le titre généré
un cran plus petit sur téléphone (1,7 rem) ; la fraîcheur en deux étiquettes (données
jusqu'à…, mis à jour le…) avant le chapeau court ; « Voir aussi » en pastilles courtes après
lui. Le paragraphe pour les robots (`[data-double]`) reste sous le surtitre ; les pages sans
chapeau court gardent l'ancien bloc unique. Jugé sur captures de préversion.

Même jour, à la suite : cinq pictogrammes de plus dans le même style (maquette validée,
« go ») — Synthèse (quatre blocs sur un socle), Prévision (colonnes pleines puis deux colonnes
en pointillé brique), Le modèle face au réel (colonnes réalisées doublées du contour prévu),
Carte (damier en relief), Télécharger (plateau, feuille, flèche) ; Méthode reprend celui de
Prévision. « · France entière » n'est ajouté au surtitre que pour les quatre marchés
(`.hm-picto-page` l'exclut). Sur les pages sans `hm-page-une` (Carte, Télécharger, Méthode),
le pictogramme reste au-dessus du titre, à 64 px.

## 2026-12-15 — Graphiques allégés (maquette validée par Baptiste)

Courbes à 2 px (1,5 px pour la capacité d'emprunt de l'accessibilité, qui passe derrière le
prix), étiquettes de fin en graisse normale, axes sans tirets (CSS global sur les
`aria-label` de Plot, `observablehq.config.js`), chiffres d'axe gris à 13 px, quadrillage
`#ECE8DF`. Sur l'accessibilité, « −4 % » sort des courbes : accolade à droite des points
finaux, colonne prix / écart / capacité. Rendu non vérifié en session (pas de build local) :
à relire sur une branche `site/**`.

## 2026-12-15 — Chantiers rapportés aux permis : décaler les permis ? Non (mesuré)

Question de Baptiste : le ratio 12 mois / 12 mois a-t-il un sens avec le délai permis → chantier ?
Mesure sur SIT@DEL France 2002-2026 (permis décalés de 0 à 18 mois) : le lien avec les chantiers
sur 12 mois est le plus fort à 0 mois (corrélation en niveau 0,95 ; 0,75 à 9 mois ; 0,34 à
18 mois ; idem sur 2010-19) et la dispersion du ratio est minimale à 0 (écart-type 4,8 pts ;
9,4 pts à 9 mois). Cohérent avec le profil R² déjà publié sur la page Neuf. Le ratio décalé est
donc REFUSÉ ; le ratio reste un indicateur de régime. Extrêmes : 98 % en mars 2021 (rebond
après le creux Covid), 69 % en octobre 2025. Corrigé : étiquette « moyenne 2010-19 » déplacée
(chevauchait la courbe) et un paragraphe de « Limites » sur le décalage. Rendu non vérifié
en session : à relire via une branche `site/**`.

## 2026-12-16 — Pastilles Permis et Mises en chantier : confirmation à deux mois

**Constat** (audit industriel du 2026-12-11, « le crédit l'a fait ») : une pastille peut
basculer d'un mois à l'autre sur un écart minime. Mesuré sur le crédit : la pastille
annuelle (±0,1 pt sur un an) ne bascule que 10 fois en 94 mois depuis 2019, une hystérésis
n'y change presque rien (8) : pas de problème. Le problème est le momentum SÉQUENTIEL de
SIT@DEL (3 mois contre les 3 précédents, ±2 pt) : depuis 2015, 52 bascules pour les permis
et 58 pour les mises en chantier en 142 mois.

**Mesure** (nombre de bascules, permis / mises) : seuil simple ±2 : 52 / 58 ; ±4 : 57 / 51 ;
hystérésis entrée 4 sortie 1 : 43 / 42 ; entrée 4 sortie 0 : 41 / 39 ; confirmation
à deux mois : 30 / 29 ; à trois mois : 14 / 13. L'hystérésis demandée ne retire qu'un
cinquième des bascules (le momentum saute de 5 pt par mois, plus que la bande) ; la
confirmation à deux mois en retire 40 à 45 % pour un mois de retard. C'est elle qui est
adoptée (le demandeur a approuvé le but, pas le mécanisme).

**Règle** : un statut ne change que si le nouvel état est lu deux mois de suite
(`analysis.etat_confirme`, rejouée sur les 24 derniers mois, sans état stocké).
`momentum_metrics` la porte (`status_seq`), `headline_momentum` l'expose (`status`),
`pillar_neuf` et `commun.statut_tete` la lisent. Sur les données du jour rien ne change
(export 0/9) : permis stables, mises en chantier en hausse dans les deux lectures.
Non fait : m² de logements, locaux, ECLN, ventes neuves (`docs/idees.md`).

## 2026-12-22 — Audit « vu par un dirigeant du bâtiment » : corrections 1 à 5

Audit du 2026-12-21 sur le site en ligne, « go 1 à 10 » de Baptiste : les points 1 à 5 (textes
et données) corrigés ici, 6 à 10 (visuels) passent par une maquette.

- **Textes cassés.** « 1,5\u00a0% » s'affichait en toutes lettres sur /neuf (un gabarit `html`
  lit les chaînes brutes) et « Invalid Date » sur /previsions-comparees (`pied` recevait le
  payload au lieu de sa date). Deux gardes : `test_aucun_echappement_ne_s_affiche_dans_un_gabarit_html`
  et `test_aucune_valeur_cassee_dans_le_html_ecrit_au_build`.
- **« La seule prévision du site »** : faux depuis le 2026-12-16 (ventes et chantiers du neuf).
  Retiré de la Synthèse ; la ligne du neuf renvoie à sa prévision.
- **Contradictions.** La Synthèse titrait « le neuf recule » (ventes) et la page Neuf « le neuf
  repart » (chantiers) : chaque clause nomme son sujet. Deux niveaux de ventes aux particuliers
  sur la même page (série CVS du site, série brute du modèle) : seule la seconde reste, celle de
  l'archive publiée. La hausse de l'OAT valait 1,4 pt ici (dernier mois) et 0,7 pt là (moyenne du
  3e trimestre) : chacune porte sa date. Fourchettes à la dizaine de milliers partout. « À
  12-18 mois » retiré : au-delà de dix mois la trajectoire se répète. Journal des changements :
  « neutre » au lieu de « stable », et deux lignes de novembre récrites sans leurs signes
  (le fait publié ne change pas).
- **Date du crédit.** L'étage 1 traduit l'OAT au pas de son décalage : +0,66 pt entre mars et mai
  2027, quand la plus forte variation observée en deux mois depuis 2003 est de 0,36 pt. Le niveau
  reste, la date devient « au plus tôt en » (règle calculée, `date_incertaine`). « Va renchérir »
  devient « devrait renchérir ».
- **Score en direct sur l'accueil** : 3,8 % d'erreur contre 0,4 % pour la naïve, sur dix échéances
  jugées, à côté des 5,9 % contre 7,4 % rétro-simulés. Ne citer que le second était trompeur.
- **Titre des chantiers** : le pic (334 000 à fin juin 2027) puis le repli (328 000), et le cumul
  d'octobre déjà publié (320 000), au lieu du seul point d'arrivée.

## 2026-12-22 — Audit, points 6 à 10 : le Baromètre face aux autres

Maquette https://claude.ai/artifact/Nu2BftiZSnNBTsQednec2S, commentée puis validée par Baptiste
(« go »). Ce qui a été retenu, et pourquoi :

- **La ligne « neuf » de la Synthèse passe des ventes aux mises en chantier** (demande de
  Baptiste) : c'est l'indicateur que la FFB prévoit, donc celui qu'on peut comparer. Les ventes
  restent dites dans la phrase. Une cinquième ligne, la rénovation, est un solde d'opinion INSEE.
- **Ancien et neuf côte à côte**, sur la Synthèse et l'accueil, et non l'un ou l'autre
  (commentaire de Baptiste). L'ancien reçoit aussi ses repères : BPCE et SAFTI pour 2027.
- **Deux chemins de crédit pour l'ancien.** Le second applique l'étage 1 aux OAT déjà publiées.
  Il reste un scénario : rejoué sur le passé, il n'a pas amélioré la prévision (journal 06).
  À cette date, les deux chemins se confondent jusqu'en août 2027, puis 870 000 contre 786 000
  ventes en avril 2028.
- **L'écart de 53 000 chantiers avec la FFB** (328 000 contre 275 000) : 21 000 de point de
  départ, 32 000 de trajectoire. La base 2026 de la FFB, 306 000, est DÉDUITE de son −10,1 % ;
  sa note du 1er octobre annonçait 302 000 avec des chiffres arrêtés à juillet.
- **Le rythme mensuel des chantiers** (question de Baptiste : pourquoi un plateau quand les taux
  montent ?) : 28 900 par mois au 3e trimestre 2026, 26 900 prévus un an plus tard. Le cumul
  tient parce que ces mois en remplacent de plus faibles. Montré sur la page Neuf.
- **La fiche du mois** devient une page de comité de direction ; les entrées du journal des
  changements n'y sont plus (elles restent sur l'accueil et dans le flux).
- **Menu** : Aides & dispositifs et Confronter vos ventes en sortent tant que leurs pages sont en
  construction ; leurs adresses répondent toujours. Carte, Méthode, Télécharger et À propos
  prennent l'entête des autres pages ; la mise en page « titre à gauche » (2026-12-13) disparaît.
- **Build local en session distante** : `scripts/cdn-local.mjs` sert les modules de jsdelivr depuis
  le registre npm. Les captures de cette séance en viennent (aucune cellule en erreur).

## 2026-12-22 — Accueil jusqu'à fin 2027, icône rénovation, prévision sur le graphique du Neuf

Quatre questions de Baptiste après la mise en ligne.

- **Horizon de l'accueil** (« go ») : le titre garde juin 2027, le mois où la fiabilité est mesurée
  et utile ; la phrase et la courbe vont à la fin de l'année suivante, l'horizon d'un budget. Le
  −17 % d'avril 2028 (crédit suivant l'OAT) reste sur Prévision. Le neuf s'arrête à fin septembre
  2027, son dernier trimestre prévu, et ira à décembre avec les ventes du 4e trimestre 2026.
- **Premier graphique du Neuf** : il ne montrait pas la prévision que l'Ancien montre. C'était un
  reste du temps où seul l'ancien était prévu, pas un choix. Les chantiers y ont leur trajectoire
  et leur fourchette ; les permis non, puisque le site ne les prévoit pas.
- **Second œuvre, « activité prévue »** : la question de l'INSEE porte sur les trois prochains mois,
  datée du mois de l'enquête ; la courbe s'arrête donc au même mois que l'activité passée. Les
  séries sont renommées et une note le dit. Mesure du jour (2002-2026, hors 2020-21) : à trois
  mois, corrélation avec l'activité passée future de 0,917 pour l'activité prévue contre 0,922 pour
  l'activité passée elle-même. Elle ne justifie pas une prévision de la rénovation.
- **Pictogramme rénovation** (maison derrière un échafaudage), sur la Synthèse et l'accueil ; les
  quatre autres marchés prennent aussi le leur sur l'accueil.
- **Premier graphique de l'Ancien** (« oui » de Baptiste, même jour) : sa prévision va aussi à fin
  2027, lue dans `comparaisons.json` (`bout`) comme l'accueil. Le sous-titre de la page garde le
  mois du verdict.

## 2026-12-22 — Second audit du jour : corrections 1 à 5

Même grille que le matin (« go 1 à 10 »). Les points 6 à 10, visuels, passent par une maquette.

- **Fiche du mois** : son titre datait de septembre 2027 l'effet du crédit, alors que la prévision
  centrale en compte déjà une part. `separation` est le mois où les deux chemins divergent, pas
  celui où le crédit commence à peser : la phrase dit « et davantage à partir de … ».
- **Neuf** : la prévision part du dernier trimestre de ventes (T3), l'OAT a monté depuis
  (+1,37 pt sur un an en octobre-novembre, contre +0,67). Même équation, cette seule valeur
  changée : 322 000 chantiers au lieu de 328 000, 52 000 ventes au lieu de 54 000. Dit sous la
  prévision, sans la remplacer : l'archive garde ce qui a été publié.
- **Prévisions comparées** : notre scénario (≈ 860 000) en rond creux face à BPCE et SAFTI, qui
  supposent un crédit plus cher ; l'ensemble du bâtiment (−1,6 %) et l'explication du +1 % du neuf.
- **« Pourquoi s'y fier »** : « fait mieux dès le premier mois » et « fait moins bien » se
  suivaient. La phrase dit maintenant laquelle est rejouée sur le passé, laquelle est en direct.
- **Journal des changements** : la ligne du 9 décembre dit que la lecture a été corrigée (le « en
  reprise » du 7 tenait à un effet de base, voir l'entrée du 2026-12-09).
- **Curseur du crédit** au centième : il partait de 3,25 quand la page titrait 3,23.
- **Image de partage** : titre actuel, polices du site embarquées, donc la même sur toute machine.

## 2026-12-22 — Second audit du jour : points 6 à 10, sur maquette

Maquette « fin 2027 » validée par Baptiste (« Go », en réponse à la question sur l'échéance).

- **Une seule échéance, fin 2027** : l'accueil titrait juin 2027, la fiche septembre, Prévision
  avril 2028. Les titres visent maintenant le dernier décembre projeté (`verdict.fin_annee`),
  l'horizon d'un budget et celui de la FFB, de BPCE et de SAFTI. Fiabilité rétro-simulée à cette
  échéance : 6,6 % d'erreur contre 11,2 % pour la naïve ; à celle du verdict, 5,9 %. L'erreur
  est plus grande : la page publie les deux. Avril 2028 ne reste que sur Prévision.
- **Accueil** : l'hypothèse de crédit et son effet passent dans la phrase de tête, la FFB sur le
  graphique du neuf. Les cases sont quatre : le prix de l'ancien y entre (question de Baptiste :
  d'autres sites le mettent en tête), en petit, parce que le site parle de volumes.
- **Synthèse et fiche** : la FFB en regard du non résidentiel et de la rénovation (sans position
  sur la jauge, son chiffre étant une évolution d'activité), une ligne de m² de logements neufs.
- **Carte** : mises en chantier sur douze mois contre les douze précédents, en un bouton. Données
  brutes, d'où un total France différent de la page Neuf, dit en note.
- **Neuf raccourcie** : un seul graphique de tête, trois blocs (ce qui est prévu, le rythme qui
  ralentit, la FFB), les régions, les m², les ventes ; le reste replié avec ses ancres.
- **Fiche en PDF** : la ligne ajoutée la faisait passer à deux pages, l'impression est resserrée.

## 2026-12-22 — Troisième audit du jour : corrections 1 à 5

« Go pour tout » sur 8 points ; 6 à 8 (titre « −8 à −10 % », fiche départementale, page Crédit)
passent par une maquette.

- **Fin 2027, suite** : le sous-titre de l'Ancien, le schéma et « D'où vient le −x % » de la
  Méthode, l'état du marché de l'accueil et la phrase nationale des fiches étaient restés à juin
  2027. `fin_annee` porte maintenant sa phrase et ses « deux lectures » (testé).
- **Résumé des 101 fiches** : la tendance des chantiers sur un an avant leur niveau. Celui du Rhône
  disait « 30 % en dessous » sans dire « 52 % de plus que les douze mois précédents ».
- **Accessibilité** (axe-core, 16 pages, première fois) : agrandissement rendu possible
  (`maximum-scale` du framework retiré au build), curseurs de Prévision nommés, liens des cartes et
  des nuages nommés. Restent deux défauts du framework et de Plot (`list`, `aria-label` sur les
  groupes SVG), sans effet connu pour un lecteur d'écran.
- **Repère de taux** : l'Observatoire Crédit Logement ne publie pas la série que le site modélise,
  contrairement à ce qu'écrivaient la page Méthode et `reperes.py`. La nôtre est celle de la BCE,
  sur les crédits signés : 3,23 % en octobre 2026, contre 3,48 % pour l'Observatoire, qui est à
  3,66 % en novembre. Prévision relevée : 3,85 % en moyenne sur 2027 (15 octobre 2026, relevé de
  presse ; un autre article dit 3,80 %), au lieu de 3,95 % fin 2027 (janvier).
- **Textes** : parts du recul en pourcentage quand la fraction simple tombe à plus de 3 points,
  journal sans « vent favorable → neutre », dates en toutes lettres, liste des prévisions passées
  repliée, description de l'accueil pour Google.

## 2026-12-22 — Troisième audit du jour : points 6 à 8, sur maquette

Maquette validée par Baptiste (« Oui go »), avec un choix : le prix reste dans le titre Google et la
description des fiches départementales.

- **« −8 à −10 % »** : l'accueil, la fiche du mois et Prévision titraient « −8 % », puis l'autre chemin
  de crédit en second. Les deux tiennent maintenant dans le chiffre ; la fourchette (770 000 à
  960 000) et la fiabilité du sens (8 fois sur 10) passent en toutes lettres sous le titre.
- **Fiches départementales** : elles ouvraient sur le prix, quand le public visé suit les volumes.
  Titre généré sur les chantiers, quatre cases (chantiers, permis, ventes, locaux), quatre écrans,
  dix replis. Le texte est écrit au build par le module que la page importe : pas de seconde
  rédaction. `ventes_an` et les médianes de `departements.json` (`reperes`) sont nouveaux.
- **Cas à part** : Mayotte n'a pas de « normale » 2010-19 (ses locaux ne sont comptés que depuis 2015,
  la moyenne affichée jusqu'ici comptait des zéros) ; le Tarn et la Martinique n'ont pas de cumul
  annuel des ventes, un trimestre y étant incomplet, et la page le dit. Le sélecteur propose
  désormais les quatre départements hors DVF, qui affichaient « Ain » par défaut.
- **Page Crédit** : notre 4,15 % (au plus tôt en mai 2027) à côté de BPCE (4,25 %, 3e trimestre),
  SAFTI (environ 4 %, mi-2027) et Crédit Logement (3,85 % en moyenne sur 2027). Le taux de Crédit
  Logement est déjà 0,25 pt au-dessus du nôtre au même mois : une note le dit.

## 2026-12-22 — Prévisions comparées retitrée sur l'année des repères

Search Console (21 septembre au 20 décembre) : très peu de clics, et la page ne portait ni
« 2027 » ni « immobilier » au singulier, la recherche de saison. Le `<title>`, l'aperçu de
partage, la description et le grand titre portent désormais l'année la plus lointaine que les
repères publient (`site.config.js`, `metaComparees`), lue à chaque build, comme le titre de
/previsions : rien à retoucher quand les prévisions 2028 sortiront. Adresse et libellé de menu
inchangés. À relire dans Search Console vers février 2027, avec le reste.

## 2026-12-22 — La fiche du mois prend la marque et les pictogrammes

À la demande de Baptiste, après la maquette de la lettre mensuelle : logo et nom en tête, un
pictogramme par marché, filet brique sous la phrase. La fiche tient toujours sur une page A4
(vérifié en PDF, fonds non imprimés : le logo et le filet forcent `print-color-adjust`).
Chaque ligne de `comparaisons.json` porte désormais `cle`.

## 2026-12-22 — « Aides & dispositifs » retirée

Décision de Baptiste. La veille (`actualites.py`) se tenait à la main, une aide périmée aurait
abîmé la crédibilité du reste, et l'effet de chaque mesure y était une appréciation d'auteur alors
que le site se distingue par ses mesures. Sont partis : la page générique et son contenu en
attente, la veille et ses tests, `actualites.json` (le compteur d'export passe à 8), et la carte
« Prochaine échéance aides » de `synthese.json`, que la Synthèse n'affichait déjà plus.
`/actualites` redirige en 301 vers `/synthese` (`dist/_redirects`, écrit par `postbuild.mjs`).

Les grandes échéances (PTZ, MaPrimeRénov', DPE) n'ont donc plus d'emplacement sur le site : la
lettre mensuelle est le lieu envisagé. Le texte de la dernière relecture (2026-10-04) reste dans
`git`.

## 2026-12-22 — Lettre mensuelle nationale

Demande de Baptiste (« est-ce intéressant d'avoir une mode newsletter ? ») : revient sur « pas de
lettre » (2026-10-04). Maquette validée le jour même (charte du site). Choix : nationale pour
commencer ; un envoi par mois, après la mise à jour des chiffres ; brouillon relu puis envoyé à la
main ; double confirmation ; aucun suivi individuel (recommandation CNIL sur les pixels, mars
2026) ; le score en direct reste en pied, même défavorable. Elle fait revenir, elle n'amène pas
de nouveaux lecteurs : à juger sur le nombre d'inscrits.

## 2026-12-22 — Chantiers face à la production de matériaux, sur la page Neuf

Maquette https://claude.ai/artifact/Y7JikWF2Mtggv1fCBsrRuD ; Baptiste choisit « Écart à la
moyenne 2010-19 » contre l'évolution sur un an.

- **Ce qui est tracé** : m² commencés (logements et locaux, cumul 12 mois) et IPI NAF 23
  (moyenne 3 mois), chacun en écart à sa moyenne 2010-19. À octobre 2026 : −22 % et −23 %,
  alors que sur un an les m² montent de 13 % et la production recule de 6 %. La divergence
  est un rattrapage : les m² étaient tombés plus bas (−31 % un an plus tôt, contre −18 %).
- **Ce que ce n'est pas** : une avance. Le lien est contemporain (mesures E2 du 2026-12-11)
  et SIT@DEL ne paraît qu'environ une semaine avant l'IPI. Un niveau commun décrit, il ne
  prouve pas un lien : le lien a été mesuré sur les évolutions sur un an.
- **Proximité** : depuis mi-2009, hors crise sanitaire, moins de 10 points d'écart environ
  neuf mois sur dix (part recalculée à chaque export). Avant, les m² montaient bien plus haut
  que la production : le graphique part de 2003 pour le montrer.
- **Collecte** : `build_ipi_materiaux`, colonne `IPI_Materiaux` de `macro`, amorcée avec le
  relevé du 2026-12-11 (`bench/results/ipi_naf23.csv`). `verifier_fraicheur.py` surveille la
  colonne : `macro.csv` avance par ses autres séries.


## 2026-12-22 — « Confronter vos ventes » rouverte, exemple matériaux, règle durcie

Maquette validée par Baptiste. L'exemple passe de la production de crédits à l'IPI NAF 23
(colonne `IPI_Materiaux`). Une première maquette annonçait « les chantiers ont 5 mois d'avance
sur les matériaux » : l'ancien critère (30 % hors échantillon, hasard battu) l'acceptait. Il ne
comparait pas aux ventes passées elles-mêmes : hors 2020-21, la production 5 mois plus tôt
explique plus que les chantiers (53 % contre 39 % sur l'historique depuis 2000 ; 52 % contre
37 % sur celui de l'entrepôt, depuis 2001). D'où les deux conditions ajoutées : battre ses
propres ventes, avec et sans la crise sanitaire. Avec elles, aucun indicateur ne tient sur les
matériaux. L'exemple montre donc un refus, choix assumé. « Tous les logements » devient le type
par défaut, et le pont vers la prévision s'étend aux chantiers (prévision trimestrielle ramenée
au mois en ligne droite). `bench/mesure_materiaux.py` dit retirer la crise « comme Confronter » :
l'outil ne la retirait pas avant ce jour.

## 2026-12-22 — Fiche et lettre, deuxième version ; désinscription

Demande : « améliore le one pager qui tient en 2 pages sous forme de pdf, et le mail ». Maquette
validée (« Coder telle quelle »). La fiche : trois tuiles (ancien, chantiers, crédit), deux
courbes avec la prévision, les autres marchés en petit tableau ; les deux scénarios et les pictos
en sortent. L'e-mail : la même phrase de titre que la fiche, trois chiffres, les ventes en barres
HTML (aucune image à fabriquer). Les tuiles sont écrites par `redaction_comparaisons.tuiles`,
partagées par les deux.

Le débordement venait des en-têtes et pieds de page du navigateur : `@page { margin: 0 }` ne
leur laisse plus de place, la marge blanche est celle de la fiche.

Désinscription : le lien d'un e-mail d'automatisation bloque l'expéditeur en transactionnel, sans
sortir l'adresse de la liste (elle aurait reçu la lettre du mois) et en bloquant l'e-mail de
confirmation d'une réinscription. Le script reporte ces désinscriptions sur la liste avant chaque
brouillon ; la route lève le blocage, seulement s'il vient d'une désinscription auprès de nos
expéditeurs (le compte Brevo sert aussi un autre site).

## 2026-12-22 — Audit de design (Impeccable), corrections sans changement de charte

Détecteur d'Impeccable 4.13.20 sur 15 pages, ordinateur et téléphone : aucun dégradé, halo ni
verre dépoli. Les défauts étaient de lisibilité. Corrigés :

- **Graphiques réduits par le navigateur** : dessinés pour une largeur puis mis à l'échelle, leurs
  textes tombaient à 6,4-7,4 px sur téléphone. Ils sont dessinés à la largeur de leur colonne
  (`resize`, ou `largeurEcran(width)` de `hm.js` dans un écran à deux colonnes).
- **Légende fausse sur la Synthèse** : « pointillé : normale » s'affichait aussi quand la normale
  sortait du cadre. `sparkMarche` dit désormais où elle est (`data-normale`).
- **Graphiques sans nom** pour un lecteur d'écran : `cadreGraphique` pose `role` et `aria-label`.
- Un raccourci de menu vers une ancre ne s'affiche plus comme page active (deux onglets actifs
  sur la Carte) ; un seul anneau de focus ; indications de saisie plus contrastées.

Restent : le schéma de flux de Méthode (textes à 6,4 px sur téléphone, à redessiner en vertical)
et des niveaux de titre sautés sur l'accueil et la carte.

## 2026-12-22 — À propos allégée, le contact sur sa page

Demande : « je trouve aussi la page à propos et me contacter trop lourde ». Maquette validée.
À propos ne montre plus que le titre, un paragraphe, l'auteur et cinq replis (sources, méthode,
limites, sigles, fabrication). Le formulaire passe à `/contact`, perd le champ « sujet » et son
paragraphe légal (le détail est dans les mentions légales). Les deux entrées du menu visaient la
même page et se surlignaient ensemble. L'ancre `/a-propos#me-contacter` reste, sur le lien
« Écrivez-moi ».

## 2026-12-22 — Accueil éditorial, Synthèse en tableau de bord

L'audit de design du même jour n'avait rien changé de visible (« je ne vois pas de changement
significatif »). Deux directions maquettées sur les vraies données, A « éditoriale » et B
« tableau de bord », chacune pour l'accueil et la Synthèse. Choix de Baptiste : le mélange,
l'accueil de A et la Synthèse de B. Les autres pages ne sont pas concernées.

- **Accueil** : la courbe pleine largeur depuis 2003 (2015 sur téléphone) remplace les deux
  colonnes ; la teinte entre la courbe et la moyenne 2010-19 montre l'écart, les étiquettes
  (sommet, creux, moyenne) sont placées par calcul et se taisent faute de place.
- **Synthèse** : les jauges en écarts-types et la tendance sur 24 mois cèdent la place à un
  tableau à explorer. `ligneMarche`, `positionNormale` et `sparkMarche` sont retirées de `hm.js`,
  avec leur CSS. Nouveau fichier `synthese_tableau.json`, dérivé, hors compteur (export : 0/8, 0/102).
- **Navigation** : ces deux pages passent à un menu horizontal sur ordinateur, posé au build ;
  sur téléphone, la barre et le bouton « Menu » restent.
- Aucune bibliothèque ajoutée : SVG et CSS du site, animations coupées si le visiteur le demande.

## 2026-12-23 — La Synthèse s'ouvre sur « Suit les taux de marché »

Demande de Baptiste. Le titre de la page (« le crédit devrait renchérir ») et le tableau disent
ainsi la même chose. L'ancien s'y lit donc d'abord au scénario, alors que la prévision archivée et
jugée reste celle à crédit inchangé : la note au-dessus du tableau le dit, la prévision centrale
reste tracée en filigrane, et l'accueil donne les deux en un chiffre.

## 2026-12-23 — Accueil lisible, verdicts de la Synthèse, menu horizontal partout

« Plus design, mais moins lisible », capture à l'appui : la courbe de l'accueil n'avait ni échelle ni
années, et le texte passait dessus. Et sur la Synthèse : « il manque les référentiels, aujourd'hui et
la normale », « un code couleur, le marché est porteur ou non ». Maquette validée le même jour
(« oui et oui », menu compris).

- **Accueil** : chiffre à gauche, lecture à droite, graphique dessous, sans rien par-dessus. Dix ans
  (sept sur téléphone), axe, années, normale chiffrée, zone « Prévision », bornes de la fourchette.
- **Verdicts** : sous −2 % prévus, « En repli », même si le niveau est haut (l'ancien, 16 % au-dessus de
  sa normale, en est l'exemple) ; sinon « Porteur » à la normale ou au-dessus ; sous la normale, « En
  reprise » au-delà de +2 %, « Stable » entre les deux. Crédit : défavorable au-dessus de sa normale sans
  devoir redescendre. Non résidentiel et rénovation : prévision de la FFB, nommée. Le « repli » est en
  prune, la brique restant au prévu.
- **« Ce que nous prévoyons »** : une ligne par chiffre, « Aujourd'hui » et « Normale 2010-19 » en
  repères verticaux, et l'écart à aujourd'hui en pourcentage.
- **Menu horizontal sur toutes les pages**, colonne de 64 à 80 rem. Le sommaire latéral ne reste que
  sur Méthode et les mentions légales ; à l'impression les marges reviennent à zéro (la fiche du mois
  débordait sur une seconde page A4).
- **Lettre et post LinkedIn** : l'autre chemin de crédit y est dit, comme sur l'accueil et la fiche.

## 2026-12-23 — Critique de design : défauts, cohérence et lisibilité

Critique /impeccable des pages accueil, Synthèse, Prévision, fiche 74 et carte (23/40). Baptiste :
« tous les constats ». Corrigé sans maquette ce qui ne change pas la mise en page.

- **Téléphone** : le menu ouvert suivait le lecteur d'une page à l'autre (état retenu par le
  framework) ; libellés des encarts de la carte coupés ; un toucher ouvrait la fiche sans laisser lire
  le chiffre ; boutons d'export invisibles sans survol ; cibles sous 44 px.
- **Cohérence** : « −10 % prévu » désignait le scénario ; titre (derniers mois) et verdicts (suite)
  semblaient se contredire, une phrase le dit désormais ; « bon sens 8 fois sur 10 » à côté de
  « ordre de grandeur ».
- **Scénario au millier** : arrondi à la dizaine de milliers, « 860 000 contre 947 000 » accompagnait
  « −10 % » (le calcul sur les chiffres affichés donne −9). Les bornes restent à la dizaine de milliers.
- **Reste, à maquetter** : chapeau après la figure sur téléphone, chiffre d'erreur de l'accueil, pied
  de page, pictogramme de Prévision, menu « Plus » par groupes, liserés de la frise, brique de la carte.

## 2026-12-23 — Mise en page après la critique (maquette validée)

Sept changements, validés sur captures avant/après : sur téléphone, les deux cartes chiffrées de la
Prévision passent avant le chapeau, et la fourchette de l'ancien se lit avant la courbe de
l'accueil ; l'erreur du modèle porte sa comparaison en grand ; « Plus » est groupé comme le menu du
téléphone ; le bas du pied de page est fait de liens ; la frise de fiabilité perd son liseré ; le
pictogramme de la Prévision passe à 64 px.

## 2026-12-23 — Les deux graphiques de l'accueil (maquette validée)

Baptiste, sur son portable : la courbe des ventes et son titre ne disaient pas la même chose, « +1 % »
en très grand disait peu. Retouches successives sur la maquette, toutes à sa demande :

- **Ventes** : titre « −10 % … si le crédit suit les taux de marché », texte et courbe sur ce seul
  scénario ; la courbe à crédit inchangé et sa zone sont retirées. Le scénario prend donc sur
  l'accueil la place de la prévision, contre la règle « à côté, jamais à la place » : signalé une
  fois, son choix. La fourchette reste celle de la prévision et se nomme « à crédit inchangé ».
- **Autres prévisionnistes** (BPCE, SAFTI, FFB) : un losange en décembre au lieu d'une ligne sur
  l'année, une légende « Fin 2027 » reliée aux points, plus de phrase à leur sujet.
- **Chantiers** : « Stable » en grand, « +1 % » dessous ; « fin 2027 » écrit dans les deux graphiques.

## 2026-12-23 — Prévisions comparées en deux blocs (maquette validée)

Baptiste distinguait mal l'ancien du neuf et lisait mal la page : neuf en tête, même fond partout,
points sur des axes d'échelles différentes, longs paragraphes. Deux blocs comme sur l'accueil,
ancien d'abord, avec la même courbe, et un tableau « qui prévoit quoi » à la place des points. Une
première version repliait l'explication des écarts avec la FFB : il l'a redemandée, elle est à
découvert. Les points sur axes (`pointsCompares`) sont retirés.

## 2026-12-23 — Pictogrammes en tête des deux bandes de l'accueil

Demande de Baptiste (« rajoute nos icônes »). Sur la bande encre, une première version posait le
picto du neuf sur une pastille crème : refusée. Il est dessiné en traits blancs, sans fond.

## 2026-12-23 — Ancien et Neuf comme l'accueil, le neuf titré sur les chantiers

Demande de Baptiste : « une passe sur les onglets ancien et neuf » avec les leçons de l'accueil, puis
« que la page sur le neuf insiste sur les chantiers et pas sur le m2, pour être cohérent avec la page
d'accueil ». Marché en grand, courbe de l'accueil en tête, longs graphiques et frise repliés. Titre
de Neuf en logements commencés. Essayé sur bande encre, puis fond crème à sa question : seule sur sa
page, la bande ne sépare rien. Sur l'accueil, il a demandé de remettre la zone d'incertitude sur la
courbe de l'ancien : elle vient de la prévision à crédit inchangé (le scénario n'en a pas), sans
texte ni ligne centrale. Validé sur captures.

## 2026-12-23 — La frise revient en haut, les permis sur la courbe du Neuf

La frise rangée sous « Aller plus loin » a manqué à Baptiste : « réintègre-le ». Elle est sous le
titre et règle la courbe de tête. Puis les permis (« j'aimerais aussi voir les permis de
construire ») en gris, et une frise « plus design, avec le même fond que la page » : sans pavé, deux
filets, préréglages soulignés, années en serif, pour toutes les pages qui l'ont.

## 2026-12-23 — Quatre autres pages à la façon d'Ancien et Neuf

Baptiste : « par défaut ouvre les pages ancien et neuf sur 10 ans » (en ligne le même jour ; la
période gardée en mémoire du navigateur masquait le réglage, d'où `memoire: false`), « puis mets à
jour les pages non résidentiel, crédit, prévisions et départements en prenant en compte le travail
fait aujourd'hui ». Marché en grand, courbe de tête, dix ans, sources en lien, permis sur les fiches ;
la carte ne prend que le grand en-tête. Validé sur captures.

## 2026-12-23 — Les sept dernières pages, liens et zone du neuf

Sur capture du menu « Plus », Baptiste : « mets maintenant à jour les pages qui ne l'ont pas été avec
la même méthode » (face au réel, Méthode, Confronter, Télécharger, Fiche, À propos, Contact), validé
sur captures. Le même jour : « la zone cliquable est très petite » (les cases de l'accueil, dont le
grand chiffre recouvrait le nom : la case entière mène à la page) et « supprime la zone de tolérance
du neuf » (tableau de la Synthèse : plus aucune fourchette dedans).

