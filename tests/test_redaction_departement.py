"""Les phrases des 101 fiches départementales (`components/redaction-departement.js`).

Le module est en JavaScript parce que la page ET le HTML écrit au build le partagent ; on le
juge ici par Node, sur des faits fabriqués puis sur les 101 fichiers publiés."""
import json
import pathlib
import shutil
import subprocess

import pytest

NODE = shutil.which("node")
SRC = pathlib.Path(__file__).resolve().parents[1] / "web" / "observable" / "src"
NB = "\u00a0"

pytestmark = pytest.mark.skipif(NODE is None, reason="Node.js absent")


def _rediger(deps, annuaire=None):
    module = (SRC / "components" / "redaction-departement.js").as_uri()
    script = f"""import * as R from {json.dumps(module)};
let s = ""; for await (const c of process.stdin) s += c;
const {{deps, annuaire}} = JSON.parse(s);
console.log(JSON.stringify(deps.map((d) => ({{titre: R.titreFiche(d), sous: R.sousTitreFiche(d),
  cases: R.casesFiche(d, annuaire.reperes), ecrans: R.ecransFiche(d, annuaire)}}))));"""
    out = subprocess.run([NODE, "--input-type=module", "-e", script], capture_output=True, text=True,
                         encoding="utf-8", timeout=120,
                         input=json.dumps({"deps": deps, "annuaire": annuaire or {}}))
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def _dep(com, **k):
    return {"nom": "Test", "code": "00", "couvert": False,
            "logements": {"date": "2026-10-01", "com": com, "aut": [1000, 1000, 1000], "ind": 100}, **k}


@pytest.mark.parametrize("com, attendu", [
    ([700, 500, 1000], f"repartent, mais restent 30{NB}% sous la normale."),
    ([700, 900, 1000], f"reculent, 30{NB}% sous la normale."),
    ([1200, 900, 1000], f"progressent, 20{NB}% au-dessus de la normale."),
    ([1200, 1500, 1000], f"reculent, mais restent 20{NB}% au-dessus de la normale."),
    ([700, 710, 1000], f"sont stables, 30{NB}% sous la normale."),
    ([1010, 800, 1000], "progressent, à leur normale."),
])
def test_le_titre_dit_le_mouvement_et_le_niveau(com, attendu):
    assert _rediger([_dep(com)])[0]["titre"] == f"Test{NB}: les chantiers de logements {attendu}"


def test_une_normale_a_moitie_vide_ne_se_dit_pas():
    """Mayotte : la source ne commence qu'en 2015, sa moyenne 2010-19 compterait des zéros."""
    locaux = {"date": "2026-10-01", "com": [13000, 13100, 6000], "aut": [50000, 70000, 20000],
              "annuel": {"annees": list(range(2010, 2020)), "com": [0] * 5 + [9000] * 5}}
    r = _rediger([{"nom": "Test", "code": "00", "couvert": False, "locaux": locaux}])[0]
    assert "normale" not in json.dumps(r, ensure_ascii=False)
    locaux["annuel"]["com"] = [9000] * 10
    r = _rediger([{"nom": "Test", "code": "00", "couvert": False, "locaux": locaux}])[0]
    assert "au-dessus de la normale" in r["titre"]


def test_les_101_fiches_publiees_n_ont_ni_trou_ni_classement():
    annuaire = json.loads((SRC / "data" / "departements.json").read_text(encoding="utf-8"))
    deps = [json.loads((SRC / "data" / "departements" / f"{d['code']}.json").read_text(encoding="utf-8"))
            for d in annuaire["departements"]]
    fiches = _rediger(deps, annuaire)
    assert len(fiches) == 101
    for dep, f in zip(deps, fiches):
        t = json.dumps(f, ensure_ascii=False)
        assert f["titre"] and f["cases"], dep["code"]
        for trou in ("undefined", "NaN", "Infinity", "null %", " %", "  "):
            assert trou not in t, f"{dep['code']} : « {trou} »"
        for mot in ("gagnant", "meilleur", "classement"):
            assert mot not in t, dep["code"]
        assert (f["ecrans"]["prix"] is None) == (not dep["couvert"]), dep["code"]
