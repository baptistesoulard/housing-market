"""Mesure : fondu Holt-Winters vers le modèle publié (2026-12-16, journal 06).

Question : la moyenne modèle + Holt-Winters gagne jusqu'à 12 mois et perd à 13-18 ; un poids
de Holt-Winters qui s'éteint avec l'horizon garde-t-il le gain sans la perte ?

Poids de Holt-Winters à l'horizon h : `W_MAX * max(0, 1 - (h-1)/L)`. `L = None` : poids
constant (la moyenne 50/50 du banc d'essai). Protocole de `tsfm_benchmark` : millésimes
rétro depuis 2009, horizons 1-18, cible = cumul 12 mois, troncature au millésime.

ATTENTION : la longueur L a été choisie APRÈS avoir vu les résultats complets. Pour ne pas
juger la copie sur ce qui l'a inspirée, le script découpe les millésimes en deux moitiés et
imprime les deux : un fondu qui ne tient que sur l'une n'est pas un résultat.

    python bench/mesure_fondu_hw.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tsfm_benchmark as b  # noqa: E402

W_MAX = 0.5
LONGUEURS = [None, 18, 12, 9, 6]
COUPURE = "2017-01-01"


def poids(h: np.ndarray, longueur: int | None) -> np.ndarray:
    if longueur is None:
        return np.full(h.shape, W_MAX, dtype=float)
    return W_MAX * np.clip(1 - (h - 1) / longueur, 0, None)


def blocs(df: pd.DataFrame) -> list[float]:
    par_h = df.groupby("horizon")["ape"].mean()
    return [round(float(par_h.loc[lo:hi].mean()), 2) for _, lo, hi in b.BLOCS]


def main() -> None:
    d = b.charger()
    hw = pd.DataFrame(b.hw_flux(d)).rename(columns={"predicted": "hw"})
    m = d["retro"][["data_vintage", "target_month", "horizon", "predicted", "naive"]]
    j = m.merge(hw[["data_vintage", "horizon", "hw"]], on=["data_vintage", "horizon"])
    j["realise"] = pd.to_datetime(j["target_month"]).map(d["tx12"].dropna())
    j = j[j["realise"].notna()].copy()
    h = j["horizon"].to_numpy()
    cadres = {"tous": j, f"< {COUPURE[:4]}": j[j["data_vintage"] < COUPURE],
              f">= {COUPURE[:4]}": j[j["data_vintage"] >= COUPURE]}
    for nom, g in cadres.items():
        print(f"\n== millésimes {nom} ({g['data_vintage'].nunique()}) — MAPE 1-3 / 4-6 / 7-12 / 13-18")
        gh = g["horizon"].to_numpy()
        ape = lambda p: (p - g["realise"]).abs() / g["realise"] * 100  # noqa: E731
        base = blocs(g.assign(ape=ape(g["predicted"])))
        print(f"{'modèle publié':<28}{base}")
        print(f"{'naïve':<28}{blocs(g.assign(ape=ape(g['naive'])))}")
        print(f"{'Holt-Winters seul':<28}{blocs(g.assign(ape=ape(g['hw'])))}")
        for L in LONGUEURS:
            w = poids(gh, L)
            p = (1 - w) * g["predicted"] + w * g["hw"]
            bl = blocs(g.assign(ape=ape(p)))
            gain = [f"{1 - x / y:+.0%}" for x, y in zip(bl, base)]
            lab = "50/50 constant" if L is None else f"fondu 0,5 -> 0 sur {L} mois"
            print(f"{lab:<28}{bl}  vs modèle {gain}")


if __name__ == "__main__":
    main()
