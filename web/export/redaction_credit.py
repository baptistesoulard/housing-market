"""Crédit & conjoncture — les titres des écrans de la page (2026-12-14, journal 05).

Comme `redaction_ancien`, ce module NE LIT AUCUNE DONNÉE (`tests/test_redaction_credit.py`).
Le titre de tête vient de `synthese_cadrans.titres_pages`.
"""
from __future__ import annotations

_NBSP = " "


def _fr(x: float, n: int = 0) -> str:
    return f"{abs(x):.{n}f}".replace(".", ",")


def titre_volume(md: float, yoy: float) -> str:
    """Les crédits nouveaux (hors renégociations) sur douze mois, et leur sens sur un an."""
    tete = f"{md:.0f}{_NBSP}Md€ de crédits nouveaux sur un an"
    if abs(yoy) < 2:
        return f"{tete}{_NBSP}: un volume stable."
    return f"{tete}, {'en hausse' if yoy > 0 else 'en baisse'} de {_fr(yoy)}{_NBSP}%."


def titre_intentions(z: float) -> str:
    """Le dernier solde d'intentions d'achat, centré-réduit (0 = moyenne de long terme)."""
    if abs(z) < 0.25:
        return "Les intentions d'achat des ménages sont dans leur moyenne de long terme."
    pluriel = "s" if abs(z) >= 2 else ""
    return (f"Les intentions d'achat sont {_fr(z, 1)} écart{pluriel}-type{pluriel} "
            f"{'au-dessus' if z > 0 else 'sous'} leur moyenne de long terme.")
