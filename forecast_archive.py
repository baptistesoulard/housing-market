"""Archive des prévisions — ce que le modèle annonçait, face à ce qui s'est passé.

Une prévision publiée sans trace de ses prévisions passées est une opinion : rien ne
permet au lecteur de savoir si l'exercice réussit. Ce module donne au projet la seule
chose qui transforme l'une en l'autre — une mémoire, tenue automatiquement.

## Deux natures de lignes, à ne jamais confondre

La colonne `kind` sépare deux choses qui se ressemblent dans un tableau et n'ont pas la
même valeur de preuve :

| `kind` | Ce que c'est | Ce que ça prouve |
|---|---|---|
| `archive` | Une prévision **réellement publiée** ce jour-là, enregistrée par le job hebdomadaire avant que la suite ne soit connue. | Beaucoup : personne ne peut la retoucher après coup. |
| `retro` | Une prévision **recalculée après coup**, en tronquant les données au millésime visé. | Moins : elle montre que la MÉTHODE tenait, pas que nous l'avions publiée. |

Les lignes `retro` existent pour que la page ne soit pas vide au lancement — sans elles,
il faudrait attendre un an avant d'avoir quoi que ce soit à montrer. Elles doivent rester
étiquetées comme telles partout où elles sont affichées. Les mélanger dans un même chiffre
« notre erreur moyenne » serait une tromperie.

**Limite des lignes `retro`, à énoncer sur la page** : elles sont calculées sur les séries
d'AUJOURD'HUI tronquées à la date du millésime, pas sur les valeurs telles qu'elles
étaient publiées à l'époque. Or les transactions dans l'ancien sont révisées. Une
rétro-simulation voit donc des données légèrement meilleures que celles dont on disposait
réellement — il n'existe pas d'archive de millésimes qui permettrait de faire autrement.
Pour ne pas ajouter un second avantage à ce premier, la troncature s'applique AUSSI aux
séries macro, alors qu'elles sont publiées plus vite que les transactions : la
rétro-simulation travaille donc avec un mois de macro de moins que la réalité.

## Ce qui n'est pas stocké, et pourquoi

Le **réalisé** n'est pas dans le fichier. Il est rejoint à la lecture, depuis la série
courante (`evaluate`). C'est délibéré : la source révise ses chiffres, et une valeur
réalisée figée à l'enregistrement vieillirait mal — on comparerait alors une prévision à
un réalisé périmé. Ce qui est figé, c'est ce qui ne doit jamais bouger : la prévision.

La **référence naïve** (`naive`), elle, est stockée : c'est le dernier cumul 12 mois
observé au moment de la prévision, donc une information qui n'existe plus telle quelle une
fois la série révisée. Elle sert d'étalon — un modèle qui ne bat pas « demain ressemblera
à aujourd'hui » ne mérite pas d'être publié, et le montrer vaut mieux que de l'espérer.

## Utilisation

    python forecast_archive.py --record       # enregistre la prévision du jour (hebdo)
    python forecast_archive.py --backfill     # (re)calcule les millésimes rétro-simulés
    python forecast_archive.py --report       # erreur par horizon, modèle contre naïve

Le module lui-même ne dépend ni de DuckDB ni du moteur : ses fonctions prennent des
structures déjà calculées. Seul `main()` fait le câblage, par des imports tardifs — ce qui
permet aux tests de tourner sans entrepôt.
"""
from __future__ import annotations

import argparse
import os

import numpy as np
import pandas as pd

ARCHIVE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "data", "forecast_archive.csv")

#: Bande calibrée sur les erreurs passées, produite par `--calibrate` (voir `band_table`).
BAND_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         "data", "forecast_band.csv")

#: Premier millésime rétro-simulé. 2009 et non 2022 : la fenêtre courte ne couvre qu'un
#: épisode — le choc de taux de 2022-2024 — c'est-à-dire précisément celui qu'un modèle
#: piloté par les taux réussit le mieux. Mesuré dessus, le modèle évite 49 % de l'erreur
#: naïve ; mesuré sur 2009-2026, 18 %, et il PERD contre elle pendant la crise financière,
#: le creux de 2012-2015 et le Covid. Publier le premier chiffre seul serait choisir sa
#: fenêtre. Avant 2009, la recherche de décalages n'a pas assez d'historique et retombe
#: sur ses valeurs de repli : ces millésimes-là ne prouveraient rien.
BACKFILL_START = "2009-01-01"

#: Fenêtre d'entraînement du backtest — même valeur que `api.engine.FORECAST_SPLIT`,
#: recopiée plutôt qu'importée : ce module ne doit pas dépendre de l'API.
FORECAST_SPLIT = "2021-12-01"

COLUMNS = [
    "run_date",         # jour de l'enregistrement (UTC)
    "kind",             # "archive" (publiée) ou "retro" (recalculée après coup)
    "data_vintage",     # dernier mois de transactions CONNU à ce moment-là
    "target_month",     # le mois prévu
    "horizon",          # mois d'écart entre data_vintage et target_month (1..18)
    "predicted",        # cumul 12 mois de transactions prévu
    "lo", "hi",         # bande à ~80 % (± 1,2816 sigma)
    "assured",          # True : aucun prédicteur n'a eu besoin d'être prolongé
    "naive",            # référence : dernier cumul 12 mois observé (marche aléatoire)
    "sigma",            # écart-type retenu pour la bande
    "r2",               # R² du modèle au moment de la prévision
    "backtest_mape",    # MAPE hors échantillon connue à ce moment-là
    "lag_rate", "lag_intentions", "lag_unemployment",  # décalages retenus
]

# Les transactions sont des comptages : les arrondir à l'unité évite qu'un bruit de calcul
# au douzième chiffre après la virgule fasse croire à un changement de prévision et
# déclenche une ligne d'archive de plus chaque semaine.
_UNIT_COLS = ("predicted", "lo", "hi", "naive", "sigma")
_RATIO_COLS = ("r2", "backtest_mape")


#: Archive EN DIRECT de Holt-Winters, ouverte le 2026-12-06. La comparaison des modèles de
#: « Le modèle face au réel » ne repose que sur des rétro-simulations (instantané du banc
#: d'essai) : la revue du 6 décembre a relevé que l'argument qui refuse d'adopter un autre
#: modèle (« une rétro-simulation montre que la méthode aurait tenu, pas qu'elle tiendra »)
#: vaut aussi pour le modèle publié. Chaque lundi sans enregistrement est une preuve
#: perdue. Holt-Winters tourne en quelques secondes avec statsmodels ; la combinaison avec
#: Timestral demanderait torch et les poids du modèle à chaque lundi : elle n'y est pas.
HW_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       "data", "archive_holt_winters.csv")
HW_COLUMNS = ["run_date", "data_vintage", "target_month", "horizon", "predicted"]


def flux_vers_tx12(flux_obs, flux_prev) -> np.ndarray:
    """Cumul 12 mois à chaque horizon : les 11 derniers mois observés + les mois prévus.
    Même calcul que `bench/tsfm_benchmark.flux_vers_tx12` (testé dans tests/test_bench.py)."""
    serie = np.concatenate([np.asarray(flux_obs)[-11:], np.asarray(flux_prev)])
    return np.array([serie[h - 1: h + 11].sum() for h in range(1, len(flux_prev) + 1)])


def holt_winters_rows(flux: pd.Series, run_date, horizon: int = 18) -> pd.DataFrame:
    """La prévision Holt-Winters du jour, sur les ventes MENSUELLES, cumulée sur 12 mois.

    Spécification identique à `bench/tsfm_benchmark.hw_flux` (tendance additive amortie,
    saisonnalité additive de 12 mois), pour que l'archive en direct prolonge l'instantané
    rétro sans changer de modèle en route."""
    import warnings
    from statsmodels.tsa.holtwinters import ExponentialSmoothing

    y = pd.Series(flux).dropna().sort_index()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fit = ExponentialSmoothing(y.values, trend="add", damped_trend=True,
                                   seasonal="add", seasonal_periods=12).fit()
    point = flux_vers_tx12(y.values, fit.forecast(horizon))
    vintage = pd.Timestamp(y.index.max())
    return pd.DataFrame({
        "run_date": pd.Timestamp(run_date).strftime("%Y-%m-%d"),
        "data_vintage": vintage.strftime("%Y-%m-%d"),
        "target_month": [(vintage + pd.DateOffset(months=h)).strftime("%Y-%m-%d")
                         for h in range(1, horizon + 1)],
        "horizon": range(1, horizon + 1),
        "predicted": np.round(point).astype(int),
    }, columns=HW_COLUMNS)


def read_hw(path: str = HW_PATH) -> pd.DataFrame:
    if not os.path.exists(path):
        return pd.DataFrame(columns=HW_COLUMNS)
    return pd.read_csv(path, dtype={"run_date": str, "data_vintage": str, "target_month": str})


def append_hw(archive: pd.DataFrame, rows: pd.DataFrame) -> tuple[pd.DataFrame, bool]:
    """Une seule prévision par millésime de données : la PREMIÈRE, jamais réécrite.

    Holt-Winters ne voit que les ventes : tant qu'aucun mois nouveau n'est publié, il n'a
    rien de neuf à dire. Une révision de la source le même mois ne remplace pas la ligne
    déjà publiée — c'est la règle de l'archive du modèle (`page_archive._premiere_passe`)."""
    if rows.empty or rows["data_vintage"].iloc[0] in set(archive["data_vintage"]):
        return archive, False
    out = pd.concat([archive, rows], ignore_index=True) if len(archive) else rows.copy()
    return out.sort_values(["data_vintage", "horizon"]).reset_index(drop=True), True


#: Le fondu Holt-Winters → modèle, mesuré le 2026-12-16 (`bench/mesure_fondu_hw.py`, journal
#: 06) : poids de Holt-Winters `FONDU_W_MAX * max(0, 1 - (h-1)/FONDU_MOIS)`. Gain en rétro
#: sur les deux moitiés de l'historique, rien de perdu à 13-18 mois. La longueur a été choisie
#: après avoir vu les résultats : c'est l'archive en direct qui le jugera. NON PUBLIÉ : le
#: mélange se recalcule à la lecture à partir de deux lignes déjà figées (la première passe du
#: modèle, la ligne Holt-Winters du millésime) ; il n'a donc pas d'archive propre.
FONDU_W_MAX = 0.5
FONDU_MOIS = 12


def poids_fondu(horizon) -> np.ndarray:
    h = np.asarray(horizon, dtype=float)
    return FONDU_W_MAX * np.clip(1 - (h - 1) / FONDU_MOIS, 0, None)


def fondu_hw(modele: pd.DataFrame, hw: pd.DataFrame) -> pd.DataFrame:
    """Le mélange modèle + Holt-Winters, millésime par millésime, horizon par horizon.

    `modele` : lignes `archive` du modèle publié (on garde la PREMIÈRE passe de chaque
    millésime, comme `page_archive._premiere_passe`) ; `hw` : l'archive en direct de
    Holt-Winters. Seuls les millésimes présents des deux côtés sont mélangés. Rend les
    colonnes de `modele` avec `predicted` remplacé par le mélange et `lo`/`hi` vides (une
    moyenne de deux trajectoires n'a pas la bande du modèle)."""
    if modele.empty or hw.empty:
        return modele.iloc[0:0].copy()
    premier = modele.groupby("data_vintage")["run_date"].transform("min")
    m = modele[modele["run_date"] == premier]
    j = m.merge(hw[["data_vintage", "horizon", "predicted"]].rename(columns={"predicted": "hw"}),
                on=["data_vintage", "horizon"], how="inner")
    w = poids_fondu(j["horizon"])
    j["predicted"] = (1 - w) * j["predicted"] + w * j["hw"]
    j["lo"] = np.nan
    j["hi"] = np.nan
    return j.drop(columns="hw").reset_index(drop=True)


# --------------------------------------------------------------------- construction
def snapshot_rows(projection: dict, model: dict, *, run_date, data_vintage,
                  kind: str = "archive") -> pd.DataFrame:
    """Les lignes d'archive correspondant à UNE prévision.

    `projection` et `model` sont les sorties de `api.engine.projection()` et
    `api.engine.transactions_model()` — c'est-à-dire exactement ce que le site publie.
    Reconstruire ici un calcul équivalent créerait une seconde vérité ; on archive donc la
    sortie publiée, pas une copie qui pourrait en diverger.
    """
    if not projection.get("available"):
        return pd.DataFrame(columns=COLUMNS)

    vintage = pd.Timestamp(data_vintage)
    lags = model.get("lags", {})
    backtest = model.get("backtest", {})
    rows = []
    for point in projection["series"]:
        target = pd.Timestamp(point["date"])
        rows.append({
            "run_date": pd.Timestamp(run_date).strftime("%Y-%m-%d"),
            "kind": kind,
            "data_vintage": vintage.strftime("%Y-%m-%d"),
            "target_month": target.strftime("%Y-%m-%d"),
            "horizon": _months_between(vintage, target),
            "predicted": point["predicted"],
            "lo": point["lo"],
            "hi": point["hi"],
            "assured": bool(point["assured"]),
            "naive": projection.get("last_observed"),
            "sigma": projection.get("sigma"),
            "r2": model.get("r2"),
            "backtest_mape": backtest.get("mape"),
            "lag_rate": lags.get("kr"),
            "lag_intentions": lags.get("ki"),
            "lag_unemployment": lags.get("kc"),
        })
    return _round(pd.DataFrame(rows, columns=COLUMNS))


def _months_between(start, end) -> int:
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    return (end.year - start.year) * 12 + (end.month - start.month)


def _round(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for col in _UNIT_COLS:
        df[col] = pd.to_numeric(df[col], errors="coerce").round(0)
    for col in _RATIO_COLS:
        df[col] = pd.to_numeric(df[col], errors="coerce").round(6)
    return df


# --------------------------------------------------------------------- lecture/écriture
def read(path: str = ARCHIVE_PATH) -> pd.DataFrame:
    """L'archive, ou une frame vide et correctement typée s'il n'y en a pas encore."""
    if not os.path.exists(path):
        return pd.DataFrame(columns=COLUMNS)
    df = pd.read_csv(path)
    missing = [c for c in COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"{path} : colonnes manquantes {missing}")
    return df[COLUMNS]


def write(df: pd.DataFrame, path: str = ARCHIVE_PATH) -> None:
    """Écrit l'archive, triée pour que le fichier versionné produise des diffs lisibles."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    ordered = df.sort_values(["kind", "data_vintage", "target_month", "run_date"])
    ordered.to_csv(path, index=False)


def append_if_new(archive: pd.DataFrame, rows: pd.DataFrame) -> tuple[pd.DataFrame, bool]:
    """Ajoute `rows` à `archive`, sauf si la dernière prévision du même type est identique.

    Le job hebdomadaire tourne même les semaines où aucune source n'a bougé. Sans cette
    garde, l'archive gonflerait d'une copie conforme par semaine et le fichier versionné
    produirait un diff à chaque passage — exactement ce que l'acquisition des sources
    évite déjà de son côté.
    """
    if rows.empty:
        return archive, False
    same_kind = archive[archive["kind"] == rows["kind"].iloc[0]] if len(archive) else archive
    if len(same_kind):
        last_run = same_kind["run_date"].max()
        previous = same_kind[same_kind["run_date"] == last_run].drop(columns=["run_date"])
        candidate = rows.drop(columns=["run_date"])
        if _same_forecast(previous, candidate):
            return archive, False
    return pd.concat([archive, rows], ignore_index=True), True


def _same_forecast(a: pd.DataFrame, b: pd.DataFrame) -> bool:
    key = ["data_vintage", "target_month"]
    a = a.sort_values(key).reset_index(drop=True)
    b = b.sort_values(key).reset_index(drop=True)
    if a.shape != b.shape:
        return False
    return a.astype(str).equals(b.astype(str))


# --------------------------------------------------------------------- évaluation
def evaluate(archive: pd.DataFrame, realized: pd.Series) -> pd.DataFrame:
    """Joint le réalisé et calcule l'erreur — pour les mois qui sont arrivés.

    `realized` : la série courante du cumul 12 mois, indexée par mois. Elle est relue à
    chaque appel plutôt que stockée, pour que l'archive suive les révisions de la source
    (voir l'en-tête du module).
    """
    if archive.empty:
        return archive.assign(realized=[], error=[], ape=[], naive_ape=[])
    obs = pd.Series(realized).dropna()
    obs.index = pd.to_datetime(obs.index)

    out = archive.copy()
    out["realized"] = pd.to_datetime(out["target_month"]).map(obs)
    out = out[out["realized"].notna()].copy()
    if out.empty:
        return out.assign(error=[], ape=[], naive_ape=[])
    out["error"] = out["predicted"] - out["realized"]
    out["ape"] = (out["error"].abs() / out["realized"]) * 100
    out["naive_ape"] = ((out["naive"] - out["realized"]).abs() / out["realized"]) * 100
    return out


def by_horizon(evaluated: pd.DataFrame) -> pd.DataFrame:
    """Erreur moyenne par horizon, modèle contre référence naïve.

    Un score unique ne dit rien d'utile : l'erreur à trois mois et celle à dix-huit n'ont
    aucune raison de se ressembler, et c'est l'horizon qui intéresse le lecteur. La colonne
    `skill` est la part d'erreur évitée par rapport à la naïve — négative, elle dit que le
    modèle fait moins bien que « demain ressemblera à aujourd'hui », ce qui doit se voir.

    `direction` répond à la question que le lecteur se pose vraiment — « le marché
    monte-t-il ou baisse-t-il ? » — en comparant le SENS annoncé au sens réalisé, tous deux
    mesurés par rapport au dernier chiffre connu au moment de la prévision. Une MAPE
    demande de savoir ce qu'est une erreur relative moyenne ; un taux de bon sens se lit
    tel quel, et c'est l'information sur laquelle une décision d'achat ou un plan de charge
    se prennent réellement. `coverage` est la part de mois réellement tombés dans la bande
    annoncée : sans elle, rien ne dit qu'une bande « à 80 % » en vaut 80.
    """
    cols = ["horizon", "n", "mape", "naive_mape", "skill", "direction", "coverage"]
    if evaluated.empty:
        return pd.DataFrame(columns=cols)
    ev = evaluated.copy()
    ev["_hit"] = (np.sign(ev["predicted"] - ev["naive"])
                  == np.sign(ev["realized"] - ev["naive"])).astype(float)
    ev["_in"] = ((ev["realized"] >= ev["lo"]) & (ev["realized"] <= ev["hi"])).astype(float)
    grouped = ev.groupby("horizon").agg(
        n=("ape", "size"), mape=("ape", "mean"), naive_mape=("naive_ape", "mean"),
        direction=("_hit", "mean"), coverage=("_in", "mean"),
    ).reset_index()
    grouped["skill"] = 1 - grouped["mape"] / grouped["naive_mape"].where(
        grouped["naive_mape"] > 0)
    return grouped[cols]


def band_table(evaluated: pd.DataFrame, lo_q: float = 0.10, hi_q: float = 0.90,
               min_obs: int = 20) -> pd.DataFrame:
    """Décalages empiriques de la bande, par horizon — la calibration que la bande n'a pas.

    L'archive contient déjà la distribution des erreurs passées à chaque horizon : c'est
    exactement ce qu'il faut pour dire de combien une prévision à six mois peut se tromper.
    La bande devient donc calibrée sur le module qui la juge, au lieu d'être postulée à
    ±1,28·RMSE — une largeur constante qui couvrait 94 % des cas à court terme et 57 % à
    dix-huit mois pour une promesse de 80 %.

    Les quantiles portent sur l'erreur SIGNÉE `predicted − realized`, d'où l'inversion des
    bornes : si le modèle a surestimé de 30 000 dans 90 % des cas, alors le réalisé se
    trouve au moins 30 000 SOUS la prévision d'autant de fois.

    Un horizon vu moins de `min_obs` fois est écarté plutôt que calibré sur trop peu :
    `forecast_path` retombe alors sur la bande constante pour ces horizons-là.
    """
    cols = ["horizon", "n", "lo_off", "hi_off"]
    if evaluated.empty:
        return pd.DataFrame(columns=cols)
    err = evaluated["predicted"] - evaluated["realized"]
    grouped = evaluated.assign(_err=err).groupby("horizon")["_err"]
    table = pd.DataFrame({
        "horizon": [int(h) for h in grouped.groups],
        "n": [int(grouped.get_group(h).size) for h in grouped.groups],
        "lo_off": [-float(grouped.get_group(h).quantile(hi_q)) for h in grouped.groups],
        "hi_off": [-float(grouped.get_group(h).quantile(lo_q)) for h in grouped.groups],
    })
    return table[table["n"] >= min_obs].sort_values("horizon").reset_index(drop=True)


def read_band(path: str = BAND_PATH) -> pd.DataFrame | None:
    """La table de bande calibrée, ou None si elle n'a pas encore été produite."""
    if not os.path.exists(path):
        return None
    band = pd.read_csv(path)
    missing = [c for c in ("horizon", "lo_off", "hi_off") if c not in band.columns]
    if missing:
        raise ValueError(f"{path} : colonnes manquantes {missing}")
    return band


def write_band(band: pd.DataFrame, path: str = BAND_PATH) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    band.sort_values("horizon").to_csv(path, index=False)


# --------------------------------------------------------------------- câblage
def _engine_snapshot(kind: str = "archive", run_date=None) -> pd.DataFrame:
    """La prévision du jour, telle que le site la publie."""
    from api import engine  # tardif : le module reste importable sans entrepôt

    engine.reset()
    projection = engine.projection()
    model = engine.transactions_model()
    vintage = engine.health()["transactions_last_month"]
    return snapshot_rows(projection, model, kind=kind,
                         run_date=run_date or pd.Timestamp.now("UTC").normalize(),
                         data_vintage=vintage)


def retro_rows(macro: pd.DataFrame, tx12: pd.Series, vintages, *,
               split: str = FORECAST_SPLIT, horizon: int = 18,
               band: pd.DataFrame | None = None) -> pd.DataFrame:
    """Rétro-simule le modèle à chaque millésime : entrées tronquées, modèle réajusté.

    La troncature est la seule chose qui rende l'exercice honnête — elle porte sur la macro
    ET sur les transactions (voir l'en-tête : c'est le choix conservateur). Les décalages
    sont recherchés à chaque millésime, comme ils le seraient en vrai ; la fenêtre
    d'entraînement du backtest ne bouge pas, elle est antérieure à tous les millésimes.
    """
    import forecast as fc

    macro_dates = pd.to_datetime(macro["Date"])
    frames = []
    for vintage in vintages:
        vintage = pd.Timestamp(vintage)
        m = macro[macro_dates <= vintage]
        t = tx12[tx12.index <= vintage].dropna()
        if t.empty or len(m) < 60:
            continue
        lags = fc.search_tx_lags(m, t, split=split)
        model = fc.fit_tx_model(m, t, split=split, **lags)
        backtest = model["backtest"]
        sigma = float(backtest.get("rmse", model["rmse"]))
        path = fc.forecast_path(m, t, lags, model["beta"], sigma, horizon=horizon,
                                anchor=fc.anchor_of(model, t, macro=m, lags=lags), band=band,
                                court=fc.court_terme(m, t, split=split))
        if path is None or path.empty:
            continue
        projection = {
            "available": True,
            "sigma": sigma,
            "last_observed": float(t.iloc[-1]),
            "series": [{"date": row.Date, "predicted": row.pred, "lo": row.lo,
                        "hi": row.hi, "assured": row.assured}
                       for row in path.itertuples()],
        }
        published = {"r2": model["r2"], "lags": lags,
                     "backtest": {"mape": backtest.get("mape")}}
        # `run_date` = le millésime lui-même : ces lignes n'ont pas été produites un jour
        # donné, prétendre le contraire brouillerait la distinction avec `archive`.
        frames.append(snapshot_rows(projection, published, kind="retro",
                                    run_date=vintage, data_vintage=vintage))
    return (pd.concat(frames, ignore_index=True) if frames
            else pd.DataFrame(columns=COLUMNS))


def monthly_vintages(tx12: pd.Series, start: str, *, until=None) -> list[pd.Timestamp]:
    """Un millésime par mois observé : la série est mensuelle, donc c'est le rythme réel
    auquel une prévision aurait été republiée."""
    index = pd.to_datetime(tx12.dropna().index)
    end = pd.Timestamp(until) if until is not None else index.max()
    return [d for d in index if pd.Timestamp(start) <= d <= end]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--record", action="store_true",
                        help="enregistre la prévision du jour (job hebdomadaire)")
    parser.add_argument("--backfill", metavar="DEPUIS", nargs="?", const=BACKFILL_START,
                        help="recalcule les millésimes rétro-simulés depuis cette date")
    parser.add_argument("--calibrate", action="store_true",
                        help="réétalonne la bande sur les erreurs rétro-simulées, puis "
                             "rejoue le backfill avec elle (implique --backfill)")
    parser.add_argument("--report", action="store_true",
                        help="affiche l'erreur par horizon, modèle contre naïve")
    parser.add_argument("--path", default=ARCHIVE_PATH)
    parser.add_argument("--band-path", default=BAND_PATH)
    args = parser.parse_args(argv)
    if not (args.record or args.backfill or args.calibrate or args.report):
        parser.error("choisir --record, --backfill, --calibrate ou --report")
    if args.calibrate and not args.backfill:
        args.backfill = BACKFILL_START

    archive = read(args.path)

    if args.backfill:
        import queries as q
        from data_manager import DataManager

        con = q.open_warehouse()
        macro = DataManager().read_frames()[2]
        tx12 = q.transactions_run_rate(con)
        vintages = monthly_vintages(tx12, args.backfill)
        band = None if args.calibrate else read_band(args.band_path)
        print(f"[archive] rétro-simulation de {len(vintages)} millésime(s)…")
        rows = retro_rows(macro, tx12, vintages, band=band)
        if args.calibrate:
            # DEUX passes, et l'ordre n'est pas négociable. La bande se calibre sur les
            # erreurs de POINT, qui ne dépendent pas d'elle : la première passe les
            # produit avec la bande constante, la seconde rejoue les mêmes prévisions en
            # n'ayant changé que lo/hi. Calibrer sur des erreurs déjà corrigées par une
            # bande précédente ferait dériver l'étalon à chaque exécution.
            band = band_table(evaluate(rows, tx12))
            write_band(band, args.band_path)
            print(f"[archive] bande calibrée sur {len(band)} horizon(s) "
                  f"-> {args.band_path}")
            rows = retro_rows(macro, tx12, vintages, band=band)
        # La rétro-simulation est REJOUÉE en entier : elle est déterministe, et la garder
        # incrémentale mélangerait des lignes calculées avec des versions différentes du
        # modèle. Les lignes `archive`, elles, ne sont jamais réécrites.
        archive = pd.concat([archive[archive["kind"] != "retro"], rows], ignore_index=True)
        print(f"[archive] {len(rows)} ligne(s) rétro-simulée(s)")

    if args.record:
        try:
            rows = _engine_snapshot()
        except Exception as error:                      # noqa: BLE001
            # Ce script tourne dans le job hebdomadaire, AVANT l'export du front. Un modèle
            # que les séries du jour ne permettent pas de calibrer ne doit pas faire échouer
            # la publication des données : on perd une ligne d'archive, pas un rafraîchis-
            # sement. L'échec reste visible dans le journal du job.
            print(f"[archive] prévision non enregistrée — {type(error).__name__}: {error}")
            return 0
        archive, added = append_if_new(archive, rows)
        if added:
            print(f"[archive] prévision du {rows['run_date'].iloc[0]} enregistrée "
                  f"({len(rows)} points, millésime {rows['data_vintage'].iloc[0]})")
        else:
            print("[archive] prévision inchangée depuis le dernier enregistrement — rien à ajouter.")

    if args.record:
        # Holt-Winters en direct, à côté (voir HW_PATH). Même philosophie d'échec que la
        # ligne du modèle : une ligne perdue, jamais une publication bloquée.
        try:
            import queries as q

            flux = q.monthly(q.open_warehouse(), "ventes_ancien", ["Transactions"]) \
                .set_index("Date")["Transactions"]
            hw, ajoute = append_hw(read_hw(), holt_winters_rows(
                flux, pd.Timestamp.now("UTC").normalize()))
            if ajoute:
                hw.to_csv(HW_PATH, index=False)
                print(f"[archive] Holt-Winters enregistré (millésime {hw['data_vintage'].max()})")
            else:
                print("[archive] Holt-Winters : millésime déjà enregistré — rien à ajouter.")
        except Exception as error:                      # noqa: BLE001
            print(f"[archive] Holt-Winters non enregistré — {type(error).__name__}: {error}")

    if args.record or args.backfill:
        write(archive, args.path)
        print(f"[archive] {len(archive)} ligne(s) au total dans {args.path}")

    if args.report:
        import queries as q

        realized = q.transactions_run_rate(q.open_warehouse())
        melange = fondu_hw(archive[archive["kind"] == "archive"], read_hw())
        if len(melange):
            ev = evaluate(melange, realized)
            print(f"\n=== fondu Holt-Winters (non publié) — {len(melange)} ligne(s) ===")
            print(by_horizon(ev).to_string(index=False) if len(ev) else "aucun mois échu")
        for kind in ("archive", "retro"):
            subset = archive[archive["kind"] == kind]
            table = by_horizon(evaluate(subset, realized))
            print(f"\n=== {kind} — {len(subset)} ligne(s) ===")
            print(table.to_string(index=False) if len(table) else "aucun mois échu")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
