"""Couche 2 bis — composition du moteur de calcul, **sans HTTP**.

Ce module n'importe pas Flask : c'est l'invariant central du patron « API
HTTP locale ». Il se teste et s'exécute serveur éteint (`python -c "from api import
engine; print(engine.rate_model())"`), et `api/routes.py` ne fait que le traduire en JSON.

Il n'y a **aucune logique métier ici** non plus : les calculs vivent dans `queries.py`
(agrégations SQL) et `forecast.py` (OLS, backtest, scénarios). Ce module ne fait que trois
choses qu'aucun des deux ne doit porter :

1. tenir la connexion DuckDB et les frames pandas d'entrée, ouvertes une fois ;
2. mémoriser l'ajustement des modèles, coûteux (recherche en grille des décalages), pour
   qu'un déplacement de curseur ne le relance pas ;
3. convertir les sorties (Timestamp, numpy.float64, DataFrame) en types JSON-sérialisables,
   **avec un format de date figé** — voir `_iso`.

Concurrence : un serveur HTTP sert plusieurs requêtes en parallèle, chacune dans son
thread. Les agrégations passent par `queries.py`, qui isole déjà chaque `execute()` dans
son propre curseur (`queries._cur`) — ne jamais contourner cette règle ici. L'état ajouté
par ce module (le cache des modèles) est protégé par un verrou : sans lui, deux requêtes
simultanées lanceraient deux recherches en grille identiques.
"""
from __future__ import annotations

import threading

import numpy as np
import pandas as pd

import forecast as fc
import queries as q
from data_manager import DataManager

# Fenêtre d'entraînement du backtest — même valeur que `forecast_archive.FORECAST_SPLIT`.
# Recopiée plutôt qu'importée : ni l'un ni l'autre ne doit dépendre de l'autre.
FORECAST_SPLIT = "2021-12-01"

# Grilles de décalage exposées au curseur « Vérifier les décalages retenus » de la page
# de prévision (courbes pré-calculées par web_export, voir page_previsions).
LAG_GRIDS = {
    "rate": ("kr", "Credit_Logement_Taux_Interet", range(0, 13)),
    "intentions": ("ki", "Intentions_Achat_Logement", range(0, 19)),
    "unemployment": ("kc", "Taux_Chomage_BIT", range(0, 13)),
}

_REQUIRED_MACRO = {"OAT_10ans", "Euribor_3M", "Credit_Logement_Taux_Interet",
                   "Intentions_Achat_Logement", "Taux_Chomage_BIT"}

_lock = threading.Lock()
_state: dict = {}


class EngineUnavailable(RuntimeError):
    """Les séries d'entrée ne permettent pas de calibrer le modèle (macro incomplète)."""


# ------------------------------------------------------------------ sérialisation
def _iso(ts) -> str:
    """Date en `YYYY-MM-DD`, **toujours**.

    Le format des clés de date est figé ici et vérifié par `tests/test_api_contract.py`.
    C'est le piège que le patron signale nommément : une requête qui réussit et renvoie
    zéro ligne parce qu'un côté écrit `2025-03` et l'autre `2025-03-01`.
    """
    return pd.Timestamp(ts).strftime("%Y-%m-%d")


def _num(v):
    """numpy.float64 → float, NaN → None (JSON n'a pas de NaN)."""
    if v is None:
        return None
    f = float(v)
    return None if np.isnan(f) else f


def _series(frame: pd.DataFrame, date_col: str, cols: dict[str, str]) -> list[dict]:
    """DataFrame → [{date, <clés>}], dates ISO et valeurs JSON-propres."""
    out = []
    for _, r in frame.iterrows():
        row = {"date": _iso(r[date_col])}
        row.update({out_key: _num(r[src]) for out_key, src in cols.items()})
        out.append(row)
    return out


# ------------------------------------------------------------------ état partagé
def _load():
    """Connexion + frames + modèles ajustés, calculés une seule fois."""
    with _lock:
        if _state:
            return _state
        con = q.open_warehouse()
        frames = DataManager().read_frames()
        macro = frames[2]
        tx12 = q.transactions_run_rate(con)

        if tx12.dropna().empty or not _REQUIRED_MACRO.issubset(set(macro.columns)):
            raise EngineUnavailable(
                "Séries macro incomplètes — le modèle ne peut pas être calibré. "
                f"Colonnes manquantes : {sorted(_REQUIRED_MACRO - set(macro.columns))}")

        rate = fc.fit_rate_model(macro)
        lags = fc.search_tx_lags(macro, tx12, split=FORECAST_SPLIT)
        tx = fc.fit_tx_model(macro, tx12, split=FORECAST_SPLIT, **lags)
        court = fc.court_terme(macro, tx12, split=FORECAST_SPLIT)

        _state.update(con=con, macro=macro, tx12=tx12,
                      rate=rate, lags=lags, tx=tx, court=court)
        return _state


def reset():
    """Vide l'état (tests, ou données rafraîchies sous le serveur)."""
    with _lock:
        _state.clear()


def _band():
    """La bande calibrée, ou None si l'archive n'a pas encore été étalonnée.

    Import tardif : `forecast_archive` n'est pas une dépendance du moteur de calcul, et
    l'absence de la table ne doit jamais empêcher une projection — elle retombe alors sur
    la bande de largeur constante.
    """
    try:
        import forecast_archive as fa
        return fa.read_band()
    except Exception:                                   # noqa: BLE001
        return None


# ------------------------------------------------------------------ questions métier
def health() -> dict:
    """L'API répond-elle, et sur quelles données ?"""
    try:
        s = _load()
        obs = s["tx"]["frame"]
        # DEUX dates, et il fallait les distinguer : le champ unique s'appelait
        # `transactions_last_month` mais reportait la dernière ligne de la frame AJUSTÉE,
        # bornée par le prédicteur le plus en retard (le chômage BIT, trimestriel, entrant
        # avec kc=0). Il annonçait donc « avril » quand l'IGEDD publie jusqu'à juin : de
        # quoi conclure que les ventes ont deux mois de retard, ce qui est faux.
        return {
            "status": "ok",
            "datasets": sorted(DataManager().dataset_sources().items()),
            "transactions_last_month": _iso(s["tx12"].dropna().index.max()),
            "model_last_fitted_month": _iso(obs["Date"].iloc[-1]),
            "macro_last_month": _iso(pd.to_datetime(s["macro"]["Date"]).max()),
            "forecast_split": FORECAST_SPLIT,
        }
    except EngineUnavailable as e:
        return {"status": "degraded", "detail": str(e)}


def rate_model() -> dict:
    """Étage 1 : le taux de crédit expliqué par l'OAT 10 ans et l'Euribor 3 mois."""
    s = _load()
    rm = s["rate"]
    b = [float(x) for x in rm["beta"]]
    # `lag` : le délai de répercussion des taux de marché sur le barème des banques, et
    # `projected` : les mois à venir que les taux de marché DÉJÀ publiés déterminent, sans
    # aucune hypothèse. Voir `forecast.rate_path`.
    path = fc.rate_path(s["macro"], rm["beta"], rm["lag"])
    return {
        "r2": _num(rm["r2"]),
        "rmse": _num(rm["rmse"]),
        "lag": int(rm["lag"]),
        # Un seul coefficient de marché depuis le retrait de l'Euribor : `marche` reste
        # exposé sous ce nom, le front et les tests le lisant ainsi, mais il ne somme plus
        # rien — il EST le coefficient de l'OAT, et se lit donc tel quel.
        "coefficients": {"intercept": b[0], "oat": b[1], "marche": b[1]},
        # `rate` = la valeur publiée, recalée sur le dernier taux observé ; `modelled` = la
        # sortie brute du même modèle, qui prolonge la courbe d'ajustement sans rupture.
        "projected": [{"date": _iso(r.Date), "rate": _num(r.taux),
                       "modelled": _num(r.modelled), "source": _iso(r.source)}
                      for r in path.itertuples()],
        "series": _series(rm["frame"], "Date", {"observed": "obs", "modelled": "fit"}),
    }


def transactions_model() -> dict:
    """Étage 2 : les ventes anciennes (cumul 12 mois) et le backtest hors échantillon."""
    s = _load()
    tm, bt = s["tx"], s["tx"]["backtest"]
    b = [float(x) for x in tm["beta"]]
    # PROVENANCE et INCERTITUDE de l'équation. Elle était publiée en coefficients nus :
    # ni la période d'ajustement, ni le nombre d'observations, ni le moindre écart-type —
    # donc présentée comme un fait alors que c'est une estimation. Les deux jeux
    # d'écarts-types sont renvoyés parce que leur ÉCART est l'information (voir
    # `forecast.ols_se`) : la correction d'autocorrélation les multiplie par 2 à 3.
    d = fc._design(fc._macro_indexed(s["macro"]), s["tx12"], **s["lags"])
    se = fc.ols_se(d[["rate", "intent", "chom"]].values, d["tx12"].values, tm["beta"])
    keys = ["intercept", "rate", "intentions", "unemployment"]
    return {
        "r2": _num(tm["r2"]),
        "rmse": _num(tm["rmse"]),
        "lags": {k: int(v) for k, v in s["lags"].items()},
        "coefficients": {"intercept": b[0], "rate": b[1], "intentions": b[2],
                         "unemployment": b[3]},
        "fit": {
            "n": int(len(d)),
            "start": _iso(d.index[0]),
            "end": _iso(d.index[-1]),
            "se_ols": {k: _num(v) for k, v in zip(keys, se["ols"])},
            "se_nw": {k: _num(v) for k, v in zip(keys, se["nw"])},
            "nw_lags": se["nw_lags"],
            "residuals": _series(
                tm["frame"].assign(resid=tm["frame"]["obs"] - tm["frame"]["fit"]),
                "Date", {"resid": "resid"}),
        },
        "backtest": {
            "split": bt["split"],
            "n_test": int(bt["n_test"]),
            "mape": _num(bt.get("mape")),
            "rmse": _num(bt.get("rmse")),
            "series": (_series(bt["frame"], "Date", {"observed": "obs", "predicted": "pred"})
                       if "frame" in bt else []),
        },
        "series": _series(tm["frame"], "Date", {"observed": "obs", "fitted": "fit"}),
    }


def _anchor(s) -> float:
    """Le recalage de la projection — un seul point de calcul pour la projection publiée et
    sa décomposition, sinon les deux pourraient ne plus s'additionner."""
    return fc.anchor_of(s["tx"], s["tx12"], macro=s["macro"], lags=s["lags"])


def projection(horizon: int = 18) -> dict:
    """Projection à horizon : les décalages déjà observés fixent les mois à venir."""
    s = _load()
    bt = s["tx"]["backtest"]
    sigma = float(bt["rmse"]) if "rmse" in bt else float(s["tx"]["rmse"])
    # Recalage sur le dernier point observé, et bande calibrée sur les erreurs passées :
    # les deux viennent de `forecast_archive`, qui est le juge du modèle. La projection
    # publiée est donc corrigée par sa propre feuille de match, ce qui est le seul emploi
    # honnête d'une archive de prévisions.
    path = fc.forecast_path(s["macro"], s["tx12"], s["lags"], s["tx"]["beta"], sigma,
                            horizon=horizon, anchor=_anchor(s),
                            band=_band(), court=s["court"])
    if path is None or path.empty:
        return {"available": False, "reason": "lags_too_short", "series": []}
    rows = _series(path, "Date", {"predicted": "pred", "lo": "lo", "hi": "hi"})
    for row, assured in zip(rows, path["assured"]):
        row["assured"] = bool(assured)
    last_obs = _num(s["tx12"].dropna().iloc[-1])
    end = _num(path["pred"].iloc[-1])
    # Horizon réellement INFORMATIF : le dernier mois où la trajectoire bouge encore.
    # Au-delà, tous les prédicteurs sont reportés à plat et la courbe répète sa dernière
    # valeur — 8 mois de ligne plate sur 18 dans la configuration actuelle (kr=10). Publier
    # « horizon 18 mois » sans le dire laisse croire à 18 mois de prévision. Mesuré sur la
    # trajectoire elle-même plutôt que dérivé des décalages : reste juste si le modèle
    # change de prédicteurs.
    vals = [float(v) for v in path["pred"]]
    informative = 1
    for i in range(len(vals) - 1, 0, -1):
        if abs(vals[i] - vals[i - 1]) > 1.0:
            informative = i + 1
            break
    # `anchor` et `fade_months` sont EXPOSÉS parce que la projection n'est pas la sortie
    # brute de l'étage 2 : on lui ajoute l'écart observé−ajusté du dernier mois, avec un
    # poids qui s'éteint linéairement. Sans ces deux nombres, la formule publiée sur la
    # page ne permet PAS de refaire le calcul — et un lecteur qui la vérifierait trouverait
    # un écart sans comprendre d'où il vient.
    return {
        "available": True,
        "horizon_months": len(path),
        "informative_months": informative,
        "assured_months": int(path["assured"].sum()),
        "anchor": _num(_anchor(s)),
        "fade_months": int(fc.FADE_MONTHS),
        # Le modèle de court terme (sans intentions d'achat) vers lequel la projection
        # penche aux premiers mois, avec le même poids que le recalage.
        "court": {"beta": [_num(b) for b in s["court"]["beta"]],
                  "lags": {k: int(v) for k, v in s["court"]["lags"].items()},
                  "anchor": _num(s["court"]["anchor"])},
        "predictors": _predictor_horizons(s, path),
        "sigma": sigma,
        "last_observed": last_obs,
        "end_value": end,
        "end_change_pct": (end / last_obs - 1) * 100 if last_obs else None,
        "series": rows,
    }


def scenario_oat(horizon: int = 18) -> dict | None:
    """La même projection, avec le crédit que les OAT DÉJÀ publiées déterminent (étage 1).

    Un SCÉNARIO, pas une seconde prévision : prolonger ainsi le taux dans l'étage 2 a dégradé
    l'erreur en rétro-simulation (journal 06, `reperes.REFUTATIONS`). Aucune fourchette ne
    l'accompagne donc, et la prévision centrale garde le dernier taux publié. Même appel à
    `forecast_path` que `projection`, seul le taux de crédit des mois à venir change."""
    s = _load()
    chemin = fc.rate_path(s["macro"], s["rate"]["beta"], s["rate"]["lag"])
    if chemin.empty:
        return None
    m = s["macro"].copy()
    m["Date"] = pd.to_datetime(m["Date"])
    m = m.set_index("Date")
    col = "Credit_Logement_Taux_Interet"
    for r in chemin.itertuples():
        if r.Date not in m.index or pd.isna(m.loc[r.Date, col]):
            m.loc[r.Date, col] = r.taux
    m = m.sort_index().reset_index()
    bt = s["tx"]["backtest"]
    sigma = float(bt["rmse"]) if "rmse" in bt else float(s["tx"]["rmse"])
    path = fc.forecast_path(m, s["tx12"], s["lags"], s["tx"]["beta"], sigma, horizon=horizon,
                            anchor=_anchor(s), band=_band(), court=s["court"])
    if path is None or path.empty:
        return None
    fin = chemin.iloc[-1]
    return {"series": _series(path, "Date", {"predicted": "pred"}),
            "credit": {"date": _iso(fin["Date"]), "rate": _num(fin["taux"])}}


def decomposition(horizon: int) -> dict | None:
    """D'où vient le mouvement projeté entre le dernier mois observé et l'horizon `horizon`.

    La projection vaut, à chaque mois, l'équation de l'étage 2 plus un recalage (l'écart
    entre le marché réel et l'équation, qui s'éteint). Le mouvement se partage donc
    EXACTEMENT en deux familles :
      * l'effet de chaque entrée : coefficient × (valeur qui pilote le mois cible − valeur
        qui pilote le dernier mois observé), avec la même règle de report à plat que la
        projection (`forecast.inputs_at`) ;
      * la résorption de l'écart : ce qui reste du recalage à l'horizon, moins l'écart
        constaté au dernier mois observé.
    La somme redonne au chiffre près « projection(horizon) − dernier chiffre observé » —
    c'est la condition pour la publier, et `tests/test_decomposition.py` la vérifie.

    C'est la question que le lecteur se pose devant le verdict (« pourquoi ? »), et la
    réponse n'est pas celle qu'il attend : à la mesure du 2026-10-20, l'essentiel du recul
    annoncé venait de l'écart qui se résorbe, pas d'un indicateur qui se dégrade.
    """
    s = _load()
    obs = s["tx12"].dropna()
    if obs.empty or horizon < 1:
        return None
    m = fc._macro_indexed(s["macro"])
    lags, beta = s["lags"], s["tx"]["beta"]
    last_vals = {}
    for col in fc.TX_PREDICTORS:
        serie = m[col].dropna()
        if serie.empty:
            return None
        last_vals[col] = float(serie.iloc[-1])
    t0 = obs.index.max()
    cible = t0 + pd.DateOffset(months=horizon)
    v0, _ = fc.inputs_at(m, t0, lags, last_vals)
    vh, _ = fc.inputs_at(m, cible, lags, last_vals)
    eq0 = float(beta[0] + sum(b * v for b, v in zip(beta[1:], v0)))
    eqh = float(beta[0] + sum(b * v for b, v in zip(beta[1:], vh)))
    # Le point publié mélange le modèle complet et celui de court terme (sans intentions),
    # avec le poids `w` du recalage : chaque effet est mélangé de même, et la somme redonne
    # toujours exactement la projection.
    w = fc._fade(horizon, fc.FADE_MONTHS)
    court = s["court"]
    cb, cl = court["beta"], court["lags"]
    c0 = fc.court_inputs_at(m, t0, cl, last_vals)
    ch = fc.court_inputs_at(m, cible, cl, last_vals)
    effet_court = {"kr": float(cb[1]) * (ch[0] - c0[0]), "ki": 0.0,
                   "kc": float(cb[2]) * (ch[1] - c0[1])}
    ceq0 = float(cb[0] + cb[1] * c0[0] + cb[2] * c0[1])
    ceqh = float(cb[0] + cb[1] * ch[0] + cb[2] * ch[1])
    ecart_actuel = float(obs.iloc[-1]) - ((1 - w) * eq0 + w * ceq0)
    ecart_restant = ((1 - w) * float(_anchor(s)) + w * float(court["anchor"])) * w
    eqh = (1 - w) * eqh + w * ceqh

    def _mois_lu(col, t, lag):
        """Le mois dont la valeur est réellement utilisée (le dernier publié si reporté)."""
        voulu = t - pd.DateOffset(months=int(lag))
        dernier = m[col].dropna().index.max()
        return min(voulu, dernier), voulu > dernier

    entrees = []
    for (col, label, key), b, a, z in zip(_TX_INPUTS, beta[1:], v0, vh):
        lag = int(lags[key])
        m0, rep0 = _mois_lu(col, t0, lag)
        mh, reph = _mois_lu(col, cible, lag)
        entrees.append({
            "cle": key, "label": label, "lag": lag,
            "de": {"mois": _iso(m0), "valeur": _num(a)},
            "a": {"mois": _iso(mh), "valeur": _num(z), "reporte": bool(reph)},
            "effet": _num((1 - w) * float(b) * (z - a) + w * effet_court[key]),
        })
    return {
        "horizon": int(horizon),
        "depuis": {"mois": _iso(t0), "valeur": _num(obs.iloc[-1])},
        "cible": {"mois": _iso(cible), "valeur": _num(eqh + ecart_restant)},
        "entrees": entrees,
        "ecart_actuel": _num(ecart_actuel),
        "ecart_restant": _num(ecart_restant),
        "resorption": _num(ecart_restant - ecart_actuel),
        "part_court_terme": _num(w),
        # Depuis quand le marché se tient du même côté de l'équation : le recalage suppose
        # que l'écart se résorbe, et le lecteur doit savoir s'il l'a fait récemment.
        "ecart_depuis": _ecart_depuis(s["tx"], t0, ecart_actuel),
    }


def _ecart_depuis(model, t0, ecart_actuel: float) -> str | None:
    """Premier mois de la série ininterrompue de résidus du même signe que l'écart actuel.

    Les résidus sont ceux de l'ajustement (marché − équation), lus en remontant depuis la
    fin du frame ; l'écart au dernier mois de ventes (`t0`) ouvre la série. Rend `t0` si le
    dernier résidu ajusté est déjà de l'autre signe, None sans frame ou sans écart.
    """
    frame = model.get("frame") if isinstance(model, dict) else None
    if frame is None or frame.empty or not ecart_actuel:
        return None
    f = frame.assign(Date=pd.to_datetime(frame["Date"])).sort_values("Date")
    signe = np.sign(ecart_actuel)
    debut = t0
    for date, r in zip(f["Date"][::-1], (f["obs"] - f["fit"])[::-1]):
        if np.sign(r) != signe:
            break
        debut = date
    return _iso(debut)


#: Libellés des trois entrées de l'étage 2, dans l'ordre où elles apparaissent dans
#: l'équation publiée. Colonne macro -> (libellé, clé du décalage).
_TX_INPUTS = [("Credit_Logement_Taux_Interet", "taux de crédit", "kr"),
              ("Intentions_Achat_Logement", "intentions d'achat", "ki"),
              ("Taux_Chomage_BIT", "taux de chômage", "kc")]


def _predictor_horizons(s, path) -> list[dict]:
    """Jusqu'à quel mois projeté CHAQUE entrée est encore une valeur observée.

    `informative_months` dit quand la trajectoire cesse de bouger ; il est piloté par le
    prédicteur qui tient le plus longtemps — le taux, avec ses dix mois d'avance. Mais les
    trois entrées ne s'épuisent pas ensemble, et l'écart est large : avec `kc = 0`, le
    chômage est reporté à plat DÈS LE PREMIER mois projeté (il a déjà deux mois de retard
    sur les ventes), et les intentions tiennent trois mois. Autrement dit le modèle tourne
    sur une entrée vivante sur trois à partir du quatrième mois — un fait que « 10 mois
    pilotés par des indicateurs déjà publiés » laisse croire meilleur qu'il n'est.
    """
    m = fc._macro_indexed(s["macro"])
    out = []
    for col, label, key in _TX_INPUTS:
        obs = m[col].dropna()
        if obs.empty:
            continue
        lag = int(s["lags"][key])
        derniers = 0                       # nb de mois projetés encore adossés à l'observé
        for h, t in enumerate(path["Date"], start=1):
            v = m[col].get(pd.Timestamp(t) - pd.DateOffset(months=lag))
            if v is None or pd.isna(v):
                break
            derniers = h
        out.append({
            "label": label,
            "lag": lag,
            "last_observed": _iso(obs.index[-1]),
            "observed_months": derniers,
            "held_value": _num(obs.iloc[-1]),
        })
    return out


def lag_sensitivity(predictor: str) -> dict:
    """Sensibilité du modèle au décalage d'UN prédicteur, les deux autres figés.

    Renvoie la courbe R² **entière** plutôt qu'un point : le front peut alors déplacer son
    curseur sans un aller-retour réseau par cran, ce qui est le seul moyen d'avoir un
    curseur fluide sur une API distante.
    """
    if predictor not in LAG_GRIDS:
        raise KeyError(predictor)
    s = _load()
    key, macro_col, grid = LAG_GRIDS[predictor]
    retained = int(s["lags"][key])

    curve = []
    for lag in grid:
        trial = dict(s["lags"])
        trial[key] = int(lag)
        fit = fc.fit_tx_model(s["macro"], s["tx12"], split=FORECAST_SPLIT, **trial)
        curve.append({"lag": int(lag), "r2": _num(fit["r2"])})

    pred_frame = s["macro"][["Date", macro_col]].dropna(subset=[macro_col]).copy()
    pred_frame["Date"] = pd.to_datetime(pred_frame["Date"])
    return {
        "predictor": predictor,
        "macro_column": macro_col,
        "retained_lag": retained,
        "retained_r2": _num(s["tx"]["r2"]),
        "curve": curve,
        "predictor_series": _series(pred_frame, "Date", {"value": macro_col}),
        "transactions_series": _series(s["tx"]["frame"], "Date", {"value": "obs"}),
    }


def scenario_baseline() -> dict:
    """Valeurs actuelles réelles servant d'ancrage aux scénarios."""
    s = _load()
    mi = s["macro"].set_index("Date").sort_index()
    intent = mi["Intentions_Achat_Logement"].dropna()
    mu, sd = float(intent.mean()), float(intent.std())
    last = float(intent.iloc[-1])
    return {
        "oat": _num(mi["OAT_10ans"].dropna().iloc[-1]),
        "euribor": _num(mi["Euribor_3M"].dropna().iloc[-1]),
        "rate_now": _num(mi["Credit_Logement_Taux_Interet"].dropna().iloc[-1]),
        "intentions": last,
        "intentions_mean": mu,
        "intentions_std": sd,
        "intentions_z": (last - mu) / sd if sd > 0 else 0.0,
        "unemployment": _num(mi["Taux_Chomage_BIT"].dropna().iloc[-1]),
        "tx_now": _num(s["tx12"].dropna().iloc[-1]),
    }


def run_scenario(oat=None, euribor=None, unemployment=None, intentions_z=None) -> dict:
    """Effet à terme d'un jeu d'hypothèses macro sur les transactions.

    Approche en écart, ancrée sur les valeurs actuelles réelles : les sensibilités
    estimées sont appliquées aux VARIATIONS, pas aux niveaux (le modèle de taux
    sur-prédit le niveau courant, cf. `forecast.scenario`).
    """
    s = _load()
    base = scenario_baseline()
    z = base["intentions_z"] if intentions_z is None else float(intentions_z)
    # `euribor` reste accepté pour ne pas casser les appelants, mais n'entre plus dans le
    # calcul du taux : voir `forecast.RATE_DRIVER`.
    scen = {
        "oat": base["oat"] if oat is None else float(oat),
        "euribor": base["euribor"] if euribor is None else float(euribor),
        "chom": base["unemployment"] if unemployment is None else float(unemployment),
        "intent": base["intentions_mean"] + z * base["intentions_std"],
    }
    res = fc.scenario(s["rate"]["beta"], s["tx"]["beta"],
                      {"oat": base["oat"], "euribor": base["euribor"],
                       "intent": base["intentions"], "chom": base["unemployment"],
                       "rate_now": base["rate_now"], "tx_now": base["tx_now"]},
                      scen)
    tx0 = base["tx_now"]
    return {
        "baseline": base,
        "assumptions": {"oat": scen["oat"], "euribor": scen["euribor"],
                        "unemployment": scen["chom"], "intentions_z": z,
                        "intentions": scen["intent"]},
        "rate": _num(res["rate"]),
        "rate_change": _num(res["d_rate"]),
        "transactions": _num(res["tx"]),
        "transactions_change": _num(res["d_tx"]),
        "transactions_change_pct": (res["d_tx"] / tx0 * 100) if tx0 else None,
    }


def transactions_run_rate() -> dict:
    """La série pilote elle-même : ventes anciennes en cumul 12 mois (IGEDD).

    Exposée parce que le front calcule EN LOCAL l'élasticité vers les ventes société
    importées — celles-ci ne quittent jamais le navigateur, donc leur régression ne peut
    pas se faire ici (voir `web/README.md`, « ventes société »).
    """
    s = _load()
    ser = s["tx12"].dropna()
    return {"series": [{"date": _iso(d), "value": _num(v)} for d, v in ser.items()]}


def permits_run_rate(housing_type: str, metric: str = "Permis") -> dict:
    """Permis (ou mises en chantier) en cumul 12 mois, pour un type de logement.

    Même cadence que la série de transactions, pour que les deux drivers amont soient
    comparés à armes égales côté front.
    """
    if metric not in ("Permis", "MisesEnChantier"):
        raise ValueError(metric)
    s = _load()
    df = q.monthly(s["con"], "sitadel", [metric], windows=(12,), types=[housing_type])
    col = f"{metric}_12M"
    df = df.dropna(subset=[col])
    return {
        "housing_type": housing_type,
        "metric": metric,
        "series": _series(df, "Date", {"value": col}),
    }


def housing_types() -> dict:
    """Les types de logement disponibles, pour peupler le sélecteur du front."""
    s = _load()
    rows = q.rows(s["con"], 'SELECT DISTINCT Type FROM sitadel ORDER BY Type')
    return {"types": [r["Type"] for r in rows]}
