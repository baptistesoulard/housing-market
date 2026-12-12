"""Le taux et les intentions d'achat se comptent-ils deux fois ? (demande de Baptiste,
2026-12-12). Hypothèse : les intentions d'achat réagissent au taux, plus vite et avec moins
de vision longue ; l'étage 2 lit alors le même choc deux fois, ce qui expliquerait que le
taux prolongé par l'étage 1 fasse reculer le marché trop tôt (refus du 2026-12-06).

Variantes de l'étage 2, toutes rejouées par la MÊME mécanique (décalages cherchés sur la
fenêtre d'entraînement ≤ `FORECAST_SPLIT`, ajustement sur tout le millésime, recalage au
dernier mois de ventes éteint en 9 mois, entrées manquantes reportées à plat) :

* `publie`            taux + intentions + chômage (le modèle en ligne) ;
* `sans intentions`   taux + chômage ;
* `sans taux`         intentions + chômage ;
* `indicateur unique` première composante principale de (taux, intentions), centrés-réduits
                      sur le millésime, + chômage : un coefficient de moins ;
* `+ étage 1`         chacune des deux premières avec le taux prolongé par l'étage 1
                      (`forecast.rate_path`) au lieu du report à plat.

Juge : erreur absolue moyenne en % par plage d'horizon et sens annoncé, contre `publie`.

    python bench/mesure_double_comptage.py      # ≈ 5 min

Contrôle : `publie` et `publie + etage 1` reproduisent exactement la mesure du 2026-12-06
(−3,2 % et −1,1 % à 7-12 et 13-18 mois). Résultat du 2026-12-12 au journal 06.
"""
from __future__ import annotations

import itertools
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

TAUX, INT, CHO = fc.TX_PREDICTORS
GRILLE = {TAUX: range(0, 13), INT: range(0, 19, 2), CHO: range(0, 13, 2)}
VARIANTES = {
    "publie": ([TAUX, INT, CHO], False, False),
    "sans intentions": ([TAUX, CHO], False, False),
    "sans taux": ([INT, CHO], False, False),
    "indicateur unique": ([TAUX, INT, CHO], True, False),
    "publie + etage 1": ([TAUX, INT, CHO], False, True),
    "sans intentions + etage 1": ([TAUX, CHO], False, True),
}
HORIZON, FADE = 18, fc.FADE_MONTHS


def grille_mensuelle(mi, tx12):
    idx = pd.date_range(min(mi.index.min(), tx12.index.min()),
                        max(mi.index.max(), tx12.index.max()) + pd.DateOffset(months=HORIZON), freq="MS")
    return mi.reindex(idx), tx12.reindex(idx)


def cherche_decalages(mi, y, cols, split):
    commun = y.notna() & (y.index <= split)
    for c in cols:
        for k in GRILLE[c]:
            commun &= mi[c].shift(k).notna()
    best = None
    for ks in itertools.product(*(GRILLE[c] for c in cols)):
        X = np.column_stack([mi[c].shift(k)[commun].values for c, k in zip(cols, ks)])
        _, r2, _, _ = fc.ols(X, y[commun].values)
        if best is None or r2 > best[0]:
            best = (r2, ks)
    return dict(zip(cols, best[1]))


def entrees(mi, cols, lags, t_index, dernier):
    """Entrées décalées ; au-delà du dernier point publié, report à plat (comme `inputs_at`)."""
    out = {}
    for c in cols:
        s = mi[c].shift(lags[c])
        der = mi[c].loc[:dernier].dropna()
        out[c] = s.reindex(t_index).fillna(float(der.iloc[-1]))
    return pd.DataFrame(out)


def run():
    con = q.open_warehouse()
    macro = DataManager().read_frames()[2]
    macro["Date"] = pd.to_datetime(macro["Date"])
    tx12 = q.transactions_run_rate(con)
    tx12.index = pd.to_datetime(tx12.index)
    split = pd.Timestamp(fa.FORECAST_SPLIT)
    rows = []
    for v in fa.monthly_vintages(tx12, fa.BACKFILL_START):
        m = macro[macro["Date"] <= v]
        t = tx12[tx12.index <= v].dropna()
        if t.empty or len(m) < 60:
            continue
        r1 = fc.fit_rate_model(m)
        chemin = fc.rate_path(m, r1["beta"], r1["lag"]).set_index("Date")["taux"]
        mi0, y = grille_mensuelle(fc._macro_indexed(m), t)
        mi1 = mi0.copy()
        mi1.loc[chemin.index, TAUX] = chemin.values
        futur = pd.date_range(v + pd.DateOffset(months=1), periods=HORIZON, freq="MS")
        cache = {}
        for nom, (cols, unique, etage1) in VARIANTES.items():
            if os.environ.get("VARIANTES") and nom not in os.environ["VARIANTES"].split(","):
                continue
            cle = tuple(cols)
            if cle not in cache:
                cache[cle] = cherche_decalages(mi0, y, cols, min(split, v))
            lags = cache[cle]
            ajust = y.dropna().index
            X = entrees(mi0, cols, lags, ajust, v)
            ok = X.notna().all(axis=1)
            # l'ajustement n'utilise que des entrées OBSERVÉES (pas le report)
            for c in cols:
                ok &= mi0[c].shift(lags[c]).reindex(ajust).notna()
            Xf = X[ok]
            yf = y.reindex(Xf.index)
            tr = (lambda D: D)
            if unique:
                mu, sd = Xf[[TAUX, INT]].mean(), Xf[[TAUX, INT]].std()
                Z = (Xf[[TAUX, INT]] - mu) / sd
                w = np.linalg.eigh(np.cov(Z.values.T))[1][:, -1]
                w = w if w[0] > 0 else -w
                tr = (lambda D, mu=mu, sd=sd, w=w: pd.DataFrame(
                    {"pc": ((D[[TAUX, INT]] - mu) / sd).values @ w, CHO: D[CHO].values}, index=D.index))
            beta, _, _, _ = fc.ols(tr(Xf).values, yf.values)
            mi_proj = mi1 if etage1 else mi0
            Xa = tr(entrees(mi0, cols, lags, pd.DatetimeIndex([v]), v))   # recalage : macro publié
            ancre = float(t.iloc[-1] - (beta[0] + Xa.values[0] @ beta[1:]))
            Xp = tr(entrees(mi_proj, cols, lags, futur, v if not etage1 else max(v, chemin.index.max() if len(chemin) else v)))
            pred = beta[0] + Xp.values @ beta[1:]
            for h, (d, p) in enumerate(zip(futur, pred), start=1):
                p += ancre * max(0.0, 1 - (h - 1) / FADE)
                rows.append({"variante": nom, "vintage": v, "h": h, "target": d, "pred": p,
                             "naive": float(t.iloc[-1])})
    df = pd.DataFrame(rows)
    df.to_pickle("/tmp/double_comptage.pkl")
    df["real"] = df["target"].map(tx12.dropna())
    df = df.dropna(subset=["real"])
    df["ape"] = (df["pred"] - df["real"]).abs() / df["real"] * 100
    df["sens"] = np.sign(df["pred"] - df["naive"]) == np.sign(df["real"] - df["naive"])
    df["bloc"] = pd.cut(df["h"], [0, 3, 6, 12, 18], labels=["1-3", "4-6", "7-12", "13-18"])
    t = df.groupby(["variante", "bloc"], observed=True).agg(mape=("ape", "mean"), sens=("sens", "mean")).unstack("bloc")
    ref = t.loc["publie", "mape"]
    print(f"=== {df['vintage'].nunique()} millésimes, erreur moyenne % (part évitée contre publie) et sens ===")
    for var in [v for v in VARIANTES if v in t.index]:
        mp, se = t.loc[var, "mape"], t.loc[var, "sens"]
        gain = (1 - mp / ref) * 100
        print(f"{var:26s} " + "  ".join(f"{b}: {mp[b]:.2f} ({gain[b]:+.1f} %) {se[b] * 100:.0f} %" for b in mp.index))


if __name__ == "__main__":
    run()
