"""Couche de calcul SQL partagée — DuckDB comme moteur unique des agrégations.

L'entrepôt `housing_data/` expose déjà les datasets en Parquet typé avec une vue SQL
DuckDB par dataset (zéro serveur). Ce module est la **porte d'entrée unique des
agrégations** pour toutes les surfaces (l'export du site `web/export/`, l'API `api/`,
l'archive des prévisions) : il ouvre cette connexion et fait faire au moteur ce qui était auparavant
refait à la main en pandas — GROUP BY, cumuls glissants (fonctions de fenêtre), YoY par
LAG, z-score, capacité d'emprunt, jointures, filtrage des NULL. Définir chaque agrégation
UNE fois ici garantit que toutes les pages affichent exactement les mêmes chiffres.

Ce qui reste hors de ce module (par nature) : les **modèles statistiques** (OLS de
`forecast.py`) restent en numpy — DuckDB n'est pas un moteur de régression — mais leurs
séries d'entrée sont produites ici. Les helpers de post-agrégation `analysis.calculate_kpis`
/ `momentum_metrics` / `level_context` restent réutilisés tels quels (ils
opèrent sur de petites frames déjà agrégées).

Deux formes de sortie :
  * `rows(...)`  -> list[dict] directement sérialisable (NULL SQL -> None, jamais de
    NaN, dates déjà formatées par strftime côté SQL) ;
  * `frame(...)` -> DataFrame, pour les helpers de post-agrégation
    (`analysis.calculate_kpis` / `momentum_metrics`) qu'on réutilise tels quels.

Les cumuls glissants SQL répliquent exactement `pandas.rolling(w, min_periods=w).sum()` :
fenêtre sur les w dernières LIGNES, NULL tant qu'elle n'est pas pleine.
"""
from __future__ import annotations

import os
import sys

import pandas as pd

_REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

import housing_data as hd            # noqa: E402
from data_manager import DataManager  # noqa: E402

DATA_DIR = os.path.join(_REPO_ROOT, "data")


# ============================ connexion ===========================================
def open_warehouse(refresh: bool = True):
    """Connexion DuckDB (une vue par dataset) sur les Parquet de `data/`.

    `refresh=True` lance d'abord `DataManager.load_or_generate_all()`, qui reconstruit
    les CSV manquants et met à jour les miroirs Parquet validés : c'est le seul moment
    où pandas voit les données brutes. Tout le reste passe par SQL. Les appelants qui ont
    déjà rafraîchi les données (web_export.py, qui vient d'appeler `load_frames()`) passent
    `refresh=False` pour rouvrir une connexion sur les Parquet déjà à jour.
    """
    if refresh:
        DataManager().load_or_generate_all()
    return hd.connect(DATA_DIR)


# ============================ exécution ===========================================
def _cur(con):
    """Curseur DuckDB **isolé** pour UNE requête — jamais la connexion partagée.

    Un process long (l'API HTTP, et avant elle l'app Streamlit retirée le 2026-09-23)
    garde UNE connexion partagée par toutes ses requêtes, qui s'exécutent chacune dans
    son thread. Or un `DuckDBPyConnection` porte le résultat de son dernier `execute()` :
    deux threads qui l'utilisent en même temps se volent mutuellement leur jeu de
    résultats. Le symptôme n'est pas une erreur SQL mais un DataFrame **bien formé et
    faux** — celui de la requête de l'autre session : `q.monthly(con, "ventes_ancien",
    ["Transactions"])` renvoyait les colonnes de la requête sitadel concurrente, d'où un
    `KeyError: 'Transactions'` dans `analysis.calculate_kpis`, en production seulement
    (en local il n'y avait qu'une session, donc jamais de concurrence).

    `con.cursor()` ouvre une connexion indépendante sur la MÊME base en mémoire — les
    vues créées par `housing_data.connect()` restent visibles, l'état de résultat ne l'est
    plus. Coût négligeable, et pas de verrou qui sérialiserait les sessions.
    """
    return con.cursor()


def rows(con, sql: str, params=(), digits: dict | None = None) -> list[dict]:
    """Exécute `sql` et renvoie des dicts JSON-ready.

    `digits` = {clé: nb_décimales} applique l'arrondi côté Python : `round()` SQL et
    `round()` Python n'ont pas la même règle de départage (moitié-vers-le-haut vs
    banquier), et l'arrondi est du formatage, pas de l'agrégation.
    """
    cur = _cur(con).execute(sql, list(params))
    cols = [d[0] for d in cur.description]
    out = []
    for rec in cur.fetchall():
        row = dict(zip(cols, rec))
        for k, v in row.items():
            if isinstance(v, float) and v != v:   # NaN éventuel -> null JSON valide
                row[k] = None
        if digits:
            for k, nd in digits.items():
                if row.get(k) is not None:
                    row[k] = round(row[k], nd)
        out.append(row)
    return out


def frame(con, sql: str, params=()) -> pd.DataFrame:
    """Résultat en DataFrame, `Date` normalisée en datetime64[ns] pour les helpers
    d'`analysis.py` (qui comparent des Timestamp et appliquent des DateOffset)."""
    df = _cur(con).execute(sql, list(params)).df()
    if "Date" in df.columns:
        df["Date"] = pd.to_datetime(df["Date"])
    return df


def scalar(con, sql: str, params=()):
    """Première colonne de la première ligne, ou None si le résultat est vide."""
    r = _cur(con).execute(sql, list(params)).fetchone()
    return r[0] if r else None


# ============================ cumuls glissants ====================================
def _roll_exprs(cols, windows) -> str:
    """Colonnes `<col>_<w>M` = somme glissante sur w lignes, NULL si fenêtre incomplète
    (équivalent de min_periods=w). Le partitionnement éventuel vit dans `_window_clause`."""
    return ", ".join(
        f'CASE WHEN COUNT("{c}") OVER w{w} = {w} THEN SUM("{c}") OVER w{w} END AS "{c}_{w}M"'
        for c in cols for w in windows)


def _window_clause(windows, partition: str | None = None) -> str:
    part = f'PARTITION BY "{partition}" ' if partition else ""
    return "WINDOW " + ", ".join(
        f"w{w} AS ({part}ORDER BY Date ROWS BETWEEN {w - 1} PRECEDING AND CURRENT ROW)"
        for w in windows)


def _row_filter(types=None, years=None):
    """Clause WHERE + paramètres communs aux agrégats : filtre de type et/ou de période.

    `years=(min, max)` borne sur l'ANNÉE civile (bornes incluses), appliqué avant le GROUP BY comme le faisait le filtrage pandas.
    """
    clauses, params = [], []
    if types:
        clauses.append('"Type" IN (' + ", ".join(["?"] * len(types)) + ")")
        params += list(types)
    if years:
        clauses.append("year(Date) BETWEEN ? AND ?")
        params += [int(years[0]), int(years[1])]
    return (" WHERE " + " AND ".join(clauses) if clauses else ""), params


def _select_with_windows(value_cols, windows):
    """Projection + clause WINDOW, en tolérant `windows=()` (agrégat mensuel nu, sans
    cumul glissant : c'est le cas des barres de comparaison mois-par-mois, où
    une clause WINDOW vide produirait du SQL invalide)."""
    quoted = ", ".join(f'"{c}"' for c in value_cols)
    if not windows:
        return quoted, ""
    return f"{quoted}, {_roll_exprs(value_cols, windows)}", _window_clause(windows)


def monthly(con, dataset: str, value_cols, windows=(12,), types=None,
            years=None) -> pd.DataFrame:
    """Série mensuelle nationale d'un dataset + ses cumuls glissants, en UN passage SQL.

    Remplace la chaîne `analysis.aggregate_* -> calculate_rolling_12m -> calculate_rolling`,
    qui recopiait le DataFrame à chaque étape. `types` filtre la colonne `Type` côté
    SQL (aucune ligne inutile ne remonte).
    `years=(min, max)` restreint à une période, pour les vues où l'agrégat lui-même est
    borné par le slicer d'années.

    Attention : borner par `years` borne AUSSI les fenêtres glissantes. Les vues qui
    veulent un cumul 12 mois correct en début de période doivent agréger sur l'historique
    complet puis découper à l'affichage — c'est ce que fait le front (frise de période).
    """
    sums = ", ".join(f'SUM("{c}")::DOUBLE AS "{c}"' for c in value_cols)
    where, params = _row_filter(types, years)
    projection, window = _select_with_windows(value_cols, windows)
    return frame(con, f"""
        WITH mensuel AS (
            SELECT Date, {sums} FROM "{dataset}"{where} GROUP BY Date
        )
        SELECT Date, {projection}
        FROM mensuel
        {window}
        ORDER BY Date
    """, params)


def monthly_by_group(con, dataset: str, groups: dict, value_cols, windows=(12,)) -> pd.DataFrame:
    """Idem `monthly`, mais pour plusieurs regroupements de types **en une seule requête**.

    `groups` = {libellé: [types...]}. La table de correspondance est jointe au dataset,
    un même type pouvant alimenter plusieurs groupes (l'individuel pur compte aussi dans
    l'individuel total) ; les fenêtres sont partitionnées par groupe. Une passe SQL là où
    le code faisait un `aggregate + rolling` complet par groupe et par métrique.

    Renvoie un DataFrame long [Groupe, Date, <cols>, <cols>_<w>M].
    """
    pairs, params = [], []
    for label, types in groups.items():
        for t in types:
            pairs.append("(?, ?)")
            params += [label, t]
    quoted = ", ".join(f'"{c}"' for c in value_cols)
    sums = ", ".join(f'SUM(s."{c}")::DOUBLE AS "{c}"' for c in value_cols)
    return frame(con, f"""
        WITH g(Groupe, Type) AS (VALUES {", ".join(pairs)}),
        mensuel AS (
            SELECT g.Groupe, s.Date, {sums}
            FROM "{dataset}" s JOIN g ON s.Type = g.Type
            GROUP BY g.Groupe, s.Date
        )
        SELECT Groupe, Date, {quoted}, {_roll_exprs(value_cols, windows)}
        FROM mensuel
        {_window_clause(windows, "Groupe")}
        ORDER BY Groupe, Date
    """, params)


def chantiers_materiaux(con) -> pd.DataFrame:
    """Surfaces commencées et production de matériaux, mois par mois, en ÉCART À LA
    NORMALE 2010-19 (%), sur les seuls mois où les deux existent.

    `Chantiers` : m² de logements (SIT@DEL) et de locaux commencés, cumul 12 mois, face à
    douze fois leur moyenne mensuelle 2010-19. `Materiaux` : IPI NAF 23, moyenne 3 mois,
    face à sa moyenne 2010-19. Colonnes : Date, Chantiers, Materiaux."""
    dest = ", ".join(f"'{t}'" for t in hd.schema.LOCAUX_DESTINATIONS)
    return frame(con, f"""
        WITH logements AS (
            SELECT Date, SUM(SurfaceChantiers) v FROM sitadel GROUP BY Date),
        locaux_tot AS (
            SELECT Date, SUM(SurfaceChantiers) v FROM locaux
            WHERE Niveau = 'Destination' AND Type IN ({dest}) GROUP BY Date),
        m2 AS (
            SELECT Date, logements.v + locaux_tot.v AS v
            FROM logements JOIN locaux_tot USING (Date)),
        cumul AS (
            SELECT Date, SUM(v) OVER w AS v, COUNT(v) OVER w AS n FROM m2
            WINDOW w AS (ORDER BY Date ROWS BETWEEN 11 PRECEDING AND CURRENT ROW)),
        ipi AS (
            SELECT Date, AVG("IPI_Materiaux") OVER w AS v, COUNT("IPI_Materiaux") OVER w AS n,
                   "IPI_Materiaux" AS brut
            FROM macro WHERE "IPI_Materiaux" IS NOT NULL
            WINDOW w AS (ORDER BY Date ROWS BETWEEN 2 PRECEDING AND CURRENT ROW)),
        norme AS (
            SELECT (SELECT AVG(v) * 12 FROM m2 WHERE year(Date) BETWEEN 2010 AND 2019) AS m2,
                   (SELECT AVG(brut) FROM ipi WHERE year(Date) BETWEEN 2010 AND 2019) AS ipi)
        SELECT c.Date, (c.v / norme.m2 - 1) * 100 AS Chantiers,
               (i.v / norme.ipi - 1) * 100 AS Materiaux
        FROM cumul c JOIN ipi i USING (Date), norme
        WHERE c.n = 12 AND i.n = 3 ORDER BY c.Date
    """)


def transactions_run_rate(con) -> pd.Series:
    """Série « ventes sur un an » : cumul glissant 12 mois des transactions nationales,
    indexée par Date et nommée `tx12`.

    C'est le DRIVER de toute la chaîne de prévision (`forecast.fit_tx_model`,
    `search_tx_lags`, `fit_tx_to_ca`, `propagate_to_series`). Les modèles eux-mêmes
    restent en numpy — DuckDB n'est pas un moteur de régression — mais leur série
    d'entrée est produite ici, comme le reste des agrégations.

    Motif : c'était le dernier chiffre AFFICHÉ défini deux fois. L'onglet « Marché de
    l'ancien » montre `Transactions_12M` calculé en SQL, tandis que la prévision
    recalculait le même cumul en pandas (`forecast.build_target`). Une seule définition
    supprime la possibilité que les deux divergent.

    Renvoie une Series (et non un DataFrame) parce que les modèles la manipulent par son
    index temporel : `.shift()`, `.resample("QS")`, `.join()`, décalage par DateOffset.
    """
    df = monthly(con, "ventes_ancien", ["Transactions"], windows=(12,))
    return df.set_index("Date")["Transactions_12M"].rename("tx12")


# ============================ macro ===============================================
def macro_data_columns(con) -> set:
    """Indicateurs macro effectivement renseignés (au moins une valeur non NULL).

    Remplace les gardes `col in df.columns and df[col].notna().any()` : un seul
    aller-retour SQL au lieu d'un scan pandas par colonne.
    """
    cols = [r[0] for r in _cur(con).execute('DESCRIBE "macro"').fetchall() if r[0] != "Date"]
    if not cols:
        return set()
    counts = _cur(con).execute(
        "SELECT " + ", ".join(f'COUNT("{c}")' for c in cols) + ' FROM "macro"').fetchone()
    return {c for c, n in zip(cols, counts) if n}


def macro_series(con, col: str, digits: int = 4, key: str = "value") -> list[dict]:
    """Points [{date, <key>}] d'un indicateur, NULL filtrés côté SQL."""
    return rows(con, f"""
        SELECT strftime(Date, '%Y-%m-%d') AS date, "{col}" AS "{key}"
        FROM "macro" WHERE "{col}" IS NOT NULL ORDER BY Date
    """, digits={key: digits})


def macro_frame(con, col: str, key: str = "value") -> pd.DataFrame:
    """Variante DataFrame de `macro_series` : [Date, <key>], NULL filtrés côté SQL.
    Pour les consommateurs qui tracent la série (matplotlib du rapport PDF) plutôt que
    de la sérialiser en JSON."""
    return frame(con, f"""
        SELECT Date, "{col}" AS "{key}"
        FROM "macro" WHERE "{col}" IS NOT NULL ORDER BY Date
    """)


def macro_rolling(con, dropna_col: str, roll_cols, window: int = 12,
                  keep_cols=()) -> pd.DataFrame:
    """Frame macro restreinte aux lignes où `dropna_col` est renseigné, avec un cumul
    glissant `<col>_cum{window}` par colonne de `roll_cols`.

    Réplique exactement `df.dropna(subset=[dropna_col])[col].rolling(window).sum()` :
    la fenêtre porte sur les LIGNES restantes après le filtre (pas sur des mois
    calendaires), et vaut NULL tant qu'elle n'est pas pleine. Contrairement à
    `rolling_sum()`, les lignes à cumul NULL sont CONSERVÉES et les colonnes brutes
    aussi — les vues qui superposent des barres mensuelles et une courbe cumulée ont
    besoin des deux sur le même axe temporel.
    """
    cols = list(dict.fromkeys([dropna_col, *roll_cols, *keep_cols]))
    quoted = ", ".join(f'"{c}"' for c in cols)
    rolls = ", ".join(
        f'CASE WHEN COUNT("{c}") OVER w = {window} THEN SUM("{c}") OVER w END '
        f'AS "{c}_cum{window}"' for c in roll_cols)
    return frame(con, f"""
        SELECT Date, {quoted}, {rolls}
        FROM "macro"
        WHERE "{dropna_col}" IS NOT NULL
        WINDOW w AS (ORDER BY Date ROWS BETWEEN {window - 1} PRECEDING AND CURRENT ROW)
        ORDER BY Date
    """)


def macro_last_and_year_ago(con, col: str, months: int = 12):
    """(dernière valeur, dernière valeur d'au moins `months` mois plus tôt) — la
    comparaison glissante des cartes de synthèse, faite par SQL sur deux LIMIT 1."""
    r = _cur(con).execute(f"""
        WITH s AS (SELECT Date, "{col}" AS v FROM "macro" WHERE "{col}" IS NOT NULL),
             dernier AS (SELECT Date, v FROM s ORDER BY Date DESC LIMIT 1)
        SELECT (SELECT v FROM dernier) AS last,
               (SELECT v FROM s
                 WHERE Date <= (SELECT Date FROM dernier) - INTERVAL {int(months)} MONTH
                 ORDER BY Date DESC LIMIT 1) AS prev
    """).fetchone()
    return (r[0], r[1]) if r else (None, None)


def capacity_expr(rate_expr: str, years: int) -> str:
    """Expression SQL du facteur de capacité d'emprunt (valeur actuelle d'une mensualité
    unitaire sur `years` ans), 1 − (1+i)⁻ⁿ sur i, au taux mensuel i."""
    n = years * 12
    i = f"(({rate_expr}) / 1200.0)"
    return f"CASE WHEN {i} > 0 THEN (1.0 - POWER(1.0 + {i}, -{n})) / {i} ELSE {float(n)} END"


def capacity_2015_base(con, years: int, rate_col: str = "Credit_Logement_Taux_Interet"):
    """Facteur de capacité moyen de 2015 (base 100 des indices d'accessibilité). Replie
    sur la première capacité disponible si 2015 n'a aucune observation (même repli que
    l'ancien code pandas)."""
    cap15 = scalar(con, f"""
        SELECT AVG({capacity_expr(rate_col, years)}) FROM "macro"
        WHERE "{rate_col}" IS NOT NULL AND year(Date) = 2015
    """)
    if cap15:
        return cap15
    return scalar(con, f"""
        SELECT {capacity_expr(rate_col, years)} FROM "macro"
        WHERE "{rate_col}" IS NOT NULL ORDER BY Date LIMIT 1
    """)


#: Revenu qui indexe la mensualité des mesures d'accessibilité : revenu disponible brut
#: PAR MÉNAGE (INSEE, trimestriel, en indice). Une mensualité qui suit le revenu d'un
#: ménage, et non la même somme en euros courants qu'en 2015 (journal 05, 2026-12-07).
REVENU_COL = "Revenu_Menage_Indice"


def _revenu_2015(con, revenu_col: str) -> float:
    """Revenu moyen de 2015, base de l'indexation. Pas de repli : une accessibilité dite
    « indexée sur le revenu » qui ne le serait pas mentirait, mieux vaut échouer."""
    r15 = scalar(con, f"""
        SELECT AVG("{revenu_col}") FROM "macro"
        WHERE "{revenu_col}" IS NOT NULL AND year(Date) = 2015
    """)
    if not r15:
        raise ValueError(f"{revenu_col} : aucune observation en 2015, indexation impossible")
    return r15


def capacity_accessibility(con, years: int, price_col: str = "Prix_Ancien_Ensemble",
                            rate_col: str = "Credit_Logement_Taux_Interet",
                            revenu_col: str | None = REVENU_COL) -> pd.DataFrame:
    """DataFrame [Date, capidx, prix, access, revidx] : capacité d'emprunt indexée (base
    100 = moyenne 2015) et indice d'accessibilité (capacité ÷ prix), pour une durée de
    prêt donnée.

    Avec `revenu_col` (défaut), la mensualité SUIT LE REVENU : capidx = facteur de
    capacité (taux, durée) × revenu, chacun rapporté à sa moyenne 2015 ; revidx est
    l'indice du revenu seul. Le revenu, trimestriel et publié avec retard, est reporté à
    plat jusqu'au mois lu (comme les prédicteurs du modèle). Avec revenu_col=None, la
    mensualité est constante en euros courants (revidx = 100) : c'est la transcription
    de `_borrow_capacity_factor` que vérifie la parité avec pandas.
    """
    cap15 = capacity_2015_base(con, years, rate_col)
    if not cap15:
        return pd.DataFrame(columns=["Date", "capidx", "prix", "access", "revidx"])
    if revenu_col is None:
        revidx = "100.0"
        rev = "NULL"
    else:
        r15 = _revenu_2015(con, revenu_col)
        rev = (f'LAST_VALUE("{revenu_col}" IGNORE NULLS) OVER (ORDER BY Date '
               f'ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)')
        revidx = f"rev / {r15} * 100"
    capidx = f"{capacity_expr(rate_col, years)} / {cap15} * ({revidx})"
    return frame(con, f"""
        WITH m AS (SELECT *, {rev} AS rev FROM "macro")
        SELECT Date, ({capidx}) AS capidx, "{price_col}" AS prix,
               ({capidx}) / "{price_col}" * 100 AS access, ({revidx}) AS revidx
        FROM m
        WHERE "{rate_col}" IS NOT NULL AND "{price_col}" IS NOT NULL
          AND ({revidx}) IS NOT NULL
        ORDER BY Date
    """)


# ============================ transformations génériques ==========================
def series_with_lag_pct(con, col: str, lag: int = 4, digits: int = 3,
                         table: str = "macro") -> list[dict]:
    """Niveaux + variation en % vs `lag` observations valides plus tôt, sur les lignes
    non NULL de `col` — équivalent SQL de `serie.dropna().pct_change(lag) * 100`
    (le décalage porte sur des lignes déjà filtrées, pas sur des mois calendaires : pour
    une série trimestrielle avec lag=4, c'est bien un YoY)."""
    return rows(con, f"""
        WITH s AS (SELECT Date, "{col}" AS v FROM "{table}" WHERE "{col}" IS NOT NULL)
        SELECT strftime(Date, '%Y-%m-%d') AS date,
               (v - LAG(v, {lag}) OVER (ORDER BY Date))
                 / LAG(v, {lag}) OVER (ORDER BY Date) * 100 AS value
        FROM s
        QUALIFY value IS NOT NULL
        ORDER BY Date
    """, digits={"value": digits})


def rolling_sum(con, col: str, window: int = 12, table: str = "macro",
                 digits: int = 3) -> list[dict]:
    """Cumul glissant sur `window` lignes valides de `col`, NULL filtrées avant la
    fenêtre — équivalent SQL de `serie.dropna().rolling(window).sum()`."""
    return rows(con, f"""
        WITH s AS (SELECT Date, "{col}" AS v FROM "{table}" WHERE "{col}" IS NOT NULL)
        SELECT strftime(Date, '%Y-%m-%d') AS date,
               CASE WHEN COUNT(v) OVER w = {window} THEN SUM(v) OVER w END AS value
        FROM s
        WINDOW w AS (ORDER BY Date ROWS BETWEEN {window - 1} PRECEDING AND CURRENT ROW)
        QUALIFY value IS NOT NULL
        ORDER BY Date
    """, digits={"value": digits})


def macro_zscore(con, col: str, digits: int = 4) -> list[dict]:
    """Série centrée-réduite (z-score, écart-type d'échantillon comme `pandas.Series.std`)
    sur les valeurs non NULL de `col`. AVG/STDDEV_SAMP sont calculés par DuckDB en un
    seul passage plutôt que par un `.mean()`/`.std()` pandas séparé."""
    r = _cur(con).execute(f"""
        SELECT AVG("{col}"), STDDEV_SAMP("{col}") FROM "macro" WHERE "{col}" IS NOT NULL
    """).fetchone()
    mu, sd = (r or (None, None))
    if not sd:
        return []
    return rows(con, f"""
        SELECT strftime(Date, '%Y-%m-%d') AS date, (("{col}" - {mu}) / {sd}) AS value
        FROM "macro" WHERE "{col}" IS NOT NULL ORDER BY Date
    """, digits={"value": digits})


# ======================= DVF — prix au m2 par departement =========================
# Ces requetes servent les 101 pages departementales du site. Elles ne touchent QUE la vue
# `dvf`, le seul dataset dont Department n'est pas "France" : les autres restent nationaux
# et leurs tests de parite avec pandas restent valables tels quels.


def dvf_departements(con) -> list[dict]:
    """Les departements ayant des donnees, avec leur dernier prix au m2 connu.

    Alimente le selecteur de departement et l'index des pages. Une seule requete pour les
    97 departements : le front n'a pas a interroger 97 fichiers pour dessiner une liste.
    """
    return rows(con, """
        WITH dernier AS (
            SELECT Department, MAX(Date) AS d FROM "dvf"
            WHERE Type = 'Ensemble' GROUP BY Department
        )
        SELECT v.Department AS code,
               strftime(v.Date, '%Y-%m-%d') AS date,
               v.PrixM2Median AS prix_m2,
               v.NbVentes AS ventes
        FROM "dvf" v JOIN dernier ON dernier.Department = v.Department AND dernier.d = v.Date
        WHERE v.Type = 'Ensemble'
        ORDER BY v.Department
    """, digits={"prix_m2": 0})


def dvf_series(con, departement: str, type_local: str = "Ensemble") -> list[dict]:
    """Serie trimestrielle d'un departement : prix au m2, prix median, nombre de ventes."""
    return rows(con, """
        SELECT strftime(Date, '%Y-%m-%d') AS date,
               PrixM2Median AS prix_m2, PrixMedian AS prix, NbVentes AS ventes
        FROM "dvf" WHERE Department = ? AND Type = ? ORDER BY Date
    """, (departement, type_local), digits={"prix_m2": 0, "prix": 0})


def dvf_dernier(con, departement: str) -> dict:
    """Le dernier trimestre publie d'un departement, par type de bien.

    Renvoie {type: {date, prix_m2, prix, ventes}}. Sert les cartes de tete de page.
    """
    out = {}
    for r in rows(con, """
        WITH dernier AS (
            SELECT Type, MAX(Date) AS d FROM "dvf" WHERE Department = ? GROUP BY Type
        )
        SELECT v.Type AS type, strftime(v.Date, '%Y-%m-%d') AS date,
               v.PrixM2Median AS prix_m2, v.PrixMedian AS prix, v.NbVentes AS ventes
        FROM "dvf" v JOIN dernier ON dernier.Type = v.Type AND dernier.d = v.Date
        WHERE v.Department = ?
    """, (departement, departement), digits={"prix_m2": 0, "prix": 0}):
        out[r.pop("type")] = r
    return out


def dvf_evolution(con, departement: str, annees: int = 1) -> float | None:
    """Variation du prix au m2 sur `annees` annees, en %, pour l'ensemble des biens.

    Compare le dernier trimestre au meme trimestre N annees plus tot — jamais a la valeur
    d'il y a 4N lignes : un trimestre manquant (retire par le plancher d'effectif) ferait
    alors comparer deux periodes differentes sans que rien ne le signale.
    """
    r = _cur(con).execute("""
        WITH s AS (SELECT Date, PrixM2Median AS v FROM "dvf"
                   WHERE Department = ? AND Type = 'Ensemble'),
             fin AS (SELECT MAX(Date) AS d FROM s)
        SELECT (SELECT v FROM s, fin WHERE s.Date = fin.d),
               (SELECT v FROM s, fin WHERE s.Date = fin.d - INTERVAL '%d years')
    """ % annees, [departement]).fetchone()
    if not r or r[0] is None or not r[1]:
        return None
    return round((r[0] / r[1] - 1) * 100, 1)


def dvf_national_median(con) -> list[dict]:
    """Mediane des medianes departementales, par trimestre.

    Ce n'est PAS le prix median national — ce serait la mediane de toutes les ventes du
    pays, que l'agregat departemental ne permet plus de calculer. C'est le departement
    median, ce qui est la bonne reference pour repondre a « est-ce cher chez moi ? » :
    on se compare a un departement typique, pas a une moyenne ecrasee par l'Ile-de-France.
    Le libelle affiche doit le dire.

    `ventes` est une SOMME : elle n'est rendue (NULL sinon) que si au moins 90 % des
    departements ont ce trimestre. Les trimestres incomplets sont retires a l'assemblage
    (`dvf_clean.sans_trimestres_incomplets`), et sommer les restants dessinerait un creux.
    """
    return rows(con, """
        WITH t AS (SELECT Date, MEDIAN(PrixM2Median) AS p, SUM(NbVentes) AS v, COUNT(*) AS n
                   FROM "dvf" WHERE Type = 'Ensemble' GROUP BY Date)
        SELECT strftime(Date, '%Y-%m-%d') AS date, p AS prix_m2,
               CASE WHEN n >= 0.9 * MAX(n) OVER () THEN v END AS ventes
        FROM t ORDER BY Date
    """, digits={"prix_m2": 0})


def dvf_surface_accessible(con, departement: str, mensualite: float, annees: int,
                           rate_col: str = "Credit_Logement_Taux_Interet",
                           revenu_col: str = REVENU_COL) -> dict | None:
    """Combien de m2 une mensualite achete dans ce departement, aujourd'hui et en 2015.

    La mensualite est celle d'AUJOURD'HUI ; celle de 2015 (`mensualite_2015`) est la meme
    part du revenu, ramenee au revenu national par menage de 2015 (`revenu_col`) : on
    compare deux menages au meme effort, pas la meme somme en euros courants. Pas de
    revenu par departement : l'indexation est nationale, la page le dit.

    LE chiffre personnel de la page. Il croise deux choses deja calculees ailleurs :
    la capacite d'emprunt nationale (`capacity_expr` / `capacity_2015_base`, transcription
    SQL du calcul de l'app) et le prix local. Rien n'est reimplemente ici.

    La comparaison a 2015 est ce qui donne son sens au chiffre : un prix au m2 seul ne dit
    pas si le logement s'eloigne, alors que « votre mensualite achetait X m2, elle en
    achete Y » le dit d'un coup — et integre le taux, que le prix ignore.
    """
    cap_now = scalar(con, f"""
        SELECT {capacity_expr(rate_col, annees)} FROM "macro"
        WHERE "{rate_col}" IS NOT NULL ORDER BY Date DESC LIMIT 1
    """)
    cap_2015 = capacity_2015_base(con, annees, rate_col)
    if not cap_now or not cap_2015:
        return None

    prix = _cur(con).execute("""
        WITH s AS (SELECT Date, PrixM2Median AS v FROM "dvf"
                   WHERE Department = ? AND Type = 'Ensemble' AND PrixM2Median > 0)
        SELECT (SELECT v FROM s ORDER BY Date DESC LIMIT 1),
               (SELECT AVG(v) FROM s WHERE year(Date) = 2015)
    """, [departement]).fetchone()
    if not prix or not prix[0]:
        return None
    prix_now, prix_2015 = prix[0], prix[1]

    out = {"m2_aujourdhui": round(mensualite * cap_now / prix_now, 1),
           "prix_m2": round(prix_now), "mensualite": mensualite, "duree_ans": annees}
    # 2015 n'existe que si l'historique long est present : sans lui, on affiche le chiffre
    # du jour seul plutot qu'une comparaison muette.
    if prix_2015:
        rev_now = scalar(con, f"""
            SELECT "{revenu_col}" FROM "macro"
            WHERE "{revenu_col}" IS NOT NULL ORDER BY Date DESC LIMIT 1
        """)
        mens_2015 = mensualite * _revenu_2015(con, revenu_col) / rev_now
        out["mensualite_2015"] = round(mens_2015)
        out["m2_2015"] = round(mens_2015 * cap_2015 / prix_2015, 1)
        out["prix_m2_2015"] = round(prix_2015)
    return out


# ======================= Territoires — profil INSEE par departement ==================
# Second dataset par departement, en DESCRIPTION seulement : la porte qui aurait autorise
# un classement « France heritee / France desiree » a ete mesuree puis manquee
# (docs/mesure-territoires-2026-09-20.md). Chaque indicateur est publie avec son
# PERCENTILE parmi les departements renseignes et la valeur France — jamais un score.

#: (cle JSON, colonne de la vue, numerateur, denominateur, decimales).
#: Numerateur/denominateur servent a la valeur FRANCE (somme sur somme : le ratio du
#: pays, pas la moyenne des ratios departementaux) ; None = mediane des departements.
TERRITOIRES_PROFIL = [
    ("part_rp_65", "PartRP65Plus", "RPProprietaires65Plus", "RPTotalAge", 1),
    ("part_maisons", "PartMaisons", "RPMaisons", "ResidencesPrincipales", 1),
    ("taux_vacance", "TauxVacance", "LogementsVacants", "Logements", 1),
    ("part_65", "Part65Plus", "Pop65Plus", "Population", 1),
    ("solde_migratoire", "SoldeMigratoire", None, None, 2),
    ("taux_arrivee", "TauxArrivee", "ArriveesHorsDep", "PopUnAnPlus", 1),
    ("niveau_vie", "NiveauVieMedian", None, None, 0),
]


def territoires_millesime(con) -> int | None:
    """Le dernier millesime RP present dans l'entrepot (None si le dataset manque)."""
    try:
        return scalar(con, 'SELECT MAX(Millesime) FROM "territoires"')
    except Exception:          # vue absente : la source n'a jamais ete collectee
        return None


def territoires_profil(con, departement: str) -> dict | None:
    """Le profil d'UN departement au dernier millesime : pour chaque indicateur, sa valeur
    (`v`), son percentile parmi les departements renseignes (`p`, part des departements
    strictement en dessous, 0-100) et la valeur France (`fr`).

    Un indicateur manquant pour ce departement (Filosofi ne couvre que 97 departements)
    est omis, pas mis a zero. Rend None si le departement n'a pas de ligne (Mayotte, hors
    des jeux RP) : la page dit alors l'absence au lieu d'afficher des cartes vides.
    """
    m = territoires_millesime(con)
    if m is None:
        return None
    if scalar(con, 'SELECT COUNT(*) FROM "territoires" WHERE Department = ? AND Millesime = ?',
              (departement, m)) == 0:
        return None
    items = []
    for cle, col, num, den, dec in TERRITOIRES_PROFIL:
        # Le percentile ne se calcule que parmi les valeurs presentes : percent_rank()
        # sur une colonne a NULL rangerait les absents en tete ou en queue selon le moteur.
        r = _cur(con).execute(f'''
            WITH t AS (SELECT Department, "{col}" AS v FROM "territoires"
                       WHERE Millesime = ? AND "{col}" IS NOT NULL),
                 r AS (SELECT Department, v, percent_rank() OVER (ORDER BY v) AS p FROM t)
            SELECT v, p, (SELECT COUNT(*) FROM t) FROM r WHERE Department = ?
        ''', [m, departement]).fetchone()
        if not r or r[0] is None:
            continue
        if num and den:
            fr = scalar(con, f'''SELECT 100.0 * SUM("{num}") / SUM("{den}") FROM "territoires"
                                 WHERE Millesime = ? AND "{num}" IS NOT NULL''', (m,))
        else:
            fr = scalar(con, f'''SELECT MEDIAN("{col}") FROM "territoires"
                                 WHERE Millesime = ? AND "{col}" IS NOT NULL''', (m,))
        items.append({"key": cle, "v": round(float(r[0]), dec),
                      "p": int(round(100 * float(r[1]))),
                      "fr": round(float(fr), dec) if fr is not None else None,
                      "n": int(r[2])})
    return {"millesime": int(m), "items": items} if items else None


# ======================= Carte des départements ======================================
# Les trois requêtes qui manquaient à la page « Carte des départements » : tout le reste
# (prix, évolutions, m² accessibles, profil INSEE) est déjà servi par les fonctions
# ci-dessus, département par département.

def dvf_ventes_annuelles(con) -> list[dict]:
    """Ventes des quatre derniers trimestres publiés et des quatre précédents, par département.

    Un nombre de ventes par TRIMESTRE ne se compare ni d'une saison à l'autre ni d'un
    département à l'autre ; quatre trimestres consécutifs, si. Les deux fenêtres ne sont
    rendues que COMPLÈTES (quatre trimestres chacune) : un trimestre retiré par le
    plancher d'effectif de DVF ferait sinon comparer trois trimestres à quatre.
    """
    return rows(con, """
        WITH e AS (SELECT Department AS code, Date, NbVentes AS v FROM "dvf"
                   WHERE Type = 'Ensemble'),
             fin AS (SELECT code, MAX(Date) AS d FROM e GROUP BY code),
             w AS (SELECT e.code, e.v,
                          CASE WHEN e.Date > fin.d - INTERVAL 1 YEAR THEN 'cur'
                               WHEN e.Date > fin.d - INTERVAL 2 YEAR THEN 'prev' END AS f
                   FROM e JOIN fin USING (code))
        SELECT code,
               CASE WHEN COUNT(*) FILTER (WHERE f = 'cur') = 4
                    THEN SUM(v) FILTER (WHERE f = 'cur') END AS ventes,
               CASE WHEN COUNT(*) FILTER (WHERE f = 'prev') = 4
                    THEN SUM(v) FILTER (WHERE f = 'prev') END AS ventes_prec
        FROM w GROUP BY code ORDER BY code
    """)


def territoires_colonnes(con, colonnes, millesime: int | None = None) -> dict:
    """{département: {colonne: valeur}} pour un millésime du recensement (le dernier par
    défaut). Sert les grandeurs que le profil ne publie pas telles quelles (la population,
    dénominateur des ventes par habitant)."""
    m = millesime if millesime is not None else territoires_millesime(con)
    if m is None:
        return {}
    cols = ", ".join(f'"{c}"' for c in colonnes)
    out = {}
    for r in rows(con, f'SELECT Department AS code, {cols} FROM "territoires" '
                       'WHERE Millesime = ? ORDER BY Department', (m,)):
        out[r.pop("code")] = r
    return out


def territoires_retournement(con, millesime: int, debut: int, fin: int) -> list[dict]:
    """Le nuage de la réfutation « France héritée » (docs/mesure-territoires-2026-09-20.md).

    Pour chaque département : `x`, l'indice d'âge du parc au millésime du recensement —
    part de propriétaires × part des 65 ans et plus, le proxy dont la fidélité à la mesure
    directe a été mesurée (ρ = 0,99 en 2023) ; `y`, la croissance du prix au m² entre deux
    années (moyenne des trimestres, en 100 × écart de log, soit des points de %), en ÉCART
    au département médian. Même construction que `mesure_territoires.fenetre`, donc le
    graphique montre exactement ce que la porte a mesuré.
    """
    return rows(con, """
        WITH p AS (SELECT Department AS code, year(Date) AS a, AVG(PrixM2Median) AS prix
                   FROM "dvf" WHERE Type = 'Ensemble' AND year(Date) IN (?, ?)
                   GROUP BY 1, 2),
             g AS (SELECT code,
                          100 * ln(MAX(prix) FILTER (WHERE a = ?)
                                   / MAX(prix) FILTER (WHERE a = ?)) AS dp
                   FROM p GROUP BY code),
             t AS (SELECT Department AS code,
                          "PartProprietaires" * "Part65Plus" / 100 AS x
                   FROM "territoires" WHERE Millesime = ?)
        SELECT g.code, t.x, g.dp - MEDIAN(g.dp) OVER () AS y
        FROM g JOIN t USING (code)
        WHERE g.dp IS NOT NULL AND t.x IS NOT NULL
        ORDER BY g.code
    """, (debut, fin, fin, debut, millesime), digits={"x": 2, "y": 2})


# ======================= Locaux non résidentiels par territoire ========================
# Les surfaces de locaux par département (dataset `locaux_departements`, BRUT, format
# large) et par région, qui s'en déduisent exactement : le SDES publie les régions, et
# chacune vaut la somme de ses départements au m² près — contrôlé à la collecte
# (fetch_new_sources.reduire_locaux_departements). La table département → région vient
# de `departements.py`, figée, comme partout sur le site.

#: Les colonnes du dataset, dans l'ordre du contrat : <Permis|Chantiers>_<clé>.
LOCAUX_CLES = hd.schema.LOCAUX_CLES
#: Période de référence du niveau — la même que la page nationale (page_locaux.REF_LOCAUX).
LOCAUX_REF = (2010, 2019)


def _cumuls_territoires(con, table: str, mesures: list[str], ref: tuple[int, int],
                        echelon: str) -> list[dict]:
    """Par territoire : cumul des 12 derniers mois (`<c>_12m`), des 12 précédents
    (`<c>_prec`) et NIVEAU de référence (`<c>_ref`) de chaque colonne de `mesures`, sur un
    dataset départemental au format large (une ligne par mois et par département).

    Le niveau de référence a EXACTEMENT la définition de `analysis.level_context`, celle
    des pages nationales : moyenne des cumuls 12 mois glissants dont le mois de fin tombe
    dans les années `ref`. Une moyenne des années civiles, plus simple, donnait −16,4 % là
    où la carte de tête des locaux affiche −15,5 % : deux « écarts » différents pour la
    même série, sur la même page.

    `echelon` : "departement" (codes INSEE) ou "region" (noms, ceux de departements.py).
    """
    import departements as _dep

    if echelon == "region":
        paires = list(_dep.DEPARTEMENTS.items())
        valeurs = ", ".join(["(?, ?)"] * len(paires))
        params = [x for code, (_nom, reg) in paires for x in (code, reg)]
        source = (f'(SELECT l.*, t.terr FROM "{table}" l '
                  f'JOIN (VALUES {valeurs}) t(dep, terr) ON l.Department = t.dep)')
    elif echelon == "departement":
        params = []
        source = f'(SELECT *, Department AS terr FROM "{table}")'
    else:
        raise ValueError(f"échelon inconnu : {echelon!r}")

    sums = ", ".join(f'SUM("{c}")::DOUBLE AS "{c}"' for c in mesures)
    roll = ", ".join(f'CASE WHEN COUNT("{c}") OVER w = 12 THEN SUM("{c}") OVER w END AS "{c}"'
                     for c in mesures)
    fin = ", ".join(
        f'MAX(CASE WHEN r.Date = b.d1 THEN r."{c}" END) AS "{c}_12m", '
        f'MAX(CASE WHEN r.Date = b.d1 - INTERVAL 12 MONTH THEN r."{c}" END) AS "{c}_prec", '
        f'AVG(CASE WHEN year(r.Date) BETWEEN {ref[0]} AND {ref[1]} '
        f'THEN r."{c}" END) AS "{c}_ref"'
        for c in mesures)
    return rows(con, f"""
        WITH m AS (SELECT Date, terr AS code, {sums} FROM {source} GROUP BY Date, terr),
             r AS (SELECT code, Date, {roll} FROM m
                   WINDOW w AS (PARTITION BY code ORDER BY Date
                                ROWS BETWEEN 11 PRECEDING AND CURRENT ROW)),
             b AS (SELECT MAX(Date) AS d1 FROM m)
        SELECT r.code, strftime(b.d1, '%Y-%m-%d') AS date, {fin}
        FROM r, b GROUP BY r.code, b.d1 ORDER BY r.code
    """, params)


def locaux_territoires(con, echelon: str = "departement") -> list[dict]:
    """Locaux par territoire : `_cumuls_territoires` sur chaque mesure et chaque clé
    (`Chantiers_Entrepots_12m`, …), référence 2010-19 (celle des pages logement)."""
    mesures = [f"{m}_{c}" for c in LOCAUX_CLES for m in ("Permis", "Chantiers")]
    return _cumuls_territoires(con, "locaux_departements", mesures, LOCAUX_REF, echelon)


def locaux_annuel(con, departement: str) -> list[dict]:
    """Surfaces de locaux par ANNÉE CIVILE complète pour un département : le total
    autorisé et commencé, et les m² commencés des quatre destinations. Seules les années
    de douze mois sont rendues — l'année en cours n'est pas une année."""
    cols = ["Permis_Ensemble", "Chantiers_Ensemble", "Chantiers_Agricole",
            "Chantiers_Commerce", "Chantiers_Public", "Chantiers_Activites"]
    sums = ", ".join(f'SUM("{c}")::BIGINT AS "{c}"' for c in cols)
    return rows(con, f"""
        SELECT year(Date) AS annee, {sums} FROM "locaux_departements"
        WHERE Department = ? GROUP BY 1 HAVING COUNT(*) = 12 ORDER BY 1
    """, (departement,))


# ============================ Logements par territoire ================================
# La déclinaison départementale de `sitadel` (dataset `logements_departements`, BRUT,
# format large, deux types qui partitionnent le total). Même mécanique que les locaux,
# mais la référence est celle des pages nationales du logement : 2010-19
# (analysis.LEVEL_REF_YEARS), la série départementale démarrant en 2000.

#: Les colonnes du dataset : <mesure>_<type>.
LOGEMENTS_COLONNES = [f"{m}_{t}" for m in hd.schema.LOGEMENTS_MESURES
                      for t in hd.schema.LOGEMENTS_TYPES]
#: Période de référence du niveau — celle de `analysis.level_context`.
LOGEMENTS_REF = (2010, 2019)


def logements_territoires(con, echelon: str = "departement") -> list[dict]:
    """Logements par territoire : `_cumuls_territoires` sur chaque colonne du dataset,
    référence 2010-19. L'ensemble d'une mesure est la somme de ses deux types."""
    return _cumuls_territoires(con, "logements_departements", LOGEMENTS_COLONNES,
                               LOGEMENTS_REF, echelon)


def logements_annuel(con, departement: str) -> list[dict]:
    """Logements commencés (individuel, collectif) et autorisés (total) par ANNÉE CIVILE
    complète pour un département. L'année en cours n'est pas une année."""
    return rows(con, """
        SELECT year(Date) AS annee,
               SUM(Chantiers_Individuel)::BIGINT AS ind,
               SUM(Chantiers_Collectif)::BIGINT AS coll,
               SUM(Permis_Individuel + Permis_Collectif)::BIGINT AS aut
        FROM "logements_departements"
        WHERE Department = ? GROUP BY 1 HAVING COUNT(*) = 12 ORDER BY 1
    """, (departement,))
