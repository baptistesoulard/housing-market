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
        f"Les ventes aux particuliers reculeraient{nb}: 61{nb}000 attendues à fin septembre 2027, " \
        f"contre 65{nb}000 aujourd'hui."
    assert R.titre_prevision(65000, 70000, "fin septembre 2027").startswith(f"Les ventes aux particuliers progresseraient{nb}: 70{nb}000")
    assert R.titre_prevision(65000, 65800, "fin septembre 2027").startswith("Les ventes aux particuliers devraient rester proches")


def test_les_regions_se_comptent_dans_le_sens_le_plus_repandu():
    assert R.titre_regions([("A", 5), ("B", 3), ("C", -1)]) == "Les chantiers progressent sur un an dans 2 régions sur 3."
    assert R.titre_regions([("A", -5), ("B", -3), ("C", 1)]) == "Les chantiers reculent sur un an dans 2 régions sur 3."
    assert R.titre_regions([("A", 5)]).endswith("dans toutes les régions.")
    t = R.phrase_regions([("Bretagne", 5, 2), ("Occitanie", 4, -9), ("Corse", -3, -20)])
    assert t.startswith("Une seule recule") and "Mais une seule dépasse sa normale 2010-19" in t
    t = R.phrase_regions([("Bretagne", -5, -2), ("Occitanie", -4, -9)])
    assert "Mais" not in t and t.endswith("Aucune ne dépasse sa normale 2010-19.")


def test_la_phrase_de_surface_se_tait_quand_les_effets_se_contrarient():
    assert R.phrase_surface(-26, -17, "2010-19").startswith("Sur les 26\u00a0% de surface perdus")
    assert R.phrase_surface(-5, 3, "2010-19") is None and R.phrase_surface(-5, -8, "2010-19") is None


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


def test_materiaux_au_meme_point_dit_le_rattrapage():
    titre = R.titre_materiaux(-21.6, -22.6, -13.0)
    assert titre.replace("\u00a0", " ") == ("Chantiers et matériaux sont revenus au même point, "
                                            "22 % sous les années 2010")
    phrase = R.phrase_materiaux(12.8, -6.1, -21.6, -22.6, -13.0)
    assert "ont rejoint la production" in phrase


def test_materiaux_separes_nomme_chacun_sans_rattrapage():
    titre = R.titre_materiaux(-31.0, -18.0, 0.0)
    assert "Les chantiers sont 31" in titre and "matériaux 18" in titre
    assert "rejoint" not in R.phrase_materiaux(-8.0, -6.0, -31.0, -18.0, -2.0)
    assert "au-dessus" in R.titre_materiaux(12.0, -4.0, 0.0)


def test_materiaux_reserve_suit_la_part_mesuree():
    assert "au moins 8 mois sur dix" in R.fiabilite_materiaux(0.87, "mi-2009")
