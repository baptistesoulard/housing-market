"""Mesures E2-E3 de l'audit « onglets marché vus par un industriel » (2026-12-11) : ce qui,
dans les séries du site, précède l'activité des fabricants de matériaux. Lancée à la main ;
résultats au journal 05. Aucune publication sans maquette validée.

Cible : l'indice de production industrielle de l'INSEE, division NAF 23 (autres produits
minéraux non métalliques : ciment, béton, plâtre, terre cuite, verre), CVS-CJO, base 2021,
idbank 010767862. Relevé le 2026-12-11 sur bdm.insee.fr (le conteneur cloud ne joint pas
l'INSEE) : `bench/results/ipi_naf23.csv`, 322 mois de 2000-01 à 2026-10, somme de contrôle
33 762,13.

Tout se compare en ÉVOLUTION SUR UN AN de moyennes sur 3 mois (jamais en niveau : deux
séries en tendance se ressemblent toujours). Le décalage est choisi sur 2003-2016 et jugé
sur 2017-2026, la crise sanitaire (mars 2020 - juin 2021) retirée des deux, comme
« Confronter vos ventes ».

    python bench/mesure_materiaux.py
"""
from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
os.chdir(RACINE)

import queries as q                                                      # noqa: E402
from housing_data.schema import LOCAUX_DESTINATIONS                     # noqa: E402

FIN_CHOIX = "2016-12-01"
COVID = ("2020-03-01", "2021-06-01")
LAGS = range(0, 19)


def yoy(s):
    s3 = s.rolling(3).mean()
    return (s3 / s3.shift(12) - 1) * 100


def serie(con, sql):
    f = q.frame(con, sql)
    f["Date"] = pd.to_datetime(f["Date"])
    return f.set_index("Date").iloc[:, 0].astype(float)


def r2(x, y):
    d = pd.concat([x, y], axis=1, sort=True).dropna()
    d = d[~((d.index >= COVID[0]) & (d.index <= COVID[1]))]
    if len(d) < 24:
        return np.nan, 0
    return float(np.corrcoef(d.iloc[:, 0], d.iloc[:, 1])[0, 1] ** 2), len(d)


def juger(nom, x, cible):
    """Décalage choisi sur la première période, R² jugé sur la seconde."""
    best = max(LAGS, key=lambda k: np.nan_to_num(
        r2(x.shift(k)[:FIN_CHOIX], cible[:FIN_CHOIX])[0], nan=-1))
    r_in, _ = r2(x.shift(best)[:FIN_CHOIX], cible[:FIN_CHOIX])
    r_out, n = r2(x.shift(best)[FIN_CHOIX:], cible[FIN_CHOIX:])
    # sens : même signe de l'évolution sur un an, période jugée
    d = pd.concat([x.shift(best), cible], axis=1, sort=True)[FIN_CHOIX:].dropna()
    d = d[~((d.index >= COVID[0]) & (d.index <= COVID[1]))]
    sens = float((np.sign(d.iloc[:, 0]) == np.sign(d.iloc[:, 1])).mean() * 100)
    print(f"{nom:52s} décalage {best:2d} mois · R² choix {r_in:.2f} · R² jugé {r_out:.2f} "
          f"· même sens {sens:.0f} % (n={n})")
    return best, r_out


def main():
    con = q.open_warehouse()
    ipi = pd.read_csv("bench/results/ipi_naf23.csv", parse_dates=["Date"]).set_index("Date")["IPI_NAF23"]
    cible = yoy(ipi)
    log_m2 = serie(con, "SELECT Date, SUM(SurfaceChantiers) v FROM sitadel GROUP BY Date ORDER BY Date")
    log_perm = serie(con, "SELECT Date, SUM(SurfacePermis) v FROM sitadel GROUP BY Date ORDER BY Date")
    dest = ", ".join(f"'{t}'" for t in LOCAUX_DESTINATIONS)
    loc_m2 = serie(con, f"SELECT Date, SUM(SurfaceChantiers) v FROM locaux WHERE Niveau = 'Destination' "
                        f"AND Type IN ({dest}) GROUP BY Date ORDER BY Date")
    ventes = q.transactions_run_rate(con)
    ventes.index = pd.to_datetime(ventes.index)
    reno = q.macro_frame(con, "Reno_Activite_Batiment", "v")
    reno = reno.assign(Date=pd.to_datetime(reno["Date"])).set_index("Date")["v"]

    print("=== E2 : ce qui précède la production de matériaux (IPI NAF 23, évolution sur un an) ===")
    juger("m² de logements commencés (mois)", yoy(log_m2), cible)
    juger("m² de logements autorisés (mois)", yoy(log_perm), cible)
    juger("m² de locaux commencés, cumul 12 mois", yoy(loc_m2.rolling(12).sum()), cible)
    for duree in (6, 9, 12, 15, 18, 24):
        engage = (log_m2 + loc_m2).rolling(duree).sum()
        juger(f"activité engagée : logements + locaux étalés sur {duree} mois", yoy(engage), cible)
    juger("ventes de logements anciens, cumul 12 mois", yoy(ventes), cible)

    print("\n=== E3 : des ventes anciennes au second œuvre ===")
    rn = reno.rolling(3).mean()
    juger("ventes anciennes → solde d'activité du second œuvre", yoy(ventes), rn)
    juger("m² de logements commencés → second œuvre", yoy(log_m2), rn)
    print("\nDernier point IPI :", f"{ipi.index[-1]:%Y-%m}", f"{ipi.iloc[-1]:.2f}",
          f"· sur un an (moy. 3 mois) {cible.iloc[-1]:+.1f} %")


if __name__ == "__main__":
    main()
