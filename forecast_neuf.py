"""Prévision des VENTES de logements neufs (réservations ECLN, cumul de quatre trimestres).

Adopté le 2026-12-16 après mesure (journal 06, « Prévoir les VENTES de logements neufs »).
Ce n'est PAS le modèle de l'ancien : la régression de niveau sur prédicteurs décalés échoue
sur le neuf (1,5 à 3 fois l'erreur de la naïve). Ce qui tient :

  * une régression DIRECTE, par horizon, de la croissance du cumul 4T sur deux variations —
    l'élan des deux derniers trimestres et la variation sur un an de l'OAT 10 ans ;
  * moyennée 50/50 avec un Holt-Winters (tendance amortie, saisonnalité de quatre trimestres)
    sur les réservations trimestrielles brutes ;
  * le résultat est une CROISSANCE : il s'applique à la série du site (CVS-CJO, tous
    acquéreurs particuliers), pas à celle de l'estimation (nouvelle construction, brute,
    1995-) — `construire` fait la conversion.

Réserve à garder sur toute publication : le gain tient au seul cycle de taux 2022-23
(2012-19, il est faible au-delà de six mois). Horizon publié : quatre trimestres pour les ventes ;
les CHANTIERS vont jusqu'à la fin de l'année suivante, cinq trimestres au plus (voir
`horizon_chantiers`, 2026-12-22). Les ventes n'y tiennent pas : sens annoncé une fois sur deux.

    python forecast_neuf.py --record     # enregistre la prévision du jour (jamais réécrite)
"""
from __future__ import annotations

import argparse
import os
import warnings

import numpy as np
import pandas as pd

RACINE = os.path.dirname(os.path.abspath(__file__))
CHEMIN_NC = os.path.join(RACINE, "data_manual_input", "ecln-nouvelle-construction-brut.csv")
CHEMIN_MACRO = os.path.join(RACINE, "data", "macro.csv")
CHEMIN_SITADEL = os.path.join(RACINE, "data", "sitadel.csv")
ARCHIVE_CHANTIERS_PATH = os.path.join(RACINE, "data", "archive_chantiers.csv")
#: Le modèle des chantiers ajoute aux deux variations des ventes la croissance des ventes
#: neuves sur deux trimestres (elles précèdent les chantiers de un à deux trimestres).
COLS_CHANTIERS = ("elan", "gv2", "dr")
ARCHIVE_PATH = os.path.join(RACINE, "data", "archive_ventes_neuf.csv")
COLONNES = ["run_date", "data_vintage", "target_quarter", "horizon", "predicted", "lo", "hi",
            "naive"]

#: Horizon de calcul et de publication, en trimestres.
HORIZON = 4
#: Le plus loin que les chantiers aient été mesurés et publiés : quinze mois.
HORIZON_CHANTIERS_MAX = 5
#: Premier millésime de la rétro-simulation, et plancher d'estimation (trimestres).
RETRO_DEPUIS = "2012-01-01"
MIN_ESTIMATION = 24
#: Plages de la porte d'entrée, en trimestres d'horizon (la dernière : chantiers seuls).
PLAGES = [("1 à 3 mois", [1]), ("4 à 6 mois", [2]), ("7 à 12 mois", [3, 4]),
          ("13 à 15 mois", [5])]


def horizon_chantiers(dernier_trimestre) -> int:
    """Trimestres à prévoir pour atteindre le 4e trimestre de l'année suivante (l'échéance des
    titres du site), sans descendre sous quatre ni dépasser ce qui a été mesuré."""
    t = pd.Timestamp(dernier_trimestre)
    jusqu_a_fin = 8 - t.quarter                        # T3 2026 → 5 trimestres (T4 2027)
    return int(min(max(jusqu_a_fin, HORIZON), HORIZON_CHANTIERS_MAX))


def charger_nc(path: str = CHEMIN_NC) -> pd.DataFrame:
    """Réservations et mises en vente trimestrielles brutes (nouvelle construction), 1995-."""
    df = pd.read_csv(path, parse_dates=["Date"]).set_index("Date").sort_index()
    return df.astype(float)


def charger_chantiers(path: str = CHEMIN_SITADEL) -> pd.Series:
    """Logements commencés par trimestre (France, tous types, CVS-CJO). Un trimestre auquel
    manque un mois n'est PAS publié : sa somme serait fausse."""
    s = pd.read_csv(path, parse_dates=["Date"])
    s = s[(s["Region"] == "France") & (s["Department"] == "France")]
    mensuel = s.groupby("Date")["MisesEnChantier"].sum().sort_index()
    q = mensuel.resample("QS").agg(["sum", "count"])
    return q.loc[q["count"] == 3, "sum"].astype(float)


def oat_trimestrielle(path: str = CHEMIN_MACRO) -> pd.Series:
    """OAT 10 ans, moyenne trimestrielle (les mois publiés du trimestre)."""
    m = pd.read_csv(path, parse_dates=["Date"]).set_index("Date").sort_index()
    return m["OAT_10ans"].resample("QS").mean()


def cumul4(resa: pd.Series) -> pd.Series:
    return resa.rolling(4).sum().dropna()


def _ols(X: np.ndarray, y: np.ndarray) -> np.ndarray:
    X1 = np.column_stack([np.ones(len(X)), X])
    return np.linalg.lstsq(X1, y, rcond=None)[0]


def variables(c4: pd.Series, oat: pd.Series, ventes: pd.Series | None = None) -> pd.DataFrame:
    """Les variations qui portent la prévision (échelle sans unité).

    `elan` : log du cumul 4T moins sa valeur deux trimestres plus tôt.
    `dr`   : OAT du trimestre moins l'OAT quatre trimestres plus tôt, en points.
    `gv2`  : (si `ventes`) log du cumul 4T des réservations moins sa valeur deux trimestres
             plus tôt — les ventes précèdent les chantiers de un à deux trimestres."""
    lc = np.log(c4)
    idx = c4.index.union(oat.index)
    o = oat.reindex(idx)
    out = pd.DataFrame({"elan": (lc - lc.shift(2)).reindex(idx), "dr": o - o.shift(4)})
    if ventes is not None:
        lv = np.log(cumul4(ventes.dropna()))
        out["gv2"] = (lv - lv.shift(2)).reindex(idx)
    return out


def holt_winters_c4(resa: pd.Series, horizon: int = HORIZON) -> np.ndarray:
    """Cumul 4T prévu à chaque horizon : trois derniers trimestres observés + prévus."""
    from statsmodels.tsa.holtwinters import ExponentialSmoothing

    y = resa.dropna().values.astype(float)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        prev = ExponentialSmoothing(y, trend="add", damped_trend=True, seasonal="add",
                                    seasonal_periods=4).fit().forecast(horizon)
    serie = np.concatenate([y[-3:], prev])
    return np.array([serie[i:i + 4].sum() for i in range(horizon)])


def prevoir(resa: pd.Series, oat: pd.Series, t=None, horizon: int = HORIZON,
            cols: tuple = ("elan", "dr"), ventes: pd.Series | None = None) -> pd.DataFrame | None:
    """Prévision du cumul 4T à t+1..t+horizon trimestres, avec les seules données ≤ t.

    Rend un DataFrame [horizon, date, modele, hw, predicted] ou None si l'estimation est
    impossible (historique trop court, OAT manquante). `t` : dernier trimestre connu."""
    resa = resa.dropna().sort_index()
    t = resa.index.max() if t is None else pd.Timestamp(t)
    resa = resa[resa.index <= t]
    c4 = cumul4(resa)
    if c4.empty or c4.index.max() != t:
        return None
    V = variables(c4, oat[oat.index <= t],
                  None if ventes is None else ventes[ventes.index <= t])
    cols = list(cols)
    if t not in V.index or V.loc[t, cols].isna().any():
        return None
    lc = np.log(c4)
    hw = holt_winters_c4(resa, horizon)
    lignes = []
    for h in range(1, horizon + 1):
        y = lc.shift(-h) - lc
        connus = y.index[y.index + pd.DateOffset(months=3 * h) <= t]     # issue connue à t
        D = V[cols].reindex(connus).join(y.rename("y")).dropna()
        if len(D) < MIN_ESTIMATION:
            return None
        b = _ols(D[cols].values, D["y"].values)
        modele = float(c4.iloc[-1] * np.exp(b[0] + float(np.dot(b[1:], V.loc[t, cols].values))))
        lignes.append({"horizon": h, "date": t + pd.DateOffset(months=3 * h),
                       "modele": modele, "hw": float(hw[h - 1]),
                       "predicted": (modele + float(hw[h - 1])) / 2,
                       "coef_dr": float(b[1 + cols.index("dr")]) if "dr" in cols else 0.0})
    return pd.DataFrame(lignes)


def retro(resa: pd.Series, oat: pd.Series, depuis: str = RETRO_DEPUIS,
          horizon: int = HORIZON, cols: tuple = ("elan", "dr"),
          ventes: pd.Series | None = None) -> pd.DataFrame:
    """Rétro-simulation : un millésime par trimestre, tronqué au millésime, jugé sur le réalisé
    courant. Colonnes : vintage, horizon, predicted, naive, realise. Jamais mêlée aux lignes
    de l'archive en direct (deux natures, CLAUDE.md)."""
    resa = resa.dropna().sort_index()
    c4 = cumul4(resa)
    lignes = []
    for t in c4.index[c4.index >= pd.Timestamp(depuis)]:
        p = prevoir(resa, oat, t, horizon, cols, ventes)
        if p is None:
            continue
        for r in p.itertuples():
            if r.date in c4.index:
                lignes.append({"vintage": t, "horizon": r.horizon, "predicted": r.predicted,
                               "naive": float(c4[t]), "realise": float(c4[r.date])})
    return pd.DataFrame(lignes, columns=["vintage", "horizon", "predicted", "naive", "realise"])


def bande(rt: pd.DataFrame, bas: float = 0.10, haut: float = 0.90) -> dict:
    """Quantiles 10/90 de l'erreur signée (log du réalisé sur le prévu), par horizon."""
    out = {}
    for h, g in rt.groupby("horizon"):
        e = np.log(g["realise"] / g["predicted"])
        out[int(h)] = (float(e.quantile(bas)), float(e.quantile(haut)), int(len(g)))
    return out


def fiabilite(rt: pd.DataFrame) -> list[dict]:
    """Erreur moyenne (en %) du modèle et de la reconduction, et part de bons sens annoncés,
    par plage d'horizon."""
    out = []
    for lib, hs in PLAGES:
        g = rt[rt["horizon"].isin(hs)]
        if g.empty:
            continue
        err = ((g["predicted"] - g["realise"]).abs() / g["realise"]).mean() * 100
        err_n = ((g["naive"] - g["realise"]).abs() / g["realise"]).mean() * 100
        sens = (np.sign(g["predicted"] - g["naive"]) == np.sign(g["realise"] - g["naive"])).mean() * 100
        out.append({"plage": lib, "erreur": float(err), "erreur_naive": float(err_n),
                    "sens": float(sens), "n": int(len(g))})
    return out


def evite_par_periode(rt: pd.DataFrame, coupure: str = "2020-01-01") -> list[dict]:
    """Erreur évitée face à la reconduction (%), sur 7 à 12 mois, avant et depuis `coupure`.

    La réserve à publier avec le modèle : le gain tient au cycle de taux 2022-23 (journal 06,
    2026-12-16). Calculée ici, à chaque export, pour que la phrase de la page ne gèle pas un
    chiffre."""
    g = rt[rt["horizon"].isin([3, 4])]
    out = []
    for lib, masque in (("avant 2020", g["vintage"] < pd.Timestamp(coupure)),
                        ("depuis 2020", g["vintage"] >= pd.Timestamp(coupure))):
        h = g[masque]
        if h.empty:
            continue
        e = ((h["predicted"] - h["realise"]).abs() / h["realise"]).mean()
        en = ((h["naive"] - h["realise"]).abs() / h["realise"]).mean()
        out.append({"periode": lib, "evite": float((1 - e / en) * 100), "n": int(len(h))})
    return out


def sensibilite_oat(p: pd.DataFrame, oat: pd.Series, vintage) -> dict | None:
    """Ce que donnerait la dernière échéance si l'OAT déjà publiée APRÈS le trimestre d'où part
    la prévision y entrait : même équation, mêmes coefficients, une seule valeur changée.

    Une lecture de sensibilité, ni archivée ni jugée : la prévision publiée part du dernier
    trimestre de VENTES connu, et ne voit pas une hausse plus récente (audit, 2026-12-22)."""
    o = oat.dropna()
    t = pd.Timestamp(vintage)
    suite = o[o.index > t]
    if suite.empty or p is None:
        return None
    dr = o - o.reindex(o.index - pd.DateOffset(years=1)).set_axis(o.index)
    recent = suite.index[-1]
    if pd.isna(dr.get(recent)) or pd.isna(dr.get(t)):
        return None
    f = p.iloc[-1]
    v = (f["modele"] * np.exp(f["coef_dr"] * (dr[recent] - dr[t])) + f["hw"]) / 2
    return {"trimestre": recent.strftime("%Y-%m-%d"), "variation": float(dr[recent]),
            "ecart": float(dr[recent] - dr[t]), "pred": float(v)}


def construire(resa_nc: pd.Series, oat: pd.Series, site_c4: pd.Series,
               cols: tuple = ("elan", "dr"), ventes: pd.Series | None = None,
               horizon: int = HORIZON) -> dict | None:
    """Tout ce que la page affiche, en unités de `site_c4`, le cumul 4T affiché.

    La croissance prévue s'applique à son dernier point. Les deux appelants y passent la série
    modélisée elle-même (depuis le 2026-12-22 pour les ventes) : le facteur vaut alors 1.
    Rend None si le modèle ne peut pas être estimé : la page n'affiche alors rien."""
    p = prevoir(resa_nc, oat, horizon=horizon, cols=cols, ventes=ventes)
    if p is None or site_c4.empty:
        return None
    rt = retro(resa_nc, oat, horizon=horizon, cols=cols, ventes=ventes)
    if rt.empty:
        return None
    bd = bande(rt)
    c4_nc = float(cumul4(resa_nc.dropna()).iloc[-1])
    dernier = float(site_c4.iloc[-1])
    prev = []
    for r in p.itertuples():
        lo_off, hi_off, _ = bd[r.horizon]
        k = dernier / c4_nc
        prev.append({"date": r.date.strftime("%Y-%m-%d"), "horizon": int(r.horizon),
                     "pred": r.predicted * k,
                     "lo": r.predicted * np.exp(lo_off) * k,
                     "hi": r.predicted * np.exp(hi_off) * k})
    oat_q = oat.dropna()
    V = variables(cumul4(resa_nc.dropna()), oat_q, ventes)
    t_der = resa_nc.dropna().index.max()
    dr = float(V.loc[t_der, "dr"])
    gv2 = float(V.loc[t_der, "gv2"]) if "gv2" in V else None
    sensible = sensibilite_oat(p, oat_q, t_der)
    if sensible:
        sensible["pred"] *= dernier / c4_nc
    return {
        "sensibilite_oat": sensible,
        "dernier": {"date": site_c4.index[-1].strftime("%Y-%m-%d"), "valeur": dernier},
        "historique": [{"date": d.strftime("%Y-%m-%d"), "value": float(v)}
                       for d, v in site_c4.items()],
        "prevision": prev,
        "fiabilite": fiabilite(rt),
        "sous_periodes": evite_par_periode(rt),
        "millesimes": int(rt["vintage"].nunique()),
        "depuis": pd.Timestamp(RETRO_DEPUIS).strftime("%Y-%m-%d"),
        "variation_oat": dr,
        "croissance_ventes_2t": gv2,
        "coef_oat_4t": float(p.loc[p["horizon"] == 4, "coef_dr"].iloc[0]),
        "vintage": resa_nc.dropna().index.max().strftime("%Y-%m-%d"),
    }


# ------------------------------------------------------------------ archive en direct
def lire_archive(path: str = ARCHIVE_PATH) -> pd.DataFrame:
    if not os.path.exists(path):
        return pd.DataFrame(columns=COLONNES)
    return pd.read_csv(path)


def lignes_du_jour(resa_nc: pd.Series, oat: pd.Series, run_date,
                   cols: tuple = ("elan", "dr"), ventes: pd.Series | None = None,
                   horizon: int = HORIZON) -> pd.DataFrame | None:
    """La prévision du jour, en cumul 4T de la série modélisée (l'unité du modèle)."""
    p = prevoir(resa_nc, oat, horizon=horizon, cols=cols, ventes=ventes)
    rt = retro(resa_nc, oat, horizon=horizon, cols=cols, ventes=ventes)
    if p is None or rt.empty:
        return None
    bd = bande(rt)
    t = resa_nc.dropna().index.max()
    naive = float(cumul4(resa_nc.dropna()).iloc[-1])
    return pd.DataFrame([{
        "run_date": pd.Timestamp(run_date).strftime("%Y-%m-%d"),
        "data_vintage": t.strftime("%Y-%m-%d"),
        "target_quarter": r.date.strftime("%Y-%m-%d"), "horizon": int(r.horizon),
        "predicted": round(r.predicted), "naive": round(naive),
        "lo": round(r.predicted * np.exp(bd[r.horizon][0])),
        "hi": round(r.predicted * np.exp(bd[r.horizon][1]))} for r in p.itertuples()],
        columns=COLONNES)


def ajouter_si_nouveau(archive: pd.DataFrame, lignes: pd.DataFrame) -> tuple[pd.DataFrame, bool]:
    """Une seule prévision par millésime de données et par échéance : la PREMIÈRE, jamais
    réécrite. Une échéance publiée plus tard s'ajoute avec sa propre date."""
    if lignes is None or lignes.empty:
        return archive, False
    if not archive.empty:
        deja = archive.loc[archive["data_vintage"] == lignes["data_vintage"].iloc[0], "horizon"]
        lignes = lignes[~lignes["horizon"].isin(deja.astype(int))]
        if lignes.empty:
            return archive, False
    return pd.concat([archive, lignes], ignore_index=True), True


def _enregistrer(nom: str, lignes, chemin: str) -> None:
    if lignes is None:
        print(f"[forecast_neuf] {nom} : modèle non calibrable aujourd'hui, rien d'enregistré")
        return
    archive, change = ajouter_si_nouveau(lire_archive(chemin), lignes)
    if change:
        archive.to_csv(chemin, index=False)
        print(f"[forecast_neuf] {nom} : millésime {lignes['data_vintage'].iloc[0]} enregistré")
    else:
        print(f"[forecast_neuf] {nom} : millésime déjà enregistré, rien de neuf")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--record", action="store_true", help="enregistre les prévisions du jour")
    a = ap.parse_args(argv)
    if not a.record:
        ap.print_help()
        return 0
    # SIT@DEL et la macro sont des CSV DÉRIVÉS : on les rafraîchit (comme forecast_archive
    # --record) pour ne pas enregistrer la prévision d'une semaine en retard.
    try:
        from data_manager import DataManager
        DataManager().load_or_generate_all()
    except Exception as e:                                  # noqa: BLE001
        print(f"[forecast_neuf] rafraîchissement des dérivés impossible ({e}) : copie versionnée")
    resa = charger_nc()["Reservations"]
    oat = oat_trimestrielle()
    today = pd.Timestamp.today()
    _enregistrer("ventes", lignes_du_jour(resa, oat, today), ARCHIVE_PATH)
    chantiers = charger_chantiers()
    _enregistrer("chantiers", lignes_du_jour(chantiers, oat, today, cols=COLS_CHANTIERS, ventes=resa,
                                             horizon=horizon_chantiers(chantiers.index.max())),
                 ARCHIVE_CHANTIERS_PATH)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
