"""Les phrases de « Confronter vos ventes » (components/redaction-confronter.js), sur des
mesures fabriquées : le module ne lit aucune donnée."""
import json
import pathlib
import shutil
import subprocess

import pytest

MODULE = pathlib.Path(__file__).resolve().parents[1] / "web/observable/src/components/redaction-confronter.js"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="Node absent")

FIT = {"lag": 5, "r2_train": 0.8, "hasard": 0.3, "r2_oos": 0.36, "r2_oos_sc": 0.39,
       "naif": 0.31, "naif_sc": 0.53, "bout_de_grille": False}


def _candidat(tient=False, **fit):
    return {"cle": "chantiers", "nom": "Logements mis en chantier", "sujet": "Les mises en chantier",
            "fit": {**FIT, **fit}, "tient": tient}


def _js(expression):
    code = f"import * as r from {json.dumps(MODULE.as_uri())}; process.stdout.write(JSON.stringify({expression}));"
    out = subprocess.run(["node", "--input-type=module", "-e", code], capture_output=True,
                         text=True, encoding="utf-8", check=True)
    return json.loads(out.stdout)


def test_un_lien_qui_tient_annonce_son_avance():
    v = _js(f"r.verdict({json.dumps([_candidat(True, naif_sc=0.2)])})")
    assert v["titre"] == "Les mises en chantier ont 5 mois d'avance sur vos ventes"
    assert "36 %" in v["textes"][0].replace(" ", " ").replace(" ", " ")


def test_sans_lien_aucun_delai_n_est_affiche():
    for exemple, cible in ((True, "les matériaux"), (False, "vos ventes")):
        v = _js(f"r.verdict({json.dumps([_candidat()])}, {{exemple: {json.dumps(exemple)}}})")
        assert v["titre"] == f"Aucun indicateur n'annonce {cible} de façon fiable"
        assert "mois d'avance" not in " ".join(v["textes"])
    assert "même cycle" in _js(f"r.verdict({json.dumps([_candidat()])}, {{exemple: true}})")["textes"][0]


@pytest.mark.parametrize("fit, attendu", [
    ({}, "moins bien que les ventes passées hors crise sanitaire"),
    ({"r2_oos": 0.27, "r2_oos_sc": 0.63}, "explique trop peu avec la crise sanitaire"),
    ({"r2_oos": 0.01, "r2_oos_sc": 0.04}, "explique trop peu"),
    ({"lag": 0}, "bouge en même temps, sans avance"),
    ({"r2_train": 0.2}, "pas mieux que le hasard"),
])
def test_la_raison_du_refus_est_nommee(fit, attendu):
    assert _js(f"r.raison({json.dumps(_candidat(**fit))})") == attendu
