"""Tout ce que l'export publie et que RIEN ne régénère : repères saisis à la main, mesures datées.

Ces constantes ne sont pas des oublis de l'automate : ce sont soit des relevés externes
(FNAIM, Observatoire Crédit Logement, BPCE), soit des résultats sur la MÉTHODE obtenus par
des backtests de plusieurs centaines de millésimes, trop coûteux pour être rejoués chaque
semaine et qui ne bougent pas d'une semaine à l'autre. Elles vieillissent donc, et c'est
pourquoi chacune porte sa date de relevé ou de mesure — des tests échouent quand l'une
d'elles devient périmée.

Les réunir dans un seul fichier rend visible, d'un coup d'œil, la part du site qui se
maintient à la main. Le reste de l'export est recalculé depuis les données à chaque
publication. (La veille des aides, `actualites.py`, relève du même régime et a sa propre
garde de fraîcheur.)
"""
from __future__ import annotations


# Cible BPCE 2026 : repli du bloc « Où va le marché » de la Synthèse quand le modèle n'est
# pas calibrable.
BPCE_TX_ANCIEN_2026 = 890_000


#: Repère externe : la seule prévision CHIFFRÉE de volumes publiée en France.
#:
#: Personne ne prévoit ce que ce site prévoit. Les Notaires disposent pourtant du meilleur
#: indicateur avancé qui soit — les avant-contrats, trois mois d'avance sur l'acte — mais
#: ne s'en servent que pour projeter les PRIX. La FNAIM, elle, publie une fourchette de
#: volumes pour l'année en cours. C'est notre unique point de contrôle externe.
#:
#: SAISI À LA MAIN, deux à quatre fois par an. D'où `releve_le` : sans date de relevé, ce
#: chiffre vieillirait en silence sur un graphique qui, lui, se rafraîchit toutes les
#: semaines — le mode de panne exact que le tableau des sources d'À propos évite déjà.
#: `tests/test_web_links.py` échoue si l'année visée est révolue.
BENCHMARK_FNAIM = {
    "source": "FNAIM",
    "url": "https://www.fnaim.fr/4361-marche-du-logement-la-reprise-sous-conditions.htm",
    "annee": 2026,
    "mois_cible": "2026-12-01",
    "lo": 900_000,
    "hi": 920_000,
    "releve_le": "2026-11-11",
    "court": "FNAIM",
    "note": ("Prévision annuelle publiée par la FNAIM en juin 2026, dont son président "
             "a confirmé l'atterrissage en novembre (salon RENT, article du 8 novembre, "
             "mis à jour le 11) ; la FNAIM ne chiffre pas 2027 et attend un premier "
             "semestre « très mauvais ». Son chiffre est un TOTAL d'année ; "
             "le nôtre un cumul sur douze mois glissants — les deux ne coïncident qu'en "
             "décembre. Les périmètres diffèrent aussi d'environ 0,6 % : à fin février "
             "2026, les Notaires comptaient 958 000 ventes là où notre série IGEDD en "
             "voit 952 000 en mars."),
}


#: Repère BPCE L'Observatoire pour 2027 : le seul chiffre de volumes de l'ancien publié pour
#: l'an prochain. C'est un SCÉNARIO (inflation à 4 %, deux hausses de la BCE, OAT à 5 %,
#: crédit à 4,25 % au T3 2027), publié sans fourchette ni archive de ses erreurs. Le document
#: ne dit pas si les 840 000 sont une année civile ou douze mois glissants ; sa base est
#: « environ 940 000 » en 2026. Ne pas le comparer à notre plateau comme à une prévision :
#: au-delà de `informative_months`, notre courbe est reportée à plat (voir la note).
#: Saisi à la main, daté (`releve_le`), mêmes gardes que BENCHMARK_FNAIM. Source à citer :
#: « BPCE L'Observatoire ».
BENCHMARK_BPCE = {
    "source": "BPCE L'Observatoire",
    "url": ("https://newsroom.groupebpce.fr/actualites/les-rendez-vous-de-l-immobilier-de-bpce-"
            "l-observatoire-le-logement-en-france-entre-tendances-nationales-et-realites-"
            "locales-91d0e-7b707.html"),
    "annee": 2027,
    "mois_cible": "2027-12-01",
    "lo": 840_000,
    "hi": 840_000,
    "releve_le": "2026-12-06",
    "publie_le": "2026-12-01",
    "court": "BPCE",
    "hypothese": "crédit à 4,25 %",
    # Le taux supposé, pour la page Crédit (`page_contexte._autres_taux`).
    "taux": {"valeur": 4.25, "debut": "2027-07-01", "fin": "2027-09-01", "quand": "3e trimestre 2027",
             "mesure": "Crédit à l'habitat", "note": "suppose l'OAT proche de 5 % et deux hausses de la BCE"},
    "scenario": ("deux hausses de 25 points de base de la BCE (décembre 2026, mars 2027), "
                 "OAT 10 ans proche de 5 % jusqu'en juin 2027, crédit à l'habitat à 4,25 % "
                 "au T3 2027"),
    "note": ("Scénario publié le 1er décembre 2026, un chiffre unique sans fourchette. Il ne "
             "précise pas si c'est une année civile ou douze mois glissants. Notre modèle ne "
             "voit que les taux déjà publiés et ne dit rien d'informatif au-delà de dix mois "
             ": notre valeur de décembre 2027 est la dernière projetée, reportée à plat."),
}

#: Repère SAFTI (réseau de mandataires) pour 2027 : l'autre chiffre publié sur l'ancien, relevé
#: dans la presse professionnelle, pas dans un communiqué d'origine. Même régime que BPCE : un
#: chiffre unique, sans fourchette ni historique d'erreurs publié.
BENCHMARK_SAFTI = {
    "source": "SAFTI",
    "court": "SAFTI",
    "url": "https://monimmeuble.com/actualite/marche-immobilier-safti-prevoit-900-000-transactions-en-2027",
    "annee": 2027,
    "mois_cible": "2027-12-01",
    "lo": 900_000,
    "hi": 900_000,
    "publie_le": "2026-11-02",
    "releve_le": "2026-12-22",
    "hypothese": "crédit sur 20 ans vers 4 %",
    "taux": {"valeur": 4.0, "environ": True, "debut": "2027-06-01", "fin": "2027-06-01",
             "quand": "mi-2027", "mesure": "Crédits sur 20 ans", "note": "relevé dans la presse"},
    "scenario": "taux moyen sur 20 ans autour de 4 % à la mi-2027",
    "note": ("Prévision d'un réseau de mandataires, présentée le 2 novembre 2026 et relevée dans "
             "la presse professionnelle : 900 000 ventes en 2027, en recul de 2 %, soit une base "
             "d'environ 920 000 en 2026. Un chiffre unique, sans fourchette."),
}

#: Repère FFB pour 2027 : les mises en chantier de logements, seul indicateur du neuf que le
#: site prévoit ET qu'une fédération chiffre. `tendance` est l'atterrissage 2026 qu'elle
#: annonçait le 1er octobre, `marches` ses prévisions d'activité en volume des autres marchés du
#: bâtiment. Le niveau 2026 dont elle part n'est pas publié avec la prévision : il se déduit de
#: l'évolution (`evolution_pct`), et la page le dit.
BENCHMARK_FFB = {
    "source": "FFB",
    "court": "FFB",
    "url": "https://www.ffbatiment.fr/actualites-batiment/presse/rechute-batiment-2027",
    "annee": 2027,
    "lo": 275_000,
    "hi": 275_000,
    "evolution_pct": -10.1,
    "permis": 320_000,
    "permis_evolution_pct": -13.4,
    "publie_le": "2026-12-16",
    "releve_le": "2026-12-22",
    "raisons": "la hausse des taux, l'attentisme électoral et le recul des permis",
    "tendance": {
        "annee": 2026, "valeur": 302_000, "publie_le": "2026-10-01", "arretee_a": "juillet",
        "url": ("https://www.ffbatiment.fr/actualites-batiment/actualite-ba/"
                "conjoncture-batiment-septembre-2026")},
    "marches": [
        {"nom": "Logement neuf", "evolution_pct": 1.0, "ici": "Prévision des chantiers et des ventes"},
        {"nom": "Non résidentiel neuf", "cle": "locaux", "evolution_pct": -4.0,
         "detail": "et un peu plus de 19 M m² commencés",
         "ici": "Surfaces commencées, sans prévision"},
        {"nom": "Amélioration et entretien", "cle": "renovation", "evolution_pct": -1.9,
         "detail": "dont −2,6 % pour la rénovation énergétique",
         "ici": "Solde d'opinion INSEE, sans prévision"},
        {"nom": "Ensemble du bâtiment", "evolution_pct": -1.6, "ici": "Pas d'équivalent sur le site"}],
    # Relevé dans le même communiqué : pourquoi l'activité du neuf monte quand les ouvertures baissent.
    "note_activite": ("L'activité du logement neuf progresse en 2027 alors que les mises en chantier "
                      "reculent, parce que les logements commencés en 2025 et 2026 s'y construisent "
                      "encore. La FFB attend le décrochage de l'activité en 2028."),
    "note": ("Prévision publiée le 16 décembre 2026 par la Fédération française du bâtiment : "
             "275 000 logements commencés en 2027, en recul de 10,1 %, et 320 000 permis, en recul "
             "de 13,4 %. Un total d'année civile ; le nôtre est un cumul de douze mois glissants, "
             "qui s'arrête à quatre trimestres du dernier trimestre complet."),
}


#: Date de la mesure qui a écarté le modèle « permis → mises en chantier » (voir
#: `_transformation`). Stockée plutôt que recalculée : c'est un résultat sur la MÉTHODE,
#: pas une métrique vivante, et rejouer un backtest à origine glissante de 197 millésimes
#: à chaque export ajouterait des minutes au job hebdomadaire pour un chiffre qui ne bouge
#: pas d'une semaine à l'autre. Le protocole est dans docs/journal/06-prevision-et-archive.md.
NEUF_GATE = {
    "mesure_le": "2026-08-24",
    "millesimes": 197,
    "mape": 9.15,
    "naive_mape": 7.30,
    "skill": -0.252,
    "direction": 0.52,
}


#: Les hypothèses plausibles TESTÉES ET ÉCARTÉES, publiées sur la page de prévision.
#:
#: Un site qui ne montre que ce qui a marché laisse croire que tout ce qu'on essaie marche.
#: Ces idées avaient toutes l'air bonnes — plusieurs étaient inscrites au plan, une a été
#: affirmée pendant des semaines avant d'être vérifiée. (Pas de décompte dans la prose :
#: « trois » était déjà faux d'une entrée quand la cinquième est arrivée — le mode de panne
#: des « huit épisodes ».) Les publier avec leur chiffre est le pendant naturel de la page
#: « Prévisions passées » :
#: là on montre où le modèle se trompe, ici on montre ce qu'on a renoncé à lui ajouter.
#:
#: STOCKÉES ET DATÉES, jamais recalculées : ce sont des résultats sur la MÉTHODE, pas des
#: métriques vivantes. Chaque mesure a coûté un backtest à origine glissante de plusieurs
#: centaines de millésimes ; les rejouer à chaque export ajouterait des dizaines de minutes
#: au job hebdomadaire pour des chiffres qui ne bougent pas. Le protocole de chacune est
#: dans docs/journal/06-prevision-et-archive.md.
#:
#: Le seuil d'entrée du modèle, rappelé sur la page : au moins 5 % d'erreur évitée hors
#: échantillon sur au moins 3 des 4 plages d'horizon (1-3, 4-6, 7-12 et 13-18 mois).
REFUTATIONS = [
    {
        "titre": "Basculer vers la prévision naïve quand les taux sont calmes",
        "idee": ("Ce modèle n'a qu'un moteur, le coût du crédit, et sa performance en "
                 "dépend : mesuré sur 209 millésimes, il évite 47 % de l'erreur naïve "
                 "quand les taux bougent fort et en perd 7 % quand ils sont stables. "
                 "Puisqu'on sait reconnaître le régime, autant mélanger les deux "
                 "prévisions en donnant plus de poids à la naïve quand les taux dorment."),
        "mesure": "−1,8 % d'erreur ÉVITÉE au-delà de 6 mois — la zone où le modèle sert",
        "lecon": ("Le mélange progressif franchit bien 3 plages d'horizon sur 4, mais "
                  "uniquement sur 1 à 6 mois : la zone où le site dit déjà de s'en tenir "
                  "au dernier chiffre connu. Au-delà de six mois, là où l'on consulte "
                  "vraiment le modèle, il fait 1,8 % de MOINS bien — et sa dégradation "
                  "s'aggrave avec le temps : +7 % sur les millésimes 2013-16, −6 % sur "
                  "2017-20, −23 % sur 2021-25. Une relation qui s'inverse ainsi n'en est "
                  "pas une. La variante à seuil franc, elle, effondre en plus le sens du "
                  "marché annoncé, de 73 % à 46 % : en régime calme elle recopie la "
                  "naïve, donc n'annonce plus aucun sens. Ce que la mesure justifie n'est "
                  "pas de corriger la prévision, c'est de DIRE dans quel régime elle est "
                  "publiée — ce que fait désormais l'encart en tête de page."),
        "mesure_le": "2026-08-29",
    },
    {
        "titre": "Ajouter ce que les banques disent de la demande de crédit",
        "idee": ("Chaque trimestre, les banques déclarent à la Banque de France si la "
                 "demande de prêts au logement monte ou baisse. Cette enquête paraît AVANT "
                 "les chiffres de transactions : elle devrait donc les annoncer."),
        "mesure": "+3,7 % d'erreur évitée — 1 plage d'horizon sur 4",
        "lecon": ("Sur les seules années 2022-2024, elle faisait gagner 14 %. Mais ces "
                  "années-là sont le choc de taux, c'est-à-dire précisément l'épisode où la "
                  "demande de crédit s'effondre puis rebondit le plus fort. Sur huit "
                  "épisodes de marché, l'apport fond. Et surtout, le recalage de la "
                  "prévision sur le dernier chiffre connu captait déjà une bonne part du "
                  "même signal : les deux corrections se disputaient la même information."),
        "mesure_le": "2026-08-24",
    },
    {
        "titre": "Utiliser les anticipations de taux du marché",
        "idee": ("Au-delà de leur dernière valeur connue, les indicateurs sont maintenus à "
                 "plat dans la projection. Pour les taux, cette hypothèse a un substitut "
                 "coté : la courbe des taux dit quel niveau le marché attend dans six mois, "
                 "dans un an, dans deux ans. Remplacer « rien ne bouge » par « ce que le "
                 "marché anticipe » semblait un gain acquis."),
        "mesure": "0 plage d'horizon sur 4 — et légèrement PIRE que le report à plat",
        "lecon": ("Sur les mois réellement concernés, le report à plat se trompe de 7,18 % "
                  "et les anticipations de marché de 7,20 %. C'est un résultat connu de la "
                  "littérature sur les taux : les taux à terme prédisent mal les taux "
                  "futurs, et une marche aléatoire est très difficile à battre. Ce qui "
                  "ressemblait à la faiblesse la plus évidente du modèle est en réalité son "
                  "hypothèse la plus raisonnable."),
        "mesure_le": "2026-08-24",
    },
    {
        "titre": "Prolonger le taux de crédit par ce que l'OAT publiée annonce",
        "idee": ("Le taux du crédit suit l'OAT avec sept mois de retard : l'OAT déjà publiée "
                 "fixe donc le taux des sept prochains mois, sans aucune hypothèse. Plutôt "
                 "que de maintenir le taux à plat au-delà de son dernier chiffre, la "
                 "prévision des ventes pourrait utiliser ce taux déjà déterminé."),
        "mesure": ("−3,2 % et −1,0 % d'erreur à 7-12 et 13-18 mois sur 212 millésimes ; "
                   "−8,2 % et +3,6 % sur les 33 millésimes qui suivent un mouvement de "
                   "l'OAT de plus de 0,75 point en six mois — 0 plage d'horizon sur 4"),
        "lecon": ("L'idée paraissait imparable : c'est le modèle lui-même qui fournit le taux. "
                  "Mais le taux ainsi prolongé fait reculer le marché trop tôt et trop fort ; "
                  "même après les chocs de taux, là où le report à plat devait coûter cher, "
                  "elle dégrade l'erreur à 7-12 mois et le sens annoncé. Le taux que l'OAT "
                  "annonce reste publié, sur la page Méthode, et sert de scénario sur la page "
                  "Prévision : ce n'est pas la prévision centrale."),
        "mesure_le": "2026-12-06",
    },
    {
        "titre": "Séparer la hausse de l'OAT propre à la France de celle de la zone euro",
        "idee": ("Les banques répercuteraient la hausse des taux européens (le Bund allemand) "
                 "mais amortiraient sur leur marge l'écart propre à la France : le taux de "
                 "crédit se prolongerait mieux par ces deux parts que par l'OAT entière."),
        "mesure": ("Les banques répercutent l'écart presque autant que le reste (0,61 point "
                   "contre 0,73 par point). Hors échantillon sur 213 millésimes, le taux "
                   "projeté se trompe davantage à tous les horizons, et plus encore après une "
                   "ouverture de l'écart (0,48 point d'erreur à 3 mois contre 0,26)"),
        "lecon": ("La part française de l'OAT n'est pas un bruit que les banques ignorent : "
                  "l'OAT entière reste la bonne référence du crédit en France. Le test de la "
                  "prévision des ventes n'a pas été rejoué : un taux projeté moins juste ne "
                  "pouvait pas l'améliorer."),
        "mesure_le": "2026-12-12",
    },
    {
        "titre": "Retirer les intentions d'achat, qui compteraient le taux une seconde fois",
        "idee": ("Les intentions d'achat réagissent au taux du crédit, plus vite et avec moins "
                 "de recul : le modèle lirait le même choc deux fois. Le garder seul, ou "
                 "fondre taux et intentions en un indicateur unique, serait plus sobre."),
        "mesure": ("Sans les intentions, 37 % d'erreur en moins à 1-3 mois mais 15 % et 12 % "
                   "de plus à 7-12 et 13-18 mois ; un indicateur unique dégrade toutes les "
                   "plages (19 à 55 %) ; sans le taux, l'erreur double au-delà de 6 mois. "
                   "Sans les intentions, le taux prolongé par l'OAT dégrade encore (−19 % à "
                   "7-12 mois). 213 millésimes"),
        "lecon": ("Les intentions ne recopient pas le taux : bruyantes d'un mois sur l'autre, "
                  "elles portent l'information des horizons longs. Le double comptage n'explique "
                  "pas non plus pourquoi le taux prolongé par l'OAT n'aide pas la prévision."),
        "mesure_le": "2026-12-12",
    },
    {
        "titre": "Modéliser les ventes mois par mois plutôt que leur cumul sur douze mois",
        "idee": ("Le modèle explique le niveau d'un cumul sur douze mois. Or ce cumul a une "
                 "mécanique connue : le mois suivant, il gagne le mois qui entre et perd celui "
                 "qui sort, déjà observé. Prévoir l'évolution sur un an de chaque mois de "
                 "ventes, avec les mêmes trois indicateurs, puis refaire le cumul, respecterait "
                 "cette mécanique."),
        "mesure": ("+44,6 % et +18,0 % d'erreur évitée à 1-3 et 4-6 mois, mais −7,0 % à 7-12 "
                   "et −31,9 % à 13-18 mois, sur 212 millésimes — 2 plages d'horizon sur 4"),
        "lecon": ("À court terme, le gain est spectaculaire : à 1-3 mois, ce modèle bat même la "
                  "prévision naïve, ce que le modèle publié ne fait pas. Mais l'erreur s'accumule "
                  "mois après mois, chaque mois prévu servant de base à celui d'un an plus tard, "
                  "et au-delà de six mois il fait nettement moins bien, là où le site est "
                  "consulté. Il ne remplace donc pas le modèle publié. Reste une piste : s'en "
                  "servir pour les premiers mois, où le site renvoie aujourd'hui au dernier "
                  "chiffre connu."),
        "mesure_le": "2026-12-06",
    },
    {
        "titre": "Prévoir les chantiers à partir des permis de construire",
        "idee": ("Une autorisation d'urbanisme précède forcément l'ouverture du chantier. "
                 "Les permis devraient donc donner plusieurs mois d'avance sur les mises en "
                 "chantier — l'indicateur rêvé pour qui fournit le bâtiment."),
        "mesure": "0 plage d'horizon sur 4 — 25 % d'erreur en PLUS qu'une simple persistance",
        "lecon": ("Le lien entre les deux séries est maximal à décalage NUL et faiblit "
                  "ensuite, mois après mois : les permis ne devancent rien. Les deux "
                  "séries sont corrigées des variations saisonnières et remontent par la "
                  "même voie administrative, si bien que le délai de déclaration pèse plus "
                  "que le délai de construction. Le décalage réel existe projet par projet ; "
                  "la moyenne nationale l'efface."),
        "page": {"href": "/neuf", "libelle": "Voir la mesure sur « Logement neuf »"},
        "mesure_le": "2026-08-24",
    },
    {
        # Protocole, seuils et rapport : docs/plan-territoires.md §3 et
        # docs/mesure-territoires-2026-09-20.md ; script : mesure_territoires.py.
        "titre": "Classer les départements entre « France héritée » et « France désirée »",
        "idee": ("Le transfert de patrimoine des quinze prochaines années ne ferait ni "
                 "monter ni baisser l'immobilier : il creuserait l'écart entre les "
                 "départements âgés et propriétaires, où les logements vont être hérités "
                 "puis vendus, et ceux qui attirent des habitants, où l'argent de ces "
                 "ventes irait s'investir. Deux axes observés — la part des résidences "
                 "principales détenues par un ménage de 65 ans ou plus, et l'attractivité "
                 "migratoire — devraient donc séparer les marchés qui montent de ceux qui "
                 "baissent."),
        "mesure": ("Le lien change de SIGNE d'un cycle à l'autre : +0,57 sur 2014-2019, "
                   "−0,06 sur 2019-2025"),
        "lecon": ("Sur 2014-2019, les départements âgés et propriétaires ont bien vu leurs "
                  "prix progresser moins que les autres — mais entièrement parce qu'ils "
                  "étaient déjà les moins chers, à une époque où les métropoles chères "
                  "décrochaient du reste du pays : à niveau de prix donné, l'axe "
                  "n'expliquait plus rien (corrélation partielle +0,03). Sur 2019-2025, "
                  "c'est l'inverse qui s'est produit : ces mêmes départements ont vu leurs "
                  "prix (+0,46) et leurs ventes (+0,44) progresser PLUS que les jeunes "
                  "métropoles — Covid, littoral, puis une correction qui a d'abord frappé "
                  "les grandes villes. Une relation qui change de signe avec le cycle dit "
                  "dans quel cycle on est, pas où en sera le marché dans quinze ans. Au "
                  "passage, le solde migratoire net s'est révélé mesurer la pénurie de "
                  "logements et non l'attrait : il classe Paris dernier des cent "
                  "départements. Les indicateurs eux-mêmes restent publiés, en "
                  "description, sur chaque page départementale — sans carte des gagnants "
                  "et des perdants."),
        "mesure_le": "2026-09-20",
    },
    {
        "titre": "Lisser les intentions d'achat sur trois mois",
        "idee": ("Les intentions d'achat viennent d'une enquête mensuelle, dont le solde "
                 "bouge d'un mois sur l'autre au gré de l'échantillon. Appliqué tel quel à un "
                 "cumul de ventes sur douze mois, ce bruit fait osciller la projection. Une "
                 "moyenne des trois derniers mois devrait garder le signal et retirer le bruit."),
        "mesure": ("+18,0 % et +7,8 % d'erreur évitée à 1-3 et 4-6 mois, +2,0 % et +0,3 % "
                   "au-delà — 2 plages d'horizon sur 4"),
        "lecon": ("La trajectoire devient bien plus lisse et l'erreur baisse aux horizons "
                  "courts. Mais le sens du marché annoncé se dégrade précisément là où le "
                  "modèle sert : 73 % au lieu de 76 % à 7-12 mois, 79 % au lieu de 82 % à "
                  "13-18 mois. Elle n'ajoute aucun paramètre, et passe donc par la règle "
                  "propre à ces corrections (ne dégrader aucune plage, ni en erreur ni en "
                  "sens annoncé) : elle y échoue, sur le sens. Le bruit des intentions "
                  "d'achat coûte moins cher que le retard qu'introduit le lissage. Le "
                  "recalage au dernier mois de ventes, mesuré le même jour, a passé cette "
                  "règle et a été adopté le 2026-12-06."),
        "mesure_le": "2026-10-20",
    },
    {
        "titre": "Laisser l'écart au modèle se résorber plus lentement quand il dure",
        "idee": ("La prévision suppose que l'écart entre le marché et ce que les indicateurs "
                 "expliquent se résorbe en neuf mois. En 2025-26, le marché s'est tenu "
                 "au-dessus plus d'un an d'affilée : un écart qui dure devrait se refermer "
                 "plus lentement, et la prévision annoncer une baisse moins forte."),
        "mesure": "−15 % d'erreur à 7-12 mois, précisément quand l'écart dure",
        "lecon": ("Trois variantes ont été rejouées sur 212 millésimes depuis 2009 : une "
                  "résorption aussi longue que l'écart a duré, une résorption en 18 mois "
                  "au-delà d'un an d'écart, et pas de résorption du tout. Aucune ne fait "
                  "mieux sur aucune plage d'horizon, et toutes font PIRE sur les 47 "
                  "millésimes où l'écart durait depuis un an ou plus — le cas même qu'elles "
                  "visaient : par le passé (2009, 2014-16, 2022-23, 2024-25), ces écarts "
                  "longs se sont refermés comme le modèle le supposait, et il y annonçait "
                  "le bon sens du marché plus de neuf fois sur dix à 7-12 mois. La durée de "
                  "l'écart reste dite à côté du chiffre de tête, comme un fait, pas comme "
                  "une raison d'en douter."),
        "mesure_le": "2026-12-07",
    },
]

#: Ce que la mesure du 2026-12-07 (dernière entrée de REFUTATIONS) dit des écarts LONGS au
#: modèle : ils se sont refermés comme supposé. Lu par `accueil.deux_lectures`, qui ne dit
#: la durée de l'écart en cours qu'accompagnée de ce constat. À remesurer avec
#: `bench/mesure_persistance.py` ; relevé daté, comme les autres repères de ce module.
ECARTS_LONGS = {"refermes": True, "mesure_le": "2026-12-07"}


#: Repère analyste pour le TAUX DE CRÉDIT : l'Observatoire Crédit Logement/CSA (Michel
#: Mouillart), point de conjoncture du 3e trimestre 2026, relevé dans la presse.
#:
#: Ce n'est PAS la série du site, contrairement à ce qui s'écrivait ici jusqu'au 2026-12-22 :
#: le site modélise le taux des crédits signés (statistiques MIR de la BCE), l'Observatoire
#: mesure le taux nominal des prêts qu'il garantit. En octobre 2026 : 3,23 % contre 3,48 %.
#: La sienne réagit plus tôt. `observe` porte cet écart, que la note publiée dit.
#:
#: Saisi à la main, donc daté et testé comme BENCHMARK_FNAIM.
BENCHMARK_TAUX = {
    "source": "Observatoire Crédit Logement / CSA",
    "court": "Crédit Logement",
    "url": "https://www.trouver-un-logement-neuf.com/immobilier-infos/acheter-en-2027-encore-plus-difficile-11527.html",
    "horizon": "en moyenne sur 2027",
    # Une moyenne annuelle se pose au milieu de l'année.
    "date": "2027-07-01",
    "valeur": 3.85,
    "publie_le": "2026-10-15",
    "releve_le": "2026-12-22",
    "taux": {"valeur": 3.85, "debut": "2027-01-01", "fin": "2027-12-01",
             "quand": "en moyenne sur 2027, pointes vers 4 %",
             "mesure": "Prêts garantis, hors assurance", "note": "relevé dans la presse"},
    "observe": [{"date": "2026-10-01", "valeur": 3.48}, {"date": "2026-11-01", "valeur": 3.66}],
    "observe_url": "https://lobservatoire.creditlogement.fr/publications/analyse-marche-immobilier-novembre-2026",
    "note": ("Avec des pointes proches de 4 % au printemps et à l'été. L'Observatoire ne mesure pas "
             "la même chose que ce site : le taux des prêts qu'il garantit, hors assurance (3,48 % "
             "en octobre 2026, 3,66 % en novembre), quand la série modélisée ici est celle de la "
             "BCE, sur les crédits signés (3,23 % en octobre)."),
}
