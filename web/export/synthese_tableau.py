"""Synthèse — le tableau de bord des cinq marchés (maquette validée le 2026-12-22, journal 05).

Une ligne par marché : sa série mensuelle depuis 2003, sa normale 2010-19, notre prévision
(et, pour l'ancien et le crédit, l'autre chemin de crédit), ce que d'autres attendent. Ce
module ne lit AUCUNE donnée de l'entrepôt : tout vient des payloads déjà construits, donc rien
ne peut diverger de la page Crédit, de l'accueil ou de la fiche. `synthese_tableau.json` est
hors du compteur « n/8 », comme `synthese_cadrans.json`.

Les séries sont en JSON colonnaire (`debut` et `v`, un point par mois) : la page les relit au
curseur, mois par mois. Dessin : `components/tableau-marches.js`.
"""
from __future__ import annotations

import re

from synthese_cadrans import _fr, _serie, _signe

#: Les courbes commencent ici : la première année commune aux cinq marchés.
DEBUT = "2003-01-01"
NB = "\u00a0"


def _rang(date: str) -> int:
    return int(date[:4]) * 12 + int(date[5:7]) - 1


def _date(rang: int) -> str:
    return f"{rang // 12}-{rang % 12 + 1:02d}-01"


def mensuelle(serie: dict[str, float], debut: str = DEBUT) -> tuple[str, list]:
    """(premier mois, un point par mois). Un mois absent reste un TROU (None), jamais inventé."""
    dates = sorted(d for d in serie if d >= debut)
    a, b = _rang(dates[0]), _rang(dates[-1])
    return dates[0], [serie.get(_date(k)) for k in range(a, b + 1)]


def par_mois(points: list[tuple[str, tuple]]) -> list[tuple]:
    """Une prévision trimestrielle, posée mois par mois en ligne droite (départ exclu)."""
    out = []
    for (d0, a), (d1, b) in zip(points, points[1:]):
        n = _rang(d1) - _rang(d0)
        out += [tuple(x + (y - x) * k / n for x, y in zip(a, b)) for k in range(1, n + 1)]
    return out


def _colonnes(points: list[tuple]) -> dict:
    c, lo, hi, o = zip(*points)
    return {"c": list(c), "o": list(o), "lo": list(lo), "hi": list(hi)}


def _ancien(A: dict) -> dict | None:
    """Prévision centrale et sa fourchette ; `o` suit l'autre chemin de crédit là où il s'en sépare."""
    autre = dict((d, v) for d, v in A.get("scenario") or [])
    pts = [(p["v"] / 1000, p["lo"] / 1000, p["hi"] / 1000, autre.get(p["date"], p["v"]) / 1000)
           for p in A["prevision"] if p["date"] <= A["bout"]["date"]]
    return _colonnes(pts) if pts else None


def _chantiers(C: dict) -> dict | None:
    d = C["depart"]
    pts = [(d["date"], (d["v"] / 1000,) * 4)]
    pts += [(p["date"], (p["v"] / 1000, p["lo"] / 1000, p["hi"] / 1000, p["v"] / 1000))
            for p in C["prevision"]]
    mois = par_mois(pts)
    return _colonnes(mois) if mois else None


def _credit(projete: list, dernier: float) -> dict | None:
    """À crédit inchangé, le taux reste où il est : une HYPOTHÈSE, donc sans fourchette."""
    if not projete:
        return None
    return {"c": [dernier] * len(projete), "o": [p["v"] for p in projete], "lo": None, "hi": None}


def _quand(quand: str) -> str:
    """« au 4e trimestre », « à la mi-2027 »."""
    return f"au {quand}" if quand[:1].isdigit() else f"à la {quand}" if quand.startswith("mi-") else quand


def _autres_credit(autres: dict | None) -> list[dict]:
    """Le taux qu'attend chaque prévisionniste, avec ce qu'il mesure : ils ne se comparent pas
    au dixième près."""
    return [{"court": x["court"], "url": x["url"],
             "texte": f"{'vers ' if x.get('environ') else ''}{_fr(x['valeur'], 2).rstrip('0').rstrip(',')}{NB}% "
                      f"{_quand(x['quand'])}".split(", pointes")[0]}
            for x in (autres or {}).get("lignes", [])]


def _insecable(texte: str) -> str:
    return re.sub(r"(?<=\d) (?=\d{3}\b)", NB, texte.replace(" %", f"{NB}%"))


def _suite(cle: str, c: dict, comp: dict) -> list[str]:
    """Ce que nous disons de la suite, dans les deux cas de crédit : [inchangé, suivant les taux]."""
    p = c.get("projection")
    if not p:
        return ["pas de prévision"] * 2
    if cle == "credit":
        return [f"hypothèse{NB}: {c['valeur']}", p["fiche"]]
    if cle == "ancien":
        b = comp["ancien"]["bout"]
        autre = p["fiche"] if b.get("v_oat") is None else (
            f"{round(b['v_oat'], -3):,.0f} {b['quand']}, scénario".replace(",", NB, 1))
        return [p["fiche"], autre]
    return [p["fiche"]] * 2


#: Sous ces seuils, un mouvement ou un écart ne compte pas.
SEUIL_PCT, SEUIL_PT = 2.0, 0.25


def verdict(prevu: float | None, ecart: float) -> dict | None:
    """Le verdict d'un marché de volumes. `prevu` : évolution attendue, en % ; `ecart` : niveau
    d'aujourd'hui face à la normale, en %. Le sens prévu passe avant le niveau."""
    if prevu is None:
        return None
    if prevu < -SEUIL_PCT:
        return {"mot": "En repli", "ton": "repli"}
    if ecart >= -SEUIL_PCT:
        return {"mot": "Porteur", "ton": "porteur"}
    if prevu > SEUIL_PCT:
        return {"mot": "En reprise", "ton": "reprise"}
    return {"mot": "Stable", "ton": "stable"}


def verdict_credit(prevu: float, ecart: float) -> dict:
    """Un taux au-dessus de sa normale freine l'activité, sauf s'il redescend."""
    if ecart > SEUIL_PT and prevu >= -SEUIL_PT:
        return {"mot": "Défavorable", "ton": "repli"}
    if ecart < -SEUIL_PT and prevu <= SEUIL_PT:
        return {"mot": "Favorable", "ton": "porteur"}
    return {"mot": "Neutre", "ton": "stable"}


def _verdicts(cle: str, serie: list, normale: float, comp: dict, credit: dict | None, ffb: dict) -> list:
    """[crédit inchangé, crédit suivant les taux] : {mot, ton, raison}, ou None."""
    v = serie[-1]
    if cle == "credit":
        bout = credit["o"][-1] if credit else v
        return [{**verdict_credit(0, v - normale), "raison": "taux inchangé"},
                {**verdict_credit(bout - v, v - normale), "raison": f"{_signe(bout - v, 1, NB + 'pt')} en scénario"}]
    if cle in ("ancien", "neuf"):
        b = comp["ancien"]["bout"] if cle == "ancien" else comp["chantiers"]["fin"]
        quand = b["quand"] if cle == "ancien" else b["mois"]
        pcts = [b["pct"], b["pct"] if b.get("pct_oat") is None else b["pct_oat"]]
        prevu = f"{_signe(pcts[0], 0, NB + '%')} prévu"
        # Le second chemin est un SCÉNARIO : il ne se dit jamais « prévu ».
        raisons = [prevu, prevu if b.get("pct_oat") is None else f"{_signe(pcts[1], 0, NB + '%')} en scénario ({prevu})"]
        return [{**verdict(p, (v / normale - 1) * 100), "raison": f"{r}, {quand}"} for p, r in zip(pcts, raisons)]
    p = ffb.get(cle)
    if p is None:
        return [None, None]
    ecart = (v / normale - 1) * 100 if cle == "locaux" else v - normale
    return [{**verdict(p, ecart), "raison": f"{_signe(p, 1, NB + '%').replace(',0', '')} selon la FFB"}] * 2


def phrase_devant(lignes: list[dict], choix: int) -> str:
    """Le titre lit les derniers mois, les verdicts lisent la suite : le dire sous le titre.
    Vide si l'ancien ou le neuf n'a pas de verdict."""
    par = {l["cle"]: (l["verdict"] or [None, None])[choix] for l in lignes}
    a, n = par.get("ancien"), par.get("neuf")
    if not a or not n:
        return ""
    mots = {"En repli": "en repli", "Porteur": "porteurs", "En reprise": "en reprise", "Stable": "stables"}
    ancien = "porteur" if a["mot"] == "Porteur" else "stable" if a["mot"] == "Stable" else mots[a["mot"]]
    return ("Le titre dit les derniers mois. Les verdicts disent la suite\u00a0: "
            f"l'ancien {ancien}, les chantiers {mots[n['mot']]}.")


def construire(cadrans: dict, comparaisons: dict, macro: dict, locaux: dict) -> dict:
    A, C = comparaisons.get("ancien"), comparaisons.get("chantiers")
    series = {
        "credit": _serie((r["date"], r["value"]) for r in macro["rates"]["rows"]
                         if r["series"].startswith("Taux Cr") and r["value"] is not None),
        "ancien": _serie((d, v / 1000) for d, v in A["historique"]) if A else {},
        "neuf": _serie((d, v / 1000) for d, v in C["historique"]) if C else {},
        "locaux": _serie((r["date"], r["value"]) for r in locaux["construction"]["rows"]["SurfaceChantiers"]
                         if r["series"].startswith("Locaux") and r["value"] is not None),
        "renovation": _serie((r["date"], r["value"]) for r in macro["renovation"][0]["rows"]
                             if r["value"] is not None),
    }
    projete = ((macro.get("cartes") or {}).get("courbe") or {}).get("projete") or []
    # Sans prévision du Baromètre, le verdict lit celle de la FFB et le dit.
    ffb = {m["cle"]: m["evolution_pct"] for r in (C or {}).get("reperes", []) for m in r.get("marches", []) if m.get("cle")}
    lignes = []
    for c in cadrans["cadrans"]:
        cle, serie = c["cle"], series.get(c["cle"])
        if not serie:
            continue
        debut, v = mensuelle(serie)
        prevision = (_credit(projete, v[-1]) if cle == "credit" else _ancien(A) if cle == "ancien"
                     else _chantiers(C) if cle == "neuf" else None)
        lignes.append({"cle": cle, "nom": c["nom"], "lien": c["lien"], "unite": c["note"],
                       "debut": debut, "v": v, "normale": c["normale"], "prevision": prevision,
                       "verdict": _verdicts(cle, v, c["normale"], comparaisons, _credit(projete, v[-1]), ffb),
                       "suite": [_insecable(t) for t in _suite(cle, c, comparaisons)],
                       "autres": [{k: r[k] for k in ("court", "url", "texte")} for r in c.get("autres") or []]
                                 if cle != "credit" else _autres_credit(macro.get("autres_taux"))})
    credit = next((c for c in cadrans["cadrans"] if c["cle"] == "credit"), None)
    return {"lignes": lignes, "devant": [phrase_devant(lignes, 0), phrase_devant(lignes, 1)],
            # Les deux chemins de crédit ne se proposent que s'il y en a deux.
            "choix": [f"Reste à {credit['valeur']}".replace(" %", f"{NB}%"), "Suit les taux de marché"]
                     if credit and credit.get("projection") else None}
