# Le modèle de prévision et l'archive des prévisions

> **Journal daté — ne pas réécrire.** Ce fichier est l'ancien contenu de `CLAUDE.md`,
> déplacé tel quel le 2026-09-23. Chaque paragraphe reflète l'état du dépôt À SA DATE :
> les chiffres, les noms de fichiers (`app.py`, `web_export.py` d'un seul tenant…) et les
> décomptes ont pu changer depuis. L'état courant et les règles en vigueur sont dans
> `CLAUDE.md` ; ce journal garde le POURQUOI et les mesures. On y ajoute des entrées
> datées, on ne corrige pas les anciennes.

## L'archive des prévisions — ce qui ne doit jamais bouger

Choix produit du 2026-08-20 : le projet vise un **média d'analyse à audience large** plutôt
qu'un outil de travail à maille fine. La crédibilité devient donc la fonctionnalité
principale, et `forecast_archive.py` en est le pivot — une prévision publiée sans historique
n'est qu'une opinion.

**Deux natures de lignes, jamais agrégées ensemble.** La colonne `kind` sépare `archive`
(prévision réellement publiée ce jour-là, enregistrée par le job hebdomadaire avant que la
suite ne soit connue) et `retro` (recalculée après coup en tronquant les données au
millésime visé). La première prouve une promesse tenue, la seconde seulement que la méthode
tenait. `web_export.build_archive` ventile TOUT par `kind`, compteurs compris ; produire un
« notre erreur moyenne » unique serait une tromperie.

**Ce qui est publié ne se réécrit pas.** `main()` rejoue la rétro-simulation en entier à
chaque `--backfill` (elle est déterministe) mais ne touche jamais aux lignes `archive`.
Ne pas inverser cette asymétrie.

**Le réalisé n'est PAS stocké.** Il est rejoint à la lecture (`evaluate`), depuis la série
courante. La source révise ses chiffres : une valeur réalisée figée à l'enregistrement
ferait comparer une prévision à un réalisé périmé. La référence naïve, elle, EST stockée —
c'est le dernier cumul 12 mois observé au moment de la prévision, information qui n'existe
plus une fois la série révisée.

**La référence naïve n'est pas décorative.** Sur les données réelles, le modèle est *moins
bon* qu'elle aux horizons courts et évite une bonne part de son erreur au-delà. Publier un
MAPE unique masquerait le premier fait. La page montre la zone où le modèle perd — c'est le
propos, pas un aveu.

**La fenêtre du backtest est 2009, pas 2022, et ce n'est pas un détail de mesure.**
`BACKFILL_START = "2009-01-01"`. La fenêtre courte d'origine (2022-07) ne couvre qu'UN
épisode — le choc de taux de 2022-2024 — c'est-à-dire précisément celui qu'un modèle piloté
par les taux réussit le mieux : il y évite 49 % de l'erreur naïve et annonce le bon sens
neuf fois sur dix. Mesuré sur 2009-2026 (210 millésimes, **sept** épisodes), l'écart évité
tombe à 18 % et le taux de bon sens à 74 % — et surtout la performance devient très
DISPERSÉE d'un épisode à l'autre, de **−4 % à +56 %** d'erreur évitée : le modèle excelle
quand le coût du crédit pilote le marché et ne sert à rien sinon. Choisir la fenêtre
courte, c'est choisir son résultat.

⚠️ **Le décompte nominatif a dérivé et a été recalé le 2026-08-29.** Cette phrase disait
« perd dans trois épisodes sur huit : la crise financière de 2008-2009, le creux long de
2012-2015 et le Covid » — juste à la rédaction, jamais revérifié. Sur les chiffres publiés
aujourd'hui : `_EPISODES` en compte **sept**, pas huit ; **2009 GAGNE** (+15,9 %) alors que
la phrase le donnait perdant ; **2012-15 est nul** (+0,3 %), pas perdant ; le Covid perd
bien (−3,6 %) ; et **2025-26 perd aussi** (−4,0 %), épisode qui n'existait pas à la
rédaction. Le fond tenait, les exemples nommés étaient faux. **Ne jamais nommer un épisode
gagnant ou perdant sans relire le tableau** : ces skills bougent à chaque rafraîchissement,
et c'est exactement pourquoi la page les AFFICHE au lieu de les raconter. Avant 2009 la recherche de décalages manque
d'historique et retombe sur ses valeurs de repli : ces millésimes ne prouveraient rien.

Corollaire mesuré, à connaître avant de toucher à l'un des deux : **allonger la fenêtre sans
le recalage (ci-dessous) fait passer le KPI de l'accueil de « 4,1 % contre 7,2 % » à « 6,4 %
contre 5,9 % » — donc à un modèle qui PERD à six mois.** Avec le recalage, 5,5 % contre
5,9 %. `tests/test_web_links.py` verrouille ce chiffre contre `archive.json` : les deux
changements doivent arriver ensemble, sinon le site publie pendant un temps un chiffre qui
le dessert.

**Le recalage sur le dernier point observé (`forecast.anchor_of` + `FADE_MONTHS`).** Le
modèle est une régression de NIVEAU : il reconstruit la série depuis la macro sans jamais
regarder où elle se trouve réellement. Son erreur au premier mois projeté valait donc son
résidu d'estimation (~4,2 %) là où recopier le dernier chiffre connu n'en coûte que 1,2 % —
et l'erreur restait PLATE de l'horizon 1 à l'horizon 10, signature d'un biais de niveau et
non d'une erreur d'horizon. `forecast_path` ajoute désormais l'écart observé−ajusté du
dernier mois, avec un poids qui s'éteint linéairement sur `FADE_MONTHS`.

`FADE_MONTHS = 9` est le milieu d'un PLATEAU, pas un réglage ajusté : mesuré sur 48
millésimes puis confirmé sur 210, toutes les valeurs entre 6 et 12 mois donnent la même
erreur à 0,1 point près. C'est ce qui met ce paramètre à l'abri du surapprentissage, et
c'est la raison de le documenter ici — un successeur tenté de « l'optimiser » ne gagnerait
rien et perdrait cette garantie. Gain mesuré : −11 % d'erreur globale, −42 % sur les
horizons 1 à 3, seuil de bascule contre la naïve avancé d'un mois. C'est le seul résultat
de l'audit qui ressort *renforcé* de l'allongement de la fenêtre : il ne corrige pas une
relation économique, mais un défaut de construction, donc il ne dépend pas du régime.

**La bande est calibrée sur l'archive, plus postulée.** Elle valait ±1,28·RMSE, une largeur
CONSTANTE à tous les horizons : couverture réelle 94 % aux horizons 1-10 et 57 % à dix-huit
mois, pour une promesse de 80 % — trop large là où elle rassure, trop étroite là où elle
engage. `band_table()` prend les quantiles 10/90 de l'erreur SIGNÉE par horizon et les écrit
dans `data/forecast_band.csv` (versionné, comme l'archive). L'erreur est signée exprès : le
modèle surestime de façon croissante avec l'horizon, et une bande symétrique autour d'une
prévision biaisée rate d'un côté plus que de l'autre.

**`--calibrate` fait DEUX passes, et l'ordre n'est pas négociable.** La bande se calibre sur
les erreurs de POINT, qui ne dépendent pas d'elle : la première passe les produit avec la
bande constante, la seconde rejoue exactement les mêmes prévisions en n'ayant changé que
`lo`/`hi`. Calibrer sur des erreurs déjà corrigées par une bande précédente ferait dériver
l'étalon à chaque exécution. Un horizon vu moins de 20 fois n'est pas calibré : `forecast_path`
retombe sur la bande constante pour celui-là plutôt que d'extrapoler un quantile sur cinq points.

**`_macro_indexed` n'extrapole plus.** Elle interpolait le chômage trimestriel avec
`limit_direction="both"`, ce qui PROLONGEAIT la série jusqu'à trois mois au-delà de sa
dernière observation. La valeur n'étant alors plus NaN, `forecast_path` ne déclenchait pas
son report explicite et marquait le point `assured=True` : l'hypothèse était faite, elle
n'était simplement plus signalée. `limit_area="inside"` la laisse manquante, donc visible.
Conséquence attendue et voulue : le repère « sans hypothèse » recule, et il dira la vérité —
avec `kc=0`, cette fenêtre est de toute façon structurellement nulle (0 des 864 points
rétro-simulés était assuré).

**La fenêtre d'entraînement LONGUE est la bonne, et c'est mesuré (2026-08-29).**
Objection légitime et récurrente : `fit_tx_model` estime `beta` sur TOUT l'échantillon
(270 mois, novembre 2003 → avril 2026), donc une seule relation linéaire traverse la crise
de 2008, le creux de la dette, l'expansion 2016-19, le Covid et le choc de taux — des
régimes dont les moteurs n'ont rien à voir. Faut-il glisser la fenêtre ?

Testé au protocole exact de la production (troncature macro ET transactions, décalages
recherchés à chaque millésime, ancrage), 54 millésimes trimestriels de 2012 à 2025,
967 points évalués. Erreur évitée contre la prévision naïve :

| fenêtre | 1-3 mois | 4-6 | 7-12 | 13-18 | sens juste |
|---|---|---|---|---|---|
| **extensible (production)** | −40,1 % | **+4,5 %** | **+26,3 %** | **+32,9 %** | 77,3 % |
| 15 ans | −40,2 % | −3,7 % | +15,8 % | +28,4 % | 77,0 % |
| 12 ans | −30,2 % | −0,0 % | +11,2 % | +22,1 % | 76,4 % |
| 10 ans | −15,4 % | −3,1 % | +7,1 % | +20,1 % | 75,8 % |
| 8 ans | **−1,3 %** | **+11,3 %** | +16,7 % | +21,5 % | **80,0 %** |

Trois lectures, et la troisième interdit de « régler » ce paramètre au jugé :

1. **La fenêtre longue gagne là où le modèle sert.** Sur 7-18 mois — la seule zone où la
   page dit de le lire — elle évite **+29,6 %** d'erreur en moyenne contre +19,1 % au mieux
   pour une glissante. L'histoire longue est ce qui permet d'estimer une élasticité aux
   taux qui tienne à travers les cycles ; huit ans n'en voient qu'un.
2. **La fenêtre courte gagne là où le modèle ne sert pas.** Ses avantages (1-3 et 4-6 mois)
   tombent entièrement dans la zone où le site recommande déjà de recopier le dernier
   chiffre connu. Un gain dans une zone qu'on n'utilise pas n'est pas un gain.
3. **Le milieu est le pire des deux extrêmes** — 10, 12 et 15 ans font moins bien que
   l'extensible ET que 8 ans presque partout. Trop court pour la relation structurelle,
   trop long pour coller au régime courant. Non-monotonicité franche.

**Et l'adaptation au régime est déjà là, au bon endroit.** `anchor_of` + `FADE_MONTHS`
recale le modèle sur son dernier point observé : c'est exactement ce qu'une fenêtre
glissante apporterait, mais appliqué à l'ORDONNÉE À L'ORIGINE seule, en gardant la pente
estimée sur l'histoire longue. Gain déjà mesuré : −42 % d'erreur sur les horizons 1-3. La
bonne réponse à l'hétérogénéité des cycles n'est donc pas de raccourcir la fenêtre, c'est
ce découpage-là — et pour aller plus loin, **des prédicteurs couvrant les canaux qui
dominent dans les épisodes perdants** (confiance, offre), pas une réestimation sur moins de
données. Ne pas re-tester la fenêtre glissante sans raison nouvelle.

**Un prédicteur n'entre dans l'étage 2 que s'il gagne HORS ÉCHANTILLON, sur la fenêtre
longue.** Critère : ≥ 5 % d'erreur évitée sur ≥ 3 des 4 blocs d'horizon (1-3, 4-6, 7-12,
13-18), décalage retenu stable sur les millésimes. Jamais sur le R² d'ajustement — c'est
lui qui a fait entrer, dans des tentatives antérieures, la production de crédits et
l'activité rénovation, qui *dégradent* toutes deux la prévision hors échantillon.

**Exemple travaillé, et refus : la demande de crédits BLS (2026-08-24).** Elle était la
candidate évidente — publiée avant les transactions, qualifiée d'« indicateur avancé » par
le site lui-même sur la page Environnement, décalage stable (12 mois, 95 % des
millésimes). Mesurée sur 48 millésimes elle faisait gagner 14 % ; mesurée sur les 210,
avec l'ancrage en place, **+3,7 % et un seul bloc d'horizon franchi sur quatre**. Deux
causes qui se cumulent :

1. la fenêtre courte est le choc de taux, c'est-à-dire l'épisode où la demande de crédit
   s'effondre puis rebondit spectaculairement — son information marginale y est maximale
   et nulle part ailleurs ;
2. **le recalage avait déjà pris le gain.** L'ancrage corrige l'erreur de NIVEAU du modèle,
   or c'est exactement sous cette forme qu'une variable de demande manquante se
   manifestait. Les deux correctifs se disputaient la même variance.

À retenir pour tout candidat suivant : mesurer *après* le lot 1, jamais avant, sinon on
crédite le prédicteur d'un gain que l'ancrage fournit gratuitement. Le peu de gain restant
se concentrait d'ailleurs sur 1-3 mois, la zone où le modèle est de toute façon battu par
une marche aléatoire. Le script de la porte est
`scratchpad/gate_bls.py` dans l'historique de la session — sa recherche de décalage est
CONDITIONNELLE (les trois autres figés), donc conservatrice.

**Le modèle est resté à TROIS prédicteurs, donc `forecast.py` garde ses trois colonnes en
dur.** La généralisation à N prédicteurs (`_design`, `search_tx_lags`, `forecast_path`,
`scenario`, plus `LAG_GRIDS` et le port JS `computeScenario`) a été préparée puis NON
faite : sans quatrième prédicteur qui passe la porte, c'est un refactor large — Python, JS
et tests — pour aucun gain mesurable. À faire le jour où un candidat passe, pas avant.

**L'étage 1 porte un DÉLAI DE RÉPERCUSSION, et il est estimé, pas supposé.** Le crédit
immobilier français est à taux fixe et les banques lissent leurs barèmes : leur réaction aux
taux de marché n'est pas instantanée. Le modèle était contemporain ; il décale désormais
l'OAT et l'Euribor de `search_rate_lag()` mois — **7 sur les données actuelles**. Gains
mesurés, tous dans le même sens :

| | contemporain | décalé |
|---|---|---|
| R² | 0,838 | **0,932** |
| RMSE | 0,474 | **0,307** |
| RMSE **hors échantillon** (entraîné ≤ 2019, jugé sur le choc de 2022) | 0,744 | **0,432** |

Le délai est **cherché à chaque ajustement mais remarquablement stable** : refait à chaque
millésime annuel depuis 2012, il reste entre 5 et 7 mois et ne s'effondre jamais à zéro. Le
profil du R² monte franchement jusqu'à 6-7 mois puis redescend — c'est la forme d'une vraie
relation d'avance. **Ne pas confondre avec le cas des permis de construire**, où la courbe
décroît dès le premier mois : là il n'y a aucune avance, ici il y en a une. Chercher les deux
décalages séparément donne 0,9323 au lieu de 0,9320 — un paramètre de plus pour rien.

**Le graphique de l'étage 1 porte TROIS courbes, et deux d'entre elles sortent du même
modèle — ne pas les recoller par erreur.** Première version livrée, illisible : la
reconstitution s'arrêtait au dernier mois observé (3,75 %) et la projection repartait 0,51 pt
plus bas (3,24 %), parce que la première est la sortie BRUTE et la seconde la sortie RECALÉE.
Deux fragments du même calcul sur des bases différentes, séparés par un saut qu'aucune
légende n'expliquait.

`rate_path` renvoie donc les deux — `modelled` (brute) et `taux` (publiée). La courbe brute
est tracée d'un seul tenant, ajustement puis mois à venir, et l'écart qui la sépare de la
courbe publiée **est** le biais de niveau : 0,59 pt, soit la part du mouvement de marché que
les banques ne répercutent pas. Visible et expliqué, au lieu d'être subi. Un encart « comment
lire ces trois courbes » nomme chacune ; le retirer rendrait la section incompréhensible, ce
qu'elle a été.

Deux détails qui cassent si on prolonge la courbe sans y penser : l'étiquette de fin du réel
doit viser `R.series` et non la dernière ligne (les mois projetés ont un `observed` nul, elle
afficherait « NaN % »), et la vignette de survol doit se caler sur `modelled`, seule série
définie partout.

**Conséquence produit, et c'est la vraie raison de l'avoir fait :** `forecast.rate_path()`
publie les mois de taux de crédit que les taux de marché DÉJÀ parus déterminent — sept mois
d'avance sans la moindre hypothèse. À rapprocher de la projection des transactions, dont la
fenêtre « sans hypothèse » vaut **zéro** mois sur dix-huit. Ancrée en écart sur le dernier
taux observé, comme `scenario`, parce que le modèle sur-prédit le niveau.

**Le récit de l'écart 2023-2025 a changé.** Les deux surfaces l'attribuaient entièrement à
« des banques qui retiennent leurs barèmes ». Avec le délai, l'écart résiduel tombe de 0,77 à
0,59 point : le comportement des banques en explique le reste, pas le tout. `app.py` et
`previsions.md` ont été corrigés ENSEMBLE — deux surfaces qui racontent la même chose
différemment est exactement ce que l'axe compute existe pour empêcher.

**Ce délai n'améliore PAS la prévision de transactions**, et la page le dit : l'étage 2
utilise le taux de crédit *observé*, jamais le reconstitué. C'est un gain d'explication et de
scénario, pas de MAPE.

**La page de prévision porte la frise de période, et son filtrage a DEUX régimes.** Elle ne
rogne que l'affichage : rien n'est recalculé, le modèle reste ajusté sur toute la profondeur
disponible — un modèle réestimé au gré d'un curseur ne serait plus celui que l'archive des
prévisions passées a jugé. La distinction à ne pas perdre : `histo()` applique la frise
entière aux séries observées, `depuis()` n'applique QUE la borne basse aux séries PROJETÉES.
Ces dernières sont postérieures au dernier mois publié, donc au maximum de la frise : leur
appliquer la borne haute les ferait disparaître dès qu'on touche au curseur, c'est-à-dire
masquer la prévision sur une page de prévision. Le repère analyste, daté de fin 2027, relève
du même régime.

Un piège propre au graphique d'alignement : le prédicteur y est décalé avant d'être tracé, et
le rognage doit venir APRÈS ce décalage — filtrer avant ferait glisser la fenêtre affichée du
nombre de mois du décalage, et les deux courbes ne couvriraient plus la même période.

**`BENCHMARK_TAUX` est le repère analyste du taux**, sur le modèle de `BENCHMARK_FNAIM` :
l'Observatoire Crédit Logement/CSA anticipe ~3,95 % fin 2027. Il est plus solide que le
repère des volumes — l'Observatoire PRODUIT la série que le site modélise, donc aucun écart
de périmètre à expliquer — et plus fragile sur un point : son horizon ne recouvre pas celui
que nos taux publiés déterminent (fin 2027 contre ~7 mois). La page dit que les deux se
complètent au lieu de se comparer, et le graphique le MONTRE : le repère est posé à sa date
comme un point isolé, jamais relié à notre trajectoire. L'espace vide entre notre dernier
point (janvier 2027) et le sien (fin 2027) est l'information — tracer un trait entre les deux
suggérerait une trajectoire que ni eux ni nous ne publions. Saisi à la main, donc daté et
testé.

**L'Euribor a été RETIRÉ de l'étage 1 le 2026-08-25, sur mesure.** Il n'apportait rien en
ajustement (R² 0,9320 avec, 0,9282 sans) et **dégradait de 19 % hors échantillon** — RMSE
0,432 contre 0,348 sur un test entraîné jusqu'en 2019 et jugé sur le choc de 2022, avec un
biais deux fois pire (−0,309 contre −0,160). Signature d'un régresseur colinéaire qui ajuste
du bruit : il aide sur le passé, il nuit sur l'inconnu. L'argument économique concordait — le
crédit immobilier français est à taux FIXE, adossé à du financement long, donc c'est l'OAT
10 ans qui le tarife ; l'Euribor décrit un coût court, de second ordre pour un prêt de vingt
ans. Il était là par symétrie, pas par mécanisme.

Trois bénéfices, au-delà de l'erreur : **le coefficient devient lisible tel quel** (0,742 pt
de taux de crédit par point d'OAT — toute la mise en garde « les deux ne se lisent pas
séparément » disparaît), la colinéarité (r 0,83, VIF 3,24) disparaît avec lui, et le curseur
fusionné cesse d'être un contournement pour devenir la forme naturelle du modèle : un taux,
un levier. Le décalage retenu ne bouge pas — 7 mois avec ou sans, c'est une propriété de la
transmission et non de la spécification.

`RATE_DRIVER` porte ce choix dans `forecast.py`. `rate_beta` n'a plus que DEUX éléments, ce
qui touche `forecast.scenario`, le port JS `computeScenario` et `tests/test_web_js_parity.py`
— les trois ont été mis à jour ensemble, le cas de test « +1 pt d'Euribor seul » étant
remplacé par « −1 pt d'OAT » puisqu'il testait un levier qui n'existe plus. **L'Euribor reste
une série publiée** du site (page Environnement, tableau des sources) : seul son rôle de
régresseur tombe.

**Les deux taux de l'étage 1 se pilotent ENSEMBLE, et c'est un correctif.** L'OAT 10 ans et
l'Euribor 3 mois sont corrélés à +0,83 (VIF 3,24) : l'OLS ne peut pas les séparer et
attribue presque tout au premier — coefficients publiés 0,707 et **0,013**. Exposés comme
deux curseurs indépendants sur « Prévision & Scénarios », celui de l'Euribor était donc
INERTE : balayé sur toute sa course, cinq points de taux, il déplaçait la prévision de
0,3 %, contre 11 %, 24 % et 18 % pour les trois autres. Un levier affiché qui ne lève rien
est pire qu'un levier absent — le visiteur en conclut que le taux interbancaire n'agit pas
sur le marché immobilier, ce qui est faux.

La page expose maintenant un seul curseur « taux de marché (écart, en points) » qui déplace
les deux du même écart, et affiche la SOMME des coefficients (0,72 pt de taux de crédit par
point de marché) — la seule des deux quantités qui ait un sens. `fit_rate_model`,
`forecast.scenario` et le port JS `computeScenario` sont **inchangés** : ils reçoivent
toujours les deux valeurs séparément, donc `tests/test_web_js_parity.py` tient sans
retouche. Deux tests de `test_web_links.py` verrouillent l'affaire — la somme des
coefficients doit rester ≥ 0,25, et la page n'a pas le droit de réexposer une étiquette de
curseur portant l'OAT ou l'Euribor seul. Retirer purement et simplement l'Euribor de
l'étage 1 reste une option propre (le R² passe de 0,8378 à 0,8377) mais toucherait les
textes statiques de plusieurs pages et le tableau des sources ; non fait pour cette raison.

**Passe de vocabulaire sur « Prévision & Scénarios » (2026-08-29).** La page portait le
niveau de jargon d'une note interne pour une audience de dirigeants et de particuliers.
Deux trouvailles dépassent la formulation :

* **« Nowcast » était FAUX, pas seulement obscur.** Un nowcast estime le présent avant sa
  publication officielle. La section 2 montre un modèle entraîné jusqu'en 2021 rejoué sur
  les années suivantes : elle ne comble aucun trou de publication, et ses valeurs ajustées
  s'arrêtent même AVANT le dernier chiffre connu (avril contre juin 2026, le chômage
  trimestriel les bornant). Le mot venait de l'intention d'origine du module — encore
  inscrite dans la docstring de `forecast.py`, corrigée aussi.
* **Deux titres d'`app.py` annonçaient des choses supprimées** : l'étage 1 nommait encore
  l'« Euribor 3 mois » (retiré du modèle le 2026-08-25) et le panneau de scénarios encore
  « → chiffre d'affaires » (dataset `revenue` supprimé le 2026-08-24). Un titre de section
  survit aux suppressions parce que personne ne le relit en changeant le calcul.

**La numérotation est redevenue linéaire : 1, 2, 3, 4** (les sections 🔬 et 🧪 restent
hors numérotation, ce sont un outil d'audit et une annexe). « 2 bis » désignait la
PROJECTION — la sortie du modèle, donc la section la plus importante de la page — sous le
numéro le plus apologétique qui soit. Piège rencontré en renumérotant : `app.py` a une
section de plus que le site (« Permis de construire → vos ventes »), qui portait le 4 et
s'est retrouvée en doublon avec le panneau de scénarios ; elle est passée en 5. **Vérifier
les numéros sur les DEUX surfaces après tout déplacement.**

Chaque titre dit désormais ce que le lecteur y trouve plutôt que la méthode employée, et
les libellés de cartes ont perdu le jargon non expliqué : « MAPE » → « erreur moyenne sur
des données non vues », « prédicteur » → « indicateur », « taux implicite » → « taux qui en
résulterait », « impact relatif » → « écart vs aujourd'hui ». Les deux curseurs de scénario
disent leur point de référence au lieu de nommer la statistique (« 0 = inchangé »,
« 0 = moyenne historique ») — ils gardent leur unité sans exiger de savoir ce qu'est un
écart-type.

**La section 2 ne contient PAS le futur, et c'est sa définition — mais le graphique ne le
montrait pas (2026-08-29).** Un backtest confronte ce que le modèle DISAIT à ce qui s'est
réellement passé : au-delà du dernier mois observé il n'y a plus rien à confronter, donc la
comparaison s'arrête là par construction. Le futur est le sujet de la section 3. Les fondre
détruirait le sens du test — une projection n'a pas de réalisé en face.

Deux manques faisaient chercher le futur là où il n'a rien à faire, et ils étaient dans le
graphique :

* **Aucune légende.** `multiLine` ne posait pas `legend: true` et aucun de ses 20 appelants
  n'en fournissait : deux courbes, rien qui les nomme, hors survol. `legendStatic()`
  (nouveau) rend la même chose que `legend()` sans interrupteur — sur un graphique dont
  rien ne se masque, un `<button>` promettrait une action inexistante. Le pointillé est
  reproduit dans la pastille : deux séries distinguées par la seule couleur ne se
  distinguent pas pour tout le monde. ⚠️ Ce correctif-ci n'a traité QUE ce graphique, en
  posant la légende à l'appel ; les douze autres graphiques muets du site sont restés
  muets jusqu'au 2026-09-03 — voir « Une légende n'est pas une option » plus bas.
* **Aucun repère à la frontière.** La courbe du modèle démarrait en plein graphique sans
  que rien ne dise pourquoi. `multiLine` accepte désormais `splitAt: {date, label}`, qui
  trace la limite entraînement / test. C'est ce trait qui rend le graphique lisible : tout
  ce qui est à sa DROITE a été produit sans avoir vu la suite.

Les libellés de séries disent maintenant le rôle et non la source — « Ce que le modèle
annonçait, sans avoir vu la suite » plutôt que « Prévision hors échantillon ». La même
légende a été ajoutée au graphique de la section 3, qui portait quatre objets (observé,
projection, bande, repère FNAIM) sans en nommer aucun.

**Deux exercices différents étaient présentés comme un seul (2026-08-29).** Les cartes de
tête de la section 2 annonçaient « 72 % de bon sens **sur 204 mois déjà échus** », posées
juste au-dessus d'un graphique qui couvre **2022-2026**. Un lecteur cherche forcément les
204 mois dans la courbe, et ne les trouve pas — parce qu'ils n'y sont pas :

| | source | étendue |
|---|---|---|
| les trois cartes | l'**archive** : le modèle réajusté chaque mois depuis 2009, confronté à ce qui a suivi | ~204 prévisions à 6 mois échues |
| le graphique | **un seul** ajustement, arrêté au découpage, prolongé ensuite | 52 mois (2022-2026) |

Les deux sont légitimes et complémentaires — l'un juge, l'autre illustre — mais rien ne les
distinguait. Les sous-titres des cartes nomment désormais leur source (« rejouées chaque
mois depuis 2009 — pas sur le graphique ci-dessous ») et le graphique porte un titre qui
annonce ce qu'il est. **Règle générale : quand deux mesures voisines n'ont pas la même
étendue, chacune doit dire la sienne — sinon la plus grande est lue comme une propriété de
la plus petite.**

**La carte des décalages ne rappelait pas la formule.** « 10 / 2 / 0 mois » ne veut rien
dire seul. Elle porte maintenant la phrase construite depuis `T.lags` : « ventes(mois M)
expliquées par le taux de M−10, les intentions d'achat de M−2 et le chômage de M (sans
décalage) ». Le cas `kc = 0` est écrit en toutes lettres — c'est lui qui fait qu'aucun mois
projeté n'est jamais « sans hypothèse », et un « 0 » nu ne le laisse pas deviner.

**« Huit épisodes » subsistait DEUX FOIS sur la page**, alors que le décompte avait été
corrigé dans `CLAUDE.md` et dans la docstring de `_by_episode` — l'archive en publie sept.
Le nombre a été retiré au profit de « depuis 2009 », qui est une constante
(`BACKFILL_START`) et ne dérivera pas. **Corriger un chiffre dans la doc ne le corrige pas
sur le site : `grep` la valeur dans `web/observable/src/` aussi.**

**La formule de l'étage 2 et celle de la PROJECTION sont publiées (2026-08-29).** L'étage 1
affichait la sienne en clair (`.hm-formula`) depuis toujours ; l'étage 2 ne montrait que ses
décalages — donc QUELLES variables entrent, jamais ce que le modèle en fait. Deux blocs
comblent le trou, et le second était le plus manquant :

* **L'équation** : `2 680 053 − 91 637 × taux(t−10) + 13 157 × intentions(t−2) −
  49 987 × chômage(t)`. Les coefficients se lisent tels quels, en ventes annuelles — un
  point de taux de crédit coûte ~92 000 ventes, un point de chômage ~50 000. C'est aussi ce
  qui rend le modèle vérifiable par un tiers.
* **Le RECALAGE**, qui n'était écrit nulle part : la projection n'est pas la sortie brute de
  l'équation, on lui ajoute l'écart observé−ajusté du dernier mois (`anchor_of`) avec un
  poids qui vaut 1 au premier mois projeté et s'annule au 10ᵉ (`FADE_MONTHS = 9`). Un
  lecteur qui reprenait l'équation seule trouvait un écart de 23 359 ventes sans pouvoir
  comprendre d'où il venait. `engine.projection()` expose donc `anchor` et `fade_months`.

**Les trois entrées ne s'épuisent PAS ensemble, et l'écart est large (2026-08-29).**
`informative_months` (10) est piloté par le prédicteur qui tient le plus longtemps — le
taux, avec ses dix mois d'avance. Mesuré entrée par entrée :

| entrée | décalage | dernier mois publié | observée jusqu'au | puis figée à |
|---|---|---|---|---|
| taux de crédit | 10 mois | juin 2026 | **10ᵉ** mois projeté | 3,16 % |
| intentions d'achat | 2 mois | juillet 2026 | **3ᵉ** mois projeté | −82 |
| taux de chômage | **aucun** | avril 2026 | **aucun — figé dès le 1ᵉʳ** | 8,3 % |

Le chômage entre sans décalage ET accuse deux mois de retard sur les ventes : il est donc
reporté à plat depuis le tout premier mois projeté. Les intentions tiennent trois mois.
**À partir du quatrième mois, le modèle tourne sur une entrée vivante sur trois** — ce que
« 10 mois pilotés par des indicateurs déjà publiés » laissait croire bien meilleur qu'il
n'est. `engine._predictor_horizons` publie le détail, la page le rend en tableau.

C'est aussi l'explication complète de `assured_months = 0` : le repère « sans hypothèse »
ne pouvait jamais apparaître puisque le chômage manque dès le premier mois.

**Le report à plat doit être dit LÀ OÙ LE MODÈLE EST PRÉSENTÉ, pas seulement là où il
s'applique.** Il ne figurait que dans la section 3 (la projection). Un lecteur qui
découvrait le modèle au chapeau puis à son équation en ressortait avec trois indicateurs
vivants en tête, et ne croisait la convention que bien plus bas — s'il descendait jusque-là.
Elle est donc énoncée trois fois, à trois niveaux de profondeur : le **chapeau statique**
(sans chiffre, donc pérenne : « chacun n'est publié que jusqu'à un certain mois, et au-delà
la projection le maintient à sa dernière valeur connue »), la **légende de l'équation de
l'étage 2** (« cette équation décrit le passé, où les trois entrées sont observées »), puis
le **tableau chiffré** de la section 3. Règle générale : une hypothèse de calcul se déclare
au premier endroit où le lecteur se forme une idée du modèle, pas au dernier où elle joue.

⚠️ **Le piège de l'accent grave ne concerne pas que `observablehq.config.js`.** Un
commentaire HTML placé DANS un littéral gabarit est du texte de chaîne comme le reste : y
citer un identifiant entre accents graves **referme la chaîne**, la cellule devient
invalide, et le build la retire SANS RIEN DIRE. Rencontré en écrivant le tableau ci-dessus,
et attrapé par `test_chaque_cellule_js_est_syntaxiquement_valide` — c'est exactement ce
pour quoi ce test existe.

⚠️ **Et une leçon de méthode, apprise deux fois de suite le même jour :** un `cd` en tête
de commande composée PERSISTE pour les commandes suivantes. Deux commits sont partis avec
`pytest` exécuté depuis `web/observable` (« no tests ran », pris pour un succès) et une
mise à jour de `CLAUDE.md` échouée sur `FileNotFoundError` — `git` ayant, lui, fonctionné
depuis n'importe où dans le dépôt. **Chemins absolus pour tout ce qui n'est pas git.**

**Reproductibilité vérifiée, et une convention indispensable pour l'obtenir.** Refait à la
main sur le premier mois projeté : équation (925 473) + recalage (23 359) = **948 833**,
soit exactement la valeur publiée, à 0,00 près. Mais il a fallu savoir qu'**un indicateur
dont le mois demandé n'est pas encore publié est remplacé par sa dernière valeur connue** —
le cas du chômage dès le premier mois, puisqu'il entre sans décalage. Cette convention
figurait dans la légende du graphique, pas dans le bloc de formule ; elle y est maintenant.
**Une formule publiée sans ses conventions n'est pas reproductible, elle est décorative.**

**La page de prévision est rangée par BESOIN DU LECTEUR, plus par architecture du modèle
(2026-08-29).** L'ordre était celui de la construction : verdict, puis étage 1 (taux),
étage 2 (transactions), outil d'audit des décalages, PUIS la projection, puis les
scénarios. **La sortie du modèle arrivait en quatrième position**, après deux sections de
machinerie — un dirigeant traversait la fabrique pour atteindre le produit. Nouvel ordre :

| | section |
|---|---|
| 1 | La projection : où va le marché, et jusqu'où s'y fier |
| 2 | Et si les conditions changeaient ? Le panneau de scénarios |
| 3 | Le taux de crédit : ce que l'OAT 10 ans détermine d'avance |
| 4 | Les transactions : le modèle, et sa mise à l'épreuve |
| — | 🔬 audit des décalages, 🧪 ce qui a échoué |

Aucun calcul ne change : le runtime d'Observable résout les cellules par **flot de données**,
pas par ordre dans le document, donc déplacer des sections de Markdown ne casse rien — les
tests de cellules le confirment. **Ce qui casse, ce sont les renvois écrits en dur** : « =
équation de la section 2 » pointait désormais vers une section placée APRÈS (devenu
« détaillée en section 4 »), et « le tableau de la section 3 » désignait un tableau remonté
en section 1. `grep` « section N », « ci-dessus », « plus bas » après tout réordonnancement.

**Le chapeau était remonté à 704 mots** — presque le double des 370 qui avaient été jugés
inacceptables sur la Synthèse. Il avait absorbé, correctif après correctif, le périmètre,
le report à plat et la méthode. Ramené à **148 mots** ; le reste vit dans un repli
« ℹ️ La méthode, en détail ». ⚠️ Contrairement au `how_to_read` de la Synthèse, qui est une
interpolation depuis le JSON et donc INVISIBLE aux robots, ce repli-ci est du **Markdown
statique** : son contenu reste dans le HTML livré (vérifié). Aucun texte indexé n'est perdu
— c'est la bonne façon de raccourcir un chapeau.

**L'équation est publiée comme une ESTIMATION, plus comme un fait (2026-08-29).** Elle
sortait en coefficients nus : ni période d'ajustement, ni nombre d'observations, ni le
moindre écart-type — sur une page qui admettait par ailleurs que ses résidus sont
autocorrélés à 0,88. Trois manques comblés :

* **Provenance** : « ajustée sur 270 mois, de novembre 2003 à avril 2026 ». Elle n'était
  visible nulle part dans le HTML livré (vérifié : ni « 2003 », ni « 270 »).
* **Incertitude, en DEUX jeux.** `forecast.ols_se` renvoie les écarts-types OLS *et* ceux
  corrigés de l'autocorrélation (Newey-West, noyau de Bartlett). Leur écart EST le
  résultat : la correction les **multiplie par 2,2 à 3,2**. Les trois coefficients restent
  nettement distinguables de zéro (|t| de 4,5 à 11,8) — le lien existe — mais toute lecture
  de précision fondée sur les écarts-types ordinaires serait fausse d'un facteur trois.
  `NW_LAGS = 12` et non la règle usuelle (≈ 4 ici) : celle-ci est calibrée pour des résidus
  faiblement dépendants, ce qui est exactement ce que ce modèle n'a pas. Le choix est DIT
  sur la page.
* **Les résidus sont MONTRÉS.** Le repli « pourquoi le R² n'est pas en tête » affirmait
  depuis longtemps qu'ils « ne sont pas du bruit, ce sont des vagues » sans jamais les
  tracer. C'est le premier graphique qu'un analyste veut voir, et le seul qui rende l'aveu
  vérifiable.

⚠️ **Même corrigés, ces écarts-types restent une BORNE BASSE**, et la page le dit : sur deux
séries tendancielles régressées en niveau, une part du lien peut être fortuite et aucune
correction d'écart-type ne répare ça. C'est le backtest qui tranche. Ne jamais présenter les
Newey-West comme la mesure finale de l'incertitude de ce modèle.

**Le verdict de tête est GÉNÉRÉ, jamais écrit.** « Prévision & Scénarios » publiait les
entrailles du modèle — un R², une MAPE, trois coefficients OLS, un z-score d'intentions
d'achat — et nulle part sa conclusion. `web_export._verdict` produit la phrase (sens,
ampleur, mois visé) et la fiabilité mesurée à cet horizon. Il porte des chiffres, donc il
ne peut PAS vivre dans le chapeau statique, que rien ne régénère : c'est le seul bloc de
tête de page légitimement dynamique. `_VERDICT_HORIZON = 6` — l'horizon auquel un
particulier raisonne, et le premier auquel le modèle bat la naïve. Le seuil de 1,5 %
en deçà duquel il dit « stable » n'est pas cosmétique : l'erreur à six mois vaut 5,7 %,
donc annoncer une variation plus petite reviendrait à commenter son propre bruit.

**L'horizon du verdict est celui du LECTEUR, pas du millésime (corrigé le 2026-09-03).**
`_VERDICT_HORIZON = 6` désignait le 6ᵉ rang de la série projetée. Or celle-ci démarre au
dernier mois **observé**, et l'IGEDD publie avec environ trois mois de retard : en
septembre 2026, le « verdict à six mois » visait **décembre 2026, soit trois mois devant le
lecteur**. La page annonçait donc un horizon qu'elle ne tenait pas.

Le remplacement (`_VERDICT_MOIS_DEVANT = 6` + `_verdict_horizon()`) vise le premier mois
situé à six mois de la **publication**, entre deux bornes qui peuvent se contredire :

* **plancher** `_VERDICT_HORIZON_MIN = 6` — en deçà, recopier le dernier chiffre connu fait
  mieux (voir `crossover_horizon`), donc publier le modèle là le dessert ;
* **plafond** `informative_months` — au-delà, tous les prédicteurs sont reportés à plat et
  la trajectoire RÉPÈTE sa dernière valeur. Aujourd'hui 11, et la série est effectivement
  plate à 868 752 de mai 2027 à décembre 2027. Publier un mois au-delà donnerait un nombre
  que le modèle n'a pas calculé, seulement recopié.

Si le plafond passe sous le plancher, `_verdict_horizon()` rend `None` et l'appelant
retombe sur son repli — il n'y a alors pas d'horizon honnête à publier.

⚠️ **Allonger l'horizon AMÉLIORE mécaniquement la fiabilité affichée**, et il ne faut
jamais présenter le changement ainsi : à l'horizon 6 le modèle n'évite que **+4,2 %** de
l'erreur naïve, contre **+24,2 %** à 9 et **+34,4 %** à 11. La raison du correctif est que
« six mois » doit vouloir dire six mois pour qui lit ; le gain de score est une
conséquence, pas un motif. Ce qui empêche ce réglage d'être une sélection d'horizon
flatteuse : la page publie toujours la table complète par horizon, rangs 1 à 5 compris, où
le modèle PERD.

**Trois corollaires tenus dans la foulée :**

* **`_regime_reliability` prend l'horizon du verdict en paramètre.** C'est un avertissement
  sur le chiffre de tête, pas une statistique indépendante : deux horizons différents
  feraient dire à l'un ce que l'autre ne dit pas.
* **La phrase du verdict porte le TRAJET, plus la seule variation.** « Reculer d'environ
  7 % » n'avait pas de point de départ — le lecteur devait le chercher dans une autre puce.
  Elle dit maintenant « en passant de 954 000 à 879 000 ventes sur douze mois », arrondi au
  millier, et le nombre de mois est écrit en toutes lettres.
* **La fiabilité s'annonce « à cet horizon », sans chiffre.** Écrire « à 9 mois » à côté de
  « dans six mois » ferait cohabiter les deux conventions dans la même phrase. Le rang et
  le décalage de publication sont expliqués une seule fois, dans l'encart des trois
  régimes — dont les bornes se comptent, elles, depuis le dernier mois publié.

⚠️ **Deux conventions coexistent donc sur le site, et chacune doit dire la sienne.**
L'accueil et « Prévisions passées » parlent en horizons **du millésime** (« erreur moyenne
à 6 mois : 5,7 % ») parce que c'est le cadre de l'archive ; le verdict parle en mois **du
lecteur**. C'est la règle générale déjà écrite plus haut — quand deux mesures voisines n'ont
pas la même étendue, chacune doit nommer la sienne.

**Le R² a quitté les cartes de tête, et ne doit pas y revenir.** Autocorrélation des
résidus 0,88, Durbin-Watson 0,24 : sur deux séries tendancielles régressées en niveau, un
R² de 91 % est mécanique et ne prouve rien. Il vit désormais dans un repli avec cette
explication. Les cartes portent à la place le **taux de bon sens** et l'erreur à six mois,
tous deux issus de l'archive — donc de prévisions réellement confrontées au réel.

**TROIS façons de faire disparaître une cellule sans que rien ne le dise**, et trois tests
pour les couvrir. C'est l'angle mort le plus coûteux du framework : `observable build`
valide les liens, jamais l'exécution ni même la syntaxe des cellules. Il construit la page,
annonce ses 240 liens validés, et la cellule fautive n'existe simplement plus dans le HTML
livré.

| Cause | Ce qu'on voit | Test |
|---|---|---|
| `viewof` (syntaxe notebook) | cellule absente, aucun bouton | `test_aucune_page_n_emploie_viewof` |
| Erreur de SYNTAXE dans la cellule | cellule absente | `test_chaque_cellule_js_est_syntaxiquement_valide` |
| Identifiant non importé / inexistant | `RuntimeError: X is not defined` en rouge | `test_chaque_helper_utilise_est_importe` + `test_aucune_cellule_construite_ne_reference_un_identifiant_inconnu` |

**Les deux familles ne se recouvrent pas, et c'est le piège.** Une cellule ABSENTE ne
référence aucun identifiant : le contrôle des entrées non résolues la déclare donc saine.
Vérifier le produit ne suffit jamais — il faut aussi vérifier la source. `node --check` sur
un fichier `.mjs` parse sans exécuter : identifiants inconnus, `await` de premier niveau et
`${…}` du framework passent, seule une vraie erreur de syntaxe échoue.

Le cas rencontré le 2026-08-25 mérite d'être connu : un script d'édition Python a converti
`
` en **vraie nouvelle ligne** à l'intérieur d'une chaîne JavaScript. Syntaxe invalide,
cellule retirée, graphique disparu, build muet. Depuis, **préférer l'outil d'édition à un
script pour toute chaîne contenant des échappements** — la même erreur avait déjà failli
passer sur `previsions.md`.

**Un helper utilisé sans être importé ne casse QUE dans le navigateur.** `observable build`
valide les liens, pas les références de cellules : une page qui emploie `TIP` sans l'importer
se construit sans un mot — 240 liens toujours validés — et affiche
`RuntimeError: TIP is not defined` en rouge à la place du graphique. Arrivé en production sur
le modèle de taux, parce que la vérification portait sur le HTML construit (les textes
étaient bien là) et non sur l'exécution des cellules. C'est le même angle mort que `viewof`
ci-dessous : le build ne dit rien, seul le navigateur le montre.

DEUX tests couvrent désormais ce trou, et ils sont complémentaires.
`test_chaque_helper_utilise_est_importe` compare les exports de `hm.js` aux imports de chaque
page et tourne SANS build. `test_aucune_cellule_construite_ne_reference_un_identifiant_inconnu`
est la preuve structurelle complète : le HTML construit déclare pour chaque cellule ses
`inputs` et ses `outputs`, donc une entrée qui n'est ni un global, ni un nom importé, ni la
sortie d'une autre cellule est un identifiant que le runtime ne résoudra pas. Il couvre TOUT
(y compris un `nf2` qui n'existe nulle part, que le premier test laisse passer), mais il exige
un `dist/` et se saute sans lui.

`test_chaque_helper_utilise_est_importe` couvre les onze pages.
Deux pièges dans sa fabrication, tous deux rencontrés :

* une page a le droit de définir SA propre version d'un helper — `synthese.md` spécialise
  `legend` et `fmtMonthFR` — donc les noms déclarés localement sont exclus ;
* l'opérateur de décomposition `...TIP` commence par un point, si bien qu'une règle naïve
  « pas précédé d'un point » le confond avec un accès de propriété et laisse passer
  exactement le défaut à attraper. Ma première version du test avait ce trou et ne détectait
  rien. Les `...` sont donc protégés AVANT de retirer les accès `objet.membre`, et une
  contre-épreuve vérifie que le test échoue bien sur la version cassée.

Le test structurel a lui aussi ses deux pièges, rencontrés : une cellule qui ne consomme rien
n'a PAS de clé `inputs` (il faut donc lire `inputs` et `outputs` indépendamment, sinon ses
sorties sont ignorées et l'on croit à un défaut — c'est ce qui faisait passer `zscore` pour
inconnu), et les noms importés sont des entrées sans être des sorties.

**`viewof` n'existe pas dans Observable Framework, et son emploi est SILENCIEUX.** C'est
de la syntaxe notebook : Framework retire la cellule entière du build sans erreur ni
avertissement — liens toujours validés, page construite, simplement aucun bouton. Rencontré
en câblant les scénarios nommés (`set(viewof dTaux, …)`), et repérable uniquement en
cherchant le code dans le HTML construit. Le motif correct est de garder la référence à
l'entrée : `const monInput = Inputs.range(…); const maValeur = view(monInput);`.
`tests/test_web_structure.py` refuse désormais `viewof` hors commentaire.

**Le repère externe est saisi à la main et doit porter sa date.** `BENCHMARK_FNAIM` dans
`web_export.py` : la fourchette annuelle de la FNAIM (900-920 k pour 2026) est la SEULE
prévision chiffrée de volumes publiée en France — les Notaires, qui ont pourtant les
avant-contrats, ne projettent que les prix. Notre modèle donne 912 619, dans leur
fourchette. Trois contraintes : c'est un **point de décembre**, jamais une courbe (leur
chiffre est un total d'année, le nôtre un cumul glissant) ; l'écart de périmètre (~0,6 %)
est dit sur la page ; et deux tests de `test_web_links.py` refusent une année révolue ou un
repère sans lien ni date de relevé.

**Le report à plat des prédicteurs n'est PAS une faiblesse : c'est la bonne hypothèse, au
moins pour les taux (mesuré le 2026-08-24).** Au-delà de leur dernière observation, les
prédicteurs sont maintenus à leur dernière valeur. J'ai longtemps décrit ça comme
« transparent mais faible », et suspecté ce report d'être la source du biais croissant
(+0,7 % à un mois, +6,4 % à dix-huit). Testé : **faux**.

La courbe des taux BCE (dataset `YC`, quotidienne depuis 2004) permet de calculer le taux à
10 ans que le marché attend dans h mois, et de reconstruire cette anticipation à N'IMPORTE
QUELLE date passée — la courbe d'hier *est* l'archive de ce qu'on anticipait hier. La
substitution est donc entièrement backtestable, sans avoir à retrouver une prévision
publiée. Chaîne testée : courbe → forwards 10 ans et 3 mois → variation attendue → étage 1
appliqué en ÉCART (donc immunisé à son biais de niveau de 0,77 pt) → étage 2.

Résultat sur 209 millésimes, **0 bloc d'horizon franchi sur 4** :

| bloc | report à plat | forwards | gain |
|---|---|---|---|
| 1-3 | 3,94 % | 3,94 % | +0,0 % |
| 4-6 | 5,35 % | 5,34 % | +0,2 % |
| 7-12 | 6,25 % | 6,19 % | +0,9 % |
| 13-18 | 7,10 % | 7,21 % | **−1,5 %** |

Ce n'est pas un défaut de câblage : 47 % des mois sont effectivement modifiés, et sur
ceux-là précisément le report à plat fait 7,18 % contre 7,20 % aux forwards. Les forwards
sont **légèrement moins bons**. C'est un résultat classique de la littérature sur les taux —
l'hypothèse des anticipations échoue empiriquement et la marche aléatoire est très difficile
à battre — mais il fallait le mesurer ici plutôt que le supposer dans un sens ou dans
l'autre.

Trois conséquences à tenir :

1. **Ne pas re-tenter la substitution par les forwards.** Le builder `build_yield_curve` a
   été écrit, exécuté, mesuré, puis RETIRÉ avec son CSV : laisser une source rafraîchie
   chaque semaine et un fichier versionné pour une hypothèse réfutée est du poids mort.
2. **Le biais croissant a une autre cause.** Il reste à expliquer, et ce n'est pas le report
   à plat des taux. Piste restante : le modèle est une régression de niveau sur des séries
   à supports disjoints selon le régime (voir « les cycles ne sont pas comparables »).
3. **La moitié « chômage » du lot 5b perd son fondement.** Elle supposait qu'une projection
   institutionnelle batte le report à plat. Si les forwards échouent là où le marché est
   profond et liquide, une projection de chômage publiée quatre fois par an a peu de chances
   de faire mieux — et elle coûterait ~68 PDF lus à la main (la Banque de France renvoie 403
   à tout script). Ne pas s'y lancer sans une raison nouvelle.

**Audit de « Prévision & Scénarios » (2026-08-27) — cinq correctifs.** La page est la plus
rigoureuse du site sur le fond, ce qui rendait ses écarts d'autant plus coûteux.

1. **La légende de la bande décrivait la méthode SUPPRIMÉE.** Elle disait « Bande =
   ±1,28·RMSE hors échantillon », c'est-à-dire la bande constante remplacée depuis par
   `band_table()` — quantiles 10/90 de l'erreur SIGNÉE par horizon. Faux deux fois : la
   méthode, et le `±`, qui annonce une symétrie que la bande n'a pas (à 6 mois : −84 515
   en bas contre +62 680 en haut, parce que le modèle surestime plus qu'il ne sous-estime).
2. **La légende renvoyait à un repère qui n'existe pas.** « Jusqu'au repère […] sans
   hypothèse » : le trait est tracé sur le dernier point `assured`, or `assured_months = 0`
   et le `Plot.ruleX` reçoit un tableau vide. C'est **structurel** — `kc = 0`, le chômage
   entre sans décalage, donc il manque toujours au dernier mois. La carte affichait
   d'ailleurs « dont 0 sans hypothèse » juste au-dessus.
3. **L'horizon informatif manquait, et il vaut 10 sur 18.** `kr = 10` : au-delà du dixième
   mois tous les prédicteurs sont reportés à plat et la trajectoire RÉPÈTE sa dernière
   valeur — h=10 à h=18 valent tous 896 738. La page annonçait « horizon 18 mois » et
   publiait le point final comme s'il informait. `engine.projection()` expose désormais
   `informative_months`, **mesuré sur la trajectoire elle-même** (dernier mois où elle
   bouge encore) et non dérivé des décalages : reste juste si le modèle change de
   prédicteurs.
4. **« C'est la preuve que ces indicateurs avancés prévoient réellement » portait sur la
   fenêtre la plus favorable.** Le backtest de la section 2 part de `FORECAST_SPLIT =
   2021-12`, donc teste sur 2022-2026 : le choc de taux, l'épisode qu'un modèle piloté par
   les taux réussit le mieux (4,6 % de MAPE). L'archive, construite pour éviter exactement
   ce biais, mesure sur 210 millésimes et huit épisodes que le modèle est **battu par la
   naïve en deçà de six mois** (−75,6 % à 1-3 mois, −5,5 % à 4-6). La légende nomme
   désormais sa fenêtre et renvoie aux cartes de l'archive juste au-dessus. ⚠️ Deux
   backtests coexistent sur le site : le court (section 2, illustratif) et le long
   (archive, qui juge). **Ne jamais présenter le court comme une preuve.**
5. **`health.transactions_last_month` était mal nommé** : il reportait la dernière ligne de
   la frame AJUSTÉE (avril 2026, bornée par le chômage BIT trimestriel) et non le dernier
   mois de l'IGEDD (juin 2026). De quoi conclure que les ventes ont deux mois de retard.
   Le champ garde son nom pour la vraie date, et la date d'ajustement s'appelle désormais
   `model_last_fitted_month`.

**La page dit maintenant COMMENT l'utiliser, et sur quel marché (2026-08-27).** Trois
ajouts qui n'inventent aucun calcul — ils assemblent ce que la page portait déjà à des
endroits éloignés :

* **Encart des trois régimes, sous le verdict.** Croiser l'horizon de bascule contre la
  naïve (`crossover_horizon`, 6) et l'horizon informatif (`informative_months`, 10) donne
  une règle d'usage que ni l'un ni l'autre ne donnait seul : **moins de 6 mois → s'en tenir
  au dernier chiffre connu** (le modèle y fait moins bien), **6 à 10 mois → la zone utile**,
  **au-delà de 10 → un niveau d'atterrissage, pas un chemin**. Le premier régime est
  contre-intuitif pour qui vient chercher une prévision, et c'est précisément pour ça qu'il
  doit être écrit. `crossover_horizon` reprend la MÊME définition que la page « Prévisions
  passées » (premier horizon à skill > 0) : deux définitions du même seuil finiraient par
  donner deux chiffres.
* **Les mois de taux déjà déterminés passent en PREMIÈRE carte de l'étage 1.** Sept mois de
  taux de crédit fixés par des OAT déjà publiées, contre **zéro** mois « assuré » côté
  transactions : c'est le seul chiffre prospectif du site qui ne repose sur aucune
  hypothèse, et il était présenté après deux cartes techniques comme un sous-produit du
  modèle explicatif.
* **Le chapeau statique nomme le périmètre.** « La série projetée est celle des ventes de
  logements anciens, et elle seule » — ni chantiers, ni rénovation, avec la raison
  (permis → chantiers mesuré puis écarté ; aucune série de volume pour la rénovation) et la
  conséquence pour le lecteur du bâtiment : **indicateur de contexte, pas prévision de son
  carnet**. Sans chiffre, donc pérenne.

**Les chiffres par plage d'horizon ne sont plus écrits en dur.** Le paragraphe qui justifie
le seuil d'entrée d'un prédicteur affirmait « il perd contre une prévision naïve en deçà de
six mois et lui prend 40 % d'erreur au-delà d'un an » : exact au jour où c'était tapé,
régénéré par rien. `_horizon_blocks(con)` produit le tableau depuis l'archive, comme le
verdict, et la page l'affiche.

**`.hm-table` est passée de `actualites.md` au thème global.** Une classe partagée qui vit
dans le `<style>` d'une seule page se casse en silence le jour où une seconde l'emploie :
elle rend sans style, et le build ne dit rien.

**La fiabilité est désormais publiée CONDITIONNELLE AU RÉGIME DE TAUX (2026-08-29).**
C'est la suite directe de la mesure sur la fenêtre d'entraînement. La page publiait deux
ventilations de sa performance — par horizon, par épisode — et les deux décrivent le passé.
Aucune ne disait ce que vaut le chiffre qu'on lit AUJOURD'HUI.

Or la performance dépend massivement d'une seule chose : le taux de crédit bouge-t-il ?
Corrélation de rang entre l'erreur évitée et l'amplitude du mouvement de taux sur douze
mois, sur 209 millésimes : **+0,52**. Par tercile, en agrégeant les erreurs :

| régime | erreur modèle | erreur naïve | erreur évitée | sens juste à 6 mois |
|---|---|---|---|---|
| taux quasi stables | 6,38 % | 5,96 % | **−6,9 %** | **55,2 %** |
| mouvement modéré | 5,53 % | 6,52 % | +15,2 % | 62,3 % |
| fort mouvement | 6,00 % | 11,32 % | **+47,0 %** | **97,1 %** |
| *toutes conditions (ce qui était seul publié)* | 5,97 % | 7,96 % | +25,0 % | 71,6 % |

Le « 72 % de bon sens » affiché à côté du verdict est la moyenne de deux mondes — exacte,
et trompeuse dans les deux sens. `_regime_reliability` publie donc le régime courant et la
fiabilité mesurée dans ce régime, avec un avertissement quand l'avantage est faible.

Trois points de méthode à tenir :

* **Ce n'est pas un réglage.** Le mécanisme était posé AVANT la mesure — l'étage 2 n'a
  qu'un canal, le coût du crédit — et la relation est monotone sur trois terciles de
  ~1 200 points chacun.
* **Agréger les erreurs, jamais moyenner des ratios.** Le premier calcul de cette mesure
  moyennait des skills par millésime et rendait **−110 %** : en régime calme la référence
  naïve est minuscule, donc chaque ratio explose. Le chiffre juste est −6,9 %.
* **Publier le CENTILE à côté du libellé.** Au moment de la mise en place, le mouvement
  courant (0,15 pt) tombait à **0,02 point** de la borne calme/intermédiaire. Une étiquette
  seule cacherait cette fragilité.

**Et le correctif qui semblait en découler a été mesuré puis REJETÉ.** Si le modèle perd en
régime calme et écrase en régime agité, mélanger les deux prévisions selon le régime devrait
battre les deux. Testé hors échantillon (bornes de tercile recalculées en expansion, donc
jamais choisies sur les données qui les jugent), 161 millésimes, 2 745 points :

| | 1-3 | 4-6 | 7-12 | 13-18 | **7-18 (zone utile)** | sens juste |
|---|---|---|---|---|---|---|
| seuil franc | +23,9 % | +8,5 % | −2,1 % | −12,7 % | **−8,0 %** | **45,8 %** |
| poids continu | +37,2 % | +20,1 % | +7,7 % | −9,3 % | **−1,8 %** | 72,7 % |

Le poids continu franchit 3 plages sur 4 — donc la lettre de la porte — mais **uniquement
sur 1 à 6 mois, la zone où le site dit déjà de s'en tenir au dernier chiffre connu**. Au-delà
de six mois il fait moins bien, et sa dégradation **s'aggrave avec le temps** : +7,4 % sur
les millésimes 2013-16, −6,3 % sur 2017-20, **−23,0 % sur 2021-25**. Une relation qui
s'inverse ainsi n'en est pas une. Le seuil franc, lui, effondre le sens du marché annoncé
(45,8 % contre 73,3 %) : en régime calme il recopie la naïve, qui par construction n'annonce
aucun sens. **Même leçon que le candidat BLS : un gain concentré là où le modèle n'est pas
consulté n'est pas un gain.** Publié dans `REFUTATIONS`, ne pas re-tester sans raison neuve.

**Les hypothèses écartées sont PUBLIÉES, dans `REFUTATIONS`.** La page de prévision porte
une section « Ce qu'on a essayé, et qui ne marche pas » qui liste les trois idées plausibles
mesurées puis refusées : la demande de crédit BLS, les anticipations de taux du marché, et
les permis pour prévoir les chantiers. C'est le pendant de « Prévisions passées » — là on
montre où le modèle se trompe, ici ce qu'on a renoncé à lui ajouter. Un site qui n'affiche
que ce qui a marché laisse croire que tout ce qu'on essaie marche, et c'est un biais de
sélection, pas une simplification.

Les trois entrées sont des constantes **stockées et datées** dans `web_export.py`, jamais
recalculées : chaque mesure a coûté un backtest à origine glissante de plusieurs centaines
de millésimes, ce sont des résultats sur la MÉTHODE et ils ne bougent pas d'une semaine à
l'autre. Deux tests de `test_web_links.py` refusent qu'une entrée perde sa date ou que la
section disparaisse de la page. La section rappelle aussi le seuil d'entrée du modèle
(≥ 5 % d'erreur évitée hors échantillon sur ≥ 3 blocs d'horizon), au bon endroit pour qu'il
se comprenne : juste à côté des trois candidats qu'il a refusés.

**Un permis ne précède PAS une mise en chantier — mesuré le 2026-08-24, et c'est
contre-intuitif.** Le plan prévoyait un modèle de prévision du neuf pour le professionnel du
bâtiment, sur une intuition que j'ai répétée sans la vérifier : « une autorisation précède
mécaniquement un chantier, donc SIT@DEL donne une avance gratuite ». Elle est fausse dans
cette série, et de deux façons indépendantes :

* sur les flux mensuels, le R² de `chantiers(t) ~ permis(t−k)` est **maximal à k = 0**
  (0,710) et décroît de façon **monotone** (0,627 à un mois, 0,539 à six, 0,258 à douze).
  Un indicateur avancé donnerait une bosse à un décalage positif ; ici la courbe descend
  dès le premier mois. C'est ce profil que la page publie — la preuve tient en une courbe.
* backtest à origine glissante, 197 millésimes depuis 2010, une régression par horizon
  (`y(t+h) ~ permis12(t) + écart cumulé`) : **0 bloc d'horizon franchi sur 4**, et le
  modèle fait **25 % d'erreur en PLUS** que la persistance (9,15 % contre 7,30 %), en se
  dégradant avec l'horizon (−31 % à 13-18 mois). Sens du marché annoncé juste 52 % du
  temps, c'est-à-dire à pile ou face.

Attention au piège qui m'a d'abord induit en erreur : mesuré sur les **cumuls 12 mois**, le
décalage optimal ressort aussi à 0 — mais pour une raison sans rapport, deux fenêtres de
douze mois se recouvrant presque entièrement. Il faut passer par les **flux mensuels** pour
que la question ait un sens. Et le R² brut donnait le modèle gagnant à h = 18 (0,347 contre
0,203) : artefact d'échantillon, que le backtest hors échantillon renverse complètement.

Cause probable : les deux séries sont CVS-CJO et remontent par la même voie administrative,
si bien que le délai de déclaration pèse davantage que le délai physique de chantier. Le
décalage réel existe projet par projet, mais la moyenne nationale mensuelle l'efface.

**Ce que la page publie à la place : le taux de transformation.** Mises en chantier sur
12 mois ÷ logements autorisés sur 12 mois — 78,0 % aujourd'hui contre 84,8 % en moyenne de
long terme. Il ne prévoit rien, donc il n'a besoin d'aucune validation hors échantillon, et
il dit ce qu'un fournisseur veut savoir : combien d'autorisations deviennent des chantiers.
Ses limites sont écrites sur la page et doivent y rester — il rapporte deux flux d'une même
fenêtre et non une conversion projet par projet, il peut dépasser 100 % quand un stock
ancien se débloque, et une autorisation abandonnée n'est jamais retirée de la série.
`NEUF_GATE` dans `web_export.py` porte le résultat de la mesure, **stocké et daté** plutôt
que recalculé : c'est un résultat sur la méthode, pas une métrique vivante, et rejouer
197 millésimes à chaque export coûterait des minutes au job hebdomadaire pour un chiffre qui
ne bouge pas. `tests/test_web_structure.py` refuse que la formule, le profil de décalage,
l'aveu ou les limites disparaissent de la page.

**La ventilation par épisode est le pendant de la ventilation par horizon.** `_by_episode`
découpe les millésimes en huit épisodes de marché. L'une dit *à quelle distance* le modèle
sert, l'autre *dans quelles conditions* — et c'est la seconde qui explique la première :
les trois épisodes où il perd (crise financière, creux 2012-15, Covid) ont en commun que
le moteur du marché n'y était pas le coût du crédit.

**`by_horizon` porte trois métriques, pas une.** `direction` (part de fois où le SENS annoncé
par rapport au dernier chiffre connu était le bon) est la seule des trois qu'un lecteur non
statisticien peut utiliser telle quelle — et c'est celle sur laquelle une décision d'achat ou
un plan de charge se prennent réellement. `coverage` est la part de mois tombés dans la bande
annoncée : sans elle, rien ne dit qu'une bande « à 80 % » en vaut 80. Les deux sont exportées
dans `archive.json`.

**La garde de contenu évite une archive qui gonfle pour rien.** Le job hebdomadaire tourne
même sans nouveauté ; `append_if_new` compare la prévision aux lignes du dernier
enregistrement DE SON TYPE et n'ajoute rien si elle est identique. D'où l'arrondi à l'unité
des transactions : sans lui, un bruit de calcul créerait une ligne par semaine.

**L'ordre des étapes du workflow compte.** `forecast_archive.py --record` tourne APRÈS
`fetch_new_sources.py` et AVANT `web_export.py`, qui lit l'archive pour construire sa page.
Le script ouvre l'entrepôt avec `refresh=True`, donc il reconstruit lui-même CSV dérivés et
Parquet — il ne dépend pas de l'export pour ça. Un modèle non calibrable n'interrompt pas le
job : on perdrait une publication de données pour une ligne d'archive.

**Le front comptait SIX JSON à l'ajout de l'archive**, pas cinq — et en compte **sept**
depuis le 2026-08-23 (`previsions.json`, voir « L'API HTTP ») : `python
web/export/web_export.py` doit annoncer `0/7 fichier(s) modifié(s)` quand rien n'a bougé.
`archive.json` change, lui, dès qu'une prévision est enregistrée — c'est normal,
contrairement aux autres.

**Un bloc ```` ```js ```` collé sous un `<div>` n'est plus une cellule.** Sans ligne vide
entre les deux, l'analyseur Markdown range la clôture dans le bloc HTML : le code
s'affiche **en toutes lettres** au milieu de la page et les variables qu'il devait définir
manquent, d'où un `RuntimeError: … is not defined` plus bas. Le build ne dit rien — le
Markdown reste valide, il ne veut simplement plus dire la même chose, et la validation de
liens comme le sommaire de page continuent de fonctionner. Rencontré en insérant les
renvois entre sections jumelles ; `tests/test_web_structure.py` refuse désormais toute
ouverture de bloc de code non précédée d'une ligne vide.

**Une interpolation `${…}` ne fonctionne que dans le CONTENU d'un élément.** Dans un
attribut HTML brut (`style=${…}`) elle reste affichée telle quelle, et dans un `<tbody>`
écrit en HTML brut le marqueur du framework est éjecté hors de la table par l'analyseur.
Légendes et tableaux se montent donc en JS (``display(html`…`)``). Les deux cas ont été
rencontrés en écrivant `previsions-passees.md`.

**Une branche « rien à afficher » ne passe pas par `display()`.** Le gabarit vide
`` html`` `` ne rend pas un nœud vide : htl renvoie **`null`** quand le fragment n'a aucun
enfant, et `display()` envoie à l'inspecteur tout ce qui n'est pas un nœud DOM — la page
affiche donc `null` en rouge, tout comme elle afficherait `""` pour une chaîne vide. Écrire
`if (condition) display(…)`. Rencontré sur « Données & Sources » : trois `null` sous
l'encart d'API injoignable, plus huit latents sur « Prévision » et cinq sur
« Environnement ». Le build ne dit rien, et le défaut ne se voit QUE dans l'état où la
donnée manque — API éteinte, aucun fichier importé — c'est-à-dire l'état normal d'un
visiteur du site public. `tests/test_web_structure.py` refuse désormais tout `display()`
dont une branche vaut `` html`` `` ou `""`.

## 2026-10-17 — Banc d'essai des modèles de fondation (Chronos-2, Timestral)

**Question.** Chronos-2 (Amazon, 120M) et Timestral (Mistral, 5M à 209M, sorti le
2026-10-15), sans entraînement, prévoient-ils le cumul 12 mois mieux que le modèle publié ?
Outil : `bench/tsfm_benchmark.py`, hors chaîne de publication, lancé par
`.github/workflows/tsfm-benchmark.yml` sur les branches `bench/**` (le runner télécharge
les poids). Protocole calqué sur la rétro-simulation : 210 millésimes depuis 2009, horizons
1-18, troncature au millésime (macro comprise), réalisé relu sur la série courante, naïve
de l'archive. Le contrôle intégré retrouve les épisodes publiés du modèle (0 écart).

**Mesures (rétro, 2026-10-17)** — MAPE par bloc 1-3 / 4-6 / 7-12 / 13-18 :

| | 1-3 | 4-6 | 7-12 | 13-18 |
|---|---|---|---|---|
| naïve | 2,23 | 5,02 | 8,54 | 11,86 |
| modèle publié | 3,93 | 5,33 | 6,22 | 7,09 |
| Timestral-123M, flux mensuels + 3 prédicteurs en covariables passées | 1,54 | 2,61 | 4,98 | 8,45 |
| Chronos-2, idem | 1,55 | 2,63 | 5,03 | 8,43 |
| moyenne 50/50 modèle publié + Timestral-209M (idem) | 2,11 | 3,00 | 4,42 | 6,99 |

Ce qu'il en ressort :

- **Seuls, les modèles de fondation battent le modèle publié jusqu'à 12 mois et perdent
  au-delà** (−19 % à 13-18). Ils passent la porte d'entrée (3 blocs sur 4) mais ne
  remplacent pas l'économétrie sur l'horizon long, qui est celui du propos du site.
- **La combinaison 50/50 est le meilleur résultat** : −46 %, −44 %, −29 % d'erreur
  contre le modèle sur les trois premiers blocs, égalité à 13-18 (+1,4 %, sous le seuil).
  Elle est positive contre la naïve dans les SEPT épisodes, y compris les deux où le
  modèle perd (2020-21 : +7,8 % contre −3,6 % ; 2025-26 : +41,3 % contre −4,2 %). Poids
  non ajustés (50/50 fixé d'avance) : rien n'a été appris sur la fenêtre d'évaluation.
- **Les covariables comptent plus que le modèle** : sans elles, les mêmes réseaux sur les
  flux font 6,5-6,6 % à 7-12, autant qu'un Holt-Winters (7,1 %). La variante directe sur
  le cumul est la moins bonne.
- **Taille** : 123M ≈ 209M ≈ Chronos-2 ; 28M un cran en dessous ; 5M nettement moins
  bon. Le classement des leaderboards publics (Timestral devant Chronos-2) ne se retrouve
  pas ici.
- **Bandes** : les quantiles 10-90 natifs (variante cumul) ne couvrent que 65-72 % des
  réalisés, contre 80 % pour la bande calibrée du modèle. Ne pas les publier tels quels.
- **Repère sans réseau de neurones** : la moyenne modèle + Holt-Winters sur les flux passe
  aussi la porte (−22 % à 7-12) ; les modèles de fondation avec covariables ajoutent
  environ 7 points de mieux à 7-12 et le gain à 13-18.

**Limites.** Comme toute ligne `retro`, données révisées d'aujourd'hui. Pré-entraînement
de Chronos-2 en partie sur séries réelles publiques, de Timestral sur synthétique puis
mélange : une fuite sur une série macro française proche ne peut pas être exclue ; les
épisodes récents (2022-26, postérieurs aux corpus courants) sont les plus probants, et la
combinaison y gagne aussi.

**Pas encore décidé** : intégrer la combinaison à la chaîne (archive, verdict, pages)
suppose torch et le téléchargement des poids dans le job hebdomadaire, une bande
recalibrée sur l'archive de la combinaison, et l'ouverture d'une nouvelle série `archive`
— les lignes publiées du modèle actuel ne se réécrivent pas.

## 2026-10-17 (suite) — Covariables supplémentaires, taux futur connu, XGBoost

Même banc d'essai (`bench/tsfm_benchmark.py`), même protocole. Chaque ajout est jugé
contre la variante à trois prédicteurs DU MÊME modèle, au seuil de la porte d'entrée.

**Quatrième covariable (OAT, production de crédits, confiance, prix, rénovation) : aucune
ne passe**, sur aucun des trois modèles (Chronos-2, Timestral-123M, Timestral-209M). Le
meilleur cas, la production de crédits sur Timestral-209M, plafonne à +4,5 % sur deux
blocs ; les prix dégradent partout (−2 à −5 %). Les trois prédicteurs du modèle publié
restent le bon jeu — même conclusion que pour l'économétrie, par un autre chemin.

**Taux de crédit futur connu** (étage 1 : `fit_rate_model` + `rate_path` sur la macro
tronquée, report à plat au-delà, passé en covariable future) : refusé. Chronos-2 gagne
+1 à +4 % (sous le seuil) ; Timestral PERD 7 à 12 % au-delà de 3 mois. Hypothèse : le
report à plat au-delà des quelques mois que fixe l'OAT est lu par Timestral comme une
information certaine, alors que les prédicteurs passés seuls le laissaient extrapoler.
Pas une raison de re-tester sans idée nouvelle sur la forme du futur fourni.

**XGBoost** (stratégie directe, un modèle par horizon, réglages fixés d'avance, mêmes
trois prédicteurs en variables) — MAPE 1,64 / 4,07 / 8,36 / 12,06, moins bon que la
naïve à 7-12 mois ; sa combinaison avec le modèle ne gagne que +1,4 % à 7-12. Attendu
sur UNE série de ~280 points : le gradient boosting gagne quand il apprend sur beaucoup
de séries à la fois, pas sur une seule.

**Bilan des options (MAPE 1-3 / 4-6 / 7-12 / 13-18)** : naïve 2,2 / 5,0 / 8,5 / 11,9 ;
modèle publié 3,9 / 5,3 / 6,2 / 7,1 ; Holt-Winters sur flux 1,8 / 3,6 / 7,1 / 12,0 ;
XGBoost 1,6 / 4,1 / 8,4 / 12,1 ; Timestral-123M + 3 prédicteurs 1,5 / 2,6 / 5,0 / 8,5 ;
Chronos-2 idem 1,6 / 2,6 / 5,0 / 8,4 ; modèle publié + Timestral-209M 50/50
2,1 / 3,0 / 4,4 / 7,0. La combinaison reste la seule option qui gagne sur les trois
premiers blocs sans rien perdre au-delà d'un an.

## 2026-10-17 (correction) — Erreur d'indice dans le banc d'essai, mesures refaites

**Ce qui était faux.** `bench/tsfm_benchmark.flux_vers_tx12` reconstruisait le cumul 12
mois à l'horizon h avec les mois v+h-10..v+h+1 au lieu de v+h-11..v+h : décalé d'un mois,
et amputé d'un mois au 18e horizon. Repéré à l'œil sur la page (chaque trajectoire
« flux » plongeait au dernier mois), confirmé par un test (`tests/test_bench.py`). Les
variantes `*_tx12`, XGBoost, le modèle publié et la naïve n'étaient pas concernés.

**Les deux entrées précédentes du même jour gardent leurs chiffres** (règle du journal) ;
voici les mesures qui les remplacent, MAPE 1-3 / 4-6 / 7-12 / 13-18 :

| | 1-3 | 4-6 | 7-12 | 13-18 |
|---|---|---|---|---|
| Holt-Winters sur flux | 1,36 | 3,36 | 7,05 | 11,48 |
| Chronos-2 + 3 prédicteurs | 1,12 | 2,41 | 4,86 | 7,99 |
| Timestral-123M + 3 prédicteurs | 1,16 | 2,54 | 5,05 | 8,05 |
| Timestral-209M + 3 prédicteurs | 1,17 | 2,58 | 5,16 | 8,15 |
| modèle publié + Timestral-209M 50/50 | 2,13 | 3,02 | 4,43 | 6,84 |

**Les conclusions tiennent**, une seule s'affine : la combinaison passe toujours la porte
(3 blocs sur 4) et gagne maintenant aussi un peu à 13-18 (+3,5 %, sous le seuil). Les
modèles de fondation seuls font nettement mieux qu'annoncé aux horizons courts (environ
1,1-1,2 % à 1-3 mois, contre 2,2 % pour la naïve), et perdent toujours au-delà d'un an.
Chronos-2 passe légèrement devant Timestral. Aucune covariable supplémentaire ne passe ;
le taux futur connu dégrade toujours Timestral. L'instantané du site
(`data/comparaison_modeles.csv`) est celui des mesures corrigées.

## 2026-10-20 — Les trois onglets de prévision relus pour le grand public

**Le constat.** Une relecture des trois pages (Prévision, Méthode, Face au réel) a relevé
des défauts de pertinence plus que de forme :

* **Le scénario « conditions actuelles prolongées » contredisait la prévision.** Il
  affichait 949 805 ventes (−0,1 %) sous une courbe qui en annonçait 902 000 (−5 %) : la
  formule mesure l'EFFET d'un changement par rapport à aujourd'hui, et ce delta était
  ajouté au niveau d'aujourd'hui. Il s'ajoute désormais à la prévision centrale de fin de
  projection, et « Sans changement » redonne la prévision.
* **Personne ne disait pourquoi le marché reculerait.** Décomposition du mouvement
  projeté d'août 2026 à avril 2027 (−48 839) : −15 578 viennent du taux de crédit
  (3,0 % → 3,2 % début 2026, transmis avec dix mois de retard), 0 des intentions d'achat et
  du chômage (reportés à plat), −33 261 de la résorption de l'écart entre le marché et
  l'équation (38 705 ventes au-dessus en août). Les deux tiers du recul annoncé sont donc
  une hypothèse de retour vers le modèle, pas un indicateur qui se dégrade. Publiée sur la
  page Prévision (`engine.decomposition`, somme vérifiée par `tests/test_decomposition.py`).
* **Trop de mesures de fiabilité, et deux « six mois ».** 75 % de bon sens (horizon du
  verdict), 67 % (régime), 71 % et 79 % (archive) ; 6,1 % d'erreur « à six mois » sur
  l'accueil, 5,7 % « à 6 mois » sur l'archive ; domaine utile « 6 à 10 mois » ici, « 6 à
  18 » là. Chaque chiffre était juste dans sa convention. La page Prévision n'en garde
  plus qu'un, dit en fréquence (« 3 fois sur 4 ») ; les bornes s'écrivent en mois nommés
  (« avant février 2027 ») ; l'accueil nomme l'échéance (« pour une échéance comme avril
  2027 ») ; l'archive dit « six mois après le dernier chiffre publié » et réconcilie les
  deux domaines (bat la naïve de 6 à 18 mois, ne bouge plus au-delà de 10).
* **L'encadré de régime concluait « favorable »** avec deux chiffres sous la moyenne
  affichée à côté (67 % de bon sens contre 75 %, 13,9 % d'erreur évitée contre 24,9 % tous
  régimes confondus) : il comparait des bases différentes. `fiabilite_regime` publie
  maintenant les deux moyennes de même base, et l'encadré dit « moins favorable que
  d'habitude ».
* **Une source fausse** : le taux de crédit pratiqué était attribué à l'Observatoire Crédit
  Logement ; c'est la série MIR de la BCE (Crédit Logement ne fournit que l'anticipation).

**Ce qui a changé.** /previsions : verdict, fourchette arrondie, une fiabilité ;
graphique zoomé sur les années récentes (les 18 mois projetés n'occupaient qu'un liseré),
raccordé au dernier point observé ; « d'où vient ce mouvement » ; « jusqu'où s'y fier » en
mois nommés ; scénarios en taux du crédit (%), chômage (%) et envie d'acheter en cinq
crans. /methode-prevision : schéma des deux étages en tête, glossaire, sections dans
l'ordre du modèle (taux, ventes, projection, fiabilité), et ce que /previsions a cédé
(bandes d'indicateurs, régime, statut de la comparaison, détail FNAIM). /previsions-passees :
erreur évitée toujours positive quand le modèle gagne (« +42 % », plus de « −0 % »),
faisceau sans axe forcé à zéro, R² retiré de la ligne de l'archive en direct, « D'autres
modèles » en fin de page.

**Deux corrections du modèle mesurées, puis refusées** (211 millésimes, MAPE 1-3 / 4-6 /
7-12 / 13-18 ; actuel 3,95 / 5,34 / 6,23 / 7,09 ; naïve 2,22 / 5,02 / 8,53 / 11,86) :

| Variante | 1-3 | 4-6 | 7-12 | 13-18 | Porte |
|---|---|---|---|---|---|
| Recalage mesuré au dernier mois de ventes | 3,33 (+15,8 %) | 4,92 (+7,9 %) | 6,14 (+1,4 %) | 7,09 (0) | 2/4 |
| Intentions lissées sur 3 mois | 3,24 (+18,0 %) | 4,92 (+7,8 %) | 6,10 (+2,0 %) | 7,06 (+0,3 %) | 2/4 |
| Les deux | 2,83 (+28,2 %) | 4,72 (+11,7 %) | 6,07 (+2,6 %) | 7,06 (+0,3 %) | 2/4 |

Bon sens par plage : actuel 57,8 / 66,8 / 75,5 / 81,6 % ; recalage 63,2 / 70,9 / 76,0 /
81,6 % ; lissage 58,4 / 65,9 / 72,7 / 79,4 %. Les gains se concentrent là où le site
renvoie déjà au dernier chiffre connu ; le lissage dégrade le sens annoncé là où le modèle
sert. Publiées dans `reperes.REFUTATIONS`.

**Une affirmation de la relecture, corrigée par la mesure.** La relecture disait la
trajectoire projetée trois à quatre fois plus agitée que la série réelle. C'est vrai des
derniers mois (le marché est calme), pas en moyenne : 0,95 % de variation mensuelle pour
les trajectoires rétro-simulées, contre 1,22 % pour la série réelle depuis 2009. La marche
du premier mois, elle, est réelle (3,1 % en moyenne) : elle vient de l'écart mesuré au
dernier mois où le chômage est publié, et la page Méthode l'explique.

## 2026-12-06 — Revue critique : trois mesures, une règle, une archive en direct

Scripts : `bench/mesure_corrections.py` (7 min) et `bench/mesure_flux.py` (4 s), sur les
212 millésimes rétro-simulés depuis 2009. Erreur moyenne par plage 1-3 / 4-6 / 7-12 / 13-18
et part d'erreur évitée contre le modèle publié le matin même (recalage au dernier mois
ajusté : 3,95 / 5,33 / 6,21 / 7,08 ; sens 57 / 67 / 75 / 81 %).

**Une règle pour les corrections sans paramètre.** La porte des prédicteurs (≥ 5 % sur 3
plages sur 4) a été conçue contre le surapprentissage d'une variable de plus. Une correction
qui n'ajoute ni variable ni coefficient entre désormais si elle ne dégrade AUCUNE plage, ni
en erreur ni en sens annoncé, et évite au moins 5 % d'erreur sur l'une d'elles.

| Variante | 1-3 | 4-6 | 7-12 | 13-18 | Sens | Décision |
|---|---|---|---|---|---|---|
| Recalage au dernier mois de ventes | +15,7 % | +7,8 % | +1,4 % | 0 | 64 / 71 / 76 / 81 % | adoptée |
| Intentions lissées sur 3 mois (mesure du 2026-10-20) | +18,0 % | +7,8 % | +2,0 % | +0,3 % | 58 / 66 / 73 / 79 % | refusée (sens) |
| Étage 1 dans l'étage 2 (taux prolongé par l'OAT publiée) | 0 | 0 | −3,2 % | −1,0 % | 57 / 67 / 74 / 79 % | refusée |
| Idem, 33 millésimes après un mouvement d'OAT > 0,75 pt en 6 mois | 0 | 0 | −8,2 % | +3,6 % | 66 / 70 / 72 / 83 % | refusée |

La revue (même jour) recommandait d'adopter le lissage : elle n'avait regardé que l'erreur ;
le sens annoncé se dégrade à 7-12 et 13-18 mois. Et l'étage 1 paraissait imparable (le
modèle fournit lui-même le taux, « sans hypothèse ») : il fait reculer le marché trop tôt,
même après les chocs. Le scénario « Remontée des taux (+0,7 pt) » devient « Ce que l'OAT
publiée implique déjà ».

**Le recalage adopté.** Rétro-simulation rejouée et bande recalibrée (deux passes). La
marche du premier mois disparaît (projection d'octobre 2026 : 944 000 au lieu de 933 000,
pour 956 000 publiées en septembre) ; l'épisode 2025-26 passe de −5,5 % à +3,0 % d'erreur
évitée, la bascule contre la naïve de 5 à 4 mois. Le verdict de juin 2027 ne bouge
presque pas (877 000 → 879 000) : le recalage s'éteint en 9 mois.

**Le régime reste lu sur le crédit.** La revue proposait l'OAT (« dans un système à délai,
lire le moteur en amont »). Mesuré : corrélation de rang entre erreur évitée et mouvement
sur 12 mois +0,52 pour le crédit, +0,19 pour l'OAT ; bon sens à 6 mois par tercile 54 / 61 /
97 % (crédit) contre 71 / 69 / 73 % (OAT). L'OAT (1,45 pt sur 12 mois, 93e centile) est
publiée à côté.

**Un modèle en flux mensuels.** Évolution sur un an de chaque mois de ventes, mêmes
indicateurs et décalages, puis cumul : +44,6 / +18,0 / −7,0 / −31,9 %. Il bat la naïve à
1-3 mois (1,84 % contre 2,21 %), ce que le modèle publié ne fait pas, mais l'erreur
s'accumule au-delà. Refusé ; piste d'un usage aux premiers mois dans `docs/idees.md`.

**Archive en direct de Holt-Winters**, ouverte le jour même (`data/archive_holt_winters.csv`,
spécification du banc vérifiée identique au millésime 2024-06). Chaque lundi sans
enregistrement était une preuve perdue, et l'argument qui refuse la combinaison (« une
rétro-simulation montre que la méthode aurait tenu, pas qu'elle tiendra ») vaut aussi pour
le modèle publié, rétro à 99 %. La combinaison avec Timestral demanderait torch chaque
lundi : pas ouverte.

**L'archive en direct se juge sur la première passe.** Le graphique et le score gardaient
la dernière passe de chaque millésime (la mieux informée : 935 815 contre 925 797 pour
juillet 2026) et comptaient plusieurs fois le même mois jugé (17 points au lieu de 6).

## 2026-12-07 — Deux chiffres en tête, et la persistance de l'écart mesurée

**Les deux lectures du verdict.** Le −8 % visé pour juin 2027 additionne l'effet des
indicateurs (−18 300 ventes par le taux, −12 900 par les intentions d'achat, soit −3 %) et
la résorption supposée de l'écart au modèle (−46 100). Le second audit demandait de dire
les deux. `accueil.deux_lectures` (pure, lit le `pourquoi` du verdict) l'écrit sous le
chiffre de l'accueil et en tête de /previsions ; la Synthèse prend l'incise « −3 % par les
seuls indicateurs ». Même condition que la phrase qu'elle remplace : résorption ≥ 40 % du
mouvement et dans son sens. `engine.decomposition` publie `ecart_depuis`, le premier mois
de la série ininterrompue de résidus du signe de l'écart actuel (juin 2025 à cette date) ;
la durée ne se dit qu'à partir de douze mois.

**Un écart qui dure se résorbe-t-il plus lentement ? Non.** `bench/mesure_persistance.py`,
212 millésimes depuis 2009, contre le modèle publié (extinction en 9 mois). Erreur moyenne
1-3 / 4-6 / 7-12 / 13-18 mois, en % évité (négatif = pire) :

| Variante | Tous (212) | Écart ≥ 12 mois (47) |
|---|---|---|
| extinction = durée de l'écart, au moins 9 (sans paramètre) | −0,1 / −0,6 / −1,8 / −1,8 | −0,4 / −4,5 / −14,7 / −8,2 |
| 18 mois si l'écart dure ≥ 12 mois | 0 / −0,5 / −1,8 / −2,6 | 0 / −3,2 / −13,9 / −11,7 |
| pas d'extinction si l'écart dure ≥ 12 mois | −0,2 / −2,6 / −8,2 / −15,5 | −1,1 / −16,7 / −62,6 / −69,4 |

Sur les millésimes à écart long (2009, 2014-16, 2022-23, 2024-25, 2026), le modèle publié
annonçait le bon sens 88 / 96 / 98 % du temps à 4-6 / 7-12 / 13-18 mois : ces écarts se
sont refermés comme supposé. Aucune variante ne passe ni la porte des corrections sans
paramètre ni celle des prédicteurs. Refus publié (`reperes.REFUTATIONS`) ; la phrase de
tête dit la durée de l'écart AVEC ce constat (`reperes.ECARTS_LONGS`), pour qu'un fait vrai
ne se lise pas comme une raison de douter que la mesure ne soutient pas.

## 2026-12-12 — La part française de l'OAT se transmet au crédit comme le reste

Question de Baptiste après le refus de « l'étage 1 dans l'étage 2 » (2026-12-06) : les
banques amortissent-elles la hausse de l'OAT propre à la France (écart OAT − Bund), qui
s'est ouvert de 0,8 à 1,5 point depuis l'été 2026 ? Script `bench/mesure_bund.py`, Bund
10 ans relevé à la BCE (`bench/results/`, somme de contrôle dans le script). Le Bund ne sert
qu'à la mesure : l'OAT France reste la seule référence publiée.

- Sur tout l'échantillon, même décalage (7 mois) ; le crédit répercute 0,73 point par
  point de Bund et 0,61 par point d'écart : la part française passe presque autant.
  R² 0,925 contre 0,924 pour l'OAT seule.
- Hors échantillon (213 millésimes depuis 2009, réajusté à chaque millésime), erreur
  quadratique du taux projeté de 1 à 6 mois : OAT seule 0,13 / 0,17 / 0,20 / 0,22 / 0,24 /
  0,28 pt, Bund + écart 0,17 / 0,21 / 0,28 / 0,25 / 0,26 / 0,28. Sur les 42 millésimes qui
  suivent une ouverture de l'écart de plus de 0,2 point en 6 mois, l'écart se creuse
  (0,48 contre 0,26 à 3 mois). Refusé, sans rejouer l'étage 2 : un taux projeté moins
  juste ne pouvait pas l'améliorer. Ajouté à `reperes.REFUTATIONS`.
- Le crédit projeté de mai 2027 ne change presque pas : 4,06 % contre 4,15 %.
- Fait de passage : sur 1 à 4 mois, reporter le dernier taux à plat fait mieux que
  l'étage 1 (0,07 contre 0,13 pt à 1 mois) ; l'étage 1 ne gagne qu'à partir de 5 mois. Le
  barème des banques bouge par paliers, après coup.

## 2026-12-12 (suite) — Taux et intentions d'achat : pas de double comptage

Question de Baptiste : les intentions d'achat suivent sans doute le taux, avec moins de
vision longue ; le modèle compte-t-il le même choc deux fois, et un seul indicateur
suffirait-il ? Script `bench/mesure_double_comptage.py` : une seule mécanique pour toutes
les variantes, qui reproduit exactement la mesure du 2026-12-06 pour le modèle publié et
pour « l'étage 1 dans l'étage 2 ». 213 millésimes ; erreur moyenne par plage 1-3 / 4-6 /
7-12 / 13-18 et part évitée contre le modèle publié (3,32 / 4,91 / 6,11 / 7,06 ; sens 64 /
70 / 76 / 81 %).

| Variante | 1-3 | 4-6 | 7-12 | 13-18 | Sens |
|---|---|---|---|---|---|
| Sans intentions | +36,6 % | +3,3 % | −15,0 % | −12,3 % | 71 / 70 / 75 / 78 % |
| Sans taux | −6,1 % | −50,7 % | −108,7 % | −100,7 % | 53 / 56 / 55 / 57 % |
| Indicateur unique (1re composante de taux et intentions) | −18,8 % | −24,8 % | −42,4 % | −54,8 % | 50 / 55 / 58 / 61 % |
| Sans intentions, taux prolongé par l'étage 1 | +36,6 % | +3,3 % | −19,3 % | −17,4 % | 71 / 70 / 73 / 77 % |

- L'hypothèse est contredite au long terme : ce sont les intentions qui portent les
  horizons de 7 à 18 mois. Le taux reste le moteur (sans lui l'erreur double).
- Retirer les intentions n'aide pas l'étage 1 : le refus du 2026-12-06 ne vient pas d'un
  double comptage. Refusé, ajouté à `reperes.REFUTATIONS`.
- Piste ouverte : à 1-3 mois, le modèle sans intentions fait 37 % d'erreur en moins
  (les intentions, bruyantes d'un mois sur l'autre, gênent le court terme). Une
  spécification par horizon ajoute un choix, donc passe par la porte des prédicteurs ;
  à comparer d'abord à la naïve, que le modèle publié ne bat pas à ces horizons (idées).

## 2026-12-12 (suite) — Un modèle hybride : sans intentions au départ, le publié ensuite

Test demandé par Baptiste après la mesure du double comptage. Scripts
`bench/mesure_double_comptage.py` puis `bench/mesure_hybride.py`, mêmes 213 millésimes.
Erreur moyenne 1-3 / 4-6 / 7-12 / 13-18 (sens annoncé) :

| | 1-3 | 4-6 | 7-12 | 13-18 |
|---|---|---|---|---|
| Publié | 3,32 (64 %) | 4,91 (70 %) | 6,11 (76 %) | 7,06 (81 %) |
| Bascule à 3 mois | 2,10 (71 %) | 4,91 | 6,11 | 7,06 |
| Fondu sur 9 mois | 2,09 (71 %) | 4,41 (72 %) | 6,08 (76 %) | 7,06 (81 %) |
| Naïve | 2,21 | 4,98 | 8,46 | 11,79 |

- La bascule nette crée une marche dans la courbe (3 % en moyenne entre le 3e et le 4e
  mois, jusqu'à 12 %). Le fondu linéaire, du modèle sans intentions au premier mois vers le
  modèle publié au 9e (la durée de `FADE_MONTHS`, pas une valeur réglée ; 6 mois donne à
  peu près la même chose), n'en crée pas : son plus grand pas mensuel moyen est 1,3 %,
  contre 2,0 % pour le modèle publié.
- Le fondu ne dégrade aucune plage sur l'ensemble, en erreur comme en sens, et évite 37 %
  et 10 % d'erreur à 1-3 et 4-6 mois. Il bat la naïve à TOUTES les plages (2,09 contre
  2,21 à 1-3 mois). Par période : 2009-2017, 2,48 contre 2,42 pour la naïve à 1-3 mois (à
  égalité) ; 2018-2026, 1,68 contre 1,99 ; depuis 2024, 1,08 contre 1,50. Seul recul :
  7-12 mois sur 2018-2026, 5,67 contre 5,62.
- Ce n'est pas une correction sans paramètre : le modèle sans intentions a ses propres
  coefficients. Quatre variantes regardées (bascule à 3 et 6 mois, fondu sur 6 et 9) :
  léger risque de choix a posteriori, limité parce que le fondu reprend une durée déjà
  publiée. Décision d'auteur, en attente.

## 2026-12-12 (soir) — Le fondu de court terme adopté

Choix de Baptiste (carte de décision) : adopter le fondu mesuré plus haut.
`forecast.court_terme` (taux + chômage, décalages cherchés comme ceux de l'étage 2, recalé
au dernier mois de ventes) ; `forecast_path(court=…)` mélange les deux avec le poids du
recalage ; moteur, rétro-simulation et décomposition (qui s'additionne toujours exactement,
`part_court_terme` publiée) le passent. Rétro-simulation rejouée et bande recalibrée (deux
passes, 18 min). Erreur par horizon 1 / 2 / 3 / 4 / 5 : 1,12 / 2,10 / 3,04 / 3,77 / 4,43 %
contre 2,49 / 3,36 / 4,10 / 4,56 / 4,90 % avant, la naïve à 1,20 / 2,23 / 3,21 / 4,13 /
4,99 % : la bascule contre la naïve passe de 5 mois à 1. Au-delà de 10 mois, inchangé.
Verdict de juin 2027 : 888 000 (−6,2 %). L'archive en direct n'est pas réécrite : les
prévisions publiées avant restent jugées telles quelles ; la page « Prévisions passées » le
dit. L'accueil générait « …, et la page le dit » derrière la phrase de bascule, devenue
fausse dans le nouveau cas : phrase statique réécrite, contre-épreuve du test corrigée (une
bascule à 1 mois et à −1 donnaient la même phrase).


## 2026-12-16 — Lissage exponentiel et ARIMA face au modèle, et un fondu Holt-Winters suivi en direct

**Question** : un modèle de lissage exponentiel ou un ARIMA fait-il mieux que le modèle
publié, ou en combinaison ? Mesure sur le protocole du banc d'essai (213 millésimes depuis
2009, horizons 1-18, cumul 12 mois), contre les lignes `retro` du modèle ACTUEL (avec le
court terme du 2026-12-12 : les chiffres d'octobre, 3,9 % à 1-3 mois, sont périmés).
MAPE par bloc 1-3 / 4-6 / 7-12 / 13-18 :

| | 1-3 | 4-6 | 7-12 | 13-18 |
|---|---|---|---|---|
| naïve | 2,21 | 4,98 | 8,47 | 11,80 |
| modèle publié | 2,09 | 4,41 | 6,08 | 7,07 |
| ETS amorti sur le cumul | 1,58 | 3,84 | 7,92 | 12,69 |
| Holt-Winters sur flux | 1,36 | 3,34 | 7,00 | 11,39 |
| SARIMA (1,1,1)(0,1,1)12 sur flux, log | 1,39 | 3,53 | 7,84 | 13,34 |
| ARIMA(2,1,1) sur le cumul | 2,11 | 4,83 | 8,34 | 11,74 |
| moyenne 50/50 modèle + Holt-Winters | 1,40 | 2,83 | 4,81 | 8,08 |

Seuls, les lissages gagnent à 1-6 mois et perdent largement au-delà (ils ne voient pas les
retournements de taux) ; l'ARIMA sur le cumul n'apporte rien. La moyenne 50/50 gagne
33 / 36 / 21 % sur les trois premiers blocs et perd 14 % à 13-18. XGBoost : déjà refusé
(2026-10-17).

**Fondu** (`bench/mesure_fondu_hw.py`) : poids de Holt-Winters 0,5 qui s'éteint
linéairement sur 12 mois. Rétro : 30 / 26 / 12 / 0 % d'erreur évitée contre le modèle ;
sur les millésimes depuis 2017 seuls 21 / 17 / 5 / 0 %, sur ceux d'avant 2017 36 / 33 / 17 / 0 %.
La longueur (12) a été choisie après avoir vu les résultats : un fondu sur 18 mois fait
un peu mieux à 7-12 mais perd 1 % à 13-18 sur la seconde moitié. Pas une preuve.

**Décision (2026-12-16, « go pour 1 »)** : rien n'est publié ni ajouté au modèle. Le mélange
se recalcule à la lecture (`forecast_archive.fondu_hw`, première passe du modèle +
ligne Holt-Winters du même millésime, tous deux déjà figés) : pas d'archive propre, donc
rien à réécrire. `forecast_archive.py --report` en imprime l'erreur par horizon dès que des
mois sont échus (Holt-Winters est enregistré depuis le millésime de septembre 2026, les
premiers mois seront jugés au début de 2027). Critère pour l'adopter : passer la porte
des corrections sans paramètre (aucune plage dégradée, ≥ 5 % évités sur une) sur l'archive en direct. Publier
le mélange suppose une maquette (nouvelle courbe) et une série `archive` propre.

## 2026-12-16 — Un modèle macro pour le neuf : refusé ; la statistique pure passe la porte

Demande : « un modèle économétrique pour prévoir le neuf, comme sur l'ancien ». Banc :
`bench/neuf_benchmark.py` (mécanique de l'ancien : régression de niveau du cumul 12 mois sur
prédicteurs décalés, décalages cherchés sur l'apprentissage seul, recalage au dernier mois,
extinction sur 9 mois, prédicteurs reportés à plat) et `bench/neuf_statistique.py`. 201
millésimes mensuels 2010-01 → 2026-09, troncature au millésime, horizons 1-18, blocs de la
porte d'entrée. **Contrôle du banc** : sur les ventes anciennes il retrouve les gains publiés
(MAPE 2,8 / 4,1 / 5,7 / 7,0 avec les trois prédicteurs, taux + chômage seuls 1,8 / 4,1 / 6,4 / 7,8, contre naïve 2,1 / 4,8 / 8,2 / 11,3).

**Cible : mises en chantier de logements, cumul 12 mois (France, SIT@DEL).** MAPE % par bloc 1-3 / 4-6 / 7-12 / 13-18 :

| | 1-3 | 4-6 | 7-12 | 13-18 |
|---|---|---|---|---|
| naïve | 1,93 | 4,42 | 7,74 | 11,67 |
| macro, spécification de l'ancien (taux, intentions, chômage) | 4,23 | 9,10 | 16,04 | 19,32 |
| macro, 5 autres combinaisons (confiance, OAT, activité du bâtiment, …) | 3,0-4,0 | 7,6-9,9 | 14,1-18,0 | 17,3-21,4 |
| **Holt-Winters amorti sur les flux mensuels** | **1,05** | **2,69** | **5,86** | **9,70** |
| lissage amorti du cumul | 1,37 | 3,28 | 6,29 | 10,31 |
| retour à la moyenne (écart à 5 ans, élan 6 mois) | 1,56 | 3,64 | 7,45 | 13,10 |

* **Aucun modèle macro ne passe, ni près.** Les six combinaisons font DEUX FOIS l'erreur de la
  naïve, même recalées (le sens annoncé tombe à 40-55 %). Idem sur les m² commencés et sur
  les permis. Cause probable : les chantiers suivent le carnet de projets et la
  réglementation, pas le crédit mensuel ; la corrélation de niveau (R² élevé en échantillon)
  est un effet de tendance commune. Publiable dans `REFUTATIONS` ; ne pas re-tester sans raison neuve.
* **Holt-Winters sur les flux évite 45 / 39 / 24 / 17 % d'erreur** (m² : 53 / 46 / 31 / 21),
  sens juste 81 / 83 / 76 / 73 %. Porte franchie sur 4 blocs. Mais le gain vient de la
  saisonnalité et de l'inertie, pas d'un moteur économique : c'est le « Holt-Winters » déjà
  archivé en direct pour l'ancien, pas un modèle explicatif. Par sous-période, solide à
  1-6 mois partout ; à 7-12 mois, −2 % en 2010-13, +16 à +41 % ensuite ; le long terme
  (13-18) reste modeste (+3 à +28 %).
* Limites : données courantes (SIT@DEL révisé) et non les millésimes d'époque ; pas de bande
  calibrée ; un seul paramétrage essayé de chaque famille.

## 2026-12-16 (suite) — Prévoir les VENTES de logements neufs (ECLN) : ce qui marche, ce qui ne tient qu'en partie

Demande reformulée par Baptiste : un modèle (économétrique ou autre) des ventes de logements
neufs plutôt que des chantiers, en transactions. Cible : réservations ECLN (particuliers),
cumul 4 trimestres. **Données sourcées** : `data/ecln.csv` ne couvre que 2017+ (39 trimestres),
trop court. Le fichier DiDo « ventes aux particuliers, données trimestrielles BRUTES »
(`6a038126-312a-4974-b5a6-c5a1394b4267`) donne la « Nouvelle construction » (~88 % des
réservations) depuis **1995-T1** (127 trimestres). Hôtes à autoriser côté cloud :
`data.statistiques.developpement-durable.gouv.fr`, `www.statistiques.developpement-durable.gouv.fr`.
Bancs : `bench/neuf_ventes_commun.py`, `neuf_ventes_niveau.py`, `neuf_ventes_croissance.py`.
58 millésimes trimestriels 2012-T1 → 2026-T2, horizons 1-6 trimestres regroupés en 1-3, 4-6,
7-12, 13-18 mois, troncature au millésime.

* **Régression de niveau (la mécanique de l'ancien) : refusée, encore.** Huit combinaisons (OAT,
  confiance, chômage, intentions, permis, avec décalages cherchés) : 1,5 à 3 fois l'erreur de la
  naïve, sens annoncé < 50 %. Les niveaux ne sont pas cointégrés sur cet échantillon.
* **Prévision directe de la CROISSANCE du cumul 4T**, par horizon, sur des variations : le
  seul moteur qui tient est **la variation sur un an de l'OAT 10 ans** (signe négatif à partir
  de 4 trimestres : −0,14 par point à 1 an, −0,20 à 18 mois). Permis, mises en vente, confiance,
  intentions, chômage, stock/délai : rien (erreur ≥ naïve), seuls ou ajoutés à l'OAT.
* Meilleure spécification, moyenne 50/50 de {élan sur 2 trimestres + variation d'OAT} et de
  Holt-Winters (saisonnier amorti, flux trimestriels) : erreur évitée vs naïve **43 / 39 / 22 / 12 %**
  (1-3 / 4-6 / 7-12 / 13-18 mois), sens juste 72 / 77 / 66 / 54 %. Holt-Winters seul : 29 / 33 / 13 / 6 %.
  OAT seule : 18 / 18 / 15 / 11 %. Porte du site (≥ 5 % sur ≥ 3 blocs) franchie par chacune.
* **RÉSERVE MAJEURE, à écrire sur toute page qui publierait ça : le gain vient du seul cycle de
  taux 2022-23.** 2020-26 : +52 / +48 / +34 / +31 %. 2012-19, où les taux ne bougent presque
  pas : +29 / +27 / +5 / −14 %, et Holt-Winters seul ne bat pas la naïve (−4 / +23 / −2 / −2).
  Un épisode de choc de taux dans l'échantillon, pas deux. Même leçon que l'archive de l'ancien :
  la bande se calibre sur peu d'observations (58 millésimes, couverture 10-90 de 77-79 %).
* Prévision au 2026-12-16 (nouvelle construction, cumul 4T, dernier point 57 900) : 55 700-59 000
  à 1T ; **~54 000 à 4T (−7 %)** [fourchette 10-90 : 43 800-62 100] ; ~52 600 à 6T (−9 %). Le
  mouvement vient de la hausse de l'OAT sur un an (+0,7 pt au 3e trimestre 2026), pas de l'élan. Appliquée à la série
  du site (toutes constructions, CVS-CJO), c'est la CROISSANCE qui s'applique, pas le niveau.
* Limites : OAT trimestrielle moyenne, données brutes non CVS (la saisonnalité est dans
  Holt-Winters ; le cumul 4T l'annule), SDES révise les derniers trimestres, ventes en bloc aux
  institutionnels hors champ (2018+, 5 à 25 % du total selon l'année).

### Intégration (2026-12-16, branche `claude/project-thread-mepy1d`)

Validée par Baptiste sur maquette (« maquette limitée à 12 mois », puis « ok go »). Horizon publié :
**quatre trimestres** (au-delà, le gain dépend trop du seul cycle 2022-23). Fichiers :
`forecast_neuf.py` (modèle, rétro-simulation, bande 10/90 de l'erreur signée, archive en direct
`data/archive_ventes_neuf.csv`, première prévision de chaque millésime, jamais réécrite),
`fetch_new_sources.build_ecln_nc` (ECLN brut 1995-), `web/export/page_neuf_prevision.py` →
`neuf_prevision.json` (HORS compteur « n/9 », qui reste à 0/9), titres dans `redaction_neuf`
(`titre_prevision`, `phrase_moteur`, testés), section « prévision des ventes » de `neuf.md`.
La prévision est une CROISSANCE de la nouvelle construction appliquée au dernier cumul 4T de la
série du site (CVS-CJO, particuliers). La réserve « gain porté par le cycle de taux » est
CALCULÉE à chaque export (`evite_par_periode`, 7-12 mois : ~5 % avant 2020, ~34 % depuis) et
lue par la page, pas gelée dans une phrase. Le rendu n'a pas été vérifié sur le site construit
(build impossible dans le cloud : cdn.jsdelivr.net) : seule la courbe a été rendue isolément avec
Plot. À vérifier via `apercu-rendu.yml` sur une branche `site/**`.

### Les mises en chantier (2026-12-16, même jour)

Demande : « restons sur les mises en chantier ». Les ventes précèdent les chantiers (corrélation
des croissances sur un an maximale à +1 trimestre, 0,79 pour collectif + résidences ; les permis
ont leur maximum à 0). Banc trimestriel, 58 millésimes 2012-T1 → 2026-T2, cible : cumul 4T des
logements commencés (SIT@DEL). Erreur évitée face à la reconduction, plages 1-3 / 4-6 / 7-12 /
13-18 mois : Holt-Winters seul 47 / 40 / 26 / 17 % ; **moyenne 50/50 de la régression directe
{élan, croissance des ventes sur 2 trimestres, variation d'OAT sur un an} et de Holt-Winters :
46 / 44 / 35 / 31 %**, sens juste 81 / 81 / 78 / 71 %. Par sous-période, à 7-12 mois : avant 2020
+38 % (HW seul +19), depuis 2020 +34 % (HW seul +32). Les ventes seules ajoutent surtout avant
2020 ; l'OAT surtout depuis ; l'union tient dans les deux, d'où ce choix (11 spécifications
essayées : réserve de sélection, mais union de deux moteurs identifiés séparément). Publié :
quatre trimestres. Prévision au 2026-12-16 : ~328 000 logements commencés sur 12 mois à fin
septembre 2027, contre 314 000 à fin septembre 2026 (fourchette 294 000-362 000). Banc :
la logique de `forecast_neuf.prevoir(cols=COLS_CHANTIERS, ventes=…)` ; le script exploratoire
n'est pas versionné (il se reconstruit de `forecast_neuf`).

## 2026-12-22 — Les chantiers jusqu'à fin 2027

Demande de Baptiste : que le neuf aille à la même échéance que l'ancien. Dernier trimestre complet
T3 2026, donc cinq trimestres au lieu de quatre. Mesuré sur 54 millésimes, à cinq trimestres,
même spécification (la sélection du 2026-12-16 couvrait déjà le bloc 13-18 mois) :

| | erreur | reconduction | évitée | bon sens | avant 2020 | depuis |
|---|---|---|---|---|---|---|
| chantiers | 7,7 % | 11,5 % | 33 % | 72 % | +32 % | +33 % |
| ventes | 12,9 % | 14,9 % | 13 % | 54 % | −11 % | +31 % |

Décision (carte, « Chantiers seuls jusqu'à fin 2027 ») : les chantiers passent à cinq trimestres,
les ventes restent à quatre. `horizon_chantiers` vise le 4e trimestre de l'année suivante, borné à
4 et 5. La cinquième échéance du millésime T3 2026 est entrée à l'archive en direct datée du
2026-12-22 ; les quatre lignes déjà publiées ne bougent pas. La FFB (275 000 en 2027) passe sous
la fourchette, et l'écart se lit désormais à année civile égale.

## 2026-12-31 — Versions de calcul figées

Le 2026-12-29, le job a republié la prévision des chantiers à 322 000 (fin 2027) au lieu de
323 000, sans aucune source modifiée. Entre ce run et celui de la veille, numpy était passé de
2.5.5 à 2.6.0 (bibliothèques non figées). Un recalcul en session redonne 323 000 avec l'une et
l'autre version : la cause n'est donc pas prouvée (la machine du runner reste une piste, Holt-Winters
passant par un optimiseur). `contraintes.txt` fige désormais les versions du 2026-12-28, pour le job
et les tests. Si un chiffre bouge encore sans donnée nouvelle, chercher du côté de la machine.
