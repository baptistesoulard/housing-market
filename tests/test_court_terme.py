"""Le fondu de court terme (2026-12-12, journal 06) : tout le modèle sans intentions au
premier mois, tout le modèle complet au-delà de `FADE_MONTHS`, et rien d'autre ne change."""
import pytest

import forecast as fc

api = pytest.importorskip("api.engine")


@pytest.fixture(scope="module")
def etat():
    try:
        return api._load()
    except Exception as e:                                # noqa: BLE001
        pytest.skip(f"moteur indisponible : {e}")


def _chemins(s):
    sigma = float(s["tx"]["backtest"].get("rmse", s["tx"]["rmse"]))
    args = (s["macro"], s["tx12"], s["lags"], s["tx"]["beta"], sigma)
    a = fc.anchor_of(s["tx"], s["tx12"], macro=s["macro"], lags=s["lags"])
    seul = fc.forecast_path(*args, anchor=a)
    fondu = fc.forecast_path(*args, anchor=a, court=s["court"])
    return seul, fondu


def test_au_dela_du_fondu_le_modele_complet_seul(etat):
    seul, fondu = _chemins(etat)
    for h in range(fc.FADE_MONTHS + 1, len(seul) + 1):
        assert fondu["pred"].iloc[h - 1] == pytest.approx(seul["pred"].iloc[h - 1])


def test_le_premier_mois_est_le_modele_de_court_terme(etat):
    _, fondu = _chemins(etat)
    m = fc._macro_indexed(etat["macro"])
    c = etat["court"]
    last_vals = {col: float(m[col].dropna().iloc[-1]) for col in fc.TX_PREDICTORS}
    t1 = fondu["Date"].iloc[0]
    v = fc.court_inputs_at(m, t1, c["lags"], last_vals)
    attendu = c["beta"][0] + c["beta"][1] * v[0] + c["beta"][2] * v[1] + c["anchor"]
    assert fondu["pred"].iloc[0] == pytest.approx(attendu)


def test_le_court_terme_part_du_dernier_chiffre(etat):
    """Recalé au dernier mois de ventes : son équation plus son écart y redonne le réalisé."""
    m = fc._macro_indexed(etat["macro"])
    c, obs = etat["court"], etat["tx12"].dropna()
    last_vals = {col: float(m[col].dropna().iloc[-1]) for col in fc.TX_PREDICTORS}
    v = fc.court_inputs_at(m, obs.index.max(), c["lags"], last_vals)
    eq = c["beta"][0] + c["beta"][1] * v[0] + c["beta"][2] * v[1]
    assert eq + c["anchor"] == pytest.approx(float(obs.iloc[-1]))
