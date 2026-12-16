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
        return (r.replace(" %", _NBSP + "%").replace(" :", _NBSP + ":").replace(" pt)", _NBSP + "pt)")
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
    """Les ventes sur quatre trimestres à l'horizon publié, face au niveau d'aujourd'hui.

    Sous ±2 % d'écart, on dit « proches » : un écart plus petit que l'erreur du modèle à
    cet horizon ne se lit pas comme un mouvement."""
    if abs(prevu / actuel - 1) < 0.02:
        return (f"Les ventes de logements neufs devraient rester proches de {_k(actuel)} "
                f"sur quatre trimestres jusqu'à {fin_label}.")
    return (f"Environ {_k(prevu)} ventes de logements neufs sur quatre trimestres à {fin_label}, "
            f"contre {_k(actuel)} aujourd'hui.")


@_insecable
def phrase_moteur(dr: float, cible: str = "ventes") -> str:
    """Ce qui porte la prévision : la variation sur un an de l'OAT 10 ans (±0,25 pt = stable).

    `cible` : « ventes » ou « chantiers » (ce que l'OAT freine ou soutient)."""
    v = _fr(abs(dr), 1)
    if dr >= 0.25:
        return (f"Le moteur de la prévision est la hausse de l'OAT 10 ans sur un an ({v} pt) : "
                f"elle renchérit le crédit et pèse sur les {cible} un à quatre trimestres plus tard.")
    if dr <= -0.25:
        return (f"Le moteur de la prévision est la baisse de l'OAT 10 ans sur un an ({v} pt) : "
                f"elle allège le crédit et soutient les {cible} un à quatre trimestres plus tard.")
    return ("L'OAT 10 ans est stable sur un an : la prévision prolonge surtout la saisonnalité "
            f"et l'inertie des {cible}.")


@_insecable
def titre_prevision_chantiers(actuel: float, prevu: float, fin_label: str,
                              depuis_label: str) -> str:
    """Les logements commencés sur douze mois à l'horizon publié, face au dernier trimestre
    complet (`depuis_label`, « fin septembre 2026 ») : le cumul modélisé est trimestriel, le
    graphique de tête de la page peut déjà porter un mois de plus."""
    if abs(prevu / actuel - 1) < 0.02:
        return (f"Les mises en chantier de logements devraient rester proches de {_k(actuel)} "
                f"sur douze mois jusqu'à {fin_label}.")
    return (f"Environ {_k(prevu)} logements commencés sur douze mois à {fin_label}, "
            f"contre {_k(actuel)} à {depuis_label}.")


@_insecable
def phrase_moteur_chantiers(gv2: float, dr: float) -> str:
    """Ce qui porte la prévision des chantiers : les ventes (qui les précèdent) puis l'OAT."""
    v = _fr(abs(gv2) * 100, 1)
    if gv2 <= -0.02:
        ventes = (f"Les ventes de logements neufs, qui précèdent les chantiers d'un à deux "
                  f"trimestres, ont reculé de {v} % sur deux trimestres : elles freinent les "
                  "chantiers à venir.")
    elif gv2 >= 0.02:
        ventes = (f"Les ventes de logements neufs, qui précèdent les chantiers d'un à deux "
                  f"trimestres, ont progressé de {v} % sur deux trimestres : elles portent les "
                  "chantiers à venir.")
    else:
        ventes = ("Les ventes de logements neufs, qui précèdent les chantiers d'un à deux "
                  "trimestres, sont stables sur deux trimestres.")
    return f"{ventes} {phrase_moteur(dr, 'chantiers')}"
