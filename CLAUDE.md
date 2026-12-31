# CLAUDE.md — ce qu'il faut savoir avant de toucher au dépôt

Ce fichier dit l'ÉTAT COURANT et les RÈGLES. Il est chargé à chaque session : il doit rester
court. Le pourquoi détaillé, les mesures et l'historique vivent dans
[`docs/journal/`](docs/journal/) — un fichier par thème, entrées datées, jamais réécrites.

**Règle de tenue de ce fichier** : une règle ici, sa justification là-bas. Pas de chiffre
qui bouge avec les données (erreurs du modèle, décomptes d'épisodes, nombre de tests) :
ils dérivent, et c'est exactement ce qui a fait gonfler ce fichier jusqu'à 2 400 lignes
contradictoires. Une mesure datée va au journal.

## Le projet en une page

Site public **barometre-logement.com** (« Baromètre du Logement ») : conjoncture du
logement en France, prévision des ventes anciennes et du neuf, archive des prévisions
face au réel, 101 pages départementales, et la construction non résidentielle en m² (un
des publics fabrique des matériaux : il compte en m², pas en logements). Tout vient de
sources publiques.

**Le cœur de cible est le PROFESSIONNEL dont l'activité suit les volumes du logement**
(industriels, négoces, directions commerciales, planification, promoteurs ; puis agents,
courtiers, journalistes). Les particuliers sont un bonus d'audience : ils arrivent par
Google sur les fiches départementales, pas par l'accueil. Une lettre mensuelle nationale
(décision du 2026-12-22, journal 05) les fait revenir.

```
fetch_new_sources.py ─► data_manual_input/ ─► DataManager ─► data/*.csv (versionnés) + *.parquet (non)
                                                                   │
            queries.py (DuckDB, une vue par dataset) ◄─────────────┘
                  │
  analysis.py / forecast.py / api/engine.py
                  │
  web/export/web_export.py ─► web/observable/src/data/*.json ─► Observable Framework ─► Cloudflare Pages
```

- **Python** (racine) : acquisition, contrats pandera (`housing_data/`), agrégation SQL
  (`queries.py`), modèle (`forecast.py`), archive (`forecast_archive.py`), export
  (`web/export/`). `api/` est une API Flask **optionnelle** que plus aucune page n'appelle.
- **Site** (`web/observable/`, Node) : lit les JSON, se construit en HTML statique. Le
  seul code serveur est le formulaire de contact (`functions/api/contact.js`).
- **Job hebdomadaire** (`.github/workflows/refresh-data.yml`, lundi) : `fetch_new_sources.py`
  → `forecast_archive.py --record` (le modèle ET Holt-Winters, voir l'archive) → `web_export.py`
  → commit de `data_manual_input`, `data`,
  `web/observable/src/data`, `a-propos.md`, `index.md`. Le commit déclenche Cloudflare.
  Puis `verifier_fraicheur.py` (échoue si une source a un retard anormal) ; tout échec ouvre une
  issue « Alerte » (un commentaire par nouvel échec), refermée au run suivant réussi. Reprise
  le mardi (même job, sans effet si le lundi a tout fait).
- **Versions de calcul figées** (`contraintes.txt`, job et tests) : ne les monter qu'exprès,
  en relisant le diff des JSON (journal 06).
- **Tests** (`.github/workflows/tests.yml`) : pytest (avec Node et Flask, sans quoi la parité JS,
  le SEO et l'API sont sautés) et le build du site, à chaque poussée. Ne bloque pas Cloudflare :
  il dit si le dernier commit est cassé. Lire l'onglet Actions avant de croire un `main` sain.
- **Lettre mensuelle** (`.github/workflows/lettre.yml`, premier lundi du mois) : `envoyer_lettre.py`
  prépare un BROUILLON chez Brevo et un essai à l'auteur, et tient
  le modèle « Lettre : bienvenue » (envoyé par une automatisation Brevo) aux chiffres du mois ; rien ne part aux abonnés sans son clic.
  `web/export/lettre.py` range ce que le site publie (comme la fiche), sans phrase à elle sur les
  chiffres et sans dépendance. Inscription : `functions/api/lettre.js` (double confirmation) et
  `components/lettre.js`, masqué tant que la route n'est pas configurée. Images en PNG dans
  `assets/lettre/`, adresses `/lettre/<nom>.png` à ne jamais changer. La désinscription par le lien
  de l'e-mail de bienvenue bloque l'envoi sans vider la liste : le script la reporte avant chaque
  brouillon, et la route la lève pour qui se réinscrit. Ni suivi individuel des
  ouvertures ni des clics (mentions légales). Réglages : `web/README.md`.
- L'app **Streamlit a été retirée le 2026-09-23** (journal 04). Ne pas la restaurer : le
  site est la seule interface.

## Commandes

```bash
python -m pytest tests/ -q                  # tout ; parité SQL sautée sans entrepôt, JS/SEO sans Node, API sans Flask
python web/export/web_export.py             # doit annoncer 0/8 et 0/102 si rien n'a bougé
python web/export/fond_de_carte.py          # réseau ; fond de carte des départements, à la main (rare)
npm --prefix web/observable run build       # → dist/ (observable build + scripts/postbuild.mjs)
npm --prefix web/observable run dev         # préversion ; ne sert PAS /data/departements/
python fetch_new_sources.py                 # réseau ; --sequential pour déboguer une source
python forecast_archive.py --backfill       # rejoue la rétro-simulation (jamais les lignes publiées)
python forecast_archive.py --calibrate      # recalibre la bande (deux passes, voir plus bas)
```

## L'export du site (`web/export/`)

| Module | Rôle |
|---|---|
| `web_export.py` | orchestration seule : charger, un constructeur par page, écrire ce qui a changé |
| `page_synthese.py` | `faits()` (seule fonction qui lit l'entrepôt) → `rediger()` (phrases, pastilles) |
| `page_marches.py`, `page_locaux.py`, `page_contexte.py`, `page_previsions.py`, `page_archive.py`, `page_departements.py`, `page_carte.py` | une page (ou deux jumelles) chacun |
| `page_archive.py` (suite) | aussi la comparaison des modèles de « Le modèle face au réel », lue dans l'instantané `data/comparaison_modeles.csv` |
| `commun.py` | mise en forme FR (`pct`, `pt`, `milliers`, `abrege`, `mois_annee`), palette, chemins |
| `mesures.py` | faits calculés une fois (stock neuf, taux de transformation, décomposition volume/mix/taille des m²) |
| `verdict.py` | verdict du modèle, sa fiabilité et l'échéance des titres (`fin_annee`), partagés par Synthèse, Prévision et accueil |
| `reperes.py` | **tout ce que rien ne régénère** : repères saisis à la main et mesures datées (relevés depuis moins de six mois, testé) |
| `ecriture.py` | point d'écriture unique : arrondi à 9 chiffres significatifs, garde de contenu |
| `sources_table.py`, `accueil.py` | Markdown réécrit entre marqueurs (`a-propos.md`, `index.md`) |
| `changements.py` | journal « ce qui a changé » (`changements.json`), par différence avec la publication précédente ; repris en flux RSS par `postbuild.mjs`. Une révision de la prévision ne s'y publie qu'à partir d'un point ou d'un changement de sens, jamais pour le seul glissement du mois visé, avec son principal moteur |
| `telechargements.py` | catalogue de /telecharger (`telechargements.json`) : les fichiers de chaque page, colonnes, lignes, dernière date ; hors compteur. `scripts/telechargements.mjs` en tire, au build, les copies à `/donnees/<nom>`, l'index, le ZIP et le classeur Excel |
| `page_neuf_prevision.py` | la prévision des ventes neuves (`neuf_prevision.json`, hors compteur « n/8 ») : lit `forecast_neuf.py`, titre et moteur générés par `redaction_neuf` |
| `synthese_cadrans.py` | les lignes par marché de la Synthèse (crédit, ancien, neuf, non résidentiel), leur phrase, leur projection et le TITRE généré de la page : DÉRIVÉS des payloads `synthese` et `macro`, écrits dans `synthese_cadrans.json` hors compteur « n/8 » (journal 05) |
| `synthese_tableau.py` | le tableau de bord de la Synthèse (`synthese_tableau.json`, hors compteur) : une série mensuelle par marché, sa normale, notre prévision et l'autre chemin de crédit ; DÉRIVÉ des payloads `cadrans`, `comparaisons`, `macro`, `locaux`, un mois absent y reste un trou |
| `page_comparaisons.py`, `redaction_comparaisons.py` | le Baromètre face aux autres (`comparaisons.json`, hors compteur) : ancien et chantiers, prévision, scénario, repères FFB/BPCE/SAFTI, écart expliqué, fiche du mois ; dessiné par `components/comparaisons.js`. Les phrases ne lisent aucune donnée (`tests/test_redaction_comparaisons.py`) |
| `redaction_ancien.py` | les titres générés de la page Ancien (`ancien.json`, `une`) : comme `rediger`, ne lit aucune donnée (`tests/test_redaction_ancien.py`) |
| `fond_de_carte.py` | outil ponctuel : fond de carte des départements, versionné (`departements-geo.json`) |
| `pictos.py` | les cinq pictogrammes de marché, dessinés en isométrie ; GÉNÈRE `components/pictos.js` (testé à jour) |

Règles :

- **Le compteur « n/8 fichier(s) modifié(s) » est une alarme.** Un diff inattendu sur un
  JSON national signale une divergence de calcul. Un refactor doit laisser `0/8` et
  `0/102` ; une régénération délibérée se dit dans le commit. Les départements et le
  Markdown réécrit sont comptés à part, exprès.
- **L'arrondi (`ecriture.arrondir_flottants`) est ce qui rend ce compteur fiable** entre
  Linux (CI) et Windows : en chiffres significatifs (pas en décimales), à 9, jamais sur
  les entiers ni les booléens (journal 02).
- **La rédaction ne lit pas de données.** Toute nouvelle phrase de la Synthèse passe par
  `rediger(faits)`, testable sur des faits fabriqués (`tests/test_redaction.py`).
- **Typographie** : espace avant « % » et « pt », jamais de zéro signé (« 0,0 », pas
  « -0,0 »). Les deux règles vivent dans `commun._variation` ; ne pas formater une
  variation à la main.
- **Le signe arithmétique et le signe ressenti pointent dans le même sens** : un manque
  se dit « manquent à l'appel », pas « de plus » (test + contre-épreuve). Et ne pas
  retourner une formulation juste pour frapper plus fort : c'est un choix d'auteur.
- **Un repère saisi à la main vieillit sous garde** : les repères de `reperes.py` relevés depuis
  plus de six mois font échouer un test. L'accueil dit que ces repères sont relevés à la main.
- **Les champs `title`/`caption` des JSON ne sont plus lus par le site** (les chapeaux sont
  statiques). Les retirer se fait dans une régénération délibérée, pas au détour d'autre
  chose.

- **« Aides & dispositifs » est retirée** (2026-12-22, journal 05), veille comprise : `/actualites`
  redirige vers la Synthèse (`REDIRECTIONS`, `postbuild.mjs`). Une adresse retirée se redirige,
  elle ne finit jamais en 404.

## Texte statique : aucun chiffre, aucun état

Accueil, À propos, mentions légales et les chapeaux de toutes les pages sont du **HTML
rendu au build** : c'est le seul texte que lisent les robots d'aperçu de partage (aucun
n'exécute de JavaScript), et le seul qui reste quand Google abandonne un module.

- **Test avant d'écrire une phrase statique : serait-elle encore vraie dans un an ?** Si la
  réponse dépend des données, elle appartient au générateur. Un chapeau peut geler le
  présent sans écrire un seul nombre (« le collectif s'est retourné »).
- **Les seules exceptions sont GÉNÉRÉES** et ne s'éditent jamais à la main : le tableau des
  sources d'À propos (`sources_table.py`), les passages chiffrés de l'accueil — la
  réponse sous le titre (projection, état du marché, dernier mois publié), l'erreur du
  modèle et l'horizon de bascule — (`accueil.py`), le titre, les cases et
  le paragraphe chiffré des 101 pages départementales et le tableau des départements de la page carte
  (`scripts/postbuild.mjs`, à chaque build), et les textes de `scripts/chapeaux.mjs` :
  chapeaux chiffrés des pages nationales, tableau de /previsions-comparees, titre,
  cases et voisins des fiches, `llms.txt`. Les marqueurs `hm:*` délimitent ce qui est
  réécrit.
- **Ne jamais retirer un commentaire `<!--:empreinte:-->` du HTML construit** : c'est
  l'emplacement d'une cellule, la page sort vide et rien ne le signale au build.
- **Le `<title>` de chaque page est réécrit au build** (`titreDocument`) : le framework y
  ajoute sinon le nom long du site.
- **Jamais de `# ${…}`** ni de chapeau interpolé : ≥ 40 mots statiques avant la première
  section (`tests/test_web_structure.py`).
- **Corriger un chiffre dans la doc ne le corrige pas sur le site** : `grep` la valeur dans
  `web/observable/src/` et `site.config.js` (meta descriptions) aussi.
- **Deux conventions d'horizon coexistent, chacune doit se nommer** : l'archive et ses
  tableaux comptent depuis le dernier mois de DONNÉES ; le verdict, la Synthèse et le
  bandeau de l'accueil comptent en mois devant le LECTEUR. Quand deux mesures voisines
  n'ont pas la même étendue, chacune dit la sienne — et sur les pages grand public, on
  NOMME le mois (« avant février 2027 ») plutôt qu'un horizon (« en deçà de 6 mois »).

## Données et calcul

- **DVF : geo-dvf d'abord, le brut DGFiP en complément** (`build_dvf`, 2026-12-06,
  journal 07). Les années que la DGFiP a publiées et que geo-dvf n'a pas encore reprises
  sont lues dans le jeu brut (`from_raw_dgfip`) ; un trimestre de ce complément sous 60 %
  des ventes du même trimestre un an plus tôt est écarté (millésime incomplet). La
  publication DGFiP entre dans l'empreinte. `verifier_fraicheur.py` surveille `dvf.csv`.
- **Un trimestre départemental incomplet n'entre pas dans `dvf.csv`**
  (`dvf_clean.sans_trimestres_incomplets`, appelé par `ensure_dvf`, journal 07) : ventes sous
  55 % de la médiane du même trimestre des années voisines. Conséquences : la fiche et la carte
  lisent le dernier trimestre COMPLET, les courbes s'interrompent, et une somme nationale n'est
  rendue que si 90 % des départements y sont.

- **Le Parquet est le chemin de lecture, le CSV la copie versionnée et le repli.**
  `warehouse.resolve()` ne retient un Parquet que s'il est au moins aussi récent que son
  CSV (un `git pull` qui apporte des CSV frais bascule donc en repli CSV — voulu).
- **`read_frames()` / `load_or_generate_all()` rendent QUATRE frames, déballées par
  POSITION** : sitadel, ventes_ancien, macro, ecln. `dvf`, `territoires`, `locaux`,
  `locaux_departements` et `logements_departements` ne rejoignent jamais ce tuple : SQL uniquement (l'export les relit
  à part pour le tableau des sources). Ajouter ou retirer un dataset du tuple oblige à relire tous les déballages
  (`web_export.load_frames`, `forecast_archive` et `api/engine` qui lisent `[2]`). Les
  ventes second œuvre synthétiques (`sales`) et les ventes société (`company_sales`) en
  sont sorties le 2026-09-23, faute de consommateur (journal 01).
- **Un dataset sans consommateur se retire.** Il coûte un contrat, une vue SQL, un CSV
  commité chaque semaine et une ligne de chaque déballage ; `git` le garde.
- **`queries.py` est la porte unique des agrégations.** Les agrégateurs d'`analysis.py`
  (`aggregate_*`, `calculate_rolling*`) et `forecast.build_target` ne sont plus appelés :
  ce sont les **références** de `tests/test_queries_parity.py`. Ne pas les supprimer.
- **Une requête = un curseur** (`queries._cur(con)`), jamais `con.execute` sur une
  connexion partagée : sous concurrence, deux threads se volent leur résultat et le
  symptôme est un DataFrame bien formé et FAUX (`tests/test_queries_concurrency.py`).
- **Base 100 = moyenne annuelle 2015**, via `analysis.base_100()`, qui refuse une année
  incomplète.
- **L'accessibilité suit le revenu PAR MÉNAGE** (2026-12-07, journal 05) : la mensualité
  de référence est indexée sur `queries.REVENU_COL` (RDB trimestriel ÷ population ÷
  ménages par habitant des comptes annuels), aussi sur les fiches départementales
  (`mensualite_2015`). `revenu_col=None` rend la mesure à mensualité constante : référence
  de parité, jamais publiée. Sans revenu 2015, la requête échoue plutôt que de retomber
  sans le dire. Le repère officiel tracé à côté est le rapport prix/revenu de l'OCDE,
  inversé ; l'INSEE ne publie pas d'indice d'accessibilité.
- **Régime de lecture selon la série** (`analysis.headline_momentum`) : SIT@DEL et ECLN
  sont CVS-CJO → momentum séquentiel (3 mois vs 3 précédents), jamais comparés à n-1 ;
  l'IGEDD (reconstruite d'un cumul) → 12 mois + `plateau_months`. Chaque carte porte le
  momentum ET le niveau (`level_context`, référence `LEVEL_REF_YEARS` = 2010-2019, qui
  sert aussi au taux de transformation).
- **`DelaiEcoulement` (ECLN) est en TRIMESTRES** : ×3 pour des mois.
- **Surfaces SIT@DEL** : les séries CVS de surface ne sont pas additives ; l'entrepôt garde
  la somme des 4 types (≈ 0,8 % sous le total SDES, voulu).
- **Locaux non résidentiels (`locaux`)** : deux niveaux dans `Type`. Les 4 destinations
  s'additionnent exactement au total SDES (vérifié au parse) ; les sous-destinations sont
  DÉJÀ dans la leur. Un total se lit sur `Niveau = 'Destination'`, jamais en sommant tout.
  Séries en **date de prise en compte** (chantiers en retard, non révisés) : on ne les
  compare aux logements qu'en cumul 12 mois. Lecture 12 mois vs 12 précédents (trop
  bruitées pour le séquentiel), niveau vs **2010-19** (comme les pages logement : aligné le 2026-12-12, journal 05), et pas
  de taux de transformation (journal 05).
- **Locaux par département (`locaux_departements`)** : BRUT seulement (le SDES ne publie
  pas mieux), format large, une valeur mensuelle peut être négative. Les régions ne sont
  PAS stockées : elles se recalculent en SQL (`queries.locaux_territoires`), exactes — le
  fichier régional sert de contrôle à la collecte, un écart d'un m² l'arrête. Le niveau
  de référence y a la définition de `analysis.level_context`, sinon deux « écarts à
  2010-19 » différents s'affichent pour la même série (test de parité).
- **Logements par département (`logements_departements`)** : la déclinaison locale de
  `sitadel` (même jeu SDES), BRUT, en date réelle estimée, deux types (individuel ;
  collectif + résidences) qui partitionnent le total — contrôlé à la collecte, comme la
  somme des départements contre les régions. Mayotte absente. Niveau vs **2010-19** (celle
  des pages nationales du logement). Les cumuls territoriaux des locaux et
  des logements passent par UNE fonction, `queries._cumuls_territoires` (journal 07).
- **Pas de m² dans l'ancien** : la surface moyenne d'une vente ne bouge pas (des m²
  vendus recopieraient les ventes) et m² vendus ≠ m² rénovés (journal 05).
- **Ce qui reste en pandas y reste exprès** : `forecast.build_target` (référence),
  `tx12.resample("QS")` (transformation du modèle).
- **`api/engine.py` n'importe jamais Flask** (c'est ce qui permet à l'export de l'appeler
  en Python). Aucune logique métier dans `routes.py`. Dates `YYYY-MM-DD`, jamais de `NaN`
  dans une réponse.
- **Calculs en double Python/JS, à garder alignés** : `forecast.confronter` ↔
  `confronter`, `forecast.scenario` ↔ `computeScenario` (`src/components/api.js`),
  vérifiés par `tests/test_web_js_parity.py`. Le CSV de ventes d'un visiteur ne quitte
  jamais son navigateur.
- **« Confronter vos ventes » applique la doctrine du modèle** (refonte du 2026-12-06, règle
  durcie le 2026-12-22, journal 05) : évolutions sur un an de cumuls 12 mois, jamais des
  niveaux ; décalage choisi sur les deux premiers tiers, jugé sur le dernier. Un indicateur
  ne « tient » (`forecast.tient`, port `api.js`) que s'il a au moins un mois d'avance, bat le
  hasard, et, hors échantillon, explique au moins 30 % ET mieux que les ventes du visiteur
  décalées d'autant, **avec et sans la crise sanitaire**. Le pont vers la prévision ne
  s'affiche que pour un lien qui tient, sur l'ancien ou les chantiers tous logements, et
  jamais sur l'exemple (ce serait une prévision des matériaux que le site ne suit pas).
  Exemple : la production de matériaux (`confronter.json`, hors compteur) ; la page dit la
  même chose que la page Neuf : même cycle que les chantiers, sans avance utile.
  Phrases : `components/redaction-confronter.js`.

## Le modèle de prévision et l'archive

Détail et mesures : journal 06.

- **Deux natures de lignes, jamais agrégées ensemble** : `archive` (publiée le jour même,
  intouchable) et `retro` (recalculée après coup). Tout chiffre publié dit laquelle.
- **Ce qui est publié ne se réécrit pas.** `--backfill` rejoue les `retro`, jamais les
  `archive`. Le réalisé n'est pas stocké (joint à la lecture, la source révise) ; la
  référence naïve, elle, est stockée.
- **La référence naïve est toujours publiée à côté**, et toute phrase sur qui gagne est
  GÉNÉRÉE depuis l'archive. Le modèle perdait contre elle aux horizons courts ; depuis le
  fondu de court terme (2026-12-12) les rétro-simulations la battent partout, l'archive en
  direct, publiée avant, la juge encore.
- **Fenêtre de rétro-simulation : depuis 2009** (`BACKFILL_START`), pas 2022 — la fenêtre
  courte ne couvre que l'épisode que le modèle réussit le mieux.
- **Recalage sur le dernier mois de VENTES** (`anchor_of(..., macro=, lags=)`,
  `FADE_MONTHS = 9`) : l'écart est mesuré au dernier chiffre de ventes, indicateurs pas
  encore publiés reportés à plat comme dans la projection (adopté le 2026-12-06 ; avant, au
  dernier mois ajusté, d'où une marche au premier mois). 9 est le milieu d'un plateau
  mesuré, ne pas « l'optimiser ». Le moteur et la rétro-simulation passent `macro` et
  `lags` ; sans eux, `anchor_of` rend l'ancienne mesure (tests, comparaisons).
- **La bande est calibrée sur l'archive** (quantiles 10/90 de l'erreur SIGNÉE par
  horizon, `data/forecast_band.csv`). `--calibrate` fait deux passes dans cet ordre ; un
  horizon vu moins de 20 fois retombe sur la bande constante.
- **Étage 1** : taux de crédit ~ OAT 10 ans décalée (`RATE_DRIVER`, décalage cherché).
  L'Euribor en est sorti le 2026-08-25 (dégradait hors échantillon) mais reste une série
  publiée. **Étage 2** : ventes ~ taux + intentions d'achat + chômage, décalés.
  **Court terme** (`forecast.court_terme`, adopté le 2026-12-12, journal 06) : le même
  sans les intentions, recalé de même ; la projection part de lui et glisse vers l'étage 2
  avec le poids du recalage (`_fade`, `FADE_MONTHS`). Moteur, rétro-simulation et
  décomposition passent `court` : sans lui, `forecast_path` rend le modèle complet seul. Fenêtre
  d'entraînement extensible (mesuré meilleure que glissante) ; prédicteurs reportés à plat
  au-delà de leur dernier point (mesuré meilleur que les anticipations de marché).
- **Porte d'entrée d'un prédicteur** : ≥ 5 % d'erreur évitée HORS échantillon sur ≥ 3 des
  4 blocs d'horizon (1-3, 4-6, 7-12, 13-18), mesurée APRÈS le recalage. Jamais sur le R².
  Les idées refusées sont publiées dans `reperes.REFUTATIONS` : ne pas les re-tester sans
  raison nouvelle. `forecast.py` garde ses trois colonnes en dur tant qu'aucun quatrième
  prédicteur ne passe.
- **Porte d'une correction SANS paramètre** (ni variable, ni coefficient de plus : où se
  mesure le recalage, comment se lit une entrée existante) : elle n'a pas à franchir la
  porte des prédicteurs, conçue contre le surapprentissage. Elle entre si elle ne dégrade
  AUCUNE des 4 plages, ni en erreur ni en sens annoncé, et évite ≥ 5 % d'erreur sur au
  moins une. Règle posée le 2026-12-06 (journal 06) : le recalage au dernier mois de ventes
  l'a passée, le lissage des intentions y a échoué (sens), l'étage 1 dans l'étage 2 aussi.
- **Le régime se lit sur le CRÉDIT, pas sur l'OAT** (mesuré le 2026-12-06, journal 06 :
  l'OAT distingue bien moins les périodes où le modèle réussit) ; le mouvement de l'OAT est
  publié À CÔTÉ, comme ce que le crédit va faire.
- **Les titres visent la FIN DE L'ANNÉE SUIVANTE** (`verdict.fin_annee`, « fin 2027 » ; choix de
  Baptiste, 2026-12-22, journal 05) : la même échéance sur l'accueil, la Synthèse, la fiche et
  Prévision, avec SA fiabilité à côté ; c'est l'horizon d'un budget, pas un choix de fiabilité.
  Le mois plus lointain de la projection ne se lit que sur /previsions. Le neuf s'arrête à son
  dernier trimestre prévu et le nomme.
- **Chantiers jusqu'à fin d'année suivante, ventes à quatre trimestres** (2026-12-22, journal 06) :
  `forecast_neuf.horizon_chantiers` (4 ou 5 trimestres, jamais plus que mesuré). Les ventes à cinq
  trimestres n'annoncent le bon sens qu'une fois sur deux : ne pas les prolonger. L'archive garde la
  première prévision par millésime ET par échéance.
- **Le verdict du modèle vise un mois à six mois du LECTEUR** (`verdict.MOIS_DEVANT`), borné par
  `HORIZON_MIN` (plancher gardé même depuis que la naïve est battue partout) et par `informative_months` (au-delà, la
  trajectoire se répète). Allonger l'horizon flatte la fiabilité : ce n'est jamais un motif.
- **Pas de R² en carte de tête** (résidus autocorrélés) ; les écarts-types Newey-West
  publiés sont une borne basse, pas la mesure de l'incertitude.
- **Les permis ne précèdent pas les mises en chantier** dans cette série (mesuré puis
  réfuté) : le site publie un taux de transformation, pas une prévision des chantiers.
- **Les VENTES de logements neufs ont leur prévision** (`forecast_neuf.py`, 2026-12-16,
  journal 06) : croissance du cumul 4T des réservations ECLN (brut, nouvelle construction,
  depuis 1995, `build_ecln_nc`), régression directe sur l'élan et la variation d'OAT sur un
  an, moyennée 50/50 avec Holt-Winters ; quatre trimestres publiés. La régression de niveau de
  l'ancien y échoue (refusée, journal 06). **Le gain tient au cycle de taux 2022-23** : la
  page le dit, avec un chiffre calculé (`evite_par_periode`), jamais gelé. Archive en direct
  `data/archive_ventes_neuf.csv` (première passe par millésime, jamais réécrite) ; la
  rétro-simulation se recalcule à l'export et ne se mêle jamais à elle. Sortie
  `neuf_prevision.json`, HORS compteur « n/8 ». Une seule série de ventes aux particuliers sur la
  page : celle du modèle et de son archive (brut, nouvelle construction).
- **Les MISES EN CHANTIER ont leur prévision depuis le 2026-12-16** (même module, journal 06) :
  mêmes deux variations plus la croissance des VENTES sur deux trimestres (elles précèdent les
  chantiers de un à deux trimestres ; les permis, non), moyennée avec Holt-Winters sur la série
  SIT@DEL trimestrielle ; archive `data/archive_chantiers.csv`, sortie
  `neuf_chantiers_prevision.json` (hors compteur). Mesurée sur les deux sous-périodes (avant
  2020 et depuis), le gain tient dans les deux : à la différence des ventes, il ne dépend pas du
  seul cycle de taux.
- **Holt-Winters a son archive EN DIRECT** depuis le 2026-12-06
  (`data/archive_holt_winters.csv`, `forecast_archive.holt_winters_rows`, même
  spécification que le banc d'essai) : une prévision par millésime de données, la
  première, jamais réécrite, jugée contre la première passe du modèle (phrase générée de
  « Le modèle face au réel »). La combinaison avec Timestral n'y est pas (torch).
- **L'archive en direct se juge sur la PREMIÈRE passe de chaque millésime**
  (`page_archive._premiere_passe`), jamais la dernière, mieux informée.
- **La comparaison des modèles est un INSTANTANÉ DATÉ** (`data/comparaison_modeles.csv`,
  colonne `mesure_le`) : Holt-Winters et Timestral, produits par `bench/tsfm_benchmark.py`
  (torch + poids Hugging Face, lancé par `tsfm-benchmark.yml` sur les branches `bench/**`),
  puis copiés à la main. Le job du lundi ne le refait pas. Le réalisé n'y est pas stocké
  (joint à l'export, comme l'archive) ; le modèle publié et la naïve sont relus dans
  l'archive, la combinaison recalculée. Que des lignes `retro` : jamais comparées aux
  `archive`. La phrase de statut (`page_archive._statut`) est générée : elle dit ce qui
  est publié et suit le seuil d'entrée. Journal 06.

## Le front (`web/observable/`)

- **`site.config.js` est la source unique d'identité** (URL, titres, descriptions, NAV,
  logo), lue par le `<head>`, `postbuild.mjs` et les tests.
- **La navigation est groupée par ÉCHELLE** (`SECTIONS` : France entière, Par département,
  Prévision, Vos outils, Le site), jamais par public — les publics se croisent. Mêmes
  groupes dans la barre latérale (téléphone) et le pied de page (le menu statique, masqué
  dès 1008 px, où le menu horizontal prend le relais). Un
  libellé peut changer, une URL jamais (journal 05). `observablehq.config.js` ne
  porte que le rendu. Aucune URL d'hébergement en dur : `HM_SITE_URL`, repli sur le domaine.
- **Sur téléphone, une barre fine** (nom du site, bouton « Menu », posée par `postbuild.mjs`)
  ouvre la barre latérale ; elle est masquée dès 1008 px. Les raccourcis de menu vers une
  section de page (`RACCOURCIS`) ne sont pas des pages. La **frise de période n'est plus dans
  le menu** : chaque page qui appelle `periodFilter` porte `<div id="hm-period-slot"></div>`
  avant son premier graphique, sans quoi la frise ne s'affiche pas (journal 05).
- **L'accueil est ÉDITORIAL** (direction A, maquette du 2026-12-22, journal 05) : une idée par bande,
  pleine largeur. L'ancien puis le neuf (bande encre), chacun un très grand chiffre à gauche,
  sa lecture à droite et sa courbe dessous (`components/courbe-pleine.js`), avec UN lien, en brique le seul chiffre à venir ; puis quatre grands chiffres (prix de l'ancien, crédit, non
  résidentiel, rénovation : `comparaisons.json`, `cases`), le département et la carte, « Pourquoi
  s'y fier » et « Ce qui a changé » (ancre `#revenir`, visée par le flux). JAMAIS de texte
  par-dessus le dessin : échelle, années, normale chiffrée et zone « Prévision », dix ans sur un seul
  écran (lisibilité demandée par Baptiste, 2026-12-23).
  Pas de catalogue des pages ni de cartes de tâches.
- **Sur l'accueil, l'ancien montre le SCÉNARIO quand les deux chemins de crédit diffèrent** (choix de
  Baptiste, 2026-12-23) : le titre donne son chiffre et dit « si le crédit suit les taux de marché » ;
  la courbe ne trace que lui, en pointillé, dans une zone « Scénario », sur la zone d'incertitude de
  la prévision à crédit inchangé, sans texte sur elle ni ligne centrale (`couloir`, demande de
  Baptiste, 2026-12-23 ; le scénario n'a pas de fourchette à lui) ; la
  fourchette du texte se nomme « à crédit inchangé » et la prévision centrale se lit au repli. Quand
  ils coïncident, l'accueil revient à la prévision et sa bande. Les autres pages gardent « −8 à −10 % ».
  Les autres prévisionnistes sont des losanges gris au mois qu'ils visent (décembre), légendés à
  droite de la courbe (le nom mène à la publication), sans phrase sur eux. Sur les chantiers, moins de 3 % d'écart se titre « Stable ». Chaque bande
  s'ouvre sur son marché, « Logement ancien » et « Logement neuf » (`accueil.SURTITRES`), liens vers leur page, précédés
  de leur pictogramme (en traits blancs, sans fond, sur la bande encre : ni pastille ni carré clair). Aucun
  grand titre n'est un lien (le permalien du framework est retiré au build).
- **Aucune page n'a de barre latérale sur ordinateur** (choix de Baptiste, 2026-12-23 ; `MENU`,
  `postbuild.mjs` : classe `hm-large` et menu horizontal, « Plus » liste le reste de `NAV`, groupé par
  `SECTIONS`), et la
  colonne passe à 80 rem ; sur téléphone, la barre et son bouton restent. Le sommaire « Sur cette
  page » ne sert que Méthode et les mentions légales. La préversion `dev` montre encore la barre (posé au build).
- **Compteur de visites : GoatCounter, actif** (`COMPTEUR` dans `site.config.js`, décision du
  2026-12-06) : une image, sans cookie, sans le script de GoatCounter (`COMPTEUR_HEAD`). Il
  envoie aussi les paramètres `utm_*` et quelques actions par leur seul nom (téléchargement,
  export, fiche, scénario, import de ventes, contact), jamais un contenu. Les mentions
  légales le déclarent, et `test_web_compteur.py` interdit de les faire diverger du code.
- **Une 404 réelle** (`src/404.md`) : sans elle, Cloudflare sert l'accueil en 200.
- **Aucune requête vers un tiers, sauf le compteur.** Les polices (Source Sans 3 pour le texte,
  Source Serif 4 pour les titres et les grands chiffres) sont servies par le site :
  `assets/fonts/`, copiée à `/fonts/` par `postbuild.mjs` (la préversion `dev` ne la sert
  pas et retombe sur la pile système). Ne pas réintroduire Google Fonts ni aucun script
  tiers : c'est la promesse des mentions légales. Seule exception, l'image du compteur.
- **Ce que le site garde dans le navigateur est déclaré dans les mentions légales** : la période de la frise des années
  (`hm.period.v1`) et, seulement si la case est cochée, le fichier de « Confronter vos
  ventes » (`hmCompanySales`). Toute nouvelle clé
  `localStorage` s'y ajoute, et chaque accès reste dans un `try`.
- **La charte graphique (maquette validée le 2026-12-07, journal 05)** : une encre, un accent,
  des neutres, tout dans `web/theme.json`. Le CODE DES DONNÉES est `donnees`, le même partout :
  réalisé = encre en trait plein, prévision = accent (brique) en pointillé, fourchette =
  accent pâle, comparaison (naïve, médiane, autres prévisionnistes) = gris. Jamais la brique
  sur un réalisé ni le bleu sur une prévision. Aucun emoji dans l'interface (test de la
  navigation). Pastille d'état = rond + signe « + = − » (`hm.js`, `pastilleEtat`) ; variation
  = flèche pour le SENS, couleur pour l'EFFET (`etiquetteVariation`, `effet` volume / inverse
  / neutre : un prix est neutre, un taux qui monte est ▲ en brique) ; bleu et brique, jamais
  vert et rouge. Prose ≤ 42 rem, figures et grilles 80 rem. Étiquettes à coins de 4 px,
  pilules réservées aux actions ; trois encadrés (à retenir, note, attention), sans liseré.
  **Tout changement visuel passe d'abord par une maquette** (Claude Design) que Baptiste valide.
- **La charte d'illustration (validée le 2026-12-14, journal 05)** : des images faites de nos
  données, jamais d'ambiance ; encre, brique (prévision seule) et neutres chauds du papier
  (`ui.papier`) pour les dessins, le bleu pour les données seulement. Les pictogrammes
  (cinq marchés, plus Synthèse, Prévision, Le modèle face au réel, Carte, Télécharger ; la brique
  n'y sert qu'au PRÉVU, en pointillé) sont dessinés dans `web/export/pictos.py`, qui GÉNÈRE `components/pictos.js` (ne pas
  l'éditer). On s'inspire de la mise en scène de Liais, jamais de ses dessins.
- **Le site est sur fond crème** (`brand.bg`, validé le 2026-12-14 sur captures, journal 05) :
  menu du téléphone un cran plus soutenu (`brand.surface`), « Aller plus loin » sur une bande
  blanche pleine largeur (`ui.papier`, ancre `#aller-plus-loin`), gris chauds pour filets,
  jauges et bande de normale. Les graphiques Plot sont transparents (`--plot-background`) :
  aucun fond blanc en dur dans un nouveau graphique.
- **Les pages n'importent jamais `npm:`** : tout passe par `src/components/hm.js`, qui pose
  aussi la **locale française de d3** (graduations « 1 000 », mois « janv. »). Vignettes :
  `{...TIP}` en option de marque, jamais en CSS. `multiLine` pose sa légende dès deux
  séries.
- **Six façons de faire disparaître du contenu sans que le build le dise**, toutes
  couvertes par `tests/test_web_structure.py` : `viewof` (syntaxe notebook), erreur de
  syntaxe dans une cellule, identifiant non importé, bloc ```` ```js ```` collé sous un
  `<div>` sans ligne vide, `display()` d'un `` html`` `` vide (affiche `null`), une entrée
  `view()`/`Generators.input()` lue dans SA propre cellule (elle y vaut le générateur).
  Et un `${…}` n'est interpolé que dans le CONTENU d'un élément, jamais dans un attribut
  brut. Une ancre morte, elle, sort en simple AVERTISSEMENT du build (« broken link ») :
  le lire ; le framework retire « ² » et « œ » des ancres.
- **Accent grave dans un littéral gabarit** (le CSS de `observablehq.config.js`, un
  commentaire HTML dans une cellule) : il referme la chaîne. Ne jamais citer un
  identifiant entre accents graves à ces endroits.
- **Le format des pages de marché et de prévision** (maquette « Quatre pages plus directes »,
  validée le 2026-12-14, étendue à la demande de Baptiste) : le `# titre` statique se lit en
  surtitre (`<div class="hm-page-une" hidden>`), le titre et le sous-titre sont GÉNÉRÉS
  (`.hm-une`, `.hm-sous-une` ; pour les robots, `pageUne` dans `chapeaux.mjs`), un chapeau
  statique court (`.hm-lead-court`, encadré par deux blocs posés au build : les étiquettes de
  fraîcheur `.hm-fraicheur` avant, les pastilles « Voir aussi » `.hm-suite` après, `chapeaux.mjs`
  `chapeauEntete`), la frise avec préréglages (`presets`, `defaut` pour un
  premier passage), un graphique de tête, puis un ÉCRAN par conclusion (`section.hm-ecran` :
  titre généré à gauche, figure à droite) et le reste replié sous « Aller plus loin »
  (`.hm-replis`). Les titres d'écran viennent de modules de rédaction purs, testés sur des
  faits fabriqués (`redaction_ancien`, `redaction_neuf`, `redaction_locaux`,
  `redaction_credit`, `synthese_cadrans.titres_pages`), ou du JS de la page quand ils ne
  lisent que son JSON (Prévision, Le modèle face au réel). Espace insécable avant « % » et
  « : » dans tout titre généré. Le socle commun neuf/ancien n'existe plus. Sur le neuf, les résidences gérées sont un segment À PART du collectif
  (surface par logement deux fois moindre) ; `segments_m2` donne les m² par segment.
- **Ancien et Neuf s'ouvrent comme l'accueil** (2026-12-23, journal 05) : marché et pictogramme en
  grand, puis la courbe de l'accueil (`courbe-pleine.js`, fond crème sur les deux pages : la bande
  encre ne sert qu'à séparer le neuf de l'ancien quand les deux sont sur la même page), sources en
  lien ; sur Ancien le scénario de crédit est un rond creux. La frise de période est sous le titre
  (demande de Baptiste : elle reste en haut), sur le fond de la page ; les deux pages s'ouvrent TOUJOURS sur dix ans, sans lire ni écrire la
  période partagée des autres onglets (`memoire: false`, demande de Baptiste) ;
  elle règle la courbe de tête (une période passée masque la prévision) et les graphiques repliés
  sous « Aller plus loin ». Sur le Neuf, les permis de construire sont une courbe grise fine sur la
  même échelle, nommée au-dessus du dessin avec la moyenne 2010-19. Le Neuf titre et mène sur les LOGEMENTS MIS EN CHANTIER,
  comme l'accueil ; les m² restent sous « Aller plus loin » et face aux matériaux.
- **Chantiers et production de matériaux** (page Neuf, maquette du 2026-12-22, journal 05) : deux
  réalisés en écart à la moyenne 2010-19 (m² 12 mois, IPI NAF 23 sur 3 mois), jamais présentés
  comme une avance : ils bougent ensemble. Titre et phrases dans `redaction_neuf`.
- **La Synthèse est un TABLEAU DE BORD par marché final** (direction B, maquette du 2026-12-22,
  journal 05 ; `components/tableau-marches.js`) : un titre GÉNÉRÉ (générique si un marché manque,
  jamais à moitié vrai), puis une ligne par marché dans l'ordre crédit, ancien, neuf, non
  résidentiel, rénovation : VERDICT, valeur, évolution sur un an, écart à la normale 2010-19, courbe, et la
  suite (la nôtre en brique, les autres en gris avec lien vers la source). Trois commandes : le
  chemin du crédit, la période, le mois (curseur partagé par les cinq courbes). La page s'ouvre
  sur « Suit les taux de marché » (choix de Baptiste, 2026-12-23), la prévision centrale restant en
  filigrane. Le choix de crédit ne joue que sur le crédit et l'ancien, et le SCÉNARIO n'a pas de fourchette : la page le dit.
  Le neuf s'y lit en MISES EN CHANTIER, évolution sur un an, parce que la FFB en prévoit ; la
  rénovation est un solde d'opinion de l'INSEE : ses écarts sont des points, jamais des
  pourcentages. Le chapeau statique, dessous, sert de mode de lecture. Puis nos prévisions face à
  celles des autres, une ligne par chiffre, avec « Aujourd'hui » et la normale en repères et
  l'écart à aujourd'hui (ancien et chantiers). Les m² du neuf (cadran interne `neuf_m2`) ne sont
  plus le titre de la page Neuf. Les phrases des cadrans, les piliers et « À retenir » restent
  dans les JSON (titres, fiche, lettre) sans s'afficher ici. Le signal crédit vient de
  `page_synthese.credit_engage` — la même fonction que les cartes de la page Crédit — et se
  tait sous `SIGNAL_CREDIT_PT` d'écart projeté.
- **Aucune zone de fourchette dans le tableau de la Synthèse** (demande de Baptiste, 2026-12-23) :
  seuls les chantiers en avaient une à l'écran. La fourchette reste dans la section du dessous et
  sur les pages. **Les cases « grands chiffres » de l'accueil sont cliquables en entier.**
- **Le verdict de la Synthèse regarde DEVANT** (`synthese_tableau.verdict`, 2026-12-23, journal 05) :
  un mot, une flèche et une couleur, jamais la couleur seule ; le sens prévu passe avant le niveau,
  la règle est écrite sous le tableau, et sans prévision du site il lit la FFB et le dit. Prune
  (`verdict.repli`) et non brique, réservée au prévu. Ne pas le confondre avec les pastilles, qui
  lisent le dernier mois et gardent leur confirmation à deux mois.
- **Deux chemins pour l'ancien, une seule prévision** (2026-12-22) : « crédit inchangé » est la
  prévision centrale, archivée et jugée ; « crédit suivant l'OAT » (`engine.scenario_oat`) est un
  SCÉNARIO, en points, sans fourchette, jamais appelé prévision, jamais archivé. Partout où il
  s'affiche, la page le dit. Les TITRES donnent les deux en un chiffre (« −8 à −10 % »,
  `redaction_comparaisons.couple`), la phrase dessous dit lequel est lequel, puis la fourchette et
  ce que vaut le sens annoncé. Seule exception, l'accueil, qui titre le scénario (« Le front »).
- **/previsions-comparees se lit comme l'accueil** (2026-12-23, journal 05) : l'ancien puis le neuf
  (bande encre), chacun son surtitre en lien, la courbe de l'accueil et un tableau « qui prévoit
  quoi » dont les noms mènent aux sources. L'explication de l'écart avec la FFB reste À DÉCOUVERT
  (elle manquait à Baptiste quand elle était repliée). Le grand titre cite l'ancien d'abord.
- **Face à qui suppose un crédit plus cher, montrer aussi notre scénario** (rond creux,
  `notre_scenario`), jamais à la place de la prévision. Et l'OAT publiée après le trimestre d'où
  part la prévision du neuf se dit avec son effet (`forecast_neuf.sensibilite_oat`) : un calcul,
  ni archivé ni jugé.
- **Un écart avec un autre prévisionniste s'explique et s'additionne** : point de départ plus
  trajectoire égalent l'écart affiché (testé). Un cumul sur douze mois qui tient peut cacher des
  mois qui ralentissent : la page Neuf montre aussi le rythme mensuel des chantiers.
- **Non résidentiel, Crédit, Prévision et fiches se lisent comme Ancien et Neuf** (2026-12-23,
  journal 05) : marché et pictogramme en grand sur toute page à `.hm-page-une` (la fiche garde son
  en-tête, et nomme le marché sur chaque écran), courbe de tête `courbe-pleine.js`, dix ans à
  l'ouverture sans la période partagée (`memoire: false`). Sur le non résidentiel, locaux en encre,
  logements en gris, sans prévision (`sansPrevision`). Sur /previsions, le scénario est un rond
  creux, sans trajectoire. Sur la fiche, les permis en gris sur les logements. Les noms BPCE, SAFTI
  et Crédit Logement de la page Crédit sont des liens.
- **Les pages sans marché suivent le même en-tête** (2026-12-23, journal 05) : nom en grand et
  pictogramme (`confronter`, `fiche`, `apropos`, `contact` dans `pictos.py` ; masqué à
  l'impression de la fiche). Le modèle face au réel et le détail de Méthode s'ouvrent sur dix ans
  (`memoire: false`). Sur /donnees la frise ne règle que la courbe, jamais la mesure.
- **La page Crédit situe notre taux projeté face à BPCE, SAFTI et Crédit Logement**
  (`macro.json`, `autres_taux`, repères datés de `reperes.py`) : en gris, avec leur source ; ces
  taux ne mesurent pas la même chose, la page le dit et compare les directions, pas les dixièmes.
- **`marketChart` porte la normale et la prévision** : `bande` (période de référence en
  gris), `prevision` (trajectoire et fourchette, vue cumul 12 mois seulement, code des
  données). La prévision se trace sur l'ancien et, sur le premier
  graphique du Neuf, sur les mises en chantier seules (`previsionSerie`) ; les permis ne sont pas prévus.
- **Dans le neuf, nommer ventes OU chantiers** (« les ventes du neuf reculent », « les chantiers
  repartent ») : ils vont parfois en sens contraire. Une variation d'OAT dit sa date (dernier
  mois, ou moyenne du trimestre). Bornes d'une fourchette de ventes : à la dizaine de milliers.
- **Le crédit projeté se dit « au plus tôt en »** quand son chemin est plus rapide que tout ce
  que la série a connu (`credit_engage.date_incertaine`) : le niveau tient, pas le mois.
- **Le score en direct accompagne le score rétro-simulé sur l'accueil** (`accueil.score_direct`),
  jamais additionnés.
- **Dans un gabarit `html`, pas de `\u00a0` dans le texte** : il s'affiche tel quel ; écrire
  `&nbsp;` (testé, comme « Invalid Date », `undefined` et `NaN` dans le HTML écrit au build).
- **Le format des fiches départementales** (maquette du 2026-12-22, journal 05) : l'activité
  d'abord, le prix ensuite ; titre, sous-titre et quatre cases écrits au build, quatre écrans, le
  reste replié. Toutes leurs phrases viennent de `components/redaction-departement.js` (module pur,
  partagé par la page et `postbuild.mjs`, `tests/test_redaction_departement.py`). Le `<title>`, la
  description et le surtitre gardent le PRIX : c'est ce que cherche Google (choix de Baptiste).
- **Pages départementales** : une route paramétrée (`src/departement/[code].md`) ;
  `FileAttachment` n'y marche pas (vérifié), les données sont copiées par `postbuild.mjs` à
  `/data/departements/<code>.json` et lues par `fetch()`. Budget 10 Ko par fichier, écrits
  en JSON COMPACT (`ecrire_si_change(compact=True)`), budget testé (`test_carte.py`) ; les 4
  départements hors DVF (57, 67, 68, 976) ont une page qui explique l'absence — et
  reçoivent quand même le profil INSEE, les logements neufs (sauf Mayotte) et les
  locaux, qui ne dépendent pas de DVF. Les
  repères partagés avec la carte (par habitant, rang) viennent des MÊMES fonctions
  (`mesures.locaux_indicateurs`, `mesures.percentiles`). Pas de prévision régionalisée.
- **La carte s'ouvre en trois boutons** (ventes, mises en chantier, prix), le catalogue derrière
  « Tous les indicateurs » ; `?mesure=<clé>` en vise un. L'évolution des chantiers par territoire
  est sur données BRUTES : son total France n'est pas celui, corrigé, de la page Neuf (dit sur la
  carte). La page Neuf compte les régions avec la même mesure, sans classement.
- **Un lien vers une section repliée l'ouvre** (`ouvrirRepliVise`) : l'ancre va sur le `<details>`
  ou dans son contenu statique, jamais dans un `display()`.
- **La fiche du mois tient sur UNE page A4** : après tout ajout, l'imprimer en PDF et compter.
- **Carte des départements** (`carte.md`, `page_carte.py`, `carteDepartements` et
  `nuageDepartements` dans `hm.js`) : elle DÉCRIT, elle ne classe pas — pas de score, pas
  de « gagnants » (la porte Territoires a été manquée, journal 07 ; la page le montre).
  Couleurs validées dans `web/theme.json` (`carte`) : une teinte pour une grandeur (classes
  de quantiles), deux teintes et un gris au pivot pour un écart, HACHURES pour « non
  renseigné » (un gris plein se lirait « zéro »). Le fond de carte est versionné et
  pré-tourne ses encarts pour la projection de `hm.js` : les deux doivent rester alignés
  (`tests/test_carte.py`). `components/theme.js` est GÉNÉRÉ : un nom ajouté au thème sans
  régénération casse toutes les pages dans le navigateur, sans erreur de build
  (`test_theme_js_est_a_jour_de_theme_json`).
- **Les adresses `/donnees/<nom>` ne changent jamais** (page /telecharger, maquette validée
  le 2026-12-07) : le nom servi est dans `telechargements.CATALOGUE`, découplé du fichier
  source. Un champ peut s'ajouter, aucun ne disparaît sans ligne au journal des changements.
  ZIP et XLSX sont fabriqués au build, rien de binaire n'est commité. La fiche du mois
  (/fiche, une page A4 pour comité de direction) ne lit que `comparaisons.json` et la date de
  `synthese.json`, et n'écrit aucune phrase à elle.
- **À propos tient sur un écran, le contact a sa page** (maquette du 2026-12-22, journal 05) :
  à `/a-propos`, le titre, qui écrit, puis cinq replis (`ouvrirRepliVise` ouvre celui qu'une ancre
  vise) ; le formulaire est à `/contact`. Deux entrées du menu ne visent jamais la même page
  (elles se surlignent ensemble).
- **Le formulaire de contact** : l'adresse de destination n'entre JAMAIS dans le dépôt
  (`CONTACT_TO`, `RESEND_API_KEY` côté Cloudflare) ; sans elles la route répond 503.
- **/methode-prevision s'ouvre sur l'essentiel, le détail est replié** (maquette du
  2026-12-14) : quatre étapes dépliables (aucune formule) à côté d'un schéma de flux tiré
  des vraies séries, la fiabilité par horizon contre la naïve (titre généré), d'où vient la
  prévision en cours, cinq idées écartées ; puis TOUT l'ancien contenu dans
  `<details class="hm-detail">`, qui s'ouvre seul quand l'adresse vise une de ses ancres.
- **/previsions est GRAND PUBLIC, /methode-prevision porte le reste** (scission du
  2026-10-17, refonte du 2026-10-20, journal 06) : verdict, courbe zoomée, « d'où vient ce
  mouvement » (`engine.decomposition`, qui doit s'additionner exactement à la prévision —
  `tests/test_decomposition.py`), « jusqu'où s'y fier » en mois nommés et scénarios en
  unités parlantes d'un côté ; schéma, étages 1 et 2, recalage, bandes d'indicateurs,
  régime, comparaison des modèles et idées écartées de l'autre. Sur /previsions : chiffres
  arrondis, UNE seule mesure de fiabilité (plus, quand le modèle y perd, l'avertissement
  généré sur l'épisode en cours), aucun terme de statisticien. Une explication
  nouvelle va sur la page Méthode. L'indicateur de tête vise l'échéance des titres
  (`verdict.fin_annee`), et les
  scénarios s'ajoutent à la prévision centrale, jamais au niveau d'aujourd'hui.
- **Au doigt** (2026-12-23) : le menu du téléphone se referme à chaque page (`FERMER`, `postbuild.mjs`) ;
  sur la carte, le premier toucher lit le chiffre, le second ouvre la fiche ; les boutons d'export
  restent visibles sans survol ; cibles de 44 px.
- **Le scénario ne se dit jamais « prévu »** (verdicts compris) et s'arrondit au millier, comme la
  prévision : le pourcentage affiché doit se retrouver sur les niveaux affichés.
- **Rien ne teste le RENDU.** Vérifier sur le site construit (`dist/`). Le panneau
  navigateur intégré, masqué, n'exécute aucune cellule (`document.hidden`) : importer
  alors le module construit (`/_import/components/hm.<hash>.js`) et l'appeler à la main.
  Dans une session distante, `cdn.jsdelivr.net` est injoignable mais le registre npm ne l'est
  pas : `scripts/cdn-local.mjs` (mode d'emploi en tête) permet le build local, puis
  `scripts/apercu.mjs` les captures. À défaut : pousser sur une branche `site/**` ; `apercu-rendu.yml` construit le site,
  capture les pages (`scripts/apercu.mjs`, bureau et téléphone, erreurs de cellules) et
  pousse les PNG sur `apercu/<branche>`, à supprimer après la revue.

## Pièges du poste de travail (Windows), si l'on retravaille un jour en local

- **Un `cd` en tête de commande persiste** pour les suivantes : chemins absolus, ou
  sous-shell `( cd … && … )`.
- **Scripts Python qui éditent du texte contenant des échappements** : ils écrivent des
  `\n` littéraux ou de vraies nouvelles lignes au mauvais endroit (arrivé encore le
  2026-09-23 dans le workflow). Préférer l'outil d'édition.
- **`subprocess.run(text=True)` décode en cp1252** : toujours `encoding="utf-8"` pour Node.
- **La console est en cp1252** : `PYTHONIOENCODING=utf-8` pour imprimer des émojis.
- `core.autocrlf=true` : les fichiers écrits en CRLF sont normalisés au commit.

## Idées et dette connue

Une seule liste : [`docs/idees.md`](docs/idees.md) (dette technique, pistes d'analyse,
vérifications jamais faites, diffusion). La lire avant de proposer un chantier ; y ajouter
ce qu'une séance laisse en suspens ; en sortir ce qui est fait (→ journal) ou écarté sur
mesure (→ journal et, pour un prédicteur, `reperes.REFUTATIONS`).

## Mode de travail

Projet solo de Baptiste. Il demande volontiers un **retour critique d'abord** (fondé sur
des faits vérifiés : site en ligne, JSON publiés, mesures — pas des impressions), puis
donne un **feu vert large en une phrase** (« corrige 1 à 5, mets à jour CLAUDE.md,
commit et pousse »). Exécuter alors en **commits thématiques vérifiés un par un** (export
`0/8` pour un refactor pur, tests, build quand c'est possible), poussés **directement sur
`main`** : pas de PR dans ce dépôt.

## Branches et sessions

Une seule branche, `main`. Pour savoir s'il reste quelque chose à fusionner, se fier à
`git branch -r` et `git rev-list --left-right --count`, jamais à une liste écrite ici.

**Le travail se fait en sessions Claude Code dans le cloud** depuis le 2026-12-06 : plus
de copie locale du dépôt. GitHub est la seule référence (le robot y commite chaque lundi,
Cloudflare n'y lit que `main`). Conséquences :

- **Avant de pousser** : `git fetch` puis `git rev-list --left-right --count main...origin/main`.
  Si le robot a commité entre-temps, `git pull --rebase` d'abord.
- **En fin de séance** : pousser. Un travail resté dans la machine cloud disparaît avec
  elle.
- **Le rendu se vérifie dans la session** avec `scripts/cdn-local.mjs` et
  `scripts/apercu.mjs`, ou par une branche `site/**` et `apercu-rendu.yml` (section « Le front »).
- **Aucune mémoire hors du dépôt** : ce qu'une session doit savoir pour la suivante va
  dans ce fichier (règles), le journal (pourquoi, mesures) ou `docs/idees.md` (à faire).

## Le journal (`docs/journal/`)

| Fichier | Contenu |
|---|---|
| `01-refactors-duckdb.md` | axes stockage et compute, phases, garde de fraîcheur |
| `02-invariants-historique.md` | l'histoire des invariants : concurrence, base 100, arrondi du JSON |
| `03-api-http.md` | l'API, puis son abandon côté pages ; retrait du benchmark de CA |
| `04-app-streamlit.md` | les onglets retirés en août, puis le retrait de l'app |
| `05-site-public.md` | site public, SEO, Synthèse, pages de marché, audits de rédaction, m² et locaux |
| `06-prevision-et-archive.md` | modèle, archive, bande, étage 1, prédicteurs testés, page de prévision |
| `07-pages-departementales.md` | DVF, filtre, budget, courbe nationale, module Territoires |
| `08-verification-et-branches.md` | recettes de parité, historique des branches |
