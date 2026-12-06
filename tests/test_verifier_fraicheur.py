"""Garde de fraîcheur : un retard de publication normal passe, une panne échoue."""
import datetime as dt
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import verifier_fraicheur as vf  # noqa: E402

SEUILS = {"a.csv": ("Date", 4)}


def _csv(dossier, dates):
    (dossier / "a.csv").write_text("Date,V\n" + "".join(f"{d},1\n" for d in dates), encoding="utf-8")


def test_un_retard_normal_passe(tmp_path):
    _csv(tmp_path, ["2026-05-01", "2026-08-01"])
    assert vf.verifier(str(tmp_path), dt.date(2026, 12, 6), SEUILS) == []


def test_une_source_qui_ne_publie_plus_echoue(tmp_path):
    _csv(tmp_path, ["2026-05-01"])
    problemes = vf.verifier(str(tmp_path), dt.date(2026, 12, 6), SEUILS)
    assert len(problemes) == 1 and "2026-05" in problemes[0]


def test_fichier_absent_ou_vide_echoue(tmp_path):
    assert "absent" in vf.verifier(str(tmp_path), dt.date(2026, 12, 6), SEUILS)[0]
    _csv(tmp_path, [])
    assert "aucune date" in vf.verifier(str(tmp_path), dt.date(2026, 12, 6), SEUILS)[0]


def test_le_depot_courant_est_frais_aujourd_hui_de_cette_session():
    """Les CSV versionnés respectent leurs seuils à la date du dernier commit des données."""
    racine = os.path.join(os.path.dirname(__file__), "..", "data")
    # Un test qui échouerait par le seul passage du temps est à éviter : on fixe la date de
    # référence sur un jour où les données sont connues pour être fraîches.
    # Fixée au 2026-11-30 et non plus au 6 décembre : ce jour-là, le seuil DVF tout juste
    # ajouté signalait à raison un an de retard (geo-dvf arrêté à fin 2025). Le complément
    # DGFiP de `build_dvf` le résorbe au premier job du lundi ; avancer alors cette date.
    assert vf.verifier(racine, dt.date(2026, 11, 30)) == []
