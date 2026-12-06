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

- **Locaux : passer la référence du niveau de 2013-19 à 2010-19 ?** — 2026-12-06.
  2013-19 avait été choisi parce que la série SDES commençait en 2013 ; depuis le
  millésime de novembre 2026 elle remonte à 2002 (national et départements). 2010-19
  alignerait les locaux sur les pages logement, mais changerait tous les écarts publiés
  (page Non résidentiel, carte, 101 pages départementales) : décision d'auteur, à prendre
  avant de toucher `page_locaux.REF_LOCAUX`.

- **Activer le compteur de visites (GoatCounter)** — 2026-12-06. Le code est en place mais
  éteint (`COMPTEUR = ""`, `site.config.js`). Pour l'allumer : créer un site sur
  goatcounter.com, renseigner `https://<code>.goatcounter.com/count`, et réécrire dans les
  mentions légales « aucune mesure d'audience » en une phrase qui nomme GoatCounter (le test
  `test_web_compteur.py` refuse l'un sans l'autre). Revient sur une promesse publique
  (« aucun tiers ») : décision d'auteur. Même mécanisme que champimeteo (image, sans cookie).
- **Durcir la détection de liens cassés dans `tests.yml`** — 2026-12-06. Aujourd'hui une
  annotation, jamais mesurée sur un build propre : après un premier passage vert, remplacer
  par `exit 1`.

## Dette technique, par ordre d'intérêt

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

- **Le biais croissant du modèle de prévision reste inexpliqué** — 2026-08-24.
  Ce n'est pas le report à plat des taux (mesuré : les forwards font moins bien). Piste :
  le modèle est une régression de niveau sur des séries à supports disjoints selon le
  régime (« les cycles ne sont pas comparables »). Journal 06.
- **Locaux non résidentiels : autorisations → chantiers par destination**.
  Corrélations suggestives (entrepôts, agricole) jamais passées par la porte d'entrée.
  Les séries CVS-CJO régionales du SDES ne sont pas utilisées (le site ne lit le local
  qu'en cumul 12 mois brut). Journal 05.
- **Carte « Territoires » (axes âge du parc / attractivité)** — 2026-09-20.
  Porte manquée (le lien change de signe entre 2014-19 et 2019-25). Ne revient que si
  `python mesure_territoires.py`, relancé avec une fenêtre de plus, passe les seuils
  inchangés du plan (`docs/plan-territoires.md` §3.4). Journal 07.

## Vérifications jamais faites

- **Rendu des pages départementales de la Moselle (57) et de Mayotte (976)** — 2026-09-20.
  Branches « profil sans DVF » et « absence de profil » jamais vues dans un navigateur.
  En cloud : branche `site/**` et captures d'`apercu-rendu.yml`.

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
