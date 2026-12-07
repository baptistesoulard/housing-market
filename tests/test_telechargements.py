"""Les téléchargements à adresses stables (/telecharger, /donnees/…), maquette du 2026-12-07.

Une adresse annoncée doit exister : chaque fichier du catalogue est sur le disque, le
catalogue publié est celui que l'export écrirait, et le ZIP et le classeur que fabrique
le build s'ouvrent (ils sont faits à la main, sans bibliothèque).
"""
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import zipfile

import pytest

RACINE = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "web" / "export"))

import telechargements  # noqa: E402

WEB = RACINE / "web" / "observable"
NODE = shutil.which("node")


def test_chaque_fichier_annonce_existe_et_les_noms_sont_uniques():
    noms = []
    for _page, chemin, fichiers in telechargements.CATALOGUE:
        assert chemin.startswith("/")
        for nom, source, *_ in fichiers:
            assert (RACINE / source).exists(), f"{source} annoncé mais absent"
            assert nom.rsplit(".", 1)[1] == source.rsplit(".", 1)[1]
            noms.append(nom)
    assert len(noms) == len(set(noms)), "deux fichiers à la même adresse"


def test_le_catalogue_publie_est_celui_que_l_export_ecrirait():
    publie = json.loads((WEB / "src" / "data" / "telechargements.json").read_text(encoding="utf-8"))
    attendu = telechargements.manifeste()
    publie.pop("generated_at"), attendu.pop("generated_at")
    assert publie == attendu, "relancer python web/export/web_export.py"


@pytest.mark.skipif(NODE is None, reason="Node.js absent")
def test_le_build_ecrit_un_zip_et_un_classeur_qui_s_ouvrent():
    with tempfile.TemporaryDirectory() as dist:
        script = ("import('./scripts/telechargements.mjs').then(async (m) => {"
                  f"const n = await m.ecrireTelechargements({{root: '.', repo: '../..', "
                  f"dist: {json.dumps(dist)}, siteUrl: 'https://exemple.test'}});"
                  "console.log(n); })")
        sortie = subprocess.run([NODE, "-e", script], cwd=WEB, capture_output=True,
                                encoding="utf-8", check=True).stdout
        d = pathlib.Path(dist) / "donnees"
        index = json.loads((d / "index.json").read_text(encoding="utf-8"))
        fichiers = [f for p in index["pages"] for f in p["fichiers"]]
        assert int(sortie.strip()) == len(fichiers)
        for f in fichiers:
            assert f["url"] == f"https://exemple.test/donnees/{f['nom']}"
            assert "source" not in f
            assert (d / f["nom"]).stat().st_size == f["octets"]
        with zipfile.ZipFile(d / "toutes-les-series.zip") as z:
            assert z.testzip() is None
            csv = sorted(f["nom"] for f in fichiers if f["format"] == "csv")
            assert sorted(z.namelist()) == csv
            assert z.read("macro.csv") == (RACINE / "data" / "macro.csv").read_bytes()
        with zipfile.ZipFile(d / "barometre-logement.xlsx") as x:
            assert x.testzip() is None
            classeur = x.read("xl/workbook.xml").decode("utf-8")
            assert 'name="macro"' in classeur and "locaux_departements" not in classeur
            # Les codes de département restent du texte (« 01 », pas 1).
            feuilles = [n for n in x.namelist() if n.startswith("xl/worksheets/")]
            dvf = next(x.read(n).decode("utf-8") for n in feuilles
                       if "<t>Department</t>" in x.read(n).decode("utf-8")[:3000]
                       and "<t>PrixM2Median</t>" in x.read(n).decode("utf-8")[:3000])
            assert "<t>01</t>" in dvf
