"""Mesure, sur la rétro-simulation publiée, de corrections du modèle qui n'ajoutent AUCUN
paramètre à l'étage 2. Lancée à la main (revue du 2026-12-06) ; résultats au journal 06.

Variantes, toutes jugées contre le modèle publié sur les mêmes millésimes :

* `recalage` — l'écart au marché mesuré au dernier mois de VENTES (indicateurs manquants
  reportés à plat, comme dans la projection), et non au dernier mois où les trois
  indicateurs sont publiés ;
* `etage1` — le taux de crédit des mois que l'OAT déjà publiée détermine (`rate_path`,
  étage 1 réajusté au millésime) remplace le report à plat dans l'étage 2 ;
* `recalage+etage1`.

`publie` désigne le modèle tel qu'il était publié le jour de la mesure : recalage au
dernier mois AJUSTÉ (`anchor_of` sans `macro`). Le recalage au dernier mois de ventes a été
adopté le soir même ; rejouer ce script compare donc l'ancienne mesure à la nouvelle.

Deux lectures : tous les millésimes, puis ceux où l'OAT a bougé de plus de 75 points de
base en six mois (les seuls où le report à plat du taux peut coûter cher).

    python bench/mesure_corrections.py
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

BLOCS = [(1, 3), (4, 6), (7, 12), (13, 18)]
CHOC_PB = 0.75


def ancre_dernier_mois(m_idx, t, lags, beta):
    """Écart au marché au dernier mois de ventes, entrées manquantes reportées à plat."""
    last_vals = {c: float(m_idx[c].dropna().iloc[-1]) for c in fc.TX_PREDICTORS}
    vals, _ = fc.inputs_at(m_idx, t.index.max(), lags, last_vals)
    return float(t.iloc[-1] - (beta[0] + np.dot(beta[1:], vals)))


def macro_avec_etage1(m):
    """Le macro du millésime, taux de crédit prolongé par l'étage 1 (`rate_path`)."""
    r1 = fc.fit_rate_model(m)
    chemin = fc.rate_path(m, r1["beta"], r1["lag"])
    if chemin.empty:
        return m
    ext = m.copy()
    ext["Date"] = pd.to_datetime(ext["Date"])
    ajout = pd.DataFrame({"Date": chemin["Date"]})
    ext = pd.concat([ext, ajout[~ajout["Date"].isin(ext["Date"])]], ignore_index=True)
    ext = ext.sort_values("Date").reset_index(drop=True)
    valeurs = chemin.set_index("Date")["taux"]
    masque = ext["Date"].isin(valeurs.index)
    ext.loc[masque, "Credit_Logement_Taux_Interet"] = ext.loc[masque, "Date"].map(valeurs)
    return ext


def lignes(variante, v, t, chemin):
    return [{"variante": variante, "vintage": v, "h": h, "target": row.Date,
             "pred": row.pred, "naive": float(t.iloc[-1])}
            for h, row in enumerate(chemin.itertuples(), start=1)]


def main():
    con = q.open_warehouse()
    macro = DataManager().read_frames()[2]
    tx12 = q.transactions_run_rate(con)
    band = fa.read_band()
    dates = pd.to_datetime(macro["Date"])
    oat = macro.assign(Date=dates).set_index("Date")[fc.RATE_DRIVER].dropna()
    rows, chocs = [], set()
    for v in fa.monthly_vintages(tx12, fa.BACKFILL_START):
        m = macro[dates <= v]
        t = tx12[tx12.index <= v].dropna()
        if t.empty or len(m) < 60:
            continue
        o = oat[oat.index <= v]
        if len(o) > 6 and abs(o.iloc[-1] - o.iloc[-7]) > CHOC_PB:
            chocs.add(v)
        lags = fc.search_tx_lags(m, t, split=fa.FORECAST_SPLIT)
        model = fc.fit_tx_model(m, t, split=fa.FORECAST_SPLIT, **lags)
        sigma = float(model["backtest"].get("rmse", model["rmse"]))
        beta = model["beta"]
        a_pub = fc.anchor_of(model, t)
        a_rec = ancre_dernier_mois(fc._macro_indexed(m), t, lags, beta)
        m1 = macro_avec_etage1(m)
        for nom, mm, a in (("publie", m, a_pub), ("recalage", m, a_rec),
                           ("etage1", m1, a_pub), ("recalage+etage1", m1, a_rec)):
            chemin = fc.forecast_path(mm, t, lags, beta, sigma, anchor=a, band=band)
            if chemin is not None and not chemin.empty:
                rows.extend(lignes(nom, v, t, chemin))
    df = pd.DataFrame(rows)
    obs = tx12.dropna()
    df["real"] = pd.to_datetime(df["target"]).map(obs)
    df = df.dropna(subset=["real"])
    df["ape"] = (df["pred"] - df["real"]).abs() / df["real"] * 100
    df["sens"] = (np.sign(df["pred"] - df["naive"]) == np.sign(df["real"] - df["naive"]))
    df["bloc"] = pd.cut(df["h"], [0, 3, 6, 12, 18], labels=["1-3", "4-6", "7-12", "13-18"])

    for titre, sous in (("Tous les millésimes", df),
                        (f"Millésimes après un mouvement de l'OAT > {CHOC_PB:.2f} pt en 6 mois "
                         f"({len(chocs)})", df[df["vintage"].isin(chocs)])):
        print(f"\n=== {titre} — {sous['vintage'].nunique()} millésimes ===")
        t = sous.groupby(["variante", "bloc"], observed=True).agg(
            mape=("ape", "mean"), sens=("sens", "mean"), n=("ape", "size")).unstack("bloc")
        ref = t.loc["publie", "mape"]
        for var in ["publie", "recalage", "etage1", "recalage+etage1"]:
            if var not in t.index:
                continue
            mp, se = t.loc[var, "mape"], t.loc[var, "sens"]
            gain = (1 - mp / ref) * 100
            print(f"{var:17s} " + "  ".join(
                f"{b}: {mp[b]:.2f} ({gain[b]:+.1f} %) sens {se[b] * 100:.1f} %"
                for b in mp.index))
    print("\nMillésimes de choc :", ", ".join(sorted(f"{c:%Y-%m}" for c in chocs)))


if __name__ == "__main__":
    main()
