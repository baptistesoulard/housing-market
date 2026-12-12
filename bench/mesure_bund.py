"""La part française de l'OAT se transmet-elle moins au crédit ? (demande de Baptiste,
2026-12-12, après le refus de « l'étage 1 dans l'étage 2 » le 2026-12-06, journal 06).

Hypothèse : les banques répercutent la hausse des taux de la zone euro (le Bund allemand)
mais amortissent sur leur marge celle de l'écart propre à la France (OAT − Bund). Si c'est
le cas, l'étage 1 sur l'OAT seule surestime le crédit à venir quand l'écart s'ouvre — en
2011-12 et depuis l'été 2026 — et un étage 1 à deux composantes prolongerait mieux le taux.

Bund 10 ans : BCE, IRS.M.DE.L.L40.CI.0000.EUR.N.Z, relevé le 2026-12-12 dans Chrome
(`bench/results/bund_10ans.csv`, 323 mois de 2000-01 à 2026-11, somme 750,78).

Deux mesures, sur les millésimes mensuels depuis 2009, modèles réajustés à chaque
millésime, données tronquées :
1. Étage 1 seul : erreur du taux de crédit projeté h = 1 à 7 mois devant (même ancrage en
   écart que `forecast.rate_path`), OAT seule contre Bund + écart.
2. Étage 2 : prévision des ventes avec le taux prolongé par chacun des deux étages 1,
   contre le modèle publié (report à plat), porte des corrections sans paramètre.

    python bench/mesure_bund.py            # les deux (≈ 10 min)
    python bench/mesure_bund.py --etage1   # la première seule (secondes)

Résultat du 2026-12-12 (journal 06) : la première mesure suffit à refuser l'idée ; la
seconde n'a pas été lancée.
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

CREDIT = "Credit_Logement_Taux_Interet"
CHOC_ECART = 0.20   # pt d'écart OAT − Bund gagnés en 6 mois


def avec_bund(macro):
    b = pd.read_csv("bench/results/bund_10ans.csv", parse_dates=["Date"])
    m = macro.copy()
    m["Date"] = pd.to_datetime(m["Date"])
    m = m.merge(b, on="Date", how="left")
    m["Ecart_FR"] = m["OAT_10ans"] - m["Bund_10ans"]
    return m


def _design(mi, cols, lag):
    X = pd.concat({c: mi[c].shift(lag) for c in cols}, axis=1)
    return X.join(mi[CREDIT].rename("rate")).dropna()


def ajuste(mi, cols, grid=fc.RATE_LAG_GRID, min_obs=48):
    """Étage 1 à une ou deux composantes, décalage cherché sur le R² (comme `search_rate_lag`)."""
    best = None
    for k in grid:
        d = _design(mi, cols, k)
        if len(d) < min_obs:
            continue
        beta, r2, _, _ = fc.ols(d[cols].values, d["rate"].values)
        if best is None or r2 > best[0]:
            best = (r2, k, beta)
    return {"r2": best[0], "lag": best[1], "beta": best[2], "cols": cols}


def chemin(mi, mod):
    """Taux des `lag` prochains mois, ancré en écart sur le dernier taux observé."""
    rate = mi[CREDIT].dropna()
    last, lag = rate.index.max(), mod["lag"]
    base = last - pd.DateOffset(months=lag)
    out = {}
    for h in range(1, lag + 1):
        t = last + pd.DateOffset(months=h)
        src = t - pd.DateOffset(months=lag)
        if src not in mi.index or mi.loc[src, mod["cols"]].isna().any():
            break
        delta = sum(b * (mi.loc[src, c] - mi.loc[base, c])
                    for b, c in zip(mod["beta"][1:], mod["cols"]))
        out[t] = float(rate.iloc[-1] + delta)
    return pd.Series(out, dtype=float)


def millesimes(macro):
    d = pd.to_datetime(macro["Date"])
    cr = macro.loc[macro[CREDIT].notna(), "Date"]
    return [v for v in pd.to_datetime(cr) if v >= pd.Timestamp("2009-01-01")], d


def mesure_etage1(macro):
    mi_full = fc._macro_indexed(macro)
    ecart = mi_full["Ecart_FR"]
    vint, dates = millesimes(macro)
    rows = []
    for v in vint:
        mi = fc._macro_indexed(macro[dates <= v])
        chocs = abs(ecart.get(v, np.nan) - ecart.get(v - pd.DateOffset(months=6), np.nan)) > CHOC_ECART
        for nom, cols in (("OAT seule", ["OAT_10ans"]), ("Bund + écart", ["Bund_10ans", "Ecart_FR"])):
            mod = ajuste(mi, cols)
            for t, p in chemin(mi, mod).items():
                reel = mi_full[CREDIT].get(t)
                if reel is not None and not np.isnan(reel):
                    rows.append({"modele": nom, "v": v, "h": (t.year - v.year) * 12 + t.month - v.month,
                                 "err": p - reel, "choc": bool(chocs),
                                 "b_ecart": mod["beta"][2] if len(cols) == 2 else np.nan,
                                 "b_bund": mod["beta"][1]})
    df = pd.DataFrame(rows)
    plat = []   # référence : le dernier taux reporté à plat
    for v in vint:
        r = mi_full[CREDIT]
        for h in range(1, 8):
            t = v + pd.DateOffset(months=h)
            if t in r.index and not np.isnan(r[t]):
                plat.append({"modele": "à plat", "v": v, "h": h, "err": r[v] - r[t],
                             "choc": bool(abs(ecart.get(v, np.nan) - ecart.get(v - pd.DateOffset(months=6), np.nan)) > CHOC_ECART)})
    df = pd.concat([df, pd.DataFrame(plat)], ignore_index=True)
    for titre, s in (("tous les millésimes", df), (f"après un mouvement de l'écart OAT − Bund > {CHOC_ECART} pt en 6 mois", df[df["choc"]])):
        print(f"\n=== Étage 1, {titre} ({s['v'].nunique()} millésimes) : RMSE du taux projeté (pt) ===")
        t = s.groupby(["modele", "h"])["err"].apply(lambda e: np.sqrt((e ** 2).mean())).unstack("h")
        print(t.round(3).to_string())
        print("biais moyen :", s.groupby("modele")["err"].mean().round(3).to_dict())
    last = df[df["modele"] == "Bund + écart"].sort_values("v").iloc[-1]
    mi = fc._macro_indexed(macro)
    m2 = ajuste(mi, ["Bund_10ans", "Ecart_FR"])
    m1 = ajuste(mi, ["OAT_10ans"])
    print(f"\nModèles sur tout l'échantillon : OAT seule lag {m1['lag']} β {m1['beta'][1]:.3f} R² {m1['r2']:.3f} ; "
          f"Bund + écart lag {m2['lag']} β Bund {m2['beta'][1]:.3f} β écart {m2['beta'][2]:.3f} R² {m2['r2']:.3f}")
    print("Chemin projeté aujourd'hui, OAT seule :", chemin(mi, m1).round(2).to_dict())
    print("Chemin projeté aujourd'hui, Bund + écart :", chemin(mi, m2).round(2).to_dict())
    return m1, m2


def prolonge(m, mod):
    mi = fc._macro_indexed(m)
    ch = chemin(mi, mod)
    if ch.empty:
        return m
    ext = m.copy()
    ext["Date"] = pd.to_datetime(ext["Date"])
    ajout = pd.DataFrame({"Date": [d for d in ch.index if d not in set(ext["Date"])]})
    ext = pd.concat([ext, ajout], ignore_index=True).sort_values("Date").reset_index(drop=True)
    masque = ext["Date"].isin(ch.index)
    ext.loc[masque, CREDIT] = ext.loc[masque, "Date"].map(ch)
    return ext


def mesure_etage2(macro):
    con = q.open_warehouse()
    tx12 = q.transactions_run_rate(con)
    tx12.index = pd.to_datetime(tx12.index)
    band = fa.read_band()
    dates = pd.to_datetime(macro["Date"])
    ecart = fc._macro_indexed(macro)["Ecart_FR"]
    rows, chocs = [], set()
    for v in fa.monthly_vintages(tx12, fa.BACKFILL_START):
        m = macro[dates <= v]
        t = tx12[tx12.index <= v].dropna()
        if t.empty or len(m) < 60:
            continue
        e = ecart[ecart.index <= v].dropna()
        if len(e) > 6 and abs(e.iloc[-1] - e.iloc[-7]) > CHOC_ECART:
            chocs.add(v)
        lags = fc.search_tx_lags(m, t, split=fa.FORECAST_SPLIT)
        model = fc.fit_tx_model(m, t, split=fa.FORECAST_SPLIT, **lags)
        sigma = float(model["backtest"].get("rmse", model["rmse"]))
        mi = fc._macro_indexed(m)
        variantes = (("publie", m), ("etage1 OAT", prolonge(m, ajuste(mi, ["OAT_10ans"]))),
                     ("etage1 Bund+ecart", prolonge(m, ajuste(mi, ["Bund_10ans", "Ecart_FR"]))))
        for nom, mm in variantes:
            # le recalage se mesure sur le macro PUBLIÉ du millésime dans les trois cas
            a = fc.anchor_of(model, t, macro=m, lags=lags)
            ch = fc.forecast_path(mm, t, lags, model["beta"], sigma, anchor=a, band=band)
            if ch is None or ch.empty:
                continue
            for h, row in enumerate(ch.itertuples(), start=1):
                rows.append({"variante": nom, "vintage": v, "h": h, "target": row.Date,
                             "pred": row.pred, "naive": float(t.iloc[-1])})
    df = pd.DataFrame(rows)
    obs = tx12.dropna()
    df["real"] = pd.to_datetime(df["target"]).map(obs)
    df = df.dropna(subset=["real"])
    df["ape"] = (df["pred"] - df["real"]).abs() / df["real"] * 100
    df["sens"] = np.sign(df["pred"] - df["naive"]) == np.sign(df["real"] - df["naive"])
    df["bloc"] = pd.cut(df["h"], [0, 3, 6, 12, 18], labels=["1-3", "4-6", "7-12", "13-18"])
    for titre, s in (("Tous les millésimes", df),
                     (f"Millésimes après un mouvement de l'écart > {CHOC_ECART} pt en 6 mois ({len(chocs)})",
                      df[df["vintage"].isin(chocs)])):
        print(f"\n=== Étage 2, {titre} — {s['vintage'].nunique()} millésimes ===")
        t = s.groupby(["variante", "bloc"], observed=True).agg(mape=("ape", "mean"), sens=("sens", "mean")).unstack("bloc")
        ref = t.loc["publie", "mape"]
        for var in t.index:
            mp, se = t.loc[var, "mape"], t.loc[var, "sens"]
            gain = (1 - mp / ref) * 100
            print(f"{var:18s} " + "  ".join(f"{b}: {mp[b]:.2f} ({gain[b]:+.1f} %) sens {se[b] * 100:.0f} %" for b in mp.index))
    print("\nMillésimes de choc :", ", ".join(sorted(f"{c:%Y-%m}" for c in chocs)))


def main():
    macro = avec_bund(DataManager().read_frames()[2])
    mesure_etage1(macro)
    if "--etage1" not in sys.argv:
        mesure_etage2(macro)


if __name__ == "__main__":
    main()
