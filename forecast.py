"""
Prospective module: turn the site's real leading indicators into a small, transparent
two-stage model of existing-home transactions, plus a scenario engine.

Two-stage econometrics (plain OLS via numpy — no extra dependency):
  Stage 1  credit rate  ~ OAT 10y (lagged, see search_rate_lag; Euribor removed 2026-08-25)
  Stage 2  transactions ~ credit rate(lag) + purchase-intentions(lag) + unemployment(lag)

Everything is fit on the REAL national series (macro.csv + IGEDD ventes_ancien.csv). The
transactions target is the 12-month rolling sum (the published "ventes sur un an").
A train/test split (fit ≤2021, predict 2022→) provides an honest out-of-sample backtest.
"""
import numpy as np
import pandas as pd

# Stage-2 predictor columns and the sign we expect (for display / sanity only).
TX_PREDICTORS = ["Credit_Logement_Taux_Interet", "Intentions_Achat_Logement", "Taux_Chomage_BIT"]


def ols(X, y):
    """Ordinary least squares with intercept. X:(n,k), y:(n,). Returns (beta[k+1], r2,
    rmse, pred) where beta[0] is the intercept."""
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    X1 = np.column_stack([np.ones(len(X)), X])
    beta, *_ = np.linalg.lstsq(X1, y, rcond=None)
    pred = X1 @ beta
    ss_res = float(((y - pred) ** 2).sum())
    ss_tot = float(((y - y.mean()) ** 2).sum())
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 0.0
    rmse = float(np.sqrt(ss_res / len(y))) if len(y) else float("nan")
    return beta, r2, rmse, pred


#: Fenêtre de la correction de Newey-West. Avec une autocorrélation des résidus de 0,88 au
#: premier retard, la règle usuelle (≈ 4 sur 270 points) sous-corrige massivement : elle est
#: calibrée pour des résidus faiblement dépendants. Douze mois — un cycle annuel complet —
#: est le choix conservateur, et il est DIT sur la page plutôt que caché.
NW_LAGS = 12


def ols_se(X, y, beta, nw_lags=NW_LAGS):
    """Écarts-types des coefficients : naïfs (OLS) ET corrigés de l'autocorrélation.

    Publier une équation sans incertitude, c'est la présenter comme un fait alors que c'est
    une estimation. Les deux sont renvoyés à dessein, parce que leur ÉCART est
    l'information : les écarts-types OLS supposent des résidus indépendants, hypothèse que
    ce modèle viole ouvertement (autocorrélation 0,88, Durbin-Watson 0,24). Montrer les
    deux dit d'un coup l'ampleur du problème.

    Correction de Newey-West (HAC, noyau de Bartlett) : sandwich A⁻¹ S A⁻¹ avec
    A = X'X et S = Σ u²xx' + Σ_j w_j Σ (u_t u_{t−j})(x_t x'_{t−j} + x_{t−j} x'_t),
    w_j = 1 − j/(L+1).

    ⚠️ Même corrigés, ces écarts-types restent une BORNE BASSE de l'incertitude réelle :
    sur deux séries tendancielles régressées en niveau, une part du lien peut être fortuite,
    et aucune correction d'écart-type ne répare ça. C'est le backtest qui tranche, pas eux.

    Renvoie {"ols": [...], "nw": [...], "nw_lags": L}, intercept en premier.
    """
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    X1 = np.column_stack([np.ones(len(X)), X])
    n, k = X1.shape
    u = y - X1 @ np.asarray(beta, dtype=float)
    A_inv = np.linalg.pinv(X1.T @ X1)

    sigma2 = float((u ** 2).sum()) / max(n - k, 1)
    se_ols = np.sqrt(np.diag(A_inv * sigma2))

    S = (X1 * (u ** 2)[:, None]).T @ X1
    for j in range(1, min(int(nw_lags), n - 1) + 1):
        w = 1.0 - j / (nw_lags + 1.0)
        Xt, Xl, ut, ul = X1[j:], X1[:-j], u[j:], u[:-j]
        G = (Xt * (ut * ul)[:, None]).T @ Xl
        S = S + w * (G + G.T)
    se_nw = np.sqrt(np.abs(np.diag(A_inv @ S @ A_inv)))
    return {"ols": [float(x) for x in se_ols], "nw": [float(x) for x in se_nw],
            "nw_lags": int(nw_lags)}


def build_target(df_ventes_ancien):
    """12-month rolling sum of national existing-home transactions (IGEDD), indexed by
    Date. Reproduces the published 'ventes sur un an' series.

    N'est plus appelée au runtime depuis la phase 4 : la série pilote vient de
    `queries.transactions_run_rate()`, en SQL. Comme les agrégations d'`analysis.py`,
    cette fonction est CONSERVÉE comme implémentation de référence — c'est elle que
    `tests/test_queries_parity.py` compare à la requête. Ne pas la supprimer.
    """
    tx = df_ventes_ancien.groupby("Date")["Transactions"].sum().sort_index()
    return tx.rolling(12).sum().rename("tx12")


def _macro_indexed(df_macro):
    """Date-indexed macro with unemployment interpolated to monthly (it is quarterly).

    L'interpolation remplit les mois INTERMÉDIAIRES, jamais au-delà de la dernière
    observation. `limit_direction="both"`, utilisé jusqu'ici, prolongeait la série de
    jusqu'à trois mois en recopiant le dernier trimestre publié — et comme la valeur
    n'était alors plus NaN, `forecast_path` ne déclenchait pas son report explicite et
    marquait le point `assured=True`. L'hypothèse était faite, elle n'était plus signalée.
    `limit_area="inside"` la laisse manquante, donc visible.
    """
    m = df_macro.set_index("Date").sort_index().copy()
    if "Taux_Chomage_BIT" in m:
        m["Taux_Chomage_BIT"] = m["Taux_Chomage_BIT"].interpolate(limit_area="inside")
    return m


#: Grille du délai de répercussion des taux de marché sur le taux de crédit (étage 1).
RATE_LAG_GRID = range(0, 13)


def search_rate_lag(df_macro, grid=RATE_LAG_GRID, min_obs=100):
    """Le délai, en mois, entre un mouvement des taux de marché et le barème des banques.

    Le crédit immobilier français est à taux fixe et les banques publient des barèmes
    qu'elles lissent : leur réaction à l'OAT n'est pas instantanée. Ignorer ce délai — ce
    que faisait ce modèle — coûte cher, et de façon mesurable : R² 0,838 contre 0,932, RMSE
    0,474 contre 0,307, et **0,744 contre 0,432 hors échantillon** sur un test entraîné
    jusqu'en 2019 et jugé sur le choc de taux qu'il n'avait pas vu.

    Le délai est CHERCHÉ et non figé, mais il est remarquablement stable : refait à chaque
    millésime annuel depuis 2012, il reste entre 5 et 7 mois et ne s'effondre jamais à
    zéro. Le profil du R² monte franchement jusqu'à 6-7 mois puis redescend — la forme
    d'une vraie relation d'avance, à ne pas confondre avec le cas des permis de construire
    (voir CLAUDE.md), où la courbe décroît dès le premier mois et où il n'y a donc aucune
    avance à exploiter.

    Le décalage retenu vaut 7 mois, et il ne change pas selon qu'on régresse sur l'OAT seul
    ou sur l'OAT et l'Euribor — c'est une propriété de la transmission, pas de la
    spécification.
    """
    m = _macro_indexed(df_macro)
    best = None
    for k in grid:
        d = _rate_design(m, k)
        if len(d) < min_obs:
            continue
        _, r2, _, _ = ols(d[["oat"]].values, d["rate"].values)
        if best is None or r2 > best[0]:
            best = (r2, int(k))
    return 0 if best is None else best[1]


#: Le SEUL taux de marché de l'étage 1. L'Euribor 3 mois en a été retiré le 2026-08-25 :
#: mesuré, il n'apportait rien en ajustement (R² 0,9320 contre 0,9282) et DÉGRADAIT de 19 %
#: hors échantillon (RMSE 0,432 contre 0,348), signature d'un régresseur colinéaire — r 0,83
#: avec l'OAT, VIF 3,24 — qui ajuste du bruit. L'argument économique va dans le même sens :
#: le crédit immobilier français est à taux FIXE, adossé à du financement long, donc c'est
#: l'OAT 10 ans qui le tarife ; l'Euribor décrit un coût court, de second ordre pour un prêt
#: de vingt ans. Il reste une série publiée du site (page Environnement) — seul son rôle de
#: régresseur tombe.
RATE_DRIVER = "OAT_10ans"


def _rate_design(m, lag):
    """Frame aligné [oat, rate] pour l'étage 1, marché décalé de `lag` mois."""
    X = pd.DataFrame({"oat": m[RATE_DRIVER].shift(lag)})
    return X.join(m["Credit_Logement_Taux_Interet"].rename("rate")).dropna()


def fit_rate_model(df_macro, lag=None):
    """Stage 1: credit rate ~ OAT + Euribor, market rates lagged by `lag` months.

    `lag=None` cherche le délai (voir `search_rate_lag`) ; `lag=0` restitue exactement le
    modèle contemporain d'avant. Returns dict with beta, r2, rmse, lag and an aligned frame
    [Date, obs, fit].
    """
    m = _macro_indexed(df_macro)
    lag = search_rate_lag(df_macro) if lag is None else int(lag)
    d = _rate_design(m, lag)
    beta, r2, rmse, pred = ols(d[["oat"]].values, d["rate"].values)
    frame = pd.DataFrame({"Date": d.index, "obs": d["rate"].values, "fit": pred})
    return {"beta": beta, "r2": r2, "rmse": rmse, "lag": lag, "frame": frame}


def rate_path(df_macro, beta, lag):
    """Taux de crédit des mois à venir que les taux de marché DÉJÀ PUBLIÉS déterminent.

    C'est la conséquence la plus utile du délai, et elle n'existait pas avant : puisque le
    barème des banques réagit avec `lag` mois de retard, les taux de marché des `lag`
    derniers mois fixent déjà le taux de crédit des `lag` mois à venir. Aucune hypothèse
    sur les marchés n'est nécessaire — à comparer avec la fenêtre « sans hypothèse » de la
    prévision de transactions, qui vaut zéro mois sur dix-huit.

    Ancré EN ÉCART sur le dernier taux réellement observé, comme `scenario` : le modèle
    sur-prédit le niveau (les banques ne répercutent pas tout), donc seules ses variations
    sont fiables.

    Renvoie [Date, taux, modelled, source]. `taux` est la valeur PUBLIÉE, recalée ; `modelled`
    est la sortie BRUTE du même modèle, sur laquelle l'ajustement historique est tracé. Les
    deux sont renvoyées parce que n'en montrer qu'une rendait le graphique inintelligible :
    la courbe d'ajustement s'arrêtait au dernier mois observé (à 3,75 %) et la projection
    repartait 0,51 pt plus bas (à 3,24 %), sans que rien n'explique le saut. Avec les deux,
    la courbe brute est continue et l'écart qui la sépare de la courbe publiée EST le biais
    de niveau — visible, et non plus subi. `source` est le mois de marché qui détermine la
    ligne, pour que la page puisse le montrer.
    """
    m = _macro_indexed(df_macro)
    rate = m["Credit_Logement_Taux_Interet"].dropna()
    oat = m[RATE_DRIVER].dropna()
    cols = ["Date", "taux", "modelled", "source"]
    if rate.empty or oat.empty or lag <= 0:
        return pd.DataFrame(columns=cols)
    last, marche = rate.index.max(), oat.index.max()
    base_o = oat.get(last - pd.DateOffset(months=lag))
    if base_o is None or pd.isna(base_o):
        return pd.DataFrame(columns=cols)

    rows = []
    for h in range(1, lag + 1):
        t = last + pd.DateOffset(months=h)
        src = t - pd.DateOffset(months=lag)
        if src > marche:
            break
        o = oat.get(src)
        if o is None or pd.isna(o):
            break
        rows.append({"Date": t,
                     "taux": float(rate.iloc[-1] + beta[1] * (o - base_o)),
                     "modelled": float(beta[0] + beta[1] * o),
                     "source": src})
    return pd.DataFrame(rows, columns=cols)


def _design(m, tx12, kr, ki, kc):
    """Aligned design matrix for Stage 2 with the given lead-lags (months)."""
    X = pd.DataFrame({
        "rate": m["Credit_Logement_Taux_Interet"].shift(kr),
        "intent": m["Intentions_Achat_Logement"].shift(ki),
        "chom": m["Taux_Chomage_BIT"].shift(kc),
    })
    return X.join(tx12).dropna()


def _grid_common_index(m, tx12, kr_range, ki_range, kc_range, split=None):
    """The months usable by EVERY candidate in the lag grid.

    A larger lag shifts a predictor further forward and so loses more rows at the start of
    the sample: scored on their own natural windows, two candidates are fitted on different
    numbers of observations (here 216 to 228), and their R² are not directly comparable —
    part of the gap between them is just the sample changing underneath. Restricting every
    candidate to this common index makes the comparison apples-to-apples, at the cost of a
    few early months.

    Returns a DatetimeIndex (possibly empty when the grid is wider than the sample).
    """
    cols = {"rate": "Credit_Logement_Taux_Interet",
            "intent": "Intentions_Achat_Logement",
            "chom": "Taux_Chomage_BIT"}
    full = pd.DataFrame({k: m[v] for k, v in cols.items() if v in m}).join(tx12, how="outer")
    if full.empty or "tx12" not in full:
        return pd.DatetimeIndex([])
    # Complete monthly grid, so shifting by k months is exactly a k-row shift.
    idx = pd.date_range(full.index.min(), full.index.max(), freq="MS")
    full = full.reindex(idx)

    usable = full["tx12"].notna()
    for key, rng in (("rate", kr_range), ("intent", ki_range), ("chom", kc_range)):
        if key not in full:
            return pd.DatetimeIndex([])
        observed = full[key].notna()
        for k in rng:                      # month t must be observed at EVERY lag tested
            usable &= observed.shift(k, fill_value=False)
    if split is not None:
        usable &= idx <= pd.Timestamp(split)
    return idx[usable]


def search_tx_lags(df_macro, tx12, kr_range=range(0, 13), ki_range=range(0, 19, 2),
                   kc_range=range(0, 13, 2), min_obs=60, split=None):
    """Grid-search the predictor lead-lags that maximise R² for Stage 2.

    When `split` is given (a date string), the search is run on the TRAIN window only
    (index ≤ split) — exactly the window the backtest then trains on. This avoids the
    leakage of picking the lags on the full sample (including the test period) and then
    reporting an out-of-sample MAPE on that same period, which flatters the metric.

    Every candidate is scored on the SAME months (see _grid_common_index), so the R² that
    picks the winner reflects the lags alone and not a sample that shrinks as lags grow.
    """
    m = _macro_indexed(df_macro)
    common = _grid_common_index(m, tx12, kr_range, ki_range, kc_range, split)
    if len(common) < min_obs:
        return {"kr": 9, "ki": 4, "kc": 0}
    best = None
    for kr in kr_range:
        for ki in ki_range:
            for kc in kc_range:
                d = _design(m, tx12, kr, ki, kc).reindex(common)
                if d.isna().any().any() or len(d) < min_obs:
                    continue
                _, r2, _, _ = ols(d[["rate", "intent", "chom"]].values, d["tx12"].values)
                if best is None or r2 > best[0]:
                    best = (r2, kr, ki, kc)
    if best is None:
        return {"kr": 9, "ki": 4, "kc": 0}
    return {"kr": best[1], "ki": best[2], "kc": best[3]}


def fit_tx_model(df_macro, tx12, kr, ki, kc, split="2021-12-01"):
    """Stage 2 fit on the full sample + an out-of-sample backtest (train ≤ split).
    Returns beta, r2, rmse, an aligned [Date, obs, fit] frame, and backtest metrics."""
    m = _macro_indexed(df_macro)
    d = _design(m, tx12, kr, ki, kc)
    beta, r2, rmse, pred = ols(d[["rate", "intent", "chom"]].values, d["tx12"].values)
    frame = pd.DataFrame({"Date": d.index, "obs": d["tx12"].values, "fit": pred})

    train = d[d.index <= split]
    test = d[d.index > split]
    bt = {"split": split, "n_test": len(test)}
    if len(train) >= 40 and len(test) >= 6:
        bbeta, _, _, _ = ols(train[["rate", "intent", "chom"]].values, train["tx12"].values)
        tp = bbeta[0] + test[["rate", "intent", "chom"]].values @ bbeta[1:]
        err = test["tx12"].values - tp
        bt["rmse"] = float(np.sqrt((err ** 2).mean()))
        bt["mape"] = float(np.abs(err / test["tx12"].values).mean() * 100)
        bt["frame"] = pd.DataFrame({"Date": test.index, "obs": test["tx12"].values, "pred": tp})
        bt["train_beta"] = bbeta
    return {"beta": beta, "r2": r2, "rmse": rmse, "frame": frame,
            "lags": {"kr": kr, "ki": ki, "kc": kc}, "backtest": bt}


#: Le modèle de COURT TERME : l'étage 2 sans les intentions d'achat. Adopté le 2026-12-12
#: (journal 06) : les intentions, bruyantes d'un mois sur l'autre, gênent les premiers mois
#: et portent les horizons longs. La projection part de ce modèle au premier mois et glisse
#: linéairement vers le modèle complet, atteint au mois `FADE_MONTHS` + 1 (même durée que le
#: recalage, aucune nouvelle durée réglée). Mesuré sur 213 millésimes : 37 % d'erreur en
#: moins à 1-3 mois, 10 % à 4-6, aucune plage dégradée ni en erreur ni en sens.
COURT_PREDICTORS = ["Credit_Logement_Taux_Interet", "Taux_Chomage_BIT"]
_COURT_KEYS = ("kr", "kc")


def _court_design(m, tx12, kr, kc):
    X = pd.DataFrame({"rate": m["Credit_Logement_Taux_Interet"].shift(kr),
                      "chom": m["Taux_Chomage_BIT"].shift(kc)})
    return X.join(tx12).dropna()


def search_court_lags(df_macro, tx12, kr_range=range(0, 13), kc_range=range(0, 13, 2),
                      min_obs=60, split=None):
    """Décalages du modèle de court terme, cherchés comme ceux de `search_tx_lags` : sur la
    fenêtre d'entraînement (≤ `split`) et sur les MÊMES mois pour tous les candidats."""
    m = _macro_indexed(df_macro)
    common = _grid_common_index(m, tx12, kr_range, range(0), kc_range, split)  # intentions non requises
    if len(common) < min_obs:
        return {"kr": 9, "kc": 0}
    best = None
    for kr in kr_range:
        for kc in kc_range:
            d = _court_design(m, tx12, kr, kc).reindex(common)
            if d.isna().any().any():
                continue
            _, r2, _, _ = ols(d[["rate", "chom"]].values, d["tx12"].values)
            if best is None or r2 > best[0]:
                best = (r2, kr, kc)
    return {"kr": 9, "kc": 0} if best is None else {"kr": best[1], "kc": best[2]}


def fit_court_model(df_macro, tx12, kr, kc):
    """Ajustement du modèle de court terme sur tout l'échantillon disponible."""
    m = _macro_indexed(df_macro)
    d = _court_design(m, tx12, kr, kc)
    beta, r2, rmse, pred = ols(d[["rate", "chom"]].values, d["tx12"].values)
    return {"beta": beta, "r2": r2, "rmse": rmse, "lags": {"kr": int(kr), "kc": int(kc)},
            "frame": pd.DataFrame({"Date": d.index, "obs": d["tx12"].values, "fit": pred})}


def court_inputs_at(m, t, lags, last_vals):
    """Les deux entrées du modèle de court terme au mois `t`, report à plat au-delà du
    dernier point publié (même convention que `inputs_at`)."""
    vals = []
    for col, key in zip(COURT_PREDICTORS, _COURT_KEYS):
        v = m[col].get(t - pd.DateOffset(months=int(lags[key])))
        if v is None or pd.isna(v):
            v = last_vals[col]
        vals.append(float(v))
    return vals


def court_anchor(court_model, tx12, macro):
    """Recalage du modèle de court terme au dernier mois de ventes (comme `anchor_of`)."""
    obs = tx12.dropna()
    if obs.empty:
        return 0.0
    m = _macro_indexed(macro)
    last_vals = {}
    for col in COURT_PREDICTORS:
        serie = m[col].dropna() if col in m else pd.Series(dtype=float)
        if serie.empty:
            return 0.0
        last_vals[col] = float(serie.iloc[-1])
    b = court_model["beta"]
    vals = court_inputs_at(m, obs.index.max(), court_model["lags"], last_vals)
    return float(obs.iloc[-1] - (b[0] + b[1] * vals[0] + b[2] * vals[1]))


def court_terme(df_macro, tx12, split=None):
    """Le modèle de court terme prêt pour `forecast_path` : coefficients, décalages, recalage."""
    lags = search_court_lags(df_macro, tx12, split=split)
    mod = fit_court_model(df_macro, tx12, **lags)
    mod["anchor"] = court_anchor(mod, tx12, df_macro)
    return mod


#: Durée sur laquelle le recalage sur le dernier point observé s'éteint linéairement.
#: L'optimum est PLAT : mesuré sur 48 millésimes puis confirmé sur 210, toutes les valeurs
#: entre 6 et 12 mois donnent la même erreur à 0,1 point près. 9 est le milieu de ce
#: plateau, pas un réglage ajusté — c'est ce qui met le paramètre à l'abri du
#: surapprentissage.
FADE_MONTHS = 9


def anchor_of(model, tx12, max_gap=6, *, macro=None, lags=None):
    """Erreur de NIVEAU du modèle au dernier mois de VENTES publié.

    C'est la correction d'ordonnée à l'origine du prévisionniste : le modèle est une
    régression de niveau, il reconstruit la série depuis la macro sans jamais regarder où
    elle se trouve réellement. Son erreur au premier mois projeté vaut donc son résidu
    d'estimation — 4,2 % en moyenne, quand recopier le dernier chiffre connu n'en coûte
    que 1,2 %. Mesurer cet écart et l'ajouter à la trajectoire rend au modèle l'ancrage
    qui lui manque.

    OÙ l'écart est mesuré. Jusqu'au 2026-12-06, sur la DERNIÈRE ligne du frame ajusté,
    c'est-à-dire au dernier mois où les trois prédicteurs décalés sont observés — or le
    chômage est trimestriel et paraît après les ventes, donc ce mois précède le dernier
    chiffre de ventes de un à trois mois. Le marché avait pu bouger entre-temps et la
    courbe projetée démarrait par une marche (956 000 publiées en septembre 2026, 933 000
    projetées en octobre). Avec `macro` et `lags`, l'écart est mesuré au dernier mois de
    VENTES, les prédicteurs pas encore publiés étant reportés à plat comme dans la
    projection (`inputs_at`) : la marche disparaît. Mesuré sur 212 millésimes : +15,7 %
    d'erreur évitée à 1-3 mois, +7,8 % à 4-6, +1,4 % à 7-12, 0 à 13-18, et un bon sens
    meilleur ou égal sur les quatre plages. Refusé le 2026-10-20 par la porte des
    prédicteurs (2 plages sur 4), adopté le 2026-12-06 par la règle des corrections sans
    paramètre (CLAUDE.md, journal 06). Sans `macro`, l'ancienne mesure (dernière ligne du
    frame) reste disponible pour les tests et les comparaisons.

    `max_gap` borne l'écart entre la dernière ligne ajustée et le dernier mois de ventes :
    au-delà, des prédicteurs reportés trop longtemps décriraient un état du marché qui
    n'est plus le présent, et mieux vaut ne pas recaler du tout. Renvoie alors 0.0, comme
    quand le modèle n'a pas de frame.
    """
    frame = model.get("frame") if isinstance(model, dict) else None
    if frame is None or frame.empty:
        return 0.0
    obs = tx12.dropna()
    if obs.empty:
        return 0.0
    fitted = frame.assign(Date=pd.to_datetime(frame["Date"])).sort_values("Date")
    last_fit = fitted["Date"].iloc[-1]
    gap = (obs.index.max().year - last_fit.year) * 12 + (obs.index.max().month - last_fit.month)
    if gap > max_gap or gap < 0:
        return 0.0
    if macro is None or lags is None or "beta" not in model:
        return float(fitted["obs"].iloc[-1] - fitted["fit"].iloc[-1])
    m = _macro_indexed(macro)
    last_vals = {}
    for col in TX_PREDICTORS:
        serie = m[col].dropna() if col in m else pd.Series(dtype=float)
        if serie.empty:
            return 0.0
        last_vals[col] = float(serie.iloc[-1])
    vals, _ = inputs_at(m, obs.index.max(), lags, last_vals)
    beta = model["beta"]
    return float(obs.iloc[-1] - (beta[0] + sum(b * v for b, v in zip(beta[1:], vals))))


def _fade(h, fade_months):
    """Poids du recalage à l'horizon `h` (1 = plein, 0 = éteint), extinction linéaire."""
    if not fade_months or fade_months <= 0:
        return 0.0
    return max(0.0, 1.0 - (h - 1) / float(fade_months))


def inputs_at(m, t, lags, last_vals):
    """Les trois entrées de l'étage 2 pour le mois `t`, chacune prise à son décalage.

    Une entrée pas encore publiée à cette date est REPORTÉE À PLAT à sa dernière valeur
    connue (`last_vals`, par colonne) — la convention de la projection. Renvoie
    `(valeurs, assured)` : `assured` est faux dès qu'une entrée a été reportée.

    `m` est le macro indexé par date (`_macro_indexed`). Partagé par `forecast_path` et
    par la décomposition publiée de la prévision, pour que les deux lisent les mêmes
    valeurs : une décomposition qui n'additionnerait pas exactement à la projection ne
    vaudrait rien.
    """
    vals, assured = [], True
    for col, key in zip(TX_PREDICTORS, ("kr", "ki", "kc")):
        v = m[col].get(t - pd.DateOffset(months=int(lags[key])))
        if v is None or pd.isna(v):
            v, assured = last_vals[col], False  # carry forward the last observed value
        vals.append(float(v))
    return vals, assured


def forecast_path(df_macro, tx12, lags, beta, sigma, horizon=18, z=1.2816,
                  anchor=0.0, fade_months=FADE_MONTHS, band=None, court=None):
    """Forward monthly path of 12-month transactions out to `horizon` months.

    `anchor` (voir `anchor_of`) est ajouté à chaque point avec un poids qui décroît
    linéairement sur `fade_months` : plein au premier mois projeté, nul au-delà. Le modèle
    part ainsi du dernier chiffre connu et rejoint progressivement sa propre trajectoire —
    la seule chose qu'il sait faire à long terme. `anchor=0.0` restitue exactement le
    comportement d'avant.

    `band` : table [horizon, lo_off, hi_off] des décalages empiriques de la bande, calibrée
    sur les erreurs de l'archive (voir `forecast_archive.band_table`). Quand elle est
    absente, on retombe sur l'ancienne bande de largeur CONSTANTE ±`z`·`sigma` — dont la
    couverture réelle vaut 94 % aux horizons courts et 57 % à dix-huit mois pour une
    promesse de 80 %, parce qu'une erreur qui grandit avec l'horizon ne tient pas dans une
    largeur fixe.

    Two regimes, flagged by the `assured` column:
      * assured=True — every predictor is an ALREADY-OBSERVED value (shifted by its estimated
        lag), so the point needs no assumption on where macro goes next. This part reaches
        min over predictors of (last predictor date + its lag).
      * assured=False — beyond that, a predictor has run out; it is HELD FLAT at its last
        observed value (a transparent carry-forward assumption) so the planner still gets a
        full 12-18-month projection. The app draws a marker at the assured/assumed boundary.

    `court` (voir `court_terme`) : le modèle de court terme, sans intentions d'achat. Le
    point du mois h vaut alors poids(h) × court + (1 − poids(h)) × complet, chacun avec son
    propre recalage, poids(h) étant celui du recalage (`_fade`) : tout court au premier
    mois, tout complet au-delà de `fade_months`. `court=None` restitue le modèle complet seul.

    Each point carries an ±`z`·`sigma` band (z=1.2816 ≈ 80%); `sigma` is the out-of-sample
    backtest RMSE when available (else the in-sample RMSE). Returns a
    [Date, pred, lo, hi, assured] frame (empty if no future month is reachable) or None if a
    predictor series is entirely missing.
    """
    m = _macro_indexed(df_macro)
    kr, ki, kc = lags["kr"], lags["ki"], lags["kc"]
    preds = [("Credit_Logement_Taux_Interet", kr),
             ("Intentions_Achat_Logement", ki),
             ("Taux_Chomage_BIT", kc)]
    obs = tx12.dropna()
    if obs.empty:
        return None
    last_obs = obs.index.max()

    last_vals = {}
    for col, _ in preds:
        if col not in m:
            return None
        s = m[col].dropna()
        if s.empty:
            return None
        last_vals[col] = float(s.iloc[-1])  # for carry-forward beyond availability

    end = last_obs + pd.DateOffset(months=horizon)
    future = pd.date_range(last_obs + pd.DateOffset(months=1), end, freq="MS")

    offsets = _band_offsets(band, horizon, z, sigma)

    rows = []
    for h, t in enumerate(future, start=1):
        vals, assured = inputs_at(m, t, lags, last_vals)
        pred = float(beta[0] + beta[1] * vals[0] + beta[2] * vals[1] + beta[3] * vals[2])
        pred += float(anchor) * _fade(h, fade_months)
        if court is not None:
            w = _fade(h, fade_months)
            cb = court["beta"]
            cv = court_inputs_at(m, t, court["lags"], last_vals)
            pc = float(cb[0] + cb[1] * cv[0] + cb[2] * cv[1]) + float(court["anchor"]) * w
            pred = w * pc + (1 - w) * pred
        lo_off, hi_off = offsets[h]
        rows.append({"Date": t, "pred": pred,
                     "lo": pred + lo_off, "hi": pred + hi_off, "assured": assured})
    return pd.DataFrame(rows, columns=["Date", "pred", "lo", "hi", "assured"])


def _band_offsets(band, horizon, z, sigma):
    """{horizon: (lo_off, hi_off)} — décalages de la bande, calibrés ou constants.

    La bande calibrée est ASYMÉTRIQUE, et c'est voulu : le modèle surestime le réalisé de
    façon croissante avec l'horizon (+0,7 % à un mois, +6,4 % à dix-huit sur la fenêtre
    observée). Une bande symétrique autour d'une prévision biaisée rate d'un côté plus que
    de l'autre ; les quantiles empiriques de l'erreur SIGNÉE, eux, portent le biais avec
    eux.
    """
    flat = (-z * sigma, z * sigma)
    offsets = {h: flat for h in range(1, horizon + 1)}
    if band is None or len(band) == 0:
        return offsets
    for row in band.itertuples():
        h = int(row.horizon)
        if 1 <= h <= horizon:
            offsets[h] = (float(row.lo_off), float(row.hi_off))
    return offsets


def scenario(rate_beta, tx_beta, base, scen):
    """Delta-anchored scenario, robust to the models' level biases (e.g. Stage 1 currently
    over-predicts the rate because banks hold it below what the OAT implies). We apply the
    estimated SENSITIVITIES to the *changes* vs the current actual baseline.

    base : {oat, intent, chom, rate_now, tx_now} — current actual values.
    scen : {oat, intent, chom} — scenario values. (`euribor` peut encore être présent : il
    est simplement ignoré depuis le retrait de l'Euribor de l'étage 1, voir RATE_DRIVER.)
    Returns {rate, d_rate, tx, d_tx}: implied credit rate and 12-month transactions.
    """
    # `rate_beta` ne porte plus qu'un coefficient de marché depuis le retrait de l'Euribor
    # (voir RATE_DRIVER) : un seul taux, un seul levier, et le coefficient se lit tel quel.
    d_rate = rate_beta[1] * (scen["oat"] - base["oat"])
    rate_scen = base["rate_now"] + d_rate
    d_tx = (tx_beta[1] * d_rate
            + tx_beta[2] * (scen["intent"] - base["intent"])
            + tx_beta[3] * (scen["chom"] - base["chom"]))
    return {"rate": rate_scen, "d_rate": d_rate, "tx": base["tx_now"] + d_tx, "d_tx": d_tx}


# ------------------------------------------------ « Confronter vos ventes » (refonte)
# Revue du 2026-12-06 : l'outil retenait, parmi 19 décalages, celui qui maximisait le R²
# d'une régression en NIVEAU entre des ventes mensuelles brutes et un cumul sur 12 mois.
# Deux séries qui montent ensemble donnent un R² élevé quel que soit le lien, prendre le
# meilleur de 19 essais le gonfle encore, et comparer une série saisonnière à un cumul
# lissé mélange deux natures de séries. La page Méthode dit pourtant qu'un indicateur ne
# se juge « jamais sur le R² ». La refonte :
#   * compare des GLISSEMENTS ANNUELS de cumuls sur 12 mois (ni tendance, ni saison) ;
#   * choisit le décalage sur les deux premiers tiers et le JUGE sur le dernier ;
#   * publie le profil complet, signale un décalage en bout de grille ;
#   * dit quel R² le hasard donnerait (décalages circulaires de l'indicateur, qui gardent
#     son autocorrélation : une permutation par blocs, déterministe).
# Port JS : `confronter` dans web/observable/src/components/api.js, vérifié par
# tests/test_web_js_parity.py.

CONFRONTER_MAX_LAG = 18
CONFRONTER_PART_TRAIN = 2 / 3
CONFRONTER_MIN_TRAIN = 12
CONFRONTER_MIN_TEST = 6
CONFRONTER_QUANTILE_HASARD = 0.95
#: Part des évolutions qu'un lien doit expliquer sur la période qu'il n'a pas vue.
CONFRONTER_SEUIL = 0.3
#: La crise sanitaire (mars 2020 - juin 2021), en mois de `_mois`. Le lien est jugé avec ET
#: sans : un seul choc de cette taille suffit à faire ou défaire un R².
CONFRONTER_COVID = (2020 * 12 + 2, 2021 * 12 + 5)


def _mois(date) -> int:
    d = pd.Timestamp(date)
    return d.year * 12 + d.month - 1


def ols1(xs, ys):
    """y = a + b·x, formule fermée. Même calcul que `ols1` du front (n ≥ 8)."""
    n = len(xs)
    if n < 8:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    if sxx == 0 or syy == 0:
        return None
    b = sxy / sxx
    return {"a": my - b * mx, "b": b, "r2": sxy * sxy / (sxx * syy), "n": n}


def cumul12(points):
    """{mois: cumul des 12 mois finissant à ce mois}, seulement si les 12 sont présents."""
    v = {_mois(d): float(x) for d, x in points if x is not None and not pd.isna(x)}
    out = {}
    for m in v:
        if all((m - k) in v for k in range(12)):
            out[m] = sum(v[m - k] for k in range(12))
    return out


def glissement(cumuls):
    """{mois: cumul(t) / cumul(t−12) − 1}."""
    return {m: c / cumuls[m - 12] - 1 for m, c in cumuls.items()
            if (m - 12) in cumuls and cumuls[m - 12] > 0}


def _r2_par_decalage(gd, gs, mois_train, max_lag):
    profil = []
    for lag in range(max_lag + 1):
        xs, ys = [], []
        for m in mois_train:
            if (m - lag) in gd:
                xs.append(gd[m - lag])
                ys.append(gs[m])
        fit = ols1(xs, ys) if len(xs) >= CONFRONTER_MIN_TRAIN else None
        profil.append((lag, fit))
    return profil


def _r2_juge(x, gs, train, test, lag, sans_covid=False):
    """R² sur `test` de la droite ajustée sur `train`, au décalage `lag`. `sans_covid`
    retire la crise sanitaire des deux périodes. None si trop peu de mois."""
    def paires(mois):
        return [(x[m - lag], gs[m]) for m in mois if (m - lag) in x
                and not (sans_covid and CONFRONTER_COVID[0] <= m <= CONFRONTER_COVID[1])]
    tr, te = paires(train), paires(test)
    fit = ols1([a for a, _ in tr], [b for _, b in tr]) if len(tr) >= CONFRONTER_MIN_TRAIN else None
    if fit is None or len(te) < CONFRONTER_MIN_TEST:
        return None
    my = sum(y for _, y in te) / len(te)
    sst = sum((y - my) ** 2 for _, y in te)
    sse = sum((y - (fit["a"] + fit["b"] * a)) ** 2 for a, y in te)
    return 1 - sse / sst if sst > 0 else None


def tient(fit) -> bool:
    """Un indicateur n'est retenu que s'il a de l'avance, bat le hasard sur la période de
    choix, et, sur la période qu'il n'a pas vue, explique assez ET mieux que les ventes du
    visiteur elles-mêmes décalées d'autant, avec et sans la crise sanitaire."""
    if not fit or fit["lag"] < 1 or fit["r2_train"] <= (fit["hasard"] or 0):
        return False
    return all(r2 is not None and naif is not None and r2 >= CONFRONTER_SEUIL and r2 > naif
               for r2, naif in ((fit["r2_oos"], fit["naif"]), (fit["r2_oos_sc"], fit["naif_sc"])))


def confronter(driver_cumul, ventes_mensuelles, max_lag=CONFRONTER_MAX_LAG):
    """Quel décalage relie l'indicateur (cumul 12 mois) aux ventes d'un visiteur, et ce
    lien tient-il hors de l'échantillon où il a été choisi ?

    `driver_cumul`, `ventes_mensuelles` : itérables de (date, valeur). Renvoie None si
    l'historique commun ne permet pas l'exercice."""
    gd = glissement({_mois(d): float(x) for d, x in driver_cumul
                     if x is not None and not pd.isna(x)})
    gs = glissement(cumul12(ventes_mensuelles))
    mois = sorted(gs)
    n_train = int(len(mois) * CONFRONTER_PART_TRAIN)
    train, test = mois[:n_train], mois[n_train:]
    profil = _r2_par_decalage(gd, gs, train, max_lag)
    best = None
    for lag, fit in profil:
        if fit and (best is None or fit["r2"] > best[1]["r2"]):
            best = (lag, fit)
    if best is None:
        return None
    lag, fit = best
    n_test = sum(1 for m in test if (m - lag) in gd)
    r2_oos = _r2_juge(gd, gs, train, test, lag)
    # Le repère à battre : les ventes elles-mêmes, `lag` mois plus tôt (un mois au moins).
    naif_lag = max(lag, 1)

    # Le hasard : la même recherche, sur l'indicateur décalé circulairement. Il garde sa
    # forme et son autocorrélation, perd son calendrier. Le décalage circulaire part de
    # max_lag + 12 mois : en deçà, la grille des décalages le compenserait exactement (un
    # indicateur avancé de k ≤ 18 mois se recale au décalage k) et le « hasard » égalerait
    # le vrai lien.
    dm = sorted(gd)
    dv = [gd[m] for m in dm]
    n = len(dv)
    maxima = []
    for k in range(max_lag + 12, n - 11):
        gk = {dm[i]: dv[(i + k) % n] for i in range(n)}
        r2s = [f["r2"] for _, f in _r2_par_decalage(gk, gs, train, max_lag) if f]
        if r2s:
            maxima.append(max(r2s))
    maxima.sort()
    hasard = (maxima[int(CONFRONTER_QUANTILE_HASARD * (len(maxima) - 1))]
              if maxima else None)
    return {"lag": lag, "a": fit["a"], "b": fit["b"], "r2_train": fit["r2"],
            "n_train": fit["n"], "r2_oos": r2_oos, "n_test": n_test,
            "r2_oos_sc": _r2_juge(gd, gs, train, test, lag, True), "naif_lag": naif_lag,
            "naif": _r2_juge(gs, gs, train, test, naif_lag),
            "naif_sc": _r2_juge(gs, gs, train, test, naif_lag, True),
            "hasard": hasard, "bout_de_grille": lag == max_lag,
            "profil": [{"lag": l, "r2": (f["r2"] if f else None)} for l, f in profil],
            "debut_test": (f"{test[0] // 12:04d}-{test[0] % 12 + 1:02d}-01" if test else None)}
