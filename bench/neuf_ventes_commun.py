"""Données communes des bancs « ventes de logements neufs » (ECLN brut, nouvelle construction).

Série longue : ECLN, ventes aux particuliers, données TRIMESTRIELLES BRUTES, « Nouvelle
construction », 1995-T1 → (dido, fichier 6a038126-…). Le fichier CVS-CJO que le site publie
ne commence qu'en 2017 (39 trimestres : trop court pour estimer quoi que ce soit). La
nouvelle construction est ~88 % des réservations (le reste : construction sur existant).
Le banc travaille en CROISSANCE, donc sans échelle : le résultat s'applique à la série du site.
"""
import io
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

RACINE = Path(__file__).resolve().parent.parent
URL = ("https://data.statistiques.developpement-durable.gouv.fr/dido/api/v1/datafiles/"
       "6a038126-312a-4974-b5a6-c5a1394b4267/csv")
CACHE = Path(__file__).resolve().parent / "results" / "ecln_brut.csv"


def ecln_brut():
    if not CACHE.exists():
        CACHE.parent.mkdir(exist_ok=True)
        CACHE.write_bytes(urllib.request.urlopen(URL, timeout=120).read())
    d = pd.read_csv(CACHE, sep=";")
    x = d[(d.NATURE_PROJET == "Nouvelle construction") & (d.TYPE_LGT == "Tous logements")].copy()
    x["Date"] = [pd.Timestamp(int(t[:4]), (int(t[-1]) - 1) * 3 + 1, 1) for t in x.TRIMESTRE]
    return x.set_index("Date").sort_index()


def charger():
    x = ecln_brut()
    q, mev = x["RESA"].astype(float), x["MEV"].astype(float)
    m = pd.read_csv(RACINE / "data" / "macro.csv", parse_dates=["Date"]).set_index("Date").sort_index()
    m["Taux_Chomage_BIT"] = m["Taux_Chomage_BIT"].interpolate(limit_area="inside")
    mq = m.resample("QS").mean(numeric_only=True)
    s = pd.read_csv(RACINE / "data" / "sitadel.csv", parse_dates=["Date"])
    s = s[(s.Region == "France") & (s.Department == "France")]
    mq["permis_c4"] = s.groupby("Date").Permis.sum().resample("QS").sum().rolling(4).sum()
    mq["mev_c4"] = mev.rolling(4).sum()
    return q, mev, x, mq
