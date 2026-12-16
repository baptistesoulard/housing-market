"""Helpers d'analyse en pandas.

Statut depuis la phase 2 du refactor compute : les agrégations (`aggregate_sitadel`,
`aggregate_ventes_ancien`, `calculate_rolling_12m`, `calculate_rolling`) ne sont plus sur
le chemin d'exécution — l'export du site (`web/export/`) et l'API (`api/`) passent par
la couche SQL `queries.py`. Elles sont CONSERVÉES à dessein comme **implémentation de
référence** : `tests/test_queries_parity.py` compare chaque requête DuckDB à son
équivalent pandas ici. Les supprimer supprimerait le filet de sécurité de la migration.

Les helpers de POST-agrégation (`calculate_kpis`, `momentum_metrics`, `level_context`,
`plateau_months`, `pillar_neuf`, `base_100`) restent eux bel et bien appelés au runtime : ils opèrent sur
les petites frames déjà agrégées que renvoie la couche SQL.
"""
import numpy as np
import pandas as pd

def aggregate_sitadel(df_sitadel, types=None):
    """
    Aggregates SIT@DEL data by Date.
    If 'types' is provided, filters for those housing types.
    """
    df = df_sitadel.copy()
    if types:
        df = df[df["Type"].isin(types)]
        
    # Les colonnes présentes, pas une liste figée : `SurfacePermis`/`SurfaceChantiers`
    # sont arrivées après les comptes, et cette fonction est l'implémentation de RÉFÉRENCE
    # des tests de parité — elle doit couvrir tout ce que la vue SQL expose.
    value_cols = [c for c in ("Permis", "MisesEnChantier", "SurfacePermis", "SurfaceChantiers")
                  if c in df.columns]
    df_agg = df.groupby("Date")[value_cols].sum().reset_index()
    df_agg = df_agg.sort_values("Date")
    return df_agg

def aggregate_ventes_ancien(df_ventes_ancien, types=None):
    """
    Aggregates existing-home sales (IGEDD) data by Date.
    If 'types' is provided, filters for those property types.
    """
    df = df_ventes_ancien.copy()
    if types:
        df = df[df["Type"].isin(types)]
        
    df_agg = df.groupby("Date")[["Transactions"]].sum().reset_index()
    df_agg = df_agg.sort_values("Date")
    return df_agg

def calculate_rolling_12m(df, value_cols):
    """
    Calculates the 12-month rolling sum (cumul glissant sur 12 mois) for the given column names.
    Appends columns with suffix '_12m'.
    Assumes df is ordered chronologically by 'Date' (at monthly interval).
    """
    df_rolling = df.copy()
    for col in value_cols:
        # Since frequency is monthly, window=12 calculates the 12-month rolling sum
        # min_periods=12 ensures we don't display incomplete rolling sums at the start, or min_periods=1 to show what's available
        df_rolling[f"{col}_12M"] = df_rolling[col].rolling(window=12, min_periods=12).sum()
    return df_rolling

def calculate_rolling(df, value_cols, window):
    """
    Calculates the N-month rolling sum for the given columns, appending columns with
    suffix '_{window}M' (e.g. '_6M', '_12M'). Assumes monthly-ordered 'Date'.
    """
    df_rolling = df.copy()
    for col in value_cols:
        df_rolling[f"{col}_{window}M"] = df_rolling[col].rolling(window=window, min_periods=window).sum()
    return df_rolling

# --- Base 100 : la convention est celle de l'INSEE, pas la nôtre ---
# Tous les indices publiés par le site sont ramenés à 100 sur la MOYENNE ANNUELLE 2015.
# C'est déjà la base des séries qu'on reçoit telles quelles (indices Notaires-INSEE des
# prix anciens, IPLN pour le neuf) et celle de la capacité d'emprunt. Y ramener aussi les
# séries que le site indexe lui-même a un effet précis : un lecteur peut poser deux
# graphiques côte à côte et lire l'écart entre les courbes, ce qu'une base propre à chaque
# graphique interdit. Une base « récente » (le premier mois commun de 2022, retenu
# initialement) donnait en plus un point de comparaison sans signification — un mois
# quelconque du creux post-2021.
BASE_YEAR = 2015
BASE_LABEL = "moyenne 2015"
BASE_LABEL_EN = "2015 average"


def base_100(df, value_cols, year=BASE_YEAR, date_col="Date"):
    """Le dénominateur base 100 de chaque colonne : sa moyenne sur `year`, ou None.

    Renvoie {colonne: float|None}. None quand l'année de référence n'est pas COMPLÈTE :
    une « moyenne annuelle » calculée sur trois mois n'en est pas une, elle emporterait la
    saisonnalité de ces trois mois-là dans le dénominateur de toute la série. Mieux vaut
    ne pas indexer une courbe que l'indexer sur une base fausse — l'appelant affiche alors
    les niveaux, et le manque se voit.

    Sur une série déjà en cumul 12 mois, la moyenne des 12 valeurs de 2015 est bien la
    moyenne annuelle au sens INSEE. Prendre la seule valeur de décembre (= le total de
    l'année civile) serait plus direct mais ferait dépendre toute la base d'un unique
    point, révisions comprises."""
    an = df[df[date_col].dt.year == year]
    bases = {}
    for col in value_cols:
        serie = an[col].dropna() if col in an.columns else pd.Series(dtype="float64")
        moyenne = float(serie.mean()) if len(serie) == 12 else None
        bases[col] = moyenne if moyenne else None      # 0 est aussi inutilisable
    return bases


# --- SIT@DEL housing-type groupings (individual vs collective) ---
# A single individual house carries far more "second-œuvre" content (fermetures,
# menuiseries, sécurité, domotique) than a collective dwelling, so these groupings
# isolate the individual-housing signal that drives building-materials demand.
SITADEL_INDIVIDUEL_PUR = ["Maison Individuelle Pure"]
SITADEL_INDIVIDUEL = ["Maison Individuelle Pure", "Maison Individuelle Groupée"]
SITADEL_COLLECTIF = ["Logement Collectif", "Logement en Résidence"]


def momentum_metrics(df, value_col, date_col="Date"):
    """Momentum ratios in the BPCE style, from a monthly series of `value_col`:
      - roll12_yoy: latest 12-month sum vs the previous 12-month sum ("+X % sur 12 mois
        par rapport aux 12 mois précédents");
      - last3_yoy: sum of the last 3 months vs the same 3 calendar months a year earlier
        ("+X % sur les 3 derniers mois par rapport aux mêmes mois n-1") — the metric BPCE
        uses to flag an acceleration or a "coup d'arrêt";
      - last3_seq: sum of the last 3 months vs the 3 months IMMEDIATELY BEFORE — the
        sequential read, which carries no year-old base (see `headline_momentum`).
    Returns {"roll12_yoy", "last3_yoy", "last3_seq"}, each float|None. Assumes monthly.
    """
    s = df.dropna(subset=[value_col]).sort_values(date_col)
    vals = s[value_col].values
    out = {"roll12_yoy": None, "last3_yoy": None, "last3_seq": None}
    if len(vals) >= 24:
        last12, prev12 = vals[-12:].sum(), vals[-24:-12].sum()
        if prev12 > 0:
            out["roll12_yoy"] = round((last12 - prev12) / prev12 * 100.0, 1)
    if len(vals) >= 15:
        last3, prev3 = vals[-3:].sum(), vals[-15:-12].sum()
        if prev3 > 0:
            out["last3_yoy"] = round((last3 - prev3) / prev3 * 100.0, 1)
    if len(vals) >= 6:
        last3, before3 = vals[-3:].sum(), vals[-6:-3].sum()
        if before3 > 0:
            out["last3_seq"] = round((last3 - before3) / before3 * 100.0, 1)
    out["status_seq"] = _statut_seq_confirme(vals)
    return out


# Un statut ne change que si le NOUVEL état est lu trois mois de suite (deux au départ, trois
# depuis la décision de Baptiste du 2026-12-16). Mesuré le 2026-12-16
# sur les permis et les mises en chantier nationaux depuis 2015 : à ±2 points, la pastille
# changeait 52 et 58 fois en 142 mois (le 3 mois séquentiel saute de 5 pt par mois) ; une
# hystérésis seuil d'entrée 4 / de sortie 1 n'en retirait qu'un cinquième (43 et 42), la
# confirmation à trois mois en retire 40 à 45 % (30 et 29) pour un mois de retard, à trois
# mois 75 % (14 et 13) pour deux mois de retard. Trois mois : retenu par Baptiste, au prix de deux mois de retard. Journal 05.
CONFIRMATION_MOIS = 3
RELECTURE_MOIS = 24


def etat_confirme(valeurs, tol=None, mois=CONFIRMATION_MOIS):
    """Statut d'une série de pourcentages séquentiels (du plus ancien au plus récent), avec
    confirmation : on rejoue l'historique, et l'état courant ne change que si le nouvel
    état est lu `mois` fois de suite. Sans état stocké : même série, même résultat."""
    tol = SEQ_TOL if tol is None else tol
    brut = [_tri(v, tol) for v in valeurs]
    if not brut:
        return "flat"
    etat, serie = brut[0], 0
    for i in range(1, len(brut)):
        if brut[i] == etat:
            serie = 0
            continue
        serie = serie + 1 if brut[i] == brut[i - 1] else 1
        if serie >= mois:
            etat, serie = brut[i], 0
    return etat


def _statut_seq_confirme(vals):
    """`etat_confirme` sur les `RELECTURE_MOIS` derniers « 3 mois vs 3 précédents »."""
    vals = np.asarray(vals, dtype=float)
    n = len(vals)
    hist = []
    for fin in range(max(6, n - RELECTURE_MOIS + 1), n + 1):
        d3, a3 = vals[fin - 3:fin].sum(), vals[fin - 6:fin - 3].sum()
        if a3 > 0:
            hist.append(round((d3 - a3) / a3 * 100.0, 1))
    return etat_confirme(hist) if hist else None


# ---------------------------------------------------------------------------------
# Quelle lecture de momentum pour quelle série — un choix de MESURE, pas de goût
# ---------------------------------------------------------------------------------
# SIT@DEL est chargée en `NAT_SERIES == "CVS-CJO"` (data_manager.py) : elle est DÉJÀ
# corrigée des variations saisonnières et des jours ouvrables. Or comparer « les 3
# derniers mois aux mêmes mois de l'an dernier » n'a qu'une raison d'être : neutraliser
# la saisonnalité. Sur une série déjà corrigée, cette comparaison ne neutralise rien et
# importe gratuitement une base vieille de douze mois — dont le bruit devient tout le
# signal. Mesuré sur les mises en chantier à juin 2026 : le « 3 mois vs n-1 » affichait
# +28,4 % (dont ~8 points dus au seul creux d'avril-juin 2025, base 6 % sous la moyenne
# de l'année) et perdait 13,8 points en un mois — la sortie du pic de mars 2026 de la
# fenêtre — pendant que la tendance 12 mois bougeait de 0,3 point. La même série lue
# séquentiellement disait −2,0 % : le rythme avait cessé de monter.
#
# L'IGEDD (ventes anciennes) est l'inverse : elle est reconstruite en différenciant un
# cumul 12 mois, donc ses flux mensuels sont très bruités. Mesuré : le séquentiel y saute
# de 10 points par mois en moyenne (contre 1,6 pour le cumul 12 mois) — inutilisable.
# Sa lecture honnête est le niveau 12 mois, complété par `plateau_months` qui dit depuis
# quand ce niveau ne bouge plus.
#
# D'où DEUX régimes, et une fonction qui porte le choix pour toutes les pages de l'export
# (Synthèse, Marché du neuf, Marché de l'ancien) afin qu'aucune n'en retienne un autre.
ADJUSTED_SEQUENTIAL = "seq"      # série CVS : lire le séquentiel
# Série brute ou reconstruite — ou trop bruitée pour le séquentiel même corrigée des
# variations saisonnières : lire le cumul 12 mois. C'est le cas des surfaces de locaux non
# résidentiels (CVS-CJO, mais 19 % d'écart-type d'un mois à l'autre ; le 3 mois séquentiel
# y vaut ±12,5 points, contre ±8 pour les m² de logements) : voir web/export/page_locaux.py.
RAW_TWELVE_MONTHS = "roll12"


def headline_momentum(mom, regime):
    """Le momentum à PUBLIER pour une série, selon son régime de mesure.

    `mom` est un dict de `momentum_metrics`, `regime` l'une des deux constantes
    ci-dessus. Renvoie {"value": float|None, "key": str, "window": str} — `window` étant
    l'intitulé court de la fenêtre, à afficher tel quel à côté du chiffre.
    """
    if regime == ADJUSTED_SEQUENTIAL:
        return {"value": mom.get("last3_seq"), "key": "last3_seq",
                "window": "sur 3 mois vs les 3 précédents",
                "status": mom.get("status_seq")}
    return {"value": mom.get("roll12_yoy"), "key": "roll12_yoy",
            "window": "sur 12 mois vs les 12 précédents"}


def plateau_months(df, value_col, date_col="Date", tol_pct=1.0, window=12):
    """Depuis combien de mois le cumul `window` mois reste dans une bande étroite.

    Remonte la série tant que l'amplitude du cumul (plus haut moins plus bas, rapportée au
    niveau actuel) ne dépasse pas 2 × `tol_pct` %. Répond à la question qu'un taux de
    croissance annuel ne peut pas poser : « +5,2 % sur douze mois » décrit une croissance
    qui peut très bien s'être arrêtée il y a six mois, la base étant basse.

    La bande se mesure sur TOUTE la plage parcourue, pas autour du dernier point : un
    dernier point qui vient de glisser sous le plateau (cas des ventes anciennes en
    octobre 2026, 947 k sous 956-959 k) ne le fait plus disparaître, et le recul est dit.

    Renvoie {"months", "since", "level", "haut", "haut_date", "recul_pct"} ou None si la
    série est trop courte, ou si elle bouge encore (moins de trois mois dans la bande).
    `haut` est le plus haut du plateau (dernière occurrence), `recul_pct` l'écart du
    dernier point à ce haut (≤ 0).
    """
    s = df.dropna(subset=[value_col]).sort_values(date_col)
    if len(s) < window + 3:
        return None
    roll = s[value_col].rolling(window).sum()
    dates = s[date_col].values
    valid = roll.notna().values
    if not valid.any():
        return None
    vals = roll.values
    last_i = len(vals) - 1
    level = float(vals[last_i])
    if level <= 0:
        return None
    i, lo, hi = last_i, level, level
    while i - 1 >= 0 and valid[i - 1]:
        nlo, nhi = min(lo, vals[i - 1]), max(hi, vals[i - 1])
        if (nhi - nlo) / level * 100.0 > 2.0 * tol_pct:
            break
        lo, hi, i = nlo, nhi, i - 1
    months = last_i - i
    if months < 3:
        return None
    j = max(k for k in range(i, last_i + 1) if vals[k] == hi)
    return {"months": months, "since": pd.Timestamp(dates[i]), "level": level,
            "haut": float(hi), "haut_date": pd.Timestamp(dates[j]),
            "recul_pct": (level / float(hi) - 1.0) * 100.0}


def evolution_cumul(df, value_col, date_col="Date", window=12, months=6):
    """Variation (%) du cumul `window` mois sur les `months` derniers mois : la
    confirmation que la tendance annuelle est encore en cours. Un +1,3 % sur un an peut
    n'être qu'un effet de base (la hausse a eu lieu il y a un an, le cumul n'a plus bougé
    depuis) ; ce chiffre-ci le dit. None si l'historique est trop court."""
    s = df.dropna(subset=[value_col]).sort_values(date_col)[value_col]
    roll = s.rolling(window).sum().dropna()
    if len(roll) <= months or roll.iloc[-months - 1] <= 0:
        return None
    return float(roll.iloc[-1] / roll.iloc[-months - 1] - 1.0) * 100.0


# Décennie de référence pour situer un NIVEAU. Choisie, pas trouvée : elle exclut
# 2004-2007 (la bulle de crédit, dont le pic mettrait une barre que le marché n'a jamais
# retrouvée et ne cherche pas à retrouver) et l'après-2020 (Covid puis choc de taux,
# c'est-à-dire l'anomalie que l'on veut justement mesurer). Reste une décennie de marché
# ordinaire, qui répond à « qu'est-ce qu'une année normale ».
LEVEL_REF_YEARS = ("2010", "2019")


def level_context(df, value_col, date_col="Date", window=12, ref=LEVEL_REF_YEARS):
    """Où se situe le NIVEAU actuel — la question que le momentum ne pose jamais.

    Un taux de croissance ne dit rien de l'altitude : « +16,7 % sur douze mois » se lit
    comme un marché qui va bien, alors que les mises en chantier sont au 9ᵉ percentile de
    toute leur histoire — 293 412 sur douze mois, soit 23 % sous la normale 2010-19, et un
    niveau plus bas seulement 29 mois sur 307 depuis 2000. Les deux faits sont vrais en
    même temps, et c'est le second qui dimensionne un outil industriel. Publier le premier
    seul, c'est laisser conclure à une reprise là où il y a un rebond de creux.

    Renvoie {"level", "gap_pct", "rank_pct", "below", "ref_label", "since_year"} ou None
    si l'historique est trop court. `rank_pct` est la part des mois passés STRICTEMENT
    plus bas que le niveau actuel ; `gap_pct` l'écart à la moyenne de la décennie de
    référence.
    """
    s = df.dropna(subset=[value_col]).sort_values(date_col)
    if len(s) < window + 1:
        return None
    roll = s.set_index(date_col)[value_col].rolling(window).sum().dropna()
    if roll.empty:
        return None
    level = float(roll.iloc[-1])
    window_ref = roll.loc[ref[0]:ref[1]]
    if window_ref.empty or window_ref.mean() <= 0:
        return None
    gap = (level / float(window_ref.mean()) - 1.0) * 100.0
    return {
        "level": level,
        "gap_pct": round(gap, 1),
        "rank_pct": round(float((roll < level).mean()) * 100.0, 1),
        "below": gap < 0,
        "ref_label": f"{ref[0]}-{ref[1][-2:]}",
        "since_year": int(roll.index[0].year),
    }


# Seuil de bascule du momentum séquentiel, en points de %. Plus large que le ±1 utilisé
# sur les taux annuels, et pour une raison mesurée : le 3 mois séquentiel saute en moyenne
# de 5,2 pt par mois sur les permis et de 3,5 pt sur les chantiers. À ±1 la pastille
# changerait de couleur au bruit ; à ±2 elle ne bouge que sur un mouvement qui dépasse la
# moitié de l'écart mensuel typique.
SEQ_TOL = 2.0


def _tri(v, tol=SEQ_TOL):
    """Trois états à partir d'un pourcentage (au-dessus / dans / sous la tolérance)."""
    if v is None:
        return "flat"
    return "up" if v > tol else ("down" if v < -tol else "flat")


def pillar_neuf(mom_permis, mom_mises, tol=SEQ_TOL, lang="FR"):
    """Statut du pilier « Neuf » à partir de SES DEUX ÉTAGES, sans les moyenner.

    L'ancienne règle faisait la moyenne arithmétique des deux taux de croissance
    (`(permis + chantiers) / 2`). Deux objections, et c'est la seconde qui compte :
    la moyenne de deux pourcentages portant sur des séries d'ampleurs différentes n'a pas
    de sens arithmétique ; surtout, elle DÉTRUIT l'information utile. Les permis sont
    l'amont (les autorisations, dont le site a mesuré qu'elles n'annoncent pas les
    chantiers des mois suivants) et les mises en
    chantier l'aval (ce qui consomme des matériaux aujourd'hui) : quand les deux
    divergent, c'est précisément le fait qu'un industriel doit voir. En juin 2026 la
    moyenne rendait « +9,7 % → en reprise » là où les permis reculaient de 9,8 % et les
    chantiers de 2,0 %.

    Renvoie {"status", "word", "kind", "amont", "aval"}. Le statut d'une divergence est
    « flat » : ni vent franchement favorable ni vent franchement contraire — c'est le mot
    qui porte l'information, et la puce « à retenir » qui en donne le mécanisme.
    """
    amont = mom_permis.get("status_seq") or _tri(mom_permis.get("last3_seq"), tol)
    aval = mom_mises.get("status_seq") or _tri(mom_mises.get("last3_seq"), tol)
    if amont == aval:
        kind = {"up": "reprise", "flat": "stable", "down": "repli"}[amont]
        word = {"reprise": ("en reprise", "recovering"),
                "stable": ("stable", "flat"),
                "repli": ("en repli", "declining")}[kind]
        status = amont
    elif amont == "down":
        kind, word, status = "amont_repli", ("permis en recul", "permits declining"), "flat"
    elif amont == "up":
        kind, word, status = "amont_reprise", ("permis en reprise", "permits recovering"), "flat"
    elif aval == "up":
        # Le mot nomme les DEUX étages : « chantiers en hausse » seul, sous une pastille
        # orange, se lisait comme une contradiction (revue du 2026-12-06).
        kind, word, status = "aval_hausse", ("chantiers en hausse, permis stables",
                                             "starts rising, permits flat"), "flat"
    else:
        kind, word, status = "aval_repli", ("chantiers en repli, permis stables",
                                            "starts declining, permits flat"), "flat"
    return {"status": status, "kind": kind, "amont": amont, "aval": aval,
            "word": word[0] if lang == "FR" else word[1]}


def calculate_kpis(df, value_col, date_col="Date"):
    """
    Calculates key metrics for indicator summary cards:
    - Current Value
    - Current 12M Cumulative Value
    - Year-over-Year (YoY) Change for 12M Cumulative Value (comparing latest month to same month last year)
    - Year-over-Year (YoY) Change for monthly value
    """
    df_sorted = df.sort_values(date_col).copy()
    if len(df_sorted) < 13:
        return {
            "current_val": 0,
            "current_12m": 0,
            "yoy_12m_pct": 0.0,
            "yoy_monthly_pct": 0.0,
            "trend": "Stable"
        }
        
    latest_row = df_sorted.iloc[-1]
    latest_date = latest_row[date_col]
    
    # 12-month rolling column
    col_12m = f"{value_col}_12M"
    if col_12m not in df_sorted.columns:
        df_sorted = calculate_rolling_12m(df_sorted, [value_col])
        latest_row = df_sorted.iloc[-1]
        
    current_val = latest_row[value_col]
    current_12m = latest_row[col_12m]
    
    # Look for 12 months ago row
    date_1y_ago = latest_date - pd.DateOffset(years=1)
    # Find matching row closest to date_1y_ago
    row_1y_ago_candidates = df_sorted[df_sorted[date_col] == date_1y_ago]
    
    if len(row_1y_ago_candidates) > 0:
        row_1y_ago = row_1y_ago_candidates.iloc[0]
        val_1y_ago = row_1y_ago[value_col]
        val_12m_1y_ago = row_1y_ago[col_12m]
        
        yoy_monthly_pct = ((current_val - val_1y_ago) / val_1y_ago * 100.0) if val_1y_ago > 0 else 0.0
        yoy_12m_pct = ((current_12m - val_12m_1y_ago) / val_12m_1y_ago * 100.0) if pd.notna(val_12m_1y_ago) and val_12m_1y_ago > 0 else 0.0
    else:
        yoy_monthly_pct = 0.0
        yoy_12m_pct = 0.0
        
    # Determine general trend
    if yoy_12m_pct > 2.0:
        trend = "Haussier"
    elif yoy_12m_pct < -2.0:
        trend = "Baissier"
    else:
        trend = "Stable"
        
    return {
        "current_val": int(current_val) if not pd.isna(current_val) else 0,
        "current_12m": int(current_12m) if not pd.isna(current_12m) else 0,
        "yoy_12m_pct": round(yoy_12m_pct, 1),
        "yoy_monthly_pct": round(yoy_monthly_pct, 1),
        "trend": trend
    }
