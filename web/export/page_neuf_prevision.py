"""Prévision des ventes de logements neufs (section de la page Neuf) — `neuf_prevision.json`.

Dérivé hors compteur « n/9 » (comme `synthese_cadrans.json`) : il lit une source qui n'est pas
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


def construire_chantiers(frames: dict) -> dict | None:
    """La prévision des mises en chantier de logements (même forme que `construire`).

    Le cumul 4T de la série du site (SIT@DEL, CVS-CJO) est LA série modélisée : pas de
    changement d'échelle. Les ventes (ECLN brut) n'entrent que comme variation."""
    if not os.path.exists(fn.CHEMIN_NC):
        return None
    chant = fn.charger_chantiers()
    ventes = fn.charger_nc()["Reservations"]
    base = fn.construire(chant, fn.oat_trimestrielle(), fn.cumul4(chant),
                         cols=fn.COLS_CHANTIERS, ventes=ventes)
    if base is None:
        return None
    fin = base["prevision"][-1]
    pic = max(base["prevision"], key=lambda p: p["pred"])
    base["titre"] = redaction_neuf.titre_prevision_chantiers(
        base["dernier"]["valeur"], fin["pred"], _fin_de_trimestre(fin["date"]),
        _fin_de_trimestre(base["dernier"]["date"]),
        pic=(pic["pred"], _fin_de_trimestre(pic["date"])))
    base["moteur"] = redaction_neuf.phrase_moteur_chantiers(
        base["croissance_ventes_2t"], base["variation_oat"], trimestre_annee(base["vintage"]))
    base["dernier_mois"] = _dernier_mois(frames, base["dernier"]["date"])
    base["fin_label"] = _fin_de_trimestre(fin["date"])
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
    base["fin_label"] = _fin_de_trimestre(fin["date"])
    base["source"] = "ECLN (SDES), réservations aux particuliers, nouvelle construction, données brutes ; calcul du site"
    base["ventes_longues"] = ventes_longues(frames)
    return base
