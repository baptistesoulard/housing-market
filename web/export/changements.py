"""Ce qui a changé d'une publication à l'autre — le journal daté de l'accueil et du flux RSS.

Un baromètre se lit à intervalles réguliers ; encore faut-il que le lecteur qui revient
voie ce qui a bougé depuis sa dernière visite, sans avoir à le reconstituer. Ce module
compare les payloads qui viennent d'être calculés à ceux qui sont sur le disque (la
publication précédente, telle que commitée) et en tire des lignes datées :

* une source publie un nouveau mois ;
* la projection des ventes change de sens ou d'au moins un point (jamais pour le seul
  glissement du mois visé), avec ce qui porte la révision ;
* une pastille de la Synthèse change de couleur.

Le journal (`changements.json`) est lu par l'accueil (section « Ce qui a changé récemment », ancre `#revenir`) et par
`scripts/postbuild.mjs`, qui en écrit le flux RSS (`/flux.xml`). Il ne s'écrit que s'il
y a quelque chose à dire : une semaine sans nouveauté ne produit ni ligne ni diff.

Hors du compteur « n/9 » de web_export.py, comme les pages départementales : ce n'est pas
le calcul d'une page mais l'historique de leurs différences.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone

from commun import milliers

#: Nombre d'entrées datées conservées (une par publication qui a changé quelque chose).
GARDER = 30

#: « neutre » et non « stable » : le pilier du neuf l'est aussi quand les chantiers montent
#: sans les permis, et « chantiers en hausse (→ stable) » se contredisait.
_PASTILLE = {"up": "vent favorable", "flat": "neutre", "down": "vent contraire"}


def _fraicheur(synth: dict | None) -> dict:
    """{ce que la source compte: dernier point publié}, depuis « libellé : valeur »."""
    out = {}
    for ligne in (synth or {}).get("freshness") or []:
        libelle, _, valeur = ligne.partition(" : ")
        out[libelle] = valeur
    return out


def _mouvement(v: dict) -> str:
    ampleur = f"{abs(v['change_pct']):.0f} %".replace(".", ",")
    return {"hausse": f"en hausse d'environ {ampleur}",
            "baisse": f"en recul d'environ {ampleur}",
            "stable": "à peu près stables"}.get(v.get("direction"), "sans direction nette")


#: Écart minimal, en points de pourcentage, pour qu'une révision de la projection soit
#: publiée. Revue du 2026-12-06 : le journal publiait des mouvements de quelques dixièmes
#: (7 → 8 % par simple arrondi) et même un glissement du seul mois visé, qui avance
#: mécaniquement d'un mois chaque mois. Pour une équipe qui suit le flux, c'était du bruit.
SEUIL_POINTS = 1.0

#: Sous ce nombre de ventes, une composante de la révision n'est pas citée comme moteur.
SEUIL_MOTEUR = 2_000


def _revision_publiable(avant: dict | None, apres: dict | None) -> bool:
    """Changement de sens, ou d'au moins SEUIL_POINTS — jamais le seul mois visé."""
    if not apres:
        return False
    if not avant:
        return True
    if avant.get("direction") != apres.get("direction"):
        return True
    return abs((apres.get("change_pct") or 0) - (avant.get("change_pct") or 0)) >= SEUIL_POINTS


def _moteur(avant: dict | None, apres: dict | None) -> str | None:
    """Ce qui porte la révision, en ventes, lu dans la décomposition (`verdict.pourquoi`).

    Trois candidats : chaque indicateur (variation de son effet), le point de départ (un
    nouveau mois de ventes publié) et le rapprochement du marché vers ce qu'expliquent les
    indicateurs (`resorption`). On cite le plus gros, s'il dépasse SEUIL_MOTEUR."""
    pa, pb = (avant or {}).get("pourquoi"), (apres or {}).get("pourquoi")
    if not pa or not pb:
        return None
    candidats = []
    effets_avant = {e["cle"]: e for e in pa.get("entrees") or []}
    for e in pb.get("entrees") or []:
        if e["cle"] in effets_avant:
            candidats.append((e["label"], (e.get("effet") or 0)
                              - (effets_avant[e["cle"]].get("effet") or 0)))
    depart_a = (pa.get("depuis") or {}).get("valeur")
    depart_b = (pb.get("depuis") or {}).get("valeur")
    if depart_a is not None and depart_b is not None:
        candidats.append(("le dernier mois de ventes publié", depart_b - depart_a))
    if pa.get("resorption") is not None and pb.get("resorption") is not None:
        candidats.append(("le rapprochement vers ce qu'expliquent les indicateurs",
                          pb["resorption"] - pa["resorption"]))
    if not candidats:
        return None
    label, delta = max(candidats, key=lambda c: abs(c[1]))
    if abs(delta) < SEUIL_MOTEUR:
        return None
    return f"{label} : {'+' if delta > 0 else '−'}{milliers(round(abs(delta), -3))} ventes à l'horizon"


def _phrase_verdict(v: dict) -> str:
    return (f"ventes de logements anciens projetées {_mouvement(v)} d'ici "
            f"{v['target_month']}")


def evenements(avant_synth: dict | None, apres_synth: dict,
               avant_prev: dict | None, apres_prev: dict) -> list[str]:
    """Les lignes à publier pour cette publication — vide si rien n'a bougé.

    Sans publication précédente (premier passage), une ligne d'état tient lieu de point
    de départ : elle dit ce qui est en vigueur, pas ce qui a changé, et le dit."""
    v_apres = (apres_prev or {}).get("verdict")
    if avant_synth is None:
        etat = "Ouverture de ce journal. Derniers mois publiés — " + " · ".join(
            f"{k} : {v}" for k, v in _fraicheur(apres_synth).items()) + "."
        lignes = [etat]
        if v_apres:
            lignes.append(f"Prévision en vigueur : {_phrase_verdict(v_apres)}.")
        return lignes

    lignes = []
    avant_f, apres_f = _fraicheur(avant_synth), _fraicheur(apres_synth)
    for libelle, valeur in apres_f.items():
        if libelle in avant_f and avant_f[libelle] != valeur:
            lignes.append(f"Nouvelles données — {libelle} : {valeur}.")

    v_avant = (avant_prev or {}).get("verdict")
    if _revision_publiable(v_avant, v_apres):
        phrase = f"Prévision mise à jour : {_phrase_verdict(v_apres)}"
        if v_avant:
            phrase += f" (contre {_mouvement(v_avant)} d'ici {v_avant['target_month']} jusqu'ici)"
        moteur = _moteur(v_avant, v_apres)
        if moteur:
            phrase += f" ; principal moteur, {moteur}"
        lignes.append(phrase + ".")

    avant_p = {p["key"]: p for p in (avant_synth.get("pillars") or [])}
    for p in apres_synth.get("pillars") or []:
        a = avant_p.get(p["key"])
        if a and a.get("status") != p.get("status"):
            lignes.append(f"{p['label']} : {p['word']} "
                          f"({_PASTILLE.get(a['status'], '?')} → {_PASTILLE.get(p['status'], '?')}).")
    return lignes


def lire(path: str) -> dict | None:
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def ajouter(journal: dict | None, lignes: list[str], jour: str) -> dict:
    """Le journal avec les lignes du jour en tête (fusionnées si le jour existe déjà)."""
    entrees = list((journal or {}).get("entrees") or [])
    if lignes:
        if entrees and entrees[0]["date"] == jour:
            deja = entrees[0]["items"]
            entrees[0] = {"date": jour, "items": deja + [l for l in lignes if l not in deja]}
        else:
            entrees.insert(0, {"date": jour, "items": lignes})
    return {"entrees": entrees[:GARDER]}


def aujourd_hui() -> str:
    return datetime.now(timezone.utc).date().isoformat()
