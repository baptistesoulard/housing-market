"""Mesure : le recalage doit-il s'éteindre moins vite quand l'écart au modèle dure ?

Point 2 de l'audit du 2026-12-07. Le recalage (écart entre le marché et l'équation au
dernier mois de ventes) s'éteint linéairement en `FADE_MONTHS` = 9 mois. En 2025-26, le
marché s'est tenu au-dessus de l'équation plus d'un an d'affilée, et les prévisions ont
annoncé une baisse qui n'est pas venue. Hypothèse : un écart qui dure se résorbe plus
lentement. Variantes, toutes jugées contre le modèle publié sur les mêmes millésimes :

* `duree` — l'extinction dure autant de mois que l'écart a duré, jamais moins de 9
  (aucun paramètre nouveau : jugée par la porte des corrections sans paramètre) ;
* `long18` — extinction en 18 mois si l'écart a le même signe depuis 12 mois ou plus
  (deux paramètres : jugée par la porte des prédicteurs) ;
* `plein` — recalage constant sur tout l'horizon dans le même cas (un paramètre, idem).

La durée de l'écart se lit sur les résidus de l'ajustement DU MILLÉSIME
(`engine._ecart_depuis`), jamais sur ceux d'un ajustement ultérieur.

    python bench/mesure_persistance.py
"""
from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
os.chdir(RACINE)

import forecast as fc                                                    # noqa: E402
import forecast_archive as fa                                            # noqa: E402
import queries as q                                                      # noqa: E402
from api import engine                                                   # noqa: E402
from data_manager import DataManager                                     # noqa: E402

SEUIL_MOIS = 12
VARIANTES = ["publie", "duree", "long18", "plein"]


def main():
    con = q.open_warehouse()
    macro = DataManager().read_frames()[2]
    tx12 = q.transactions_run_rate(con)
    band = fa.read_band()
    dates = pd.to_datetime(macro["Date"])
    rows, durees = [], {}
    for v in fa.monthly_vintages(tx12, fa.BACKFILL_START):
        m = macro[dates <= v]
        t = tx12[tx12.index <= v].dropna()
        if t.empty or len(m) < 60:
            continue
        lags = fc.search_tx_lags(m, t, split=fa.FORECAST_SPLIT)
        model = fc.fit_tx_model(m, t, split=fa.FORECAST_SPLIT, **lags)
        sigma = float(model["backtest"].get("rmse", model["rmse"]))
        a = fc.anchor_of(model, t, macro=m, lags=lags)
        t0 = t.index.max()
        debut = engine._ecart_depuis(model, t0, a)
        duree = 0 if debut is None else (
            (t0.year - pd.Timestamp(debut).year) * 12 + t0.month - pd.Timestamp(debut).month + 1)
        durees[v] = duree
        long = duree >= SEUIL_MOIS
        fades = {"publie": fc.FADE_MONTHS,
                 "duree": max(fc.FADE_MONTHS, duree),
                 "long18": 18 if long else fc.FADE_MONTHS,
                 "plein": 10_000 if long else fc.FADE_MONTHS}
        for nom, fade in fades.items():
            chemin = fc.forecast_path(m, t, lags, model["beta"], sigma, anchor=a,
                                      fade_months=fade, band=band)
            if chemin is None or chemin.empty:
                continue
            rows.extend({"variante": nom, "vintage": v, "h": h, "target": r.Date,
                         "pred": r.pred, "naive": float(t.iloc[-1]), "long": long}
                        for h, r in enumerate(chemin.itertuples(), start=1))
    df = pd.DataFrame(rows)
    obs = tx12.dropna()
    df["real"] = pd.to_datetime(df["target"]).map(obs)
    df = df.dropna(subset=["real"])
    df["ape"] = (df["pred"] - df["real"]).abs() / df["real"] * 100
    df["sens"] = np.sign(df["pred"] - df["naive"]) == np.sign(df["real"] - df["naive"])
    df["bloc"] = pd.cut(df["h"], [0, 3, 6, 12, 18], labels=["1-3", "4-6", "7-12", "13-18"])

    longs = sorted(v for v, d in durees.items() if d >= SEUIL_MOIS)
    for titre, sous in (("Tous les millésimes", df),
                        (f"Millésimes où l'écart dure depuis {SEUIL_MOIS} mois ou plus "
                         f"({len(longs)})", df[df["long"]])):
        print(f"\n=== {titre} — {sous['vintage'].nunique()} millésimes ===")
        tab = sous.groupby(["variante", "bloc"], observed=True).agg(
            mape=("ape", "mean"), sens=("sens", "mean")).unstack("bloc")
        ref = tab.loc["publie", "mape"]
        for var in VARIANTES:
            mp, se = tab.loc[var, "mape"], tab.loc[var, "sens"]
            gain = (1 - mp / ref) * 100
            print(f"{var:8s} " + "  ".join(
                f"{b}: {mp[b]:.2f} ({gain[b]:+.1f} %) sens {se[b] * 100:.1f} %"
                for b in mp.index))
    print("\nDurée de l'écart (mois) aux millésimes longs :")
    print(", ".join(f"{v:%Y-%m}={durees[v]}" for v in longs))


if __name__ == "__main__":
    main()
