# Idées d'amélioration et dette connue

La liste unique de ce qui pourrait être fait. Toute session (locale ou cloud) la lit avant
de proposer un chantier, et la met à jour en fin de séance.

**Tenue du fichier**
- Une entrée = un titre en gras, la date d'ajout, le pourquoi en une ou deux phrases, et
  où en est la réflexion (piste, mesure faite, journal concerné).
- Une idée **réalisée** sort d'ici : son histoire va au journal (`docs/journal/`), daté.
- Une idée **écartée sur mesure** sort aussi : elle va au journal et, s'il s'agit d'un
  prédicteur, dans `reperes.REFUTATIONS`. Ne pas la remettre ici sans raison nouvelle.
- Pas de chiffre qui bouge avec les données (même règle que CLAUDE.md).

## À trier / nouvelles idées

*(ajouter ici ; trier à la séance suivante)*

- **`new_vs_old` dans `ancien.json`** — 2026-12-14 : plus affiché depuis le retrait de la
  section neuf de la page Ancien ; à retirer dans une régénération délibérée.
- **Champs devenus inutiles dans `synthese_cadrans.json`** — 2026-12-14 : `carte` (chaleur)
  et la courbe de prévision ne s'affichent plus ; les retirer dans une régénération délibérée.
- **Image de partage (`og-image`)** — 2026-12-14 : à refaire avec le nouveau titre de
  l'accueil et la serif.

- **Relire Search Console vers février 2027** — 2026-12-13 (audit SEO, journal 05) : /neuf,
  /ancien et les fiches ont changé de titre ; comparer positions et clics à l'export du
  2026-12-13.
- **Côté comptes, non faits** — 2026-12-13 : `www` en DNS avec redirection 301 (Cloudflare),
  sitemap et rapports « Pages » et « Liens » de Search Console, déclarer le site en
  réutilisation sur data.gouv.fr.
- **Deux tests de téléchargement échouent sous Windows** (`core.autocrlf` : tailles en CRLF)
  — 2026-12-13.

- **Confirmation à deux mois : étendre aux autres séries séquentielles** — 2026-12-16.
  Faite pour les permis et les mises en chantier (pilier Neuf et cartes de la Synthèse) ;
  restent les m² de logements, les locaux, l'ECLN et les ventes neuves, qui lisent encore le
  dernier chiffre seul (`statut_seq`). À mesurer série par série avant d'étendre (journal 05).

- **Vérifier le rendu de la section « prévision des ventes » de /neuf** — 2026-12-16 : build
  impossible dans le cloud ; seule la courbe a été rendue isolément. Pousser sur `site/**`
  (`apercu-rendu.yml`) et regarder bureau et téléphone. À faire aussi : juger l'archive en
  direct `archive_ventes_neuf.csv` contre la rétro-simulation quand quatre trimestres se sont
  écoulés ; ajouter la source ECLN brut au tableau de À propos ; étendre aux m² du neuf ?
  (mesure à faire, journal 06).
- **Replier « Pourquoi pas de prévision des chantiers »** sur la page Neuf — 2026-12-11. Section
  longue en milieu de page ; la passer en `<details>` est un changement visuel à maquetter.
- **Publier l'activité de chantier engagée face à la production de matériaux** —
  2026-12-11 (mesures E2-E3, journal 05). m² de logements et de locaux commencés étalés
  sur 9 à 12 mois : contemporains de l'IPI NAF 23, R² jugé hors période ≈ 0,5, contre 0,34
  pour les seuls logements. Depuis l'été 2026 les deux divergent comme une seule fois
  depuis 2002 (début 2012). Demande : collecter l'IPI au job du lundi (`_fetch_bdm`,
  idbank 010767862, l'INSEE est joignable depuis GitHub) et une maquette (page Neuf ou
  Synthèse). Décision d'auteur.

- **Charte : le point gris de « stable » trop proche du bleu** — 2026-12-07. Au validateur,
  ΔE 10,6 en vision normale (plancher 15) ; `status.flat.dot` → #3D4757 passerait à 18,2.
  Changement visuel : à valider par Baptiste. Restent aussi les emoji des champs `title`
  des JSON (régénération délibérée) et les graduations à 12 px sur graphiques étroits.

- **Espace insécable avant « % » et « pt » partout** — 2026-12-07. Sur téléphone, « 85,0 »
  finit une ligne et « % » ouvre la suivante (aperçu de la Synthèse). Seule la phrase des
  deux chiffres l'a (`accueil._signe_pct`). Le faire dans `commun._variation` et au point
  d'écriture touche tous les JSON et des dizaines de tests : régénération délibérée.

- **Durcir la détection de liens cassés dans `tests.yml`** — 2026-12-06. Aujourd'hui une
  annotation, jamais mesurée sur un build propre : après un premier passage vert, remplacer
  par `exit 1`.

## Dette technique, par ordre d'intérêt

- **pytest en parallèle (`-n`)** : les Parquet sont parfois reconstruits pendant qu'un autre test
  les lit, d'où un échec isolé de `test_queries_parity.py` (vu le 2026-12-22, vert relancé seul).
  La CI, en série, n'est pas concernée.
- **Le délai anti-spam du formulaire est déclaré par le client** (`_t`).
  Un script qui poste directement le contourne, et il n'y a pas de limite de débit. Une
  règle de limitation de débit Cloudflare sur `/api/contact` suffit, sans code (à faire
  dans le tableau de bord Cloudflare, pas dans le dépôt).
- **`DataManager.data_signature()` n'a plus de consommateur à l'exécution** — 2026-09-23.
  Il servait de clé de cache à Streamlit ; il reste testé. À retirer avec son test, ou à
  justifier.
- **Chapeaux et `how_to_read`** (chaînes littérales de l'export) n'ont aucune garde
  contre la dérive, hors le seuil de mots.

## Pistes d'analyse (à faire passer par la porte d'entrée avant toute publication)

- **Le biais du modèle dans l'épisode en cours** — 2026-08-24, revu le 2026-12-06.
  L'entrée « biais croissant » est périmée : depuis le recalage, le biais rétro moyen reste
  faible à tous les horizons. Le sujet est devenu le biais NÉGATIF des millésimes 2025-26
  (le réel dépasse la prévision) : une régression de niveau dont les résidus persistent des
  années de suite (négatifs 2015-20, positifs 2021-23, positifs depuis 2025). À suivre sur
  l'archive en direct, qui juge maintenant la première passe. Le 2026-12-07, une
  résorption plus lente des écarts longs a été mesurée et refusée (les écarts longs du
  passé se sont refermés) : ne pas y revenir sans raison nouvelle. Journal 06.
- **Le modèle en flux mensuels aux premiers mois** — 2026-12-06. Mesuré et refusé comme
  remplaçant (2 plages sur 4) mais il bat la naïve à 1-3 mois, où le site renvoie
  aujourd'hui au dernier chiffre connu. Un raccord court terme (flux) / long terme (niveau)
  serait un nouveau modèle : il passerait la porte des prédicteurs, mesuré sur les mêmes
  millésimes (`bench/mesure_flux.py`). Journal 06.
- **La bande « 8 fois sur 10 » calibrée sans regarder l'avenir** — 2026-12-06. Elle est
  taillée sur les erreurs de tous les millésimes, donc sa couverture rétro vaut 80 % par
  construction (la page le dit désormais). La calibrer, millésime par millésime, sur les
  seules erreurs antérieures donnerait une couverture qui veut dire quelque chose.
- **Timestral a pu voir les ventes IGEDD à l'entraînement** — 2026-12-06. Modèle de
  fondation pré-entraîné sur des séries publiques récentes : sa rétro-simulation 2009-2024
  n'est pas un vrai test hors échantillon. À dire sur la page de comparaison (et, plus
  légèrement, pour le modèle publié : prédicteurs choisis en connaissant tout l'historique,
  données révisées).
- **Locaux non résidentiels : autorisations → chantiers par destination**.
  Corrélations suggestives (entrepôts, agricole) jamais passées par la porte d'entrée.
  Les séries CVS-CJO régionales du SDES ne sont pas utilisées (le site ne lit le local
  qu'en cumul 12 mois brut). Journal 05.
- **Carte « Territoires » (axes âge du parc / attractivité)** — 2026-09-20.
  Porte manquée (le lien change de signe entre 2014-19 et 2019-25). Ne revient que si
  `python mesure_territoires.py`, relancé avec une fenêtre de plus, passe les seuils
  inchangés du plan (`docs/plan-territoires.md` §3.4). Journal 07.

## Données à collecter

- **Le tableau annuel des ménages de l'INSEE peut changer d'adresse** — 2026-12-07.
  `build_revenu` lit `INSEE_RDB_ANNUEL_XLSX` (chiffres-clés 2830244), mis à jour chaque
  fin mai. Si l'INSEE renomme le fichier, le revenu par ménage cesse d'avancer (échec de
  source au manifeste) : vérifier le job du lundi début juin 2027.
- **Une série d'exemple « métier » pour Confronter vos ventes** — 2026-12-06. L'exemple
  est la production de crédits (Banque de France, depuis 2019-09 seulement). L'indice de
  production industrielle de l'INSEE pour les matériaux de construction (NAF 23) parlerait
  au cœur de cible et offrirait un historique plus long. Identifié le 2026-12-11 : idbank
  010767862 (CVS-CJO, base 2021, depuis 1990), relevé dans `bench/results/ipi_naf23.csv`.

## Vérifications jamais faites

*(rien en attente)*

## Diffusion

- **Publication LinkedIn** — préparée le 2026-09-03.
  Angle du premier post : les VOLUMES contre les prix dont tout le monde parle, et surtout
  l'archive qui publie l'erreur du modèle, y compris là où il perd contre la naïve.
  Angle écarté pour ce premier post : « construit avec Claude » (déplace le sujet vers
  l'outil et appelle le doute sur la rigueur). Réservé à un **deuxième post** sur la
  méthode (CLAUDE.md, hypothèses réfutées et datées, tests qui échouent par le seul
  passage du temps). Avant de poster : vérifier les coordonnées sur /mentions-legales,
  tester le formulaire de contact sur le site déployé, revérifier les chiffres cités (ils
  se régénèrent chaque lundi). Statut du premier post à confirmer par Baptiste.
