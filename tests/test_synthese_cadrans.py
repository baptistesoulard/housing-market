"""Les phrases générées de la Synthèse (`synthese_cadrans`), sur des faits fabriqués."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "web" / "export"))

import synthese_cadrans as S  # noqa: E402


def test_phrase_marche_mais_seulement_si_contraire():
    assert S.phrase_marche("up", "+11,9 % sur 3 mois vs les 3 précédents",
                           "26 % sous la normale 2010-19") == \
        "En hausse (+11,9\u00a0% sur 3 mois), mais 26\u00a0% sous la normale 2010-19."
    assert S.phrase_marche("down", "−3,0 % sur 3 mois", "26 % sous la normale 2010-19") == \
        "En baisse (−3,0\u00a0% sur 3 mois), 26\u00a0% sous la normale 2010-19."
    assert S.phrase_marche("flat", "au plateau depuis novembre 2025", "") == \
        "Au plateau depuis novembre 2025."


def _cadrans(credit_proj=4.15, ancien="flat", neuf="up", z_neuf=-2.5):
    return [{"cle": "credit", "dernier": 3.9, "variation_an": 0.2,
             "projection": {"valeur": credit_proj} if credit_proj else None},
            {"cle": "ancien", "status": ancien},
            {"cle": "neuf", "status": neuf, "z_niveau": z_neuf}]


def test_titre_suit_les_faits():
    assert S.titre(_cadrans()) == \
        "Le crédit va renchérir, l'ancien plafonne, et le neuf repart de très bas."
    assert S.titre(_cadrans(credit_proj=3.5, ancien="up", neuf="down", z_neuf=-0.5)) == \
        "Le crédit va baisser, l'ancien progresse, et le neuf recule."
    assert S.titre(_cadrans(credit_proj=None)).startswith("Le crédit renchérit")


def test_titre_generique_si_un_marche_manque():
    assert S.titre(_cadrans()[:2]) == "Le marché du logement ce mois-ci"
