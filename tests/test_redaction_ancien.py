"""Les titres générés de la page Ancien (`redaction_ancien`), sur des faits fabriqués.

Maquette du 2026-12-14\u00a0: chaque écran porte la conclusion de son graphique, jamais un titre
figé qui deviendrait faux au prochain chiffre.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "web" / "export"))

import redaction_ancien as R  # noqa: E402


def test_titre_volume_plateau_puis_sens():
    assert R.titre_volume(947_000, {"months": 11}, 0.5) == \
        "947 000 ventes sur un an\u00a0: l'ancien plafonne depuis onze mois."
    assert R.titre_volume(947_000, None, 0.5).endswith("l'ancien est stable.")
    assert R.titre_volume(947_000, None, 6).endswith("l'ancien progresse sur un an.")
    assert R.titre_volume(947_000, None, -6).endswith("l'ancien recule sur un an.")


def test_sous_titre_mais_seulement_si_contraire():
    prev = {"change_pct": -6.2, "target_month": "juin 2027"}
    assert R.sous_titre_volume(16.1, prev) == ("C'est 16\u00a0% de plus que la moyenne des années "
                                               "2010, mais le modèle du site attend un repli "
                                               "de 6\u00a0% d'ici juin 2027.")
    assert ", et le modèle" in R.sous_titre_volume(-10, prev)
    assert R.sous_titre_volume(None, prev).startswith("Le modèle du site attend un repli")
    assert R.sous_titre_volume(None, None) == ""


def test_accessibilite_rapport_et_signes():
    assert R.titre_accessibilite(95.8) == \
        "Avec le même effort, on achète 4\u00a0% de logement en moins qu'en 2015."
    assert "en plus" in R.titre_accessibilite(104)
    assert "autant" in R.titre_accessibilite(100.2)
    # Jamais de signe dans le texte : le verbe porte le sens.
    t = R.texte_accessibilite(121, 116)
    assert "−" not in t and "-" not in t.replace("peut-", "")
    assert "a reculé de 8\u00a0%" in R.texte_accessibilite(121, 92)


def test_prix_et_trimestre():
    assert R.titre_prix(-1.2) == "Les prix baissent un peu."
    assert R.titre_prix(0.2) == "Les prix sont stables."
    assert R.titre_prix(4) == "Les prix montent."
    assert R.trimestre("2026-07-01") == ("3e trimestre 2026", "3e trim. 2025")
    out = R.rediger({"ventes": 947_000, "prix": {"date": "2026-07-01", "yoy_ensemble": -1}})
    assert out["prix"]["comparaison"] == "vs 3e trim. 2025"
    assert "accessibilite" not in out
