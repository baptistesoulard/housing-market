"""Logement ancien — les titres générés de la page (maquette du 2026-12-14, journal 05).

Comme `page_synthese.rediger`, ce module NE LIT AUCUNE DONNÉE : il reçoit des faits déjà
calculés par `page_marches.build_ancien` et rend des phrases. Il se teste donc sur des
faits fabriqués (`tests/test_redaction_ancien.py`).

Trois titres, un par écran de la page, chacun la conclusion de son graphique :
  * le volume : « 947 000 ventes sur un an : l'ancien plafonne depuis onze mois. » ;
  * l'accessibilité : « Avec le même effort, on achète 4 % de logement en moins qu'en
    2015. » — le RAPPORT capacité ÷ prix (l'indice d'accessibilité), pas l'écart en
    points entre les deux courbes, qui se lirait autrement ;
  * les prix : « Les prix baissent un peu. », du trimestre face au même trimestre un an
    plus tôt (les indices Notaires-INSEE sont trimestriels).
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

from commun import milliers

_LETTRES = ("zéro", "un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf",
            "dix", "onze", "douze", "treize", "quatorze", "quinze", "seize", "dix-sept",
            "dix-huit", "dix-neuf", "vingt", "vingt et un", "vingt-deux", "vingt-trois",
            "vingt-quatre")
TRIMESTRES = ("1er", "2e", "3e", "4e")


def _en_lettres(n: int) -> str:
    return _LETTRES[n] if 0 <= n < len(_LETTRES) else str(n)


def _entier(x: float) -> str:
    return f"{abs(round(x)):.0f}"


@_insecable
def titre_volume(ventes: float, plateau: dict | None, yoy_pct: float | None) -> str:
    """Le titre du volume : le niveau sur un an, puis le sens, plateau d'abord."""
    tete = f"{milliers(ventes)} ventes sur un an"
    if plateau and plateau.get("months"):
        return f"{tete} : l'ancien plafonne depuis {_en_lettres(int(plateau['months']))} mois."
    if yoy_pct is None or abs(yoy_pct) < 2:
        return f"{tete} : l'ancien est stable."
    return f"{tete} : l'ancien {'progresse' if yoy_pct > 0 else 'recule'} sur un an."


@_insecable
def sous_titre_volume(ecart_normale_pct: float | None, prevision: dict | None) -> str:
    """Le niveau face aux années 2010, puis ce que le modèle attend — « mais » s'ils
    tirent en sens contraire."""
    parts = []
    if ecart_normale_pct is not None and round(ecart_normale_pct) != 0:
        sens = "de plus" if ecart_normale_pct > 0 else "de moins"
        parts.append(f"C'est {_entier(ecart_normale_pct)} % {sens} que la moyenne des "
                     "années 2010")
    if prevision and prevision.get("change_pct") is not None:
        c = prevision["change_pct"]
        if round(c) == 0:
            attente = f"le modèle du site attend des ventes stables d'ici {prevision['target_month']}"
        else:
            nom = "un repli" if c < 0 else "une hausse"
            attente = (f"le modèle du site attend {nom} de {_entier(c)} % d'ici "
                       f"{prevision['target_month']}")
        if parts:
            contraire = (ecart_normale_pct > 0) == (c < 0)
            parts.append(f"{'mais' if contraire else 'et'} {attente}")
        else:
            parts.append(attente[0].upper() + attente[1:])
    return (", ".join(parts) + ".") if parts else ""


@_insecable
def titre_accessibilite(indice: float) -> str:
    """Le rapport capacité ÷ prix, base 100 = 2015, dit en surface achetée."""
    ecart = indice - 100
    if round(ecart) == 0:
        return "Avec le même effort, on achète autant de logement qu'en 2015."
    sens = "en moins" if ecart < 0 else "en plus"
    return f"Avec le même effort, on achète {_entier(ecart)} % de logement {sens} qu'en 2015."


@_insecable
def texte_accessibilite(prix: float, capacite: float) -> str:
    def verbe(v):
        return f"ont pris {_entier(v - 100)} %" if v >= 100 else f"ont perdu {_entier(v - 100)} %"
    p = verbe(prix)
    c = "a progressé" if capacite >= 100 else "a reculé"
    return (f"Depuis 2015, les prix {p}, et ce qu'un ménage peut emprunter avec la même "
            f"part de son revenu {c} de {_entier(capacite - 100)} %.")


@_insecable
def titre_prix(yoy_ensemble: float) -> str:
    y = yoy_ensemble
    if y <= -3:
        return "Les prix baissent."
    if y <= -0.5:
        return "Les prix baissent un peu."
    if y < 0.5:
        return "Les prix sont stables."
    if y < 3:
        return "Les prix montent un peu."
    return "Les prix montent."


def trimestre(date: str) -> tuple[str, str]:
    """« 2026-07 » → (« 3e trimestre 2026 », « 3e trim. 2025 »)."""
    an, mois = int(date[:4]), int(date[5:7])
    t = TRIMESTRES[(mois - 1) // 3]
    return f"{t} trimestre {an}", f"{t} trim. {an - 1}"


def rediger(faits: dict) -> dict:
    """Les titres et sous-titres de la page, depuis des faits déjà calculés."""
    out = {"titre": titre_volume(faits["ventes"], faits.get("plateau"), faits.get("yoy_pct")),
           "sous_titre": sous_titre_volume(faits.get("ecart_normale_pct"), faits.get("prevision"))}
    acc = faits.get("accessibilite")
    if acc:
        out["accessibilite"] = {"titre": titre_accessibilite(acc["indice"]),
                                "texte": texte_accessibilite(acc["prix"], acc["capacite"])}
    px = faits.get("prix")
    if px:
        long, court = trimestre(px["date"])
        out["prix"] = {"titre": titre_prix(px["yoy_ensemble"]),
                       "texte": f"Prix du {long} face au même trimestre de {int(px['date'][:4]) - 1}, "
                                "indices Notaires-INSEE.",
                       "comparaison": f"vs {court}"}
    return out
