"""Mesure ponctuelle (revue du 2026-12-06) : un modèle sur les FLUX mensuels, cumulés
ensuite, plutôt que sur le NIVEAU du cumul de 12 mois.

Le modèle publié régresse le niveau d'un cumul de 12 mois sur des séries macro : des
résidus très autocorrélés, et une mécanique ignorée — le cumul du mois suivant vaut le
cumul actuel, plus le mois qui entre, moins le mois qui sort, déjà observé. Variante :

    log flux(t) − log flux(t−12) = a + Σ b_k · [x_k(t−lag_k) − x_k(t−12−lag_k)]

mêmes trois prédicteurs, mêmes décalages que le modèle publié au même millésime (lus dans
l'archive rétro, pour ne pas refaire la recherche), mêmes conventions (fenêtre extensible,
prédicteurs reportés à plat). Le flux prévu est reconstruit mois par mois sur les flux
observés ou déjà prévus d'un an plus tôt, puis cumulé sur 12 mois. Jugé contre le modèle
publié (lignes `retro` de l'archive), même réalisé, mêmes plages.

    python bench/mesure_flux.py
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
from data_manager import DataManager                                     # noqa: E402

COLS = list(zip(fc.TX_PREDICTORS, ("lag_rate", "lag_intentions", "lag_unemployment")))


def main():
    con = q.open_warehouse()
    macro = DataManager().read_frames()[2]
    flux = q.monthly(con, "ventes_ancien", ["Transactions"]).set_index("Date")["Transactions"]
    flux.index = pd.to_datetime(flux.index)
    tx12 = q.transactions_run_rate(con).dropna()
    tx12.index = pd.to_datetime(tx12.index)
    retro = fa.read().query("kind == 'retro'").copy()
    lags_par_v = retro.groupby("data_vintage")[[c for _, c in COLS]].first()
    dates = pd.to_datetime(macro["Date"])
    rows = []
    for v_str, lg in lags_par_v.iterrows():
        v = pd.Timestamp(v_str)
        m = fc._macro_indexed(macro[dates <= v])
        f = np.log(flux[flux.index <= v].dropna())
        X = pd.DataFrame({col: m[col].shift(int(lg[c])) - m[col].shift(int(lg[c]) + 12)
                          for col, c in COLS})
        d = X.join((f - f.shift(12)).rename("g")).dropna()
        if len(d) < 60:
            continue
        beta, *_ = np.linalg.lstsq(np.column_stack([np.ones(len(d)), d[fc.TX_PREDICTORS].values]),
                                   d["g"].values, rcond=None)
        last_vals = {col: float(m[col].dropna().iloc[-1]) for col, _ in COLS}

        def x_at(col, t):
            val = m[col].get(t)
            return last_vals[col] if val is None or pd.isna(val) else float(val)

        niveaux = dict(np.exp(f).items())
        for h in range(1, 19):
            t = v + pd.DateOffset(months=h)
            dx = [x_at(col, t - pd.DateOffset(months=int(lg[c])))
                  - x_at(col, t - pd.DateOffset(months=int(lg[c]) + 12)) for col, c in COLS]
            g = beta[0] + float(np.dot(beta[1:], dx))
            niveaux[t] = niveaux[t - pd.DateOffset(months=12)] * np.exp(g)
            cumul = sum(niveaux[t - pd.DateOffset(months=k)] for k in range(12))
            rows.append({"data_vintage": v_str, "horizon": h,
                         "target_month": t.strftime("%Y-%m-%d"), "flux": cumul})
    df = pd.DataFrame(rows).merge(
        retro[["data_vintage", "horizon", "predicted", "naive"]], on=["data_vintage", "horizon"])
    df["real"] = pd.to_datetime(df["target_month"]).map(tx12)
    df = df.dropna(subset=["real"])
    df["bloc"] = pd.cut(df["horizon"], [0, 3, 6, 12, 18], labels=["1-3", "4-6", "7-12", "13-18"])
    out = []
    for nom, col in (("publié", "predicted"), ("flux", "flux"), ("naïve", "naive")):
        ape = (df[col] - df["real"]).abs() / df["real"] * 100
        sens = np.sign(df[col] - df["naive"]) == np.sign(df["real"] - df["naive"])
        t = pd.DataFrame({"ape": ape, "sens": sens, "bloc": df["bloc"]}).groupby(
            "bloc", observed=True).mean()
        out.append((nom, t))
    ref = out[0][1]["ape"]
    print(f"{df['data_vintage'].nunique()} millésimes")
    for nom, t in out:
        print(f"{nom:7s} " + "  ".join(
            f"{b}: {t.loc[b, 'ape']:.2f} ({(1 - t.loc[b, 'ape'] / ref[b]) * 100:+.1f} %)"
            + (f" sens {t.loc[b, 'sens'] * 100:.0f} %" if nom != "naïve" else "")
            for b in t.index))


if __name__ == "__main__":
    main()
