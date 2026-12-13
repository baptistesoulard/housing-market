"""Synthèse — les cadrans par marché, la prévision de l'ancien et la carte de chaleur.

Maquette validée le 2026-12-13 (journal 05). Ce module ne lit AUCUNE donnée de l'entrepôt :
tout est dérivé des payloads déjà construits (`synthese`, `macro`), donc il ne peut pas
diverger d'eux, et `synthese_cadrans.json` reste hors du compteur « n/9 » (un JSON dérivé
bouge quand ses entrées bougent ; l'alarme reste celle des neuf constructeurs).

Le code de l'écart : une valeur est rapportée à la moyenne et à l'écart-type de la période
normale (2010-19) de SA série, à fréquence mensuelle. L'aiguille et les cases se lisent en
écarts-types (`BORNES_Z`), donc des séries d'unités différentes (m², k, points) se
comparent. Les cumuls 12 mois ne sont pas des observations indépendantes : l'écart-type
est une ÉCHELLE de lecture, pas une probabilité, et la page ne le dit pas autrement.

Le crédit se lit en EFFET sur l'activité (un taux au-dessus de sa normale freine) : son
aiguille et ses cases sont inversées, son chiffre ne l'est pas. Il n'y a de prévision que
pour l'ancien, seul marché où le modèle a passé la porte d'entrée (journal 06).
"""
from __future__ import annotations

import statistics

from commun import pt

#: Bords des 7 classes de couleur, en écarts-types (le cadran va de -3 à +3).
BORNES_Z = (-2.0, -1.2, -0.4, 0.4, 1.2, 2.0)
NB_MOIS = 12
NB_MOIS_TENDANCE = 24
HISTORIQUE_DEPUIS = "2010-01-01"
REF = (2010, 2019)
MOIS = ("janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.",
        "nov.", "déc.")

#: Les quatre cadrans : (clé, nom, précision, indice dans `synthese["marches"]`, renvoi).
_CADRANS = (
    ("neuf", "Logement neuf", "commencé, cumul 12 mois", 0, ("Logement neuf", "/neuf")),
    ("locaux", "Non résidentiel", "commencé, cumul 12 mois", 1,
     ("Construction non résidentielle", "/non-residentiel")),
    ("ancien", "Logement ancien", "ventes, cumul 12 mois", 2, ("Logement ancien", "/ancien")),
)


def classe(z: float) -> int:
    """Index de couleur 0-6 d'un écart en écarts-types."""
    return sum(z >= b for b in BORNES_Z)


def _fr(x: float, n: int) -> str:
    return f"{abs(x):.{n}f}".replace(".", ",")


def _signe(x: float, n: int, unite: str) -> str:
    """« +16 % », « −0,6 pt » : signe typographique, jamais de zéro signé."""
    arrondi = round(x, n)
    s = "" if arrondi == 0 else ("+" if arrondi > 0 else "−")
    return f"{s}{_fr(x, n)}{unite}"


def _ecarts_types(z: float) -> str:
    """« +1,1 écart-type », « −2,8 écarts-types » (pluriel dès 2 en valeur absolue)."""
    pluriel = "s" if abs(round(z, 1)) >= 2 else ""
    return f"{_signe(z, 1, '')} écart{pluriel}-type{pluriel}"


def _mois(date: str) -> str:
    return f"{MOIS[int(date[5:7]) - 1]} {date[2:4]}"


def _serie(paires) -> dict[str, float]:
    return {d: float(v) for d, v in paires}


def _normale(serie: dict[str, float]) -> tuple[float, float]:
    ref = [v for d, v in serie.items() if REF[0] <= int(d[:4]) <= REF[1]]
    return statistics.mean(ref), statistics.pstdev(ref)


def _tendance(serie: dict[str, float]) -> list[list]:
    return [[d, serie[d]] for d in sorted(serie)[-(NB_MOIS_TENDANCE + 1):]]


def _ligne(groupe, nom, sous, serie, genre, fmt_dernier, colonnes):
    mu, sd = _normale(serie)
    dernier = max(serie)
    cellules = []
    for d in colonnes:
        if d not in serie or not sd:
            cellules.append({"t": "—", "b": None})
            continue
        x = serie[d]
        z = (x - mu) / sd
        if genre == "vol":
            t = _signe((x / mu - 1) * 100, 0, " %")
        elif genre == "taux":
            t = _signe(x - mu, 1, " pt")
        else:
            t = _signe(x - mu, 0, " pt")
        # La couleur dit l'EFFET sur l'activité : un taux au-dessus de sa normale freine.
        cellules.append({"t": t, "b": classe(-z if genre == "taux" else z)})
    return {"groupe": groupe, "nom": nom, "sous": sous, "dernier": fmt_dernier(serie[dernier]),
            "date": _mois(dernier), "cellules": cellules}


def construire(synthese: dict, macro: dict) -> dict:
    marches = synthese["marches"]
    ventes = _serie((p["date"], p["v"]) for p in marches[2]["spark"])
    fin = max(ventes)
    annee, mois = int(fin[:4]), int(fin[5:7])
    colonnes = []
    for k in range(NB_MOIS - 1, -1, -1):
        m = (annee * 12 + mois - 1) - k
        colonnes.append(f"{m // 12}-{m % 12 + 1:02d}-01")

    def niveaux(cle):
        return _serie((r["date"], r["level_k"]) for r in synthese["chart"]["rows"] if r["key"] == cle)

    def taux(nom):
        return _serie((r["date"], r["value"]) for r in macro["rates"]["rows"]
                      if r["series"].startswith(nom))

    # ---- les cadrans « aujourd'hui » : dernier chiffre publié, pas une estimation ------
    cadrans = []
    for cle, nom, note, i, (label, path) in _CADRANS:
        m = marches[i]
        serie = _serie((p["date"], p["v"]) for p in m["spark"])
        mu, sd = _normale(serie)
        z = (serie[max(serie)] - mu) / sd
        cadrans.append({"cle": cle, "nom": nom, "note": note, "valeur": m["valeur"],
                        "rythme": m["rythme"], "niveau": m["niveau"], "z": z,
                        "ecart_types": _ecarts_types(z), "gauche": "très en dessous",
                        "droite": "très au-dessus", "tendance": _tendance(serie), "normale": mu,
                        "lien": {"label": label, "path": path}})
    credit = taux("Taux Cr")
    mu, sd = _normale(credit)
    dernier = max(credit)
    an = f"{int(dernier[:4]) - 1}{dernier[4:]}"
    ecart = credit[dernier] - mu
    cadrans.append({
        "cle": "credit", "nom": "Crédit", "note": "taux, toutes durées",
        "valeur": f"{_fr(credit[dernier], 2)} %",
        "rythme": f"{pt(credit[dernier] - credit[an])} sur un an" if an in credit else "",
        "niveau": f"{pt(ecart)} vs la normale {REF[0]}-{str(REF[1])[2:]} : "
                  + ("le taux freine l'activité" if ecart > 0 else "le taux porte l'activité"),
        # Cadran lu en EFFET : l'aiguille penche à gauche quand le taux est haut.
        "z": -(ecart / sd), "ecart_types": _ecarts_types(ecart / sd),
        "gauche": "freine", "droite": "porte", "tendance": _tendance(credit), "normale": mu,
        "lien": {"label": "Crédit & conjoncture", "path": "/macro"}})

    # ---- la prévision (ancien seulement) et la courbe ----------------------------------
    mu, sd = _normale(ventes)
    tr = synthese.get("trajectoire")
    courbe = {"historique": [[d, v] for d, v in sorted(ventes.items()) if d >= HISTORIQUE_DEPUIS],
              "normale": mu, "ref": list(REF), "prevision": []}
    prevision = horizon = None
    if tr:
        pred, lo, hi = (tr[c] / 1000 for c in ("predicted", "lo", "hi"))
        prevision = {"date": tr["target_date"], "mois": tr["target_month"], "valeur": pred,
                     "ecart_pct": (pred / mu - 1) * 100, "z": (pred - mu) / sd,
                     "z_bas": (lo - mu) / sd, "z_haut": (hi - mu) / sd,
                     "ecart_types": _ecarts_types((pred - mu) / sd),
                     "fourchette": f"{_signe((lo - mu) / sd, 1, '')} à {_signe((hi - mu) / sd, 1, '')}"}
        courbe["prevision"] = [{"date": t["date"], "v": t["predicted"] / 1000,
                                "bas": t["lo"] / 1000, "haut": t["hi"] / 1000} for t in tr["trajet"]]
        # La phrase de fiabilité est celle de la Synthèse (horizon 7-12), pas une réécriture.
        plages = (synthese.get("horizons") or {}).get("plages") or []
        horizon = next(({"titre": p["titre"], "texte": p["texte"]} for p in plages
                        if p["plage"] == "7-12"), None)

    # ---- la carte : ce que les cadrans ne montrent pas ---------------------------------
    lignes = [
        _ligne("Neuf", "Mises en chantier", "logements sur 12 mois", niveaux("mises"), "vol",
               lambda v: f"{v:.0f} k", colonnes),
        _ligne("Neuf", "Permis de construire", "logements sur 12 mois", niveaux("permis"), "vol",
               lambda v: f"{v:.0f} k", colonnes),
        _ligne("Crédit et taux", "OAT 10 ans", "", taux("OAT 10"), "taux",
               lambda v: f"{_fr(v, 2)} %", colonnes),
        _ligne("Rénovation", "Second œuvre", "solde d'opinion INSEE",
               _serie((p["date"], p["v"]) for p in marches[3]["spark"]), "solde",
               lambda v: _signe(v, 0, ""), colonnes),
    ]
    return {"bornes_z": list(BORNES_Z), "ref_label": f"{REF[0]}-{str(REF[1])[2:]}",
            "cadrans": cadrans, "prevision": prevision, "courbe": courbe, "horizon": horizon,
            "carte": {"colonnes": [_mois(d) for d in colonnes], "lignes": lignes}}
