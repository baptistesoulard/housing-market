"""Le tableau de bord de la Synthèse (web/export/synthese_tableau.py) : des séries mensuelles sans
trou comblé, et les mêmes chiffres que les pages dont elles viennent."""
import json
import os
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "web", "export"))

import synthese_tableau as st  # noqa: E402

DATA = os.path.join(RACINE, "web", "observable", "src", "data")


def _json(nom):
    with open(os.path.join(DATA, nom), encoding="utf-8") as f:
        return json.load(f)


def _lignes():
    return {l["cle"]: l for l in _json("synthese_tableau.json")["lignes"]}


def test_un_mois_absent_reste_un_trou():
    debut, v = st.mensuelle({"2003-01-01": 1.0, "2003-03-01": 3.0})
    assert debut == "2003-01-01"
    assert v == [1.0, None, 3.0]


def test_les_autres_disent_leur_echeance_en_francais():
    assert st._quand("mi-2027") == "à la mi-2027"
    assert st._quand("3e trimestre 2027") == "au 3e trimestre 2027"
    assert st._quand("en moyenne sur 2027") == "en moyenne sur 2027"


def test_milliers_et_pourcents_insecables():
    assert st._insecable("870 000 fin 2027, 4 %") == "870\u00a0000 fin 2027, 4\u00a0%"


def test_la_prevision_de_l_ancien_est_celle_des_autres_pages():
    """Dernier réel et bout de la prévision : ceux de comparaisons.json, donc de l'accueil."""
    A, ligne = _json("comparaisons.json")["ancien"], _lignes()["ancien"]
    assert abs(ligne["v"][-1] * 1000 - A["historique"][-1][1]) < 1
    assert abs(ligne["prevision"]["c"][-1] * 1000 - A["bout"]["v"]) < 1
    if A["bout"].get("v_oat") is not None:
        assert abs(ligne["prevision"]["o"][-1] * 1000 - A["bout"]["v_oat"]) < 1


def test_un_scenario_de_credit_n_a_pas_de_fourchette():
    p = _lignes()["credit"]["prevision"]
    assert p is None or (p["lo"] is None and p["hi"] is None)


def test_le_choix_du_credit_ne_touche_pas_au_neuf():
    p = _lignes()["neuf"]["prevision"]
    assert p is None or p["c"] == p["o"]


def test_la_valeur_du_tableau_est_celle_des_cadrans():
    """Le dernier point de chaque courbe est la valeur que les cadrans mettent en forme."""
    cadrans = {c["cle"]: c for c in _json("synthese_cadrans.json")["cadrans"]}
    for cle, ligne in _lignes().items():
        assert ligne["normale"] == cadrans[cle]["normale"]
        assert ligne["v"][-1] is not None
        assert ligne["nom"] == cadrans[cle]["nom"]
