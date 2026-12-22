"""Les titres d'écran de la page Crédit (`redaction_credit`), sur des faits fabriqués."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "web" / "export"))

import redaction_credit as R  # noqa: E402


def test_volume():
    assert R.titre_volume(156.2, 0.6) == "156 Md€ de crédits nouveaux sur un an\u00a0: un volume stable."
    assert R.titre_volume(140, -12.4).endswith("en baisse de 12 %.")


def test_intentions_sans_signe():
    assert R.titre_intentions(0.1).endswith("dans leur moyenne de long terme.")
    assert R.titre_intentions(-0.84) == \
        "Les intentions d'achat sont 0,8 écart-type sous leur moyenne de long terme."
    assert "2,3 écarts-types au-dessus" in R.titre_intentions(2.3)


def test_les_autres_previsionnistes():
    a = [{"court": "BPCE", "valeur": 4.25}, {"court": "SAFTI", "valeur": 4.0},
         {"court": "Crédit Logement", "valeur": 3.85, "observe": 3.66}]
    assert R.phrase_autres(a, 2027) == "Les autres prévisionnistes le voient entre 3,85 et 4,25\u00a0% en 2027."
    assert R.phrase_autres(a[:1], 2027) == "BPCE le voit à 4,25\u00a0% en 2027."
    assert R.titre_autres(3.23, 4.15, a, 2027) == "Tous attendent un crédit plus cher en 2027."
    # Chacun se compare au dernier taux de SA mesure : 3,85 contre 3,90 n'est pas une hausse.
    assert "Tous" not in R.titre_autres(3.23, 4.15, a[:2] + [{**a[2], "observe": 3.9}], 2027)
    assert R.titre_autres(5, 4.5, a[:2], 2027).startswith("Tous attendent un crédit moins cher")


def test_la_note_ne_compare_que_des_mesures_differentes():
    a = [{"court": "Crédit Logement", "observe_commun": 3.48, "observe_commun_date": "2026-10"}]
    t = R.note_autres(a, {"2026-10": 3.23}, "octobre 2026")
    assert "déjà au-dessus du nôtre" in t and "3,48\u00a0% contre 3,23\u00a0%" in t
    assert R.note_autres(a, {"2026-10": 3.45}, "octobre 2026") is None
    assert R.note_autres(a, {}, "octobre 2026") is None
