"""Parité entre les calculs JS du front et leurs équivalents Python.

Deux fonctions du front dupliquent délibérément un calcul Python plutôt que d'appeler un
serveur pour huit multiplications, et chacune est un risque de divergence silencieuse :

- Les ventes société importées ne quittent jamais le navigateur (décision produit : voir
  `web/observable/src/donnees.md`). Leur lien aux indicateurs est mesuré en JavaScript, par
  `confronter` dans `web/observable/src/components/api.js` — la même question, sur les
  mêmes données, est répondue en Python par `forecast.confronter` (refonte du 2026-12-06 :
  glissements annuels, décalage jugé hors échantillon, R² du hasard).
- Le panneau de scénarios de `previsions.md` applique en JS, via `computeScenario`, la
  même formule fermée que `forecast.scenario` — sur les coefficients EXPORTÉS
  (previsions.json), pas recalculés : un aller-retour réseau pour huit multiplications
  n'aurait aucun sens une fois le modèle publié.

Deux implémentations du même calcul, c'est exactement la situation qui produit deux
chiffres différents et une discussion sans arbitre. Ces tests l'empêchent : sur des
données identiques, les deux doivent produire le MÊME résultat.

Ils se skippent si Node n'est pas installé — la CI Python n'en a pas besoin pour le reste.
"""
import json
import os
import pathlib
import shutil
import subprocess
import tempfile

import numpy as np
import pandas as pd
import pytest

import forecast as fc

NODE = shutil.which("node")
API_JS = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "web",
                                      "observable", "src", "components", "api.js"))

pytestmark = pytest.mark.skipif(NODE is None, reason="Node.js absent")


def _node(script):
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "probe.mjs")
        with open(p, "w", encoding="utf-8") as f:
            f.write(script)
        # encoding="utf-8" : voir la note de tests/test_web_seo.py — sans lui, la sortie
        # de Node est decodee en cp1252 sous Windows et stdout revient a None.
        out = subprocess.run([NODE, p], capture_output=True, text=True,
                             encoding="utf-8", timeout=120)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def _run_js(driver_rows, sales_rows):
    """Appelle `confronter` du front sur les mêmes données, via Node."""
    return _node(f"""
import {{confronter, tient, ols1, shiftMonths}} from {json.dumps(pathlib.Path(API_JS).as_uri())};
const driver = {json.dumps(driver_rows)};
const sales = {json.dumps(sales_rows)};
process.stdout.write(JSON.stringify({{
  fit: confronter(driver, sales),
  tient: tient(confronter(driver, sales)),
  shiftCheck: shiftMonths([{{date: "2024-11-01", value: 1}}], 3)[0].date,
  olsCheck: ols1([1,2,3,4,5,6,7,8,9,10], [3,5,7,9,11,13,15,17,19,21])
}}));
""")


def _synthetic_case(lag_months=7, n=150, seed=3):
    """Un indicateur (cumul 12 mois d'un flux cyclique) et des ventes mensuelles
    saisonnières qui en suivent le flux avec un décalage connu."""
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2010-01-01", periods=n, freq="MS")
    # Un cycle irrégulier (marche aléatoire lissée), pas une sinusoïde : décalée
    # circulairement, une sinusoïde se retrouve elle-même et le « hasard » égalerait le lien.
    cycle = np.exp(pd.Series(np.cumsum(rng.normal(0, 0.03, n))).rolling(6, min_periods=1).mean().values)
    flux = 70_000 * cycle
    driver = pd.Series(flux, index=dates).rolling(12).sum().dropna()
    saison = 1 + 0.2 * np.sin(np.arange(n) * 2 * np.pi / 12)
    ventes = np.full(n, np.nan)
    ventes[lag_months:] = flux[:n - lag_months] / 50 * saison[lag_months:] \
        * (1 + rng.normal(0, 0.01, n - lag_months))
    sales = pd.Series(ventes, index=dates).dropna()
    driver_rows = [{"date": d.strftime("%Y-%m-%d"), "value": float(v)} for d, v in driver.items()]
    sales_rows = [{"date": d.strftime("%Y-%m-%d"), "value": float(v)} for d, v in sales.items()]
    return driver_rows, sales_rows


def _py(driver_rows, sales_rows):
    return fc.confronter([(r["date"], r["value"]) for r in driver_rows],
                         [(r["date"], r["value"]) for r in sales_rows])


def test_js_helpers_behave_as_specified():
    """Décalage de dates et régression simple : les briques de base, isolément."""
    driver_rows, sales_rows = _synthetic_case()
    got = _run_js(driver_rows, sales_rows)
    # Novembre + 3 mois = février de l'année SUIVANTE (piège classique du passage d'année).
    assert got["shiftCheck"] == "2025-02-01"
    # y = 2x + 1 exactement : pente 2, ordonnée 1, R² = 1.
    o = got["olsCheck"]
    assert o["b"] == pytest.approx(2.0, abs=1e-9)
    assert o["a"] == pytest.approx(1.0, abs=1e-9)
    assert o["r2"] == pytest.approx(1.0, abs=1e-12)


def _assert_meme_resultat(py, js):
    assert py is not None and js is not None
    assert js["lag"] == py["lag"]
    for k in ("r2_train", "a", "b", "r2_oos", "r2_oos_sc", "naif", "naif_sc", "hasard"):
        assert (js[k] is None) == (py[k] is None), k
        if py[k] is not None:
            assert js[k] == pytest.approx(py[k], abs=1e-9), k
    assert js["naif_lag"] == py["naif_lag"]
    assert js["n_train"] == py["n_train"] and js["n_test"] == py["n_test"]
    assert js["bout_de_grille"] == py["bout_de_grille"]
    assert js["debut_test"] == py["debut_test"]
    assert [p["lag"] for p in js["profil"]] == [p["lag"] for p in py["profil"]]
    for a, b in zip(js["profil"], py["profil"]):
        assert (a["r2"] is None) == (b["r2"] is None)
        if a["r2"] is not None:
            assert a["r2"] == pytest.approx(b["r2"], abs=1e-9)


@pytest.mark.parametrize("lag_months", [0, 4, 7, 12])
def test_confronter_matches_python(lag_months):
    """Même décalage, mêmes R² (dans et hors échantillon), même R² du hasard."""
    driver_rows, sales_rows = _synthetic_case(lag_months=lag_months)
    py = _py(driver_rows, sales_rows)
    got = _run_js(driver_rows, sales_rows)
    js = got["fit"]
    _assert_meme_resultat(py, js)
    assert got["tient"] == fc.tient(py)
    assert py["lag"] == lag_months, f"décalage injecté {lag_months}, retrouvé {py['lag']}"
    assert py["r2_oos"] > 0.5 and py["r2_train"] > py["hasard"]


def test_un_indicateur_ne_tient_que_s_il_bat_les_ventes_passees():
    """La règle du 2026-12-22 : avance, hasard battu, assez d'explication et mieux que les
    ventes elles-mêmes, avec ET sans la crise sanitaire."""
    bon = {"lag": 5, "r2_train": 0.8, "hasard": 0.3, "r2_oos": 0.6, "r2_oos_sc": 0.6,
           "naif": 0.3, "naif_sc": 0.5}
    assert fc.tient(bon)
    for defaut in ({"lag": 0}, {"r2_train": 0.2}, {"r2_oos": 0.2}, {"r2_oos_sc": 0.29},
                   {"naif": 0.7}, {"naif_sc": 0.63}, {"r2_oos_sc": None}):
        assert not fc.tient({**bon, **defaut}), defaut


def test_une_serie_sans_lien_ne_bat_pas_le_hasard():
    """Des ventes qui ne doivent rien à l'indicateur : le R² retenu (meilleur de 19 essais)
    ne doit pas se distinguer de celui du hasard, et le hors-échantillon doit le dire."""
    driver_rows, _ = _synthetic_case()
    rng = np.random.default_rng(5)
    dates = pd.date_range("2010-01-01", periods=150, freq="MS")
    ventes = 1000 * (1 + 0.2 * np.sin(np.arange(150) * 2 * np.pi / 12)) \
        * np.exp(np.cumsum(rng.normal(0, 0.03, 150)))
    sales_rows = [{"date": d.strftime("%Y-%m-%d"), "value": float(v)}
                  for d, v in zip(dates, ventes)]
    py = _py(driver_rows, sales_rows)
    _assert_meme_resultat(py, _run_js(driver_rows, sales_rows)["fit"])
    assert py["r2_oos"] is None or py["r2_oos"] < 0.3


def test_confronter_matches_python_on_real_transactions():
    """Même contrôle, sur la VRAIE série de transactions (bruit et trous réels)."""
    q = pytest.importorskip("queries")
    try:
        con = q.open_warehouse()
        flux = q.monthly(con, "ventes_ancien", ["Transactions"]).set_index("Date")["Transactions"]
        tx12 = q.transactions_run_rate(con).dropna()
    except Exception as e:                                        # pragma: no cover
        pytest.skip(f"entrepôt indisponible : {e}")
    lag = 5
    sales = (flux.shift(lag).dropna() * 0.004)
    driver_rows = [{"date": d.strftime("%Y-%m-%d"), "value": float(v)} for d, v in tx12.items()]
    sales_rows = [{"date": d.strftime("%Y-%m-%d"), "value": float(v)}
                  for d, v in sales.items() if d >= pd.Timestamp("2015-01-01")]
    py = _py(driver_rows, sales_rows)
    _assert_meme_resultat(py, _run_js(driver_rows, sales_rows)["fit"])
    assert py["lag"] == lag


def test_le_pont_vers_la_prevision():
    """Le pont applique le lien mesuré à l'indicateur projeté : croissance = a + b·g."""
    got = _node(f"""
import {{pontPrevision}} from {json.dumps(pathlib.Path(API_JS).as_uri())};
const mois = (i) => `${{2020 + Math.floor(i / 12)}}-${{String(i % 12 + 1).padStart(2, "0")}}-01`;
const driver = Array.from({{length: 36}}, (_, i) => ({{date: mois(i), value: 1000}}));
const prev = Array.from({{length: 18}}, (_, i) => ({{date: mois(36 + i), value: 900}}));
const ventes = Array.from({{length: 36}}, (_, i) => ({{date: mois(i), value: 10}}));
process.stdout.write(JSON.stringify(pontPrevision({{lag: 6, a: 0.01, b: 1}}, driver, prev, ventes)));
""")
    # Dernières ventes : décembre 2022 ; cible : décembre 2023 ; source : juin 2023, projetée
    # (900 contre 1000 un an plus tôt, soit −10 %) ; croissance = 0,01 + 1 × (−0,10).
    assert got["mois_fin"] == "2023-12-01" and got["source"] == "2023-06-01"
    assert got["source_projetee"] is True
    assert got["croissance"] == pytest.approx(-0.09)
    assert got["cumul_prevu"] == pytest.approx(120 * 0.91)


def test_la_prevision_des_chantiers_se_ramene_au_mois():
    """Le dernier mois observé sert d'ancre ; les trimestres déjà couverts sont ignorés."""
    got = _node(f"""
import {{mensualiserPrevision, sommeTypes}} from {json.dumps(pathlib.Path(API_JS).as_uri())};
process.stdout.write(JSON.stringify({{
  mois: mensualiserPrevision([{{date: "2026-10-01", value: 100}}],
    [{{date_fin: "2026-09-01", pred: 1}}, {{date_fin: "2026-12-01", pred: 160}}, {{date_fin: "2027-03-01", pred: 130}}]),
  somme: sommeTypes({{dates: ["2020-01-01", "2020-02-01"], series: [
    {{key: "mises", roll12: [1, 2]}}, {{key: "mises", roll12: [10, null]}}, {{key: "permis", roll12: [5, 5]}}]}}, "mises")
}}));
""")
    assert [r["date"] for r in got["mois"]] == [f"2026-{m}-01" for m in (11, 12)] + [f"2027-0{m}-01" for m in (1, 2, 3)]
    assert [r["value"] for r in got["mois"]] == pytest.approx([130, 160, 150, 140, 130])
    assert got["somme"] == [{"date": "2020-01-01", "value": 11}]


def _run_js_scenario(rate_coef, tx_coef, base, scen):
    """Appelle `computeScenario` du front sur les mêmes hypothèses, via Node."""
    script = f"""
import {{computeScenario}} from {json.dumps(pathlib.Path(API_JS).as_uri())};
process.stdout.write(JSON.stringify(computeScenario(
  {json.dumps(rate_coef)}, {json.dumps(tx_coef)}, {json.dumps(base)}, {json.dumps(scen)})));
"""
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "probe.mjs")
        with open(p, "w", encoding="utf-8") as f:
            f.write(script)
        out = subprocess.run([NODE, p], capture_output=True, text=True,
                             encoding="utf-8", timeout=120)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


# L'Euribor a disparu des hypothèses : l'étage 1 ne régresse plus que sur l'OAT (voir
# `forecast.RATE_DRIVER`). Le cas « +1 pt d'Euribor seul » n'a donc plus d'objet — il
# testait un levier qui n'existe plus.
@pytest.mark.parametrize("oat,chom,z", [
    (3.85, 8.3, 0.0),      # scénario = baseline : aucun changement
    (4.85, 8.3, 0.0),      # +1 pt d'OAT seul
    (2.85, 8.3, 0.0),      # -1 pt d'OAT seul
    (3.85, 9.3, 0.0),      # +1 pt de chômage seul
    (3.35, 7.3, 1.5),      # les trois leviers ensemble
])
def test_scenario_matches_python(oat, chom, z):
    """`computeScenario` (JS) et `forecast.scenario` (Python) sur les mêmes hypothèses."""
    rate_beta = [1.22, 0.742]
    tx_beta = [2_671_810.7, -91_616.5, 13_006.8, -50_424.8]
    rate_coef = {"intercept": rate_beta[0], "oat": rate_beta[1]}
    tx_coef = {"intercept": tx_beta[0], "rate": tx_beta[1],
               "intentions": tx_beta[2], "unemployment": tx_beta[3]}

    intentions_mean, intentions_std, intentions_now = -83.14, 2.64, -82.0
    base_intent = intentions_now  # la baseline Python ancre "intent" sur la valeur RÉELLE
    scen_intent = intentions_mean + z * intentions_std

    py_base = {"oat": 3.85, "intent": base_intent, "chom": 8.3,
               "rate_now": 3.16, "tx_now": 954_000.0}
    py_scen = {"oat": oat, "intent": scen_intent, "chom": chom}
    py = fc.scenario(rate_beta, tx_beta, py_base, py_scen)

    js_base = {"oat": 3.85, "rate_now": 3.16, "tx_now": 954_000.0,
               "intentions": intentions_now, "intentions_mean": intentions_mean,
               "intentions_std": intentions_std, "unemployment": 8.3}
    js_scen = {"oat": oat, "chom": chom, "intentZ": z}
    js = _run_js_scenario(rate_coef, tx_coef, js_base, js_scen)

    assert js["rate"] == pytest.approx(py["rate"], rel=1e-9)
    assert js["rate_change"] == pytest.approx(py["d_rate"], rel=1e-9)
    assert js["transactions"] == pytest.approx(py["tx"], rel=1e-9)
    assert js["transactions_change"] == pytest.approx(py["d_tx"], rel=1e-9)
