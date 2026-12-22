"""L'échéance des titres (« fin 2027 ») : `verdict.rang_fin_annee` et le champ `fin_annee`."""
import json
import pathlib
import sys

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "web" / "export"))

import verdict                                                            # noqa: E402


def _serie(debut, n):
    return [{"date": d} for d in pd.date_range(debut, periods=n, freq="MS")]


def test_l_echeance_est_le_dernier_decembre_projete_apres_le_verdict():
    assert verdict.rang_fin_annee(_serie("2026-11-01", 18), 8) == (14, "fin 2027")
    # Deux décembres devant : le plus lointain que porte la projection.
    assert verdict.rang_fin_annee(_serie("2026-12-01", 18), 8) == (13, "fin 2027")


def test_sans_decembre_devant_l_echeance_est_la_fin_de_la_projection():
    assert verdict.rang_fin_annee(_serie("2026-12-01", 10), 6) == (10, "septembre 2027")


def test_la_page_publie_les_deux_echeances():
    v = json.loads((ROOT / "web/observable/src/data/previsions.json").read_text(encoding="utf-8"))["verdict"]
    f = v["fin_annee"]
    assert f["horizon"] >= v["horizon"] and f["lo"] <= f["predicted"] <= f["hi"]
    assert f["from_value"] == v["from_value"]
    assert f["reliability"]["naive_mape"] is not None
    assert f["target_month"] in f["sentence"] and "crédit inchangé" in f["sentence"]
    assert not f["deux_lectures"] or f["deux_lectures"] != v["deux_lectures"]


def test_les_titres_du_site_visent_tous_la_meme_echeance():
    """Ancien, l'état du marché de l'accueil et les fiches départementales étaient restés au mois
    du verdict quand les autres titres sont passés à la fin de l'année (audit du 2026-12-22)."""
    lire = lambda n: json.loads((ROOT / f"web/observable/src/data/{n}.json").read_text(encoding="utf-8"))
    v = lire("previsions")["verdict"]
    mois = v["fin_annee"]["target_month"]
    textes = [lire("ancien")["une"]["sous_titre"], lire("synthese")["resume"],
              lire("departements")["verdict_national"]]
    for t in textes:
        assert v["target_month"] not in t, t
    assert mois in textes[0] and mois in textes[2]
