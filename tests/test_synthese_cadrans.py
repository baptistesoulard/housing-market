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
        "Le crédit devrait renchérir, l'ancien plafonne, et les chantiers de logements repartent de très bas."
    assert S.titre(_cadrans(credit_proj=3.5, ancien="up", neuf="down", z_neuf=-0.5)) == \
        "Le crédit devrait baisser, l'ancien progresse, et les chantiers de logements reculent."
    assert S.titre(_cadrans(credit_proj=None)).startswith("Le crédit renchérit")


def test_titre_generique_si_un_marche_manque():
    assert S.titre(_cadrans()[:2]) == "Le marché du logement ce mois-ci"


def test_le_titre_de_la_page_neuf_compte_les_logements():
    """Comme l'accueil et la Synthèse, le titre de la page Neuf compte les logements mis en
    chantier, pas les m² (choix de Baptiste, 2026-12-23)."""
    m2 = {"cle": "neuf_m2", "valeur": "24,2 M m²", "status": "up", "z_niveau": -2.5,
          "phrase": "En hausse."}
    chantiers = {"cle": "neuf", "valeur": "320 000", "status": "up", "z_niveau": -2.5,
                 "phrase": "En hausse."}
    out = S.titres_pages([m2, chantiers])
    assert out["neuf"]["titre"] == ("320 000 logements commencés sur un an\u00a0: "
                                    "les chantiers repartent de très bas.")
    assert "neuf" not in S.titres_pages([m2])


def test_les_ventes_du_neuf_se_disent_apres_les_chantiers():
    """Depuis le 2026-12-22 la ligne est en mises en chantier ; les ventes la suivent, et le
    « elles » ne s'écrit que si elles vont en sens contraire."""
    spark = [{"date": f"{a}-01-01", "v": v} for a, v in ((2018, 180), (2019, 180), (2026, 117))]
    vn = {"spark": spark, "ref": ["2018", "2019"], "status": "down"}
    assert S.phrase_ventes_neuf(vn, "up") == \
        " Les ventes, elles, reculent\u00a0: 117\u00a0000 sur un an tous acheteurs, 35\u00a0% sous 2018-19."
    assert S.phrase_ventes_neuf(vn, "down").startswith(" Les ventes aussi reculent")
    assert S.phrase_ventes_neuf(None, "up") == ""


def test_la_renovation_se_dit_en_entreprises():
    assert S.phrase_renovation(-13, -8) == ("Plus d'entreprises signalent une baisse d'activité "
                                            "qu'une hausse. En moyenne sur 2010-19\u00a0: −8.")
    assert S.phrase_renovation(0.2, -8).startswith("Autant")
    assert "une hausse d'activité qu'une baisse" in S.phrase_renovation(6, -8)
