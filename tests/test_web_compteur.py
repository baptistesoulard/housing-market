"""Le compteur de visites et la promesse publique ne divergent jamais.

Les mentions légales disent « aucune mesure d'audience » tant que `COMPTEUR` (site.config.js)
est vide, et nomment l'hébergeur du compteur dès qu'il est renseigné. Activer l'un sans
l'autre est une fausse déclaration : ce test l'interdit. Texte seulement, aucun Node requis.
"""
import os
import re

_RACINE = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_WEB = os.path.join(_RACINE, "web", "observable")


def _lire(*chemin):
    with open(os.path.join(_WEB, *chemin), encoding="utf-8") as f:
        return f.read()


def _compteur():
    m = re.search(r'^export const COMPTEUR = "([^"]*)";', _lire("site.config.js"), re.M)
    assert m, "site.config.js doit exporter COMPTEUR (chaîne, vide = désactivé)"
    return m.group(1)


def test_le_compteur_est_vide_ou_une_adresse_https_de_comptage():
    c = _compteur()
    assert c == "" or re.fullmatch(r"https://[a-z0-9.-]+/count", c), c


def test_les_mentions_legales_disent_la_verite_sur_le_compteur():
    c = _compteur()
    mentions = _lire("src", "mentions-legales.md")
    if c == "":
        assert "aucune mesure d'audience" in mentions.lower()
    else:
        hote = re.match(r"https://([^/]+)/", c).group(1)
        assert "aucune mesure d'audience" not in mentions.lower(), \
            "le compteur est actif : la section « Ce que le site ne fait pas » est fausse"
        assert hote in mentions, f"les mentions légales doivent nommer {hote}"


def test_le_compteur_est_branche_dans_le_head():
    cfg = _lire("observablehq.config.js")
    assert "COMPTEUR_HEAD" in cfg and "RELOAD_GUARD + COMPTEUR_HEAD" in cfg
