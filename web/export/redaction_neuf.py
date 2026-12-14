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
        return r.replace(" %", _NBSP + "%").replace(" :", _NBSP + ":") if isinstance(r, str) else r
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
