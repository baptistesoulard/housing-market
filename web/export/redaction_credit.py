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


def _taux(v: float) -> str:
    return f"{v:.2f}".replace(".", ",") + f"{_NBSP}%"


def phrase_autres(autres: list[dict], annee: int) -> str:
    """Le sous-titre de la page : où les autres prévisionnistes voient le crédit."""
    lo, hi = min(a["valeur"] for a in autres), max(a["valeur"] for a in autres)
    if len(autres) == 1:
        return f"{autres[0]['court']} le voit à {_taux(lo)} en {annee}."
    if lo == hi:
        return f"Les autres prévisionnistes le voient à {_taux(lo)} en {annee}."
    return f"Les autres prévisionnistes le voient entre {_taux(lo)[:-2]} et {_taux(hi)} en {annee}."


def titre_autres(actuel: float, projete: float | None, autres: list[dict], annee: int) -> str:
    """« Tous attendent… » seulement si chacun dépasse le dernier taux de SA mesure (`observe` ;
    à défaut, le nôtre) : Crédit Logement ne mesure pas le même taux que le site."""
    sens = [a["valeur"] - (a.get("observe") or actuel) for a in autres]
    if projete is not None:
        sens.append(projete - actuel)
    if all(x > 0.05 for x in sens):
        return f"Tous attendent un crédit plus cher en {annee}."
    if all(x < -0.05 for x in sens):
        return f"Tous attendent un crédit moins cher en {annee}."
    return f"Le crédit en {annee}, vu par les autres prévisionnistes."


def note_autres(autres: list[dict], notre: dict[str, float], mois: str) -> str | None:
    """Pourquoi on ne compare pas les niveaux au dixième : l'écart de MESURE, au même mois."""
    for a in autres:
        ici = notre.get(a.get("observe_commun_date") or "")
        if ici is not None and abs(a["observe_commun"] - ici) >= 0.1:
            cote = "au-dessus du nôtre" if a["observe_commun"] > ici else "sous le nôtre"
            return (f"Ces taux ne mesurent pas la même chose{_NBSP}: celui de {a['court']} est déjà {cote} "
                    f"en {mois} ({_taux(a['observe_commun'])} contre {_taux(ici)}). On compare donc les "
                    "directions, pas les niveaux au dixième.")
    return None
