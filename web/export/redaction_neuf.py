"""Logement neuf — les titres des écrans de la page (2026-12-14, journal 05).

Comme `redaction_ancien`, ce module NE LIT AUCUNE DONNÉE : il reçoit des faits calculés par
`page_marches` et rend des phrases (`tests/test_redaction_neuf.py`). Chaque titre est la
conclusion de son graphique ; le titre de tête vient de `synthese_cadrans.titres_pages`.
"""
from __future__ import annotations

#: Espace insécable avant « % » : le nombre et son signe ne se séparent pas en fin de ligne.
_NBSP = "\u00a0"


def _insecable(f):
    def g(*a, **k):
        r = f(*a, **k)
        return (r.replace(" %", _NBSP + "%").replace(" :", _NBSP + ":").replace(" pt)", _NBSP + "pt)").replace(" pt en", _NBSP + "pt en")
                if isinstance(r, str) else r)
    g.__name__, g.__doc__ = f.__name__, f.__doc__
    return g


def _fr(x: float, n: int = 0) -> str:
    return f"{x:.{n}f}".replace(".", ",")


@_insecable
def titre_surface(mix: float, taille: float, m2_recent: float, m2_ref: float) -> str:
    """D'où vient l'écart entre m² et logements : le mélange des types ou leur taille."""
    moins = m2_recent < m2_ref
    tete = "Moins de m² par logement" if moins else "Plus de m² par logement"
    if round(m2_recent) == round(m2_ref):
        return "Autant de m² par logement qu'en moyenne : m² et logements bougent ensemble."
    if abs(mix) >= abs(taille):
        return (f"{tete} : le mélange bascule vers les "
                f"{'petits' if mix < 0 else 'grands'} logements.")
    return f"{tete} : chaque type de logement {'rétrécit' if taille < 0 else 'grandit'}."


@_insecable
def phrase_surface(total: float, volume: float, ref_label: str) -> str | None:
    """« Sur les 26 % de surface perdus face à 2010-19, 17 points viennent du nombre de
    logements… » None quand les effets tirent en sens contraire : la phrase longue le dit."""
    if round(total) == 0 or volume * total <= 0 or abs(volume) > abs(total):
        return None
    mot = "perdus" if total < 0 else "gagnés"
    return (f"Sur les {_fr(abs(total))} % de surface {mot} face à {ref_label}, {_fr(abs(volume))} points "
            "viennent du nombre de logements, le reste de leur type et de leur taille.")


@_insecable
def titre_transformation(actuel: float, moyenne: float, ref_label: str) -> str:
    """Les chantiers rapportés aux permis, face à leur moyenne de référence (±3 pt)."""
    a, m = _fr(actuel), _fr(moyenne)
    if actuel - moyenne <= -3:
        return f"Les chantiers ne valent que {a} % des permis, contre {m} % en {ref_label}."
    if actuel - moyenne >= 3:
        return f"Les chantiers valent {a} % des permis, plus que les {m} % de {ref_label}."
    return f"Les chantiers valent {a} % des permis, comme en moyenne sur {ref_label}."


@_insecable
def titre_ecoulement(delai: float, moyenne: float) -> str:
    """Le délai d'écoulement du stock, en mois, face à sa moyenne longue (±10 %)."""
    d, m = _fr(delai), _fr(moyenne)
    if delai >= moyenne * 1.1:
        return f"Il faut {d} mois pour vendre le stock de logements neufs, contre {m} en moyenne."
    if delai <= moyenne * 0.9:
        return f"Le stock de logements neufs part vite : {d} mois pour l'écouler, contre {m} en moyenne."
    return f"Il faut {d} mois pour vendre le stock de logements neufs, comme en moyenne."


def _k(v: float) -> str:
    """Un effectif arrondi au millier, espaces insécables : « 61 000 »."""
    return f"{int(round(v / 1000.0)):,}".replace(",", _NBSP) + _NBSP + "000"


@_insecable
def titre_prevision(actuel: float, prevu: float, fin_label: str) -> str:
    """Les ventes aux particuliers sur quatre trimestres à l'horizon publié, face à aujourd'hui.

    Sous ±2 % d'écart, on dit « proches » : un écart plus petit que l'erreur du modèle à
    cet horizon ne se lit pas comme un mouvement."""
    if abs(prevu / actuel - 1) < 0.02:
        return f"Les ventes aux particuliers devraient rester proches de {_k(actuel)} jusqu'à {fin_label}."
    sens = "reculeraient" if prevu < actuel else "progresseraient"
    return (f"Les ventes aux particuliers {sens} : {_k(prevu)} attendues à {fin_label}, contre "
            f"{_k(actuel)} aujourd'hui.")


#: L'article de chaque région, pour les nommer dans une phrase.
_ARTICLES = {"Bourgogne-Franche-Comté": "la ", "Bretagne": "la ", "Centre-Val de Loire": "le ",
             "Corse": "la ", "Grand Est": "le ", "Guadeloupe": "la ", "Guyane": "la ",
             "Hauts-de-France": "les ", "Martinique": "la ", "Normandie": "la ",
             "Nouvelle-Aquitaine": "la ", "Occitanie": "l'", "Pays de la Loire": "les ",
             "Provence-Alpes-Côte d'Azur": "", "Île-de-France": "l'", "Auvergne-Rhône-Alpes": "",
             "La Réunion": "", "Mayotte": ""}
_LETTRES = ("aucune", "une", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf")


def _noms(regions: list[str]) -> str:
    n = [_ARTICLES.get(r, "") + r for r in regions]
    return n[0] if len(n) == 1 else ", ".join(n[:-1]) + " et " + n[-1]


@_insecable
def titre_regions(evolutions: list[tuple[str, float]]) -> str:
    """« Les chantiers progressent sur un an dans 16 régions sur 17. » On compte le sens le plus
    répandu : un titre « progressent dans 3 régions sur 17 » cacherait un recul général."""
    n, haut = len(evolutions), sum(e > 0 for _, e in evolutions)
    bas = sum(e < 0 for _, e in evolutions)
    verbe, k = ("progressent", haut) if haut >= bas else ("reculent", bas)
    if k == n:
        return f"Les chantiers {verbe} sur un an dans toutes les régions."
    return f"Les chantiers {verbe} sur un an dans {k} régions sur {n}."


@_insecable
def phrase_regions(lignes: list[tuple[str, float, float]]) -> str:
    """Les exceptions, nommées jusqu'à trois ; puis qui dépasse sa normale 2010-19.
    `lignes` : (nom, évolution sur un an, écart à 2010-19), en %."""
    haut, bas = [n for n, e, _ in lignes if e > 0], [n for n, e, _ in lignes if e < 0]
    rares, mot = (bas, "recule") if len(haut) >= len(bas) else (haut, "progresse")
    t = ""
    if len(rares) == 1:
        t = f"Une seule {mot} : {_noms(rares)}. "
    elif 2 <= len(rares) <= 3:
        t = f"{_LETTRES[len(rares)].capitalize()} {mot}nt : {_noms(rares)}. "
    au_dessus = [n for n, _, x in lignes if x > 0]
    # « Mais » : seulement quand une hausse générale laisse presque tout le monde sous la normale.
    lien = "Mais " if len(haut) >= len(bas) and len(au_dessus) <= 3 else ""
    if not au_dessus:
        s = "aucune ne dépasse sa normale 2010-19."
    elif len(au_dessus) == 1:
        s = f"une seule dépasse sa normale 2010-19 : {_noms(au_dessus)}."
    elif len(au_dessus) <= 3:
        s = f"{_LETTRES[len(au_dessus)]} seulement dépassent leur normale 2010-19 : {_noms(au_dessus)}."
    else:
        s = f"{len(au_dessus)} dépassent leur normale 2010-19."
    return t + (lien + s if lien else s[0].upper() + s[1:])


@_insecable
def phrase_moteur(dr: float, cible: str = "ventes", trimestre: str | None = None) -> str:
    """Ce qui porte la prévision : la variation sur un an de l'OAT 10 ans (±0,25 pt = stable).

    `cible` : « ventes » ou « chantiers » (ce que l'OAT freine ou soutient). `trimestre`
    (« 3e trimestre 2026 ») date la mesure : c'est une moyenne trimestrielle, qui n'est pas
    l'écart du dernier mois publié sur la page Crédit."""
    v = f"{_fr(abs(dr), 1)} pt" + (f" en moyenne au {trimestre}" if trimestre else "")
    if dr >= 0.25:
        return (f"Le moteur de la prévision est la hausse de l'OAT 10 ans sur un an ({v}) : "
                f"elle renchérit le crédit et pèse sur les {cible} un à quatre trimestres plus tard.")
    if dr <= -0.25:
        return (f"Le moteur de la prévision est la baisse de l'OAT 10 ans sur un an ({v}) : "
                f"elle allège le crédit et soutient les {cible} un à quatre trimestres plus tard.")
    return ("L'OAT 10 ans est stable sur un an : la prévision prolonge surtout la saisonnalité "
            f"et l'inertie des {cible}.")


@_insecable
def titre_prevision_chantiers(actuel: float, prevu: float, fin_label: str,
                              depuis_label: str, pic: tuple[float, str] | None = None) -> str:
    """Les logements commencés sur douze mois à l'horizon publié, face au dernier trimestre
    complet (`depuis_label`, « fin septembre 2026 ») : le cumul modélisé est trimestriel, le
    graphique de tête de la page peut déjà porter un mois de plus.

    `pic` : (niveau, « fin juin 2027 ») du plus haut de la trajectoire. S'il précède la fin et
    la dépasse d'au moins 1 %, le titre dit la hausse PUIS le repli : le seul point d'arrivée
    laisserait croire à une montée continue."""
    if pic and pic[0] >= prevu * 1.01 and pic[0] >= actuel * 1.02:
        return (f"Les chantiers sur douze mois monteraient à {_k(pic[0])} à {pic[1]}, puis "
                f"reviendraient vers {_k(prevu)} à {fin_label}.")
    if abs(prevu / actuel - 1) < 0.02:
        return (f"Les mises en chantier de logements devraient rester proches de {_k(actuel)} "
                f"sur douze mois jusqu'à {fin_label}.")
    return (f"Environ {_k(prevu)} logements commencés sur douze mois à {fin_label}, "
            f"contre {_k(actuel)} à {depuis_label}.")


@_insecable
def phrase_moteur_chantiers(gv2: float, dr: float, trimestre: str | None = None) -> str:
    """Ce qui porte la prévision des chantiers : les ventes (qui les précèdent) puis l'OAT."""
    v = _fr(abs(gv2) * 100, 1)
    if gv2 <= -0.02:
        ventes = (f"Les ventes de logements neufs aux particuliers, qui précèdent les chantiers d'un à deux "
                  f"trimestres, ont reculé de {v} % sur deux trimestres : elles freinent les "
                  "chantiers à venir.")
    elif gv2 >= 0.02:
        ventes = (f"Les ventes de logements neufs aux particuliers, qui précèdent les chantiers d'un à deux "
                  f"trimestres, ont progressé de {v} % sur deux trimestres : elles portent les "
                  "chantiers à venir.")
    else:
        ventes = ("Les ventes de logements neufs aux particuliers, qui précèdent les chantiers d'un à deux "
                  "trimestres, sont stables sur deux trimestres.")
    return f"{ventes} {phrase_moteur(dr, 'chantiers', trimestre)}"


@_insecable
def phrase_oat_recente(variation: float, ecart: float, prevu: float, avec: float, mois: str,
                       fin_label: str) -> str:
    """L'OAT publiée depuis le trimestre d'où part la prévision, et ce qu'elle y changerait.

    `variation` : sur un an, en moyenne des `mois` publiés depuis ; `ecart` : par rapport à celle
    que la prévision utilise. Vide sous 0,25 pt d'écart (le seuil de « stable »)."""
    if abs(ecart) < 0.25:
        return ""
    mouvement = "plus haute" if ecart > 0 else "plus basse"
    signe = "+" if variation > 0 else "−"
    t = (f"Depuis, l'OAT est {mouvement} : {signe}{_fr(abs(variation), 1)}{_NBSP}pt sur un an en moyenne "
         f"en {mois}. ")
    if round(avec / 1000) == round(prevu / 1000):
        return t + "Avec cette valeur, le même calcul donnerait à peu près le même chiffre."
    return t + (f"Avec cette valeur, le même calcul donnerait environ {_k(avec)} à {fin_label}, au lieu "
                f"de {_k(prevu)}.")


@_insecable
def phrase_dernier_mois(valeur: float, mois: str) -> str:
    """Le dernier cumul mensuel publié, quand il va au-delà du trimestre d'où part la
    prévision : le lecteur le voit sur le graphique de tête et doit le retrouver ici."""
    return f"Le dernier mois publié, {mois}, en est déjà à {_k(valeur)}."


# --- Chantiers et production de matériaux (maquette validée le 2026-12-22) -----------------
#: Écart, en points, sous lequel les deux courbes sont dites « au même point ».
MEME_POINT = 5
#: Écart au-delà duquel elles étaient franchement séparées (un rattrapage se dit alors).
ECART_NOTABLE = 10


def _sous(v: float) -> str:
    """« 22 % sous » / « 4 % au-dessus de » ; « au niveau de » quand l'arrondi est nul."""
    r = round(v)
    if r == 0:
        return "au niveau de"
    return f"{abs(r)} % {'sous' if r < 0 else 'au-dessus de'}"


@_insecable
def titre_materiaux(chantiers: float, materiaux: float, ecart_avant: float) -> str:
    """Les écarts à 2010-19 des m² commencés et de la production ; `ecart_avant` est la
    différence chantiers - production douze mois plus tôt."""
    if abs(chantiers - materiaux) < MEME_POINT:
        milieu = (chantiers + materiaux) / 2
        if round(chantiers) * round(materiaux) <= 0:
            return ("Chantiers et matériaux sont au même point, près de leur niveau des années 2010")
        verbe = "sont revenus au même point" if abs(ecart_avant) >= ECART_NOTABLE else "sont au même point"
        return (f"Chantiers et matériaux {verbe}, {_sous(milieu)} les années 2010")
    return (f"Les chantiers sont {_sous(chantiers)} les années 2010, "
                 f"la production de matériaux {_sous(materiaux)}")


def _mouvement(v: float, monte: str, recule: str, stable: str) -> str:
    if abs(v) < 2:
        return stable
    return f"{monte if v > 0 else recule} de {abs(round(v))} %"


@_insecable
def phrase_materiaux(yoy_chantiers: float, yoy_materiaux: float, chantiers: float,
                     materiaux: float, ecart_avant: float) -> str:
    """Les évolutions sur un an, puis le rattrapage quand il a eu lieu."""
    s = ("Sur un an, les mètres carrés commencés "
         f"{_mouvement(yoy_chantiers, 'montent', 'reculent', 'sont stables')} et la production de matériaux "
         f"{_mouvement(yoy_materiaux, 'monte', 'recule', 'est stable')}.")
    if (ecart_avant <= -ECART_NOTABLE and abs(chantiers - materiaux) < MEME_POINT
            and yoy_chantiers >= 2):
        s += " Les chantiers étaient tombés plus bas : ils remontent et ont rejoint la production."
    return (s)


@_insecable
def fiabilite_materiaux(part_proche: float, depuis: str) -> str:
    """Ce que vaut le rapprochement : la part des mois où les deux écarts ont été voisins,
    calculée à l'export."""
    dix = int(part_proche * 10)
    return (f"Depuis {depuis}, hors crise sanitaire, les deux courbes ont été à moins de "
                 f"{ECART_NOTABLE} points l'une de l'autre au moins {dix} mois sur dix. Elles bougent "
                 "en même temps : les chantiers n'annoncent pas la production. Les travaux publics "
                 "et les importations ne sont pas comptés.")
