"""Construction non résidentielle — les titres des écrans de la page (2026-12-14, journal 05).

Comme `redaction_ancien`, ce module NE LIT AUCUNE DONNÉE : il reçoit les lignes du tableau
de `page_locaux` (m² commencés sur 12 mois, évolution sur un an, écart à 2010-19) et rend
des phrases (`tests/test_redaction_locaux.py`). Le titre de tête vient de
`synthese_cadrans.titres_pages`.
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

#: Le nom de chaque destination dans une phrase, avec son article.
DANS_PHRASE = {
    "Exploitation agricole ou forestière": ("des bâtiments agricoles", "Les bâtiments agricoles"),
    "Commerce et services": ("du commerce et des services", "Le commerce et les services"),
    "Équipements publics": ("des équipements publics", "Les équipements publics"),
    "Industrie, entrepôts et bureaux": ("de l'industrie, des entrepôts et des bureaux",
                                        "L'industrie, les entrepôts et les bureaux"),
    "Hôtels": ("des hôtels", "Les hôtels"),
    "Industrie": ("de l'industrie", "L'industrie"),
    "Entrepôts": ("des entrepôts", "Les entrepôts"),
    "Bureaux": ("des bureaux", "Les bureaux"),
}


def _contribution(val12: float, yoy: float) -> float:
    """Ce qu'une destination a ajouté (ou retiré) au total en un an, en m²."""
    return val12 - val12 / (1 + yoy / 100)


@_insecable
def titre_destinations(lignes: list[dict], yoy_total: float) -> str:
    """D'où vient le mouvement du total : la destination qui y contribue le plus.

    `lignes` : [{"type", "val12", "yoy"}] des quatre destinations, qui partitionnent le
    total. Sous ±2 % sur un an, le total est dit stable et le titre nomme la plus grosse.
    """
    if abs(yoy_total) < 2:
        g = max(lignes, key=lambda l: l["val12"])
        part = g["val12"] / sum(l["val12"] for l in lignes) * 100
        return (f"Les surfaces commencées sont stables ; "
                f"{DANS_PHRASE[g['type']][1][0].lower()}{DANS_PHRASE[g['type']][1][1:]} "
                f"en font {part:.0f} %.")
    hausse = yoy_total > 0
    c = (max if hausse else min)(lignes, key=lambda l: _contribution(l["val12"], l["yoy"]))
    return f"{'La hausse' if hausse else 'Le recul'} vient surtout {DANS_PHRASE[c['type']][0]}."


@_insecable
def titre_sous_destinations(lignes: list[dict], ref_label: str = "2010-19") -> str:
    """Les deux extrêmes des sous-destinations face à leur normale."""
    haut = max(lignes, key=lambda l: l["ecart_ref"])
    bas = min(lignes, key=lambda l: l["ecart_ref"])

    def ecart(l):
        e = l["ecart_ref"]
        return "au niveau" if round(e) == 0 else f"{abs(e):.0f} % {'au-dessus' if e > 0 else 'en dessous'}"
    nom_h = DANS_PHRASE[haut["type"]][1]
    nom_b = DANS_PHRASE[bas["type"]][1]
    verbe = "est" if haut["type"] == "Industrie" else "sont"
    return (f"{nom_h} {verbe} {ecart(haut)} de leur normale {ref_label}, "
            f"{nom_b[0].lower()}{nom_b[1:]} {ecart(bas)}.")
