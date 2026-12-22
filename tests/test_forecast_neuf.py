"""La prévision des ventes de logements neufs (`forecast_neuf`), journal 06, 2026-12-16."""
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))
sys.path.insert(0, str(RACINE / "web" / "export"))

pytest.importorskip("statsmodels")
import forecast_neuf as fn  # noqa: E402

pytestmark = pytest.mark.skipif(not os.path.exists(fn.CHEMIN_NC),
                                reason="ECLN brut 1995- absent (fetch_new_sources)")


@pytest.fixture(scope="module")
def donnees():
    return fn.charger_nc()["Reservations"], fn.oat_trimestrielle()


def test_la_serie_longue_remonte_a_1995(donnees):
    resa, _ = donnees
    assert resa.index.min() == pd.Timestamp("1995-01-01") and len(resa) >= 120


def test_pas_de_regard_vers_l_avenir(donnees):
    """La prévision à un millésime ne change pas si l'on supprime tout ce qui le suit."""
    resa, oat = donnees
    t = pd.Timestamp("2019-01-01")
    complet = fn.prevoir(resa, oat, t)
    tronque = fn.prevoir(resa[resa.index <= t], oat[oat.index <= t], t)
    assert complet is not None
    pd.testing.assert_frame_equal(complet, tronque)


def test_la_prevision_donne_quatre_horizons_et_une_moyenne_50_50(donnees):
    resa, oat = donnees
    p = fn.prevoir(resa, oat)
    assert list(p["horizon"]) == [1, 2, 3, 4]
    assert np.allclose(p["predicted"], (p["modele"] + p["hw"]) / 2)
    assert p["date"].iloc[0] == resa.index.max() + pd.DateOffset(months=3)


def test_historique_trop_court_ne_publie_rien(donnees):
    resa, oat = donnees
    assert fn.prevoir(resa[resa.index <= "2001-01-01"], oat, "2001-01-01") is None


def test_retro_et_bande_sont_coherentes(donnees):
    resa, oat = donnees
    rt = fn.retro(resa, oat)
    assert rt["vintage"].nunique() >= 50
    bd = fn.bande(rt)
    assert set(bd) == {1, 2, 3, 4}
    assert all(lo < 0 < hi for lo, hi, _ in bd.values())          # la bande encadre le centre
    assert bd[4][1] - bd[4][0] > bd[1][1] - bd[1][0]              # elle s'élargit avec l'horizon
    f = fn.fiabilite(rt)
    assert [x["plage"] for x in f] == ["1 à 3 mois", "4 à 6 mois", "7 à 12 mois"]
    # La porte d'entrée du site : ≥ 5 % d'erreur évitée sur chaque plage publiée.
    assert all(1 - x["erreur"] / x["erreur_naive"] >= 0.05 for x in f)


def test_la_reserve_sur_le_cycle_de_taux_est_calculee(donnees):
    resa, oat = donnees
    sp = fn.evite_par_periode(fn.retro(resa, oat))
    assert [x["periode"] for x in sp] == ["avant 2020", "depuis 2020"]
    assert sp[1]["evite"] > sp[0]["evite"]          # le gain vient du cycle récent


def test_construire_applique_la_croissance_a_la_serie_du_site(donnees):
    resa, oat = donnees
    site = pd.Series([15000.0] * 12, index=pd.date_range("2023-10-01", periods=12, freq="QS"))
    site = site.reindex(pd.date_range("2018-01-01", resa.index.max(), freq="QS"), method="nearest")
    c4 = fn.cumul4(site)
    out = fn.construire(resa, oat, c4)
    assert out["dernier"]["valeur"] == c4.iloc[-1]
    k = c4.iloc[-1] / fn.cumul4(resa).iloc[-1]
    p = fn.prevoir(resa, oat)
    assert out["prevision"][0]["pred"] == pytest.approx(p["predicted"].iloc[0] * k)
    assert all(x["lo"] < x["pred"] < x["hi"] for x in out["prevision"])


def test_archive_une_seule_premiere_prevision_par_millesime(donnees):
    resa, oat = donnees
    lignes = fn.lignes_du_jour(resa, oat, "2026-12-16")
    assert list(lignes.columns) == fn.COLONNES and len(lignes) == 4
    vide = pd.DataFrame(columns=fn.COLONNES)
    a, change = fn.ajouter_si_nouveau(vide, lignes)
    assert change and len(a) == 4
    plus_tard = lignes.assign(run_date="2026-12-23", predicted=lignes["predicted"] + 999)
    b, change = fn.ajouter_si_nouveau(a, plus_tard)
    assert not change and b.equals(a)               # jamais réécrite, même si le calcul bouge


def test_le_job_hebdo_enregistre_la_prevision_neuve():
    wf = (RACINE / ".github" / "workflows" / "refresh-data.yml").read_text(encoding="utf-8")
    assert "python forecast_neuf.py --record" in wf
    assert wf.index("run: python fetch_new_sources.py") < wf.index("run: python forecast_neuf.py --record") \
        < wf.index("run: python web/export/web_export.py")


def test_chantiers_les_ventes_entrent_et_la_prevision_a_quatre_horizons(donnees):
    resa, oat = donnees
    ch = fn.charger_chantiers()
    assert ch.index.max() <= pd.Timestamp("2099-01-01") and (ch > 0).all()
    p = fn.prevoir(ch, oat, cols=fn.COLS_CHANTIERS, ventes=resa)
    assert list(p["horizon"]) == [1, 2, 3, 4]
    sans = fn.prevoir(ch, oat, cols=("elan", "dr"))
    assert not np.allclose(p["modele"], sans["modele"])        # la variable des ventes pèse
    # Pas de regard vers l'avenir, y compris sur les ventes.
    t = pd.Timestamp("2018-01-01")
    a = fn.prevoir(ch, oat, t, cols=fn.COLS_CHANTIERS, ventes=resa)
    b = fn.prevoir(ch[ch.index <= t], oat[oat.index <= t], t, cols=fn.COLS_CHANTIERS,
                   ventes=resa[resa.index <= t])
    pd.testing.assert_frame_equal(a, b)


def test_chantiers_porte_d_entree_sur_les_trois_plages(donnees):
    resa, oat = donnees
    rt = fn.retro(fn.charger_chantiers(), oat, cols=fn.COLS_CHANTIERS, ventes=resa)
    f = fn.fiabilite(rt)
    assert all(1 - x["erreur"] / x["erreur_naive"] >= 0.05 for x in f)
    sp = fn.evite_par_periode(rt)
    assert all(x["evite"] > 5 for x in sp)       # le gain tient avant ET depuis 2020


def test_la_sensibilite_ne_change_que_l_oat():
    """Sans OAT plus récente, rien à dire ; avec, seule la moitié « modèle » bouge, dans le sens
    du coefficient."""
    import numpy as np
    import pandas as pd
    import forecast_neuf as fn
    q = pd.date_range("2025-01-01", periods=8, freq="QS")
    oat = pd.Series([3, 3, 3, 3, 3, 3, 3.5, 4.5], index=q)
    p = pd.DataFrame([{"horizon": 4, "modele": 100.0, "hw": 120.0, "coef_dr": -0.1}])
    assert fn.sensibilite_oat(p, oat.iloc[:7], q[6]) is None
    s = fn.sensibilite_oat(p, oat, q[6])
    assert abs(s["variation"] - 1.5) < 1e-9 and abs(s["ecart"] - 1.0) < 1e-9
    assert abs(s["pred"] - (100 * np.exp(-0.1) + 120) / 2) < 1e-9
