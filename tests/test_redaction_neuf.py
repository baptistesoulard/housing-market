"""Les titres d'écran de la page Neuf (`redaction_neuf`), sur des faits fabriqués."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "web" / "export"))

import redaction_neuf as R  # noqa: E402


def test_surface_mix_ou_taille():
    assert R.titre_surface(-6.2, -3.5, 76, 86) == \
        "Moins de m² par logement\u00a0: le mélange bascule vers les petits logements."
    assert R.titre_surface(-1, 4, 90, 86).endswith("chaque type de logement grandit.")
    assert R.titre_surface(-1, 1, 86.2, 86).startswith("Autant de m²")


def test_transformation_seuil_trois_points():
    assert R.titre_transformation(85.5, 85.0, "2010-19").endswith("comme en moyenne sur 2010-19.")
    assert "ne valent que 70" in R.titre_transformation(70, 85, "2010-19")
    assert "plus que les 85\u00a0%" in R.titre_transformation(95, 85, "2010-19")


def test_ecoulement():
    assert R.titre_ecoulement(23.4, 15.2) == \
        "Il faut 23 mois pour vendre le stock de logements neufs, contre 15 en moyenne."
    assert R.titre_ecoulement(12, 15).startswith("Le stock de logements neufs part vite")
    assert R.titre_ecoulement(15.5, 15).endswith("comme en moyenne.")


def test_titre_prevision_baisse_hausse_stable():
    nb = " "
    assert R.titre_prevision(65283, 60910, "fin septembre 2027") == \
        f"Environ 61{nb}000 ventes de logements neufs sur quatre trimestres à fin septembre 2027, " \
        f"contre 65{nb}000 aujourd'hui."
    assert R.titre_prevision(65000, 70000, "fin septembre 2027").startswith(f"Environ 70{nb}000")
    assert R.titre_prevision(65000, 65800, "fin septembre 2027").startswith("Les ventes de logements neufs devraient rester proches")


def test_phrase_moteur_signe_du_mouvement_de_l_oat():
    assert "(1,4\u00a0pt)" in R.phrase_moteur(1.37)
    assert "hausse de l'OAT" in R.phrase_moteur(1.37)
    assert "pèse sur les ventes" in R.phrase_moteur(1.37)
    assert "baisse de l'OAT" in R.phrase_moteur(-0.8) and "soutient" in R.phrase_moteur(-0.8)
    assert "stable" in R.phrase_moteur(0.1)
