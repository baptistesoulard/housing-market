"""Les textes chiffrés que postbuild écrit dans le HTML des pages nationales, le titre des
documents, llms.txt et la page 404 (audit SEO du 2026-12-13).

Sans eux, un robot qui n'exécute pas de JavaScript ne lit aucun chiffre sur le site.
"""
import json
import os
import pathlib
import re
import shutil
import subprocess

import pytest

NODE = shutil.which("node")
WEB = pathlib.Path(__file__).resolve().parent.parent / "web" / "observable"
pytestmark = pytest.mark.skipif(NODE is None, reason="Node.js absent")

_HTML = ('<!DOCTYPE html>\n<html>\n<head>\n<meta charset="utf-8">\n<title>x | trop long</title>\n'
         '</head>\n<body><main id="observablehq-main">\n<h1 id="t">Titre</h1>\n'
         '<!-- note de travail -->\n<p><!--:5f3a:--></p>\n<!-- hm:comparatif -->\n<!-- hm:comparatif:fin -->\n'
         '</main></body>\n</html>\n')


def _build(tmp_path, *noms, fois=1):
    for nom in noms:
        (tmp_path / f"{nom}.html").write_text(_HTML, encoding="utf-8")
    for _ in range(fois):
        out = subprocess.run([NODE, str(WEB / "scripts" / "postbuild.mjs"), str(tmp_path)],
                             capture_output=True, text=True, encoding="utf-8", timeout=120)
        assert out.returncode == 0, out.stderr
    return {nom: (tmp_path / f"{nom}.html").read_text(encoding="utf-8") for nom in noms}


def _data(nom):
    return json.loads((WEB / "src" / "data" / f"{nom}.json").read_text(encoding="utf-8"))


def test_les_pages_nationales_portent_leurs_chiffres_une_seule_fois(tmp_path):
    pages = _build(tmp_path, "neuf", "previsions", "synthese", fois=2)
    for html in pages.values():
        assert html.count('class="hm-chapeau-chiffre"') == 1
        assert "note de travail" not in html
        assert "<!--:5f3a:-->" in html, "l'emplacement d'une cellule : sans lui, la page est vide"
    # Le neuf porte son titre généré (synthese_cadrans.json, `pages`), pas sa liste de chiffres.
    assert _data("synthese_cadrans")["pages"]["neuf"]["titre"].split(" de ")[0] in pages["neuf"]
    assert _data("previsions")["verdict"]["fin_annee"]["target_month"] in pages["previsions"]
    assert _data("synthese")["dernier_mois"] in pages["synthese"]


def test_les_previsions_comparees_viennent_du_json(tmp_path):
    html = _build(tmp_path, "previsions-comparees")["previsions-comparees"]
    previsions = _data("previsions")
    for cle in ("benchmark", "benchmark_bpce"):
        if previsions.get(cle):
            assert previsions[cle]["url"].replace("&", "&amp;") in html
    assert "<table>" in html


def test_les_previsions_comparees_visent_l_annee_des_reperes(tmp_path):
    """Le titre et le grand titre portent l'année la plus lointaine publiée, jamais figée."""
    html = _build(tmp_path, "previsions-comparees", fois=2)["previsions-comparees"]
    C = _data("comparaisons")
    annee = max(r["annee"] for r in C["comparables"] + C["chantiers"]["reperes"])
    assert f"<title>Prévisions immobilier {annee} : ventes et chantiers comparés</title>" in html


def test_les_titres_ne_sont_plus_suffixes_du_nom_long(tmp_path):
    pages = _build(tmp_path, "neuf", "404")
    for html in pages.values():
        titre = html.split("<title>")[1].split("</title>")[0]
        assert "trop long" not in titre and len(titre) <= 70, titre


def test_llms_txt_liste_les_pages(tmp_path):
    _build(tmp_path, "neuf")
    texte = (tmp_path / "llms.txt").read_text(encoding="utf-8")
    assert texte.startswith("# Baromètre du Logement")
    assert "/previsions-comparees" in texte and "/synthese" in texte


def test_la_page_404_existe():
    """Sans 404.html, Cloudflare Pages sert l'accueil en 200 à toute adresse fausse."""
    assert os.path.exists(WEB / "src" / "404.md")


def test_entete_des_pages_au_chapeau_court_place_fraicheur_et_liens_autour_du_chapeau(tmp_path):
    """Maquette du 2026-12-15 : étiquettes de fraîcheur AVANT le chapeau court, liens « Voir aussi »
    en pastilles APRÈS ; une seconde passe ne duplique rien."""
    html0 = _HTML.replace("<!-- note de travail -->", '<p class="hm-lead-court">Chapeau court.</p>')
    # Le code des cellules est recopié avant <main> : un chapeau court y figure aussi (cas du neuf).
    html0 = html0.replace("</head>", '<script>html`<p class="hm-lead-court">dans le code</p>`</script></head>')
    (tmp_path / "neuf.html").write_text(html0, encoding="utf-8")
    for _ in range(2):
        out = subprocess.run([NODE, str(WEB / "scripts" / "postbuild.mjs"), str(tmp_path)],
                             capture_output=True, text=True, encoding="utf-8", timeout=120)
        assert out.returncode == 0, out.stderr
        html = (tmp_path / "neuf.html").read_text(encoding="utf-8")
        assert html.count('class="hm-fraicheur"') == html.count('class="hm-suite"') == 1
        assert html.count('class="hm-chapeau-chiffre"') == 1
        main = html[html.index("<main"):]
        assert main.index("hm-chapeau-chiffre") < main.index("hm-fraicheur") < main.index("hm-lead-court") \
            < main.index("hm-suite")
        assert "Mis à jour le" in html and "Voir aussi" in html
        assert "<!--:5f3a:-->" in html
        assert "Voir aussi :" not in html
        assert html.index("hm-fraicheur") > html.index("<main")


def test_aucune_valeur_cassee_dans_le_html_ecrit_au_build(tmp_path):
    """« Mise à jour du Invalid Date » a été publié sur /previsions-comparees : un champ
    absent ne casse pas le build, il s'écrit."""
    nationales = [p.stem for p in (WEB / "src").glob("*.md")]
    for nom, html in _build(tmp_path, *nationales).items():
        # `>` et espaces : la valeur affichée, pas un nom de variable d'un script.
        visible = re.sub(r"<script.*?</script>|<[^>]+>", " ", html, flags=re.S)
        for casse in ("Invalid Date", "undefined", "NaN", "[object Object]", "\\u00a0"):
            assert casse not in visible, f"{nom} : « {casse} »"
