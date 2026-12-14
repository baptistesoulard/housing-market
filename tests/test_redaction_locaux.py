"""Les titres d'écran de la page Non résidentiel (`redaction_locaux`), sur des faits fabriqués."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "web" / "export"))

import redaction_locaux as R  # noqa: E402

DEST = [{"type": "Exploitation agricole ou forestière", "val12": 3.9e6, "yoy": 0.9},
        {"type": "Commerce et services", "val12": 3.7e6, "yoy": -2.4},
        {"type": "Équipements publics", "val12": 4.0e6, "yoy": 20.0},
        {"type": "Industrie, entrepôts et bureaux", "val12": 9.5e6, "yoy": 1.0}]


def test_destinations_contribution_pas_taux():
    assert R.titre_destinations(DEST, 4.1) == "La hausse vient surtout des équipements publics."
    recul = [dict(d, yoy=-abs(d["yoy"]) - 1) for d in DEST]
    assert R.titre_destinations(recul, -5).startswith("Le recul vient surtout des équipements")
    assert R.titre_destinations(DEST, 0.5) == ("Les surfaces commencées sont stables ; "
                                               "l'industrie, les entrepôts et les bureaux en font 45\u00a0%.")


def test_sous_destinations_extremes():
    sous = [{"type": "Entrepôts", "ecart_ref": 15.2}, {"type": "Bureaux", "ecart_ref": -38.4},
            {"type": "Industrie", "ecart_ref": 2}, {"type": "Hôtels", "ecart_ref": -10}]
    assert R.titre_sous_destinations(sous) == \
        "Les entrepôts sont 15\u00a0% au-dessus de leur normale 2010-19, les bureaux 38\u00a0% en dessous."
    sous[2]["ecart_ref"] = 30
    assert R.titre_sous_destinations(sous).startswith("L'industrie est 30\u00a0% au-dessus")
