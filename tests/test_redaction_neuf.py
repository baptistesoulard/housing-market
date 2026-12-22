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
        f"Environ 61{nb}000 ventes de logements neufs aux particuliers sur quatre trimestres à fin septembre 2027, " \
        f"contre 65{nb}000 aujourd'hui."
    assert R.titre_prevision(65000, 70000, "fin septembre 2027").startswith(f"Environ 70{nb}000")
    assert R.titre_prevision(65000, 65800, "fin septembre 2027").startswith("Les ventes de logements neufs aux particuliers devraient rester proches")


def test_phrase_moteur_signe_du_mouvement_de_l_oat():
    assert "(1,4\u00a0pt)" in R.phrase_moteur(1.37)
    assert "hausse de l'OAT" in R.phrase_moteur(1.37)
    assert "pèse sur les ventes" in R.phrase_moteur(1.37)
    assert "baisse de l'OAT" in R.phrase_moteur(-0.8) and "soutient" in R.phrase_moteur(-0.8)
    assert "stable" in R.phrase_moteur(0.1)


def test_chantiers_titre_et_moteur():
    nb = "\u00a0"
    assert R.titre_prevision_chantiers(314000, 328000, "fin septembre 2027", "fin septembre 2026") == \
        f"Environ 328{nb}000 logements commencés sur douze mois à fin septembre 2027, " \
        f"contre 314{nb}000 à fin septembre 2026."
    assert "devraient rester proches" in R.titre_prevision_chantiers(314000, 316000, "fin x", "fin y")
    m = R.phrase_moteur_chantiers(-0.05, 0.7)
    assert "ont reculé de 5,0\u00a0%" in m and "freinent les chantiers" in m and "pèse sur les chantiers" in m
    assert "portent les chantiers" in R.phrase_moteur_chantiers(0.04, 0.0)
    assert "sont stables" in R.phrase_moteur_chantiers(0.0, 0.0)
    assert "pèse sur les ventes" in R.phrase_moteur(1.0)           # la cible par défaut ne change pas


def test_chantiers_le_titre_dit_le_pic_puis_le_repli():
    """Le seul point d'arrivée laisserait croire à une montée continue (audit, 2026-12-21)."""
    nb = "\u00a0"
    t = R.titre_prevision_chantiers(314000, 328000, "fin septembre 2027", "fin septembre 2026",
                                    pic=(334000, "fin juin 2027"))
    assert t == (f"Les chantiers sur douze mois monteraient à 334{nb}000 à fin juin 2027, puis "
                 f"reviendraient vers 328{nb}000 à fin septembre 2027.")
    # Contre-épreuve : pic au dernier point, ou repli d'un cheveu, le titre reste simple.
    for pic in ((328000, "fin septembre 2027"), (329000, "fin juin 2027")):
        assert R.titre_prevision_chantiers(314000, 328000, "fin x", "fin y", pic=pic).startswith("Environ 328")


def test_l_oat_du_moteur_est_datee():
    """0,7 pt (moyenne du trimestre) et 1,4 pt (dernier mois) cohabitent sur le site."""
    assert "(0,7\u00a0pt en moyenne au 3e trimestre 2026)" in R.phrase_moteur(0.67, trimestre="3e trimestre 2026")


def test_l_oat_publiee_depuis_se_dit_avec_son_effet():
    """La prévision part du dernier trimestre de ventes : une hausse plus récente ne doit pas
    rester tue (audit, 2026-12-22)."""
    t = R.phrase_oat_recente(1.37, 0.70, 328_228, 322_260, "octobre et novembre 2026", "fin septembre 2027")
    assert "l'OAT est plus haute" in t and "+1,4\u00a0pt" in t
    assert "environ 322\u00a0000 à fin septembre 2027, au lieu de 328\u00a0000" in t
    assert R.phrase_oat_recente(0.8, 0.1, 328_000, 327_000, "octobre 2026", "x") == ""
    assert "plus basse" in R.phrase_oat_recente(-0.2, -0.9, 328_000, 334_000, "octobre 2026", "x")
    assert "même chiffre" in R.phrase_oat_recente(1.0, 0.3, 328_100, 328_050, "octobre 2026", "x")
