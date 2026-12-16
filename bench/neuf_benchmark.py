"""Banc d'essai : un modèle macro pour prévoir le neuf, face à la naïve.

Question : la mécanique de l'ancien (régression de niveau du cumul 12 mois sur des
prédicteurs décalés, recalée sur le dernier chiffre, extinction linéaire sur 9 mois,
prédicteurs reportés à plat) prévoit-elle les mises en chantier de logements mieux que la
persistance ? Verdict par la porte d'entrée du site : ≥ 5 % d'erreur évitée HORS échantillon
sur ≥ 3 des 4 blocs d'horizon (1-3, 4-6, 7-12, 13-18), un millésime par mois depuis 2010,
troncature au millésime (le modèle ne voit ni la macro ni les chantiers postérieurs).

Ne touche à RIEN de la chaîne de publication : lit data/*.csv, écrit sur la sortie standard.

    python bench/neuf_benchmark.py [--cible chantiers|permis|surface] [--depuis 2010-01]
"""
from __future__ import annotations

import argparse
import itertools
from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path(__file__).resolve().parent.parent / "data"
HORIZON = 18
FADE = 9
BLOCS = [("1-3", 1, 3), ("4-6", 4, 6), ("7-12", 7, 12), ("13-18", 13, 18)]

#: Candidats : colonne macro -> grille de décalages (mois).
SPECS = {
    "A_ancien(taux,intentions,chomage)": {"Credit_Logement_Taux_Interet": range(0, 13),
                                          "Intentions_Achat_Logement": range(0, 19, 3),
                                          "Taux_Chomage_BIT": range(0, 13, 3)},
    "B_taux,confiance": {"Credit_Logement_Taux_Interet": range(0, 13),
                         "Insee_Confiance_Menages": range(0, 19, 3)},
    "C_taux,chomage": {"Credit_Logement_Taux_Interet": range(0, 13),
                       "Taux_Chomage_BIT": range(0, 13, 3)},
    "D_taux,bati(activite)": {"Credit_Logement_Taux_Interet": range(0, 13),
                              "Reno_Activite_Batiment": range(0, 13, 3)},
    "E_intentions,chomage": {"Intentions_Achat_Logement": range(0, 19, 3),
                             "Taux_Chomage_BIT": range(0, 13, 3)},
    "F_OAT,confiance": {"OAT_10ans": range(0, 13),
                        "Insee_Confiance_Menages": range(0, 19, 3)},
}


def charger(cible: str):
    if cible == "ancien":  # contrôle du banc : doit retrouver les gains publiés
        v = pd.read_csv(DATA / "ventes_ancien.csv", parse_dates=["Date"])
        flux = v.groupby("Date")["Transactions"].sum().sort_index()
        m = pd.read_csv(DATA / "macro.csv", parse_dates=["Date"]).set_index("Date").sort_index()
        m["Taux_Chomage_BIT"] = m["Taux_Chomage_BIT"].interpolate(limit_area="inside")
        return flux, m
    s = pd.read_csv(DATA / "sitadel.csv", parse_dates=["Date"])
    n = s[(s.Region == "France") & (s.Department == "France")]
    col = {"chantiers": "MisesEnChantier", "permis": "Permis",
           "surface": "SurfaceChantiers"}[cible]
    flux = n.groupby("Date")[col].sum().sort_index()
    flux.index = pd.DatetimeIndex(flux.index)
    m = pd.read_csv(DATA / "macro.csv", parse_dates=["Date"]).set_index("Date").sort_index()
    if "Taux_Chomage_BIT" in m:
        m["Taux_Chomage_BIT"] = m["Taux_Chomage_BIT"].interpolate(limit_area="inside")
    return flux, m


def cumul12(flux):
    return flux.rolling(12).sum().dropna()


def construire(m, cols_lags, idx):
    """Matrice (len(idx), k) : la colonne c prise au mois t − k, NaN si non publiée."""
    out = []
    for col, k in cols_lags:
        s = m[col].reindex(pd.date_range(m.index.min(), idx.max(), freq="MS"))
        out.append(s.shift(k).reindex(idx).to_numpy())
    return np.column_stack(out)


def ols(X, y):
    X1 = np.column_stack([np.ones(len(X)), X])
    b, *_ = np.linalg.lstsq(X1, y, rcond=None)
    res = y - X1 @ b
    r2 = 1 - (res ** 2).sum() / ((y - y.mean()) ** 2).sum()
    return b, r2


def chercher_lags(m, y, spec, commun):
    cols = list(spec)
    best = None
    for ks in itertools.product(*[spec[c] for c in cols]):
        X = construire(m, list(zip(cols, ks)), commun)
        if np.isnan(X).any():
            continue
        _, r2 = ols(X, y.reindex(commun).to_numpy())
        if best is None or r2 > best[0]:
            best = (r2, ks)
    return best


def prevoir(m, y, spec, lags_cache, t, refaire):
    """Prévision du cumul 12 pour t+1..t+18, avec les seules données ≤ t."""
    cols = list(spec)
    m = m[m.index <= t]
    y = y[y.index <= t]
    # mois où tous les décalages de la grille sont observables : fenêtre commune
    grille_max = [max(spec[c]) for c in cols]
    full = pd.date_range(m.index.min(), t, freq="MS")
    ok = pd.Series(True, index=y.index)
    for c, gm in zip(cols, grille_max):
        obs = m[c].reindex(full).notna()
        # observé à t - gm (donc, par inclusion, pas de trou sur la plage utilisée)
        ok &= obs.shift(gm, fill_value=False).reindex(y.index).fillna(False)
    commun = y.index[ok.to_numpy()]
    if len(commun) < 48:
        return None
    if refaire or lags_cache.get(spec_id(spec)) is None:
        b = chercher_lags(m, y, spec, commun)
        if b is None:
            return None
        lags_cache[spec_id(spec)] = b[1]
    ks = lags_cache[spec_id(spec)]
    cl = list(zip(cols, ks))
    Xtr = construire(m, cl, commun)
    if np.isnan(Xtr).any():
        return None
    beta, _ = ols(Xtr, y.reindex(commun).to_numpy())
    # dernières valeurs connues, reportées à plat
    last = {c: float(m[c].dropna().iloc[-1]) for c in cols}
    mm = {c: m[c].dropna() for c in cols}

    def niveau(d):
        v = []
        for (c, k) in cl:
            x = mm[c].get(d - pd.DateOffset(months=k))
            v.append(last[c] if x is None or pd.isna(x) else float(x))
        return beta[0] + float(np.dot(beta[1:], v))

    ancre = float(y.iloc[-1]) - niveau(y.index[-1])
    fut = pd.date_range(t + pd.DateOffset(months=1), periods=HORIZON, freq="MS")
    out = []
    for h, d in enumerate(fut, start=1):
        w = max(0.0, 1 - (h - 1) / FADE)
        out.append(niveau(d) + ancre * w)
    return pd.Series(out, index=fut), ks


def spec_id(spec):
    return tuple(spec)


def ape(pred, reel, t):
    e = {}
    for h, d in enumerate(pred.index, start=1):
        if d in reel.index:
            e[h] = (pred[d] - reel[d]) / reel[d]
    return e


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cible", default="chantiers")
    ap.add_argument("--depuis", default="2010-01")
    ap.add_argument("--refaire", type=int, default=6, help="mois entre deux recherches de décalages")
    ap.add_argument("--specs", nargs="*", default=list(SPECS))
    a = ap.parse_args()
    flux, m = charger(a.cible)
    y = cumul12(flux)
    reel = y
    dernier = y.index.max()
    millesimes = pd.date_range(a.depuis + "-01", dernier - pd.DateOffset(months=1), freq="MS")
    res = {}
    for nom in a.specs + ["naive"]:
        res[nom] = {h: [] for h in range(1, HORIZON + 1)}
    sens = {nom: {b[0]: [] for b in BLOCS} for nom in res}
    caches = {nom: {} for nom in a.specs}
    for i, t in enumerate(millesimes):
        yt = y[y.index <= t]
        fut = pd.date_range(t + pd.DateOffset(months=1), periods=HORIZON, freq="MS")
        naive = pd.Series(float(yt.iloc[-1]), index=fut)
        cands = {"naive": naive}
        for nom in a.specs:
            r = prevoir(m, y, SPECS[nom], caches[nom], t, refaire=(i % a.refaire == 0))
            if r is not None:
                cands[nom] = r[0]
        for nom, p in cands.items():
            for h, d in enumerate(p.index, start=1):
                if d in reel.index:
                    res[nom][h].append((abs(p[d] - reel[d]) / reel[d],
                                        np.sign(p[d] - yt.iloc[-1]) == np.sign(reel[d] - yt.iloc[-1])))
    print(f"cible={a.cible}  millésimes {millesimes[0]:%Y-%m}..{millesimes[-1]:%Y-%m}  "
          f"(n={len(millesimes)})")
    print(f"{'modèle':40s} " + " ".join(f"{b[0]:>7s}" for b in BLOCS) + "   évité vs naïve (%)  sens")
    def bloc(nom, lo, hi, k):
        v = [x[k] for h in range(lo, hi + 1) for x in res[nom][h]]
        return np.mean(v) if v else float("nan")
    for nom in ["naive"] + a.specs:
        mape = [100 * bloc(nom, lo, hi, 0) for _, lo, hi in BLOCS]
        naiv = [100 * bloc("naive", lo, hi, 0) for _, lo, hi in BLOCS]
        evite = [100 * (1 - x / y_) for x, y_ in zip(mape, naiv)]
        dirs = [100 * bloc(nom, lo, hi, 1) for _, lo, hi in BLOCS]
        print(f"{nom:40s} " + " ".join(f"{x:7.2f}" for x in mape)
              + "   " + " ".join(f"{x:+6.1f}" for x in evite)
              + "   " + " ".join(f"{x:4.0f}" for x in dirs))


if __name__ == "__main__":
    main()
