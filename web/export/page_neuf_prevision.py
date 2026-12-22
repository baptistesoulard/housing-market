"""Prévision des ventes de logements neufs (section de la page Neuf) — `neuf_prevision.json`.

Dérivé hors compteur « n/8 » (comme `synthese_cadrans.json`) : il lit une source qui n'est pas
dans le tuple des frames (ECLN brut, nouvelle construction, 1995-) et n'est PAS un des neuf
constructeurs nationaux. Le modèle est dans `forecast_neuf.py` (journal 06, 2026-12-16).

Rend None, et n'écrit rien, quand le modèle ne peut pas être estimé ou que la source manque :
la page n'affiche alors pas la section (jamais de chiffre à moitié vrai).
"""
from __future__ import annotations

import os
import sys

import pandas as pd

from commun import mois_annee, trimestre_annee
from page_marches import reservations_totales
import redaction_comparaisons
import redaction_neuf

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import forecast_neuf as fn  # noqa: E402


def _fin_de_trimestre(date) -> str:
    """« fin septembre 2027 » pour le trimestre qui commence le 2027-07-01."""
    return "fin " + mois_annee(pd.Timestamp(date) + pd.DateOffset(months=2))


def _dernier_mois(frames: dict, trimestre) -> str | None:
    """Le cumul 12 mois du dernier mois SIT@DEL, s'il dépasse le trimestre de départ."""
    sit = frames.get("sitadel")
    if sit is None or sit.empty:
        return None
    m = sit.groupby("Date")["MisesEnChantier"].sum().sort_index()
    if pd.Timestamp(m.index[-1]) <= pd.Timestamp(trimestre) + pd.DateOffset(months=2):
        return None
    return redaction_neuf.phrase_dernier_mois(float(m.iloc[-12:].sum()), mois_annee(m.index[-1]))


def rythme_mensuel(trimestres: pd.Series, prevision: list[dict]) -> list[dict]:
    """Les logements commencés PAR MOIS (moyenne du trimestre) : réalisé, puis ce qu'implique la
    prévision. Le modèle prévoit un cumul de quatre trimestres ; le trimestre qui entre est le
    cumul prévu moins le précédent, plus le trimestre qui sort (question de Baptiste,
    2026-12-22 : pourquoi un plateau sur douze mois quand les mois ralentissent)."""
    q = {d: float(v) for d, v in trimestres.dropna().items()}
    dernier = max(q)
    cumul = sum(q[dernier - pd.DateOffset(months=3 * i)] for i in range(4))
    out = [{"date": d.strftime("%Y-%m-%d"), "v": v / 3, "prevu": False} for d, v in sorted(q.items())]
    for p in prevision:
        d = pd.Timestamp(p["date"])
        q[d] = p["pred"] - cumul + q[d - pd.DateOffset(years=1)]
        cumul = p["pred"]
        out.append({"date": p["date"], "v": q[d] / 3, "prevu": True})
    return out


def _oat_recente(base: dict, frames: dict) -> str:
    """La phrase sur l'OAT publiée depuis le trimestre de départ, ou une chaîne vide."""
    s = base.get("sensibilite_oat")
    macro = frames.get("macro")
    if not s or macro is None or "OAT_10ans" not in macro:
        return ""
    fin = base["prevision"][-1]
    d = macro.dropna(subset=["OAT_10ans"])["Date"]
    mois = [mois_annee(m) for m in sorted(d[d >= pd.Timestamp(s["trimestre"])])]
    noms = [m.rsplit(" ", 1)[0] for m in mois[:-1]] + mois[-1:]
    liste = " et ".join([", ".join(noms[:-1]), noms[-1]]) if len(noms) > 1 else noms[0]
    return redaction_neuf.phrase_oat_recente(s["variation"], s["ecart"], fin["pred"], s["pred"], liste,
                                             _fin_de_trimestre(fin["date"]))


def construire_chantiers(frames: dict) -> dict | None:
    """La prévision des mises en chantier de logements (même forme que `construire`).

    Le cumul 4T de la série du site (SIT@DEL, CVS-CJO) est LA série modélisée : pas de
    changement d'échelle. Les ventes (ECLN brut) n'entrent que comme variation."""
    if not os.path.exists(fn.CHEMIN_NC):
        return None
    chant = fn.charger_chantiers()
    ventes = fn.charger_nc()["Reservations"]
    base = fn.construire(chant, fn.oat_trimestrielle(), fn.cumul4(chant),
                         cols=fn.COLS_CHANTIERS, ventes=ventes,
                         horizon=fn.horizon_chantiers(chant.index.max()))
    if base is None:
        return None
    for p in base["prevision"]:     # le trimestre est daté de son début, le cumul finit deux mois après
        p["date_fin"] = (pd.Timestamp(p["date"]) + pd.DateOffset(months=2)).strftime("%Y-%m-%d")
    fin = base["prevision"][-1]
    pic = max(base["prevision"], key=lambda p: p["pred"])
    base["titre"] = redaction_neuf.titre_prevision_chantiers(
        base["dernier"]["valeur"], fin["pred"], _fin_de_trimestre(fin["date"]),
        _fin_de_trimestre(base["dernier"]["date"]),
        pic=(pic["pred"], _fin_de_trimestre(pic["date"])))
    base["moteur"] = redaction_neuf.phrase_moteur_chantiers(
        base["croissance_ventes_2t"], base["variation_oat"], trimestre_annee(base["vintage"]))
    base["oat_recente"] = _oat_recente(base, frames)
    base["dernier_mois"] = _dernier_mois(frames, base["dernier"]["date"])
    base["fin_label"] = _fin_de_trimestre(fin["date"])
    base["mensuel"] = rythme_mensuel(chant, base["prevision"])
    depart = [m for m in base["mensuel"] if not m["prevu"]][-1]
    arrivee = base["mensuel"][-1]
    base["phrase_mensuel"] = redaction_comparaisons.phrase_mensuel(
        depart["v"], arrivee["v"], trimestre_annee(depart["date"]), trimestre_annee(arrivee["date"]),
        cumul_tient=fin["pred"] >= base["dernier"]["valeur"] * 0.98)
    base["source"] = "SIT@DEL (SDES), séries CVS-CJO ; ECLN (SDES) ; calcul du site"
    return base


def ventes_longues(frames: dict) -> dict | None:
    """Les ventes de logements neufs sur quatre trimestres, pour le graphique sous celui des
    chantiers : les particuliers (nouvelle construction, ECLN brut, depuis 1995) et, depuis 2018,
    tous les acquéreurs (particuliers + bailleurs sociaux + institutionnels, série CVS du site).
    Deux séries de natures différentes : la page le dit."""
    if not os.path.exists(fn.CHEMIN_NC):
        return None
    ecln = frames.get("ecln")
    if ecln is None or ecln.empty:
        return None
    e = ecln.dropna(subset=["Reservations", "Resa_Sociaux", "Resa_Institutionnels"]) \
        .sort_values("Date").set_index("Date")
    tous = fn.cumul4(reservations_totales(e)) if len(e) >= 4 else pd.Series(dtype=float)
    part = fn.cumul4(fn.charger_nc()["Reservations"].dropna())
    fmt = lambda s: [{"date": d.strftime("%Y-%m-%d"), "value": float(v)} for d, v in s.items()]
    return {"particuliers": fmt(part[part.index >= "2001-01-01"]), "tous": fmt(tous)}


def construire(frames: dict) -> dict | None:
    if not os.path.exists(fn.CHEMIN_NC):
        return None
    # UNE seule série de ventes aux particuliers sur la page : celle du modèle, de son archive
    # et du graphique long (nouvelle construction, brut). Appliquer la croissance à la série
    # CVS du site affichait un second niveau, plus haut, pour la même chose (audit, 2026-12-22).
    resa_nc = fn.charger_nc()["Reservations"]
    base = fn.construire(resa_nc, fn.oat_trimestrielle(), fn.cumul4(resa_nc.dropna()))
    if base is None:
        return None
    fin = base["prevision"][-1]
    base["titre"] = redaction_neuf.titre_prevision(base["dernier"]["valeur"], fin["pred"],
                                                   _fin_de_trimestre(fin["date"]))
    base["moteur"] = redaction_neuf.phrase_moteur(
        base["variation_oat"], trimestre=trimestre_annee(base["vintage"]))
    base["oat_recente"] = _oat_recente(base, frames)
    base["fin_label"] = _fin_de_trimestre(fin["date"])
    base["source"] = "ECLN (SDES), réservations aux particuliers, nouvelle construction, données brutes ; calcul du site"
    base["ventes_longues"] = ventes_longues(frames)
    return base
