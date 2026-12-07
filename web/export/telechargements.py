"""Le catalogue des données téléchargeables (page /telecharger, adresses /donnees/…).

Un analyste veut brancher, pas recopier graphique par graphique (audit du 2026-12-07,
maquette validée le jour même). Ce module ÉCRIT `src/data/telechargements.json` : pour
chaque page du site, les fichiers qu'elle trace — les CSV versionnés de l'entrepôt
(`data/*.csv`) et les JSON du front — avec leurs colonnes, leur nombre de lignes et leur
dernière date. `scripts/postbuild.mjs` le relit pour copier ces fichiers à des adresses
STABLES (`/donnees/<nom>`), écrire `/donnees/index.json` et fabriquer le ZIP et le
classeur Excel. Rien de binaire n'entre dans le dépôt.

Le catalogue est ici, à la main, parce qu'il dit ce que chaque fichier CONTIENT et d'où il
vient : du texte qui ne bouge pas avec les données. Tout ce qui bouge (lignes, dates,
colonnes) est relu à chaque export. Un fichier du catalogue absent du disque fait échouer
l'export : une adresse annoncée doit exister (`tests/test_telechargements.py`).

Hors du compteur « n/9 » : ce n'est pas un calcul, c'est un inventaire.
"""
from __future__ import annotations

import csv
import os

from commun import DATA_DIR, REPO_ROOT, horodatage
from ecriture import ecrire_si_change

CHEMIN = os.path.join(DATA_DIR, "telechargements.json")

#: Colonnes qui portent la date d'une ligne, par ordre de préférence.
_COLONNES_DATE = ("Date", "run_date", "data_vintage", "Millesime", "target_month")

#: (page, chemin de la page, fichiers). Un fichier : (nom servi, source dans le dépôt,
#: titre, ce qu'il contient, producteurs). Le nom servi est l'ADRESSE publique
#: (/donnees/<nom>) : il ne change jamais, même si le fichier source est renommé.
CATALOGUE = [
    ("Logement neuf", "/neuf", [
        ("sitadel.csv", "data/sitadel.csv", "Permis et mises en chantier de logements",
         "Mensuel, France, par type de logement : nombre de logements autorisés et "
         "commencés, surfaces, en données corrigées des variations saisonnières.",
         "SDES (SIT@DEL)"),
        ("ecln.csv", "data/ecln.csv", "Commercialisation des logements neufs",
         "Trimestriel, France : réservations, mises en vente, encours, délai "
         "d'écoulement (en trimestres), prix au m² du collectif.", "SDES (ECLN)"),
        ("neuf.json", "web/observable/src/data/neuf.json", "La page Logement neuf",
         "Toutes les séries tracées par la page, telles qu'elle les lit.", "SDES"),
    ]),
    ("Logement ancien", "/ancien", [
        ("ventes_ancien.csv", "data/ventes_ancien.csv", "Ventes de logements anciens",
         "Mensuel, France : nombre de ventes, reconstitué du cumul sur douze mois publié.",
         "IGEDD"),
        ("ancien.json", "web/observable/src/data/ancien.json", "La page Logement ancien",
         "Ventes, prix, capacité d'emprunt, accessibilité et repère prix/revenu de "
         "l'OCDE, tels que la page les lit.", "IGEDD, INSEE, Banque de France, OCDE"),
    ]),
    ("Construction non résidentielle", "/non-residentiel", [
        ("locaux.csv", "data/locaux.csv", "Surfaces de locaux autorisées et commencées",
         "Mensuel, France, en m², par destination et sous-destination (colonne Niveau) : "
         "un total se lit sur les seules destinations.", "SDES (SIT@DEL)"),
        ("locaux.json", "web/observable/src/data/locaux.json",
         "La page Construction non résidentielle",
         "Toutes les séries tracées par la page.", "SDES"),
    ]),
    ("Crédit & conjoncture", "/macro", [
        ("macro.csv", "data/macro.csv", "Indicateurs de conjoncture",
         "Mensuel : taux du crédit immobilier, Euribor, OAT 10 ans, confiance des "
         "ménages, intentions d'achat, chômage, prix des logements, revenu par ménage, "
         "repère prix/revenu de l'OCDE.", "INSEE, Banque de France, BCE, OCDE"),
        ("macro.json", "web/observable/src/data/macro.json", "La page Crédit & conjoncture",
         "Toutes les séries tracées par la page.", "INSEE, Banque de France, BCE"),
    ]),
    ("Prévision", "/previsions", [
        ("previsions.json", "web/observable/src/data/previsions.json",
         "La prévision publiée", "Projection à dix-huit mois, fourchette, verdict, "
         "décomposition du mouvement et scénarios.", "modèle du site"),
        ("synthese.json", "web/observable/src/data/synthese.json", "La Synthèse",
         "Les chiffres clés et les phrases de la page Synthèse.", "toutes les sources"),
    ]),
    ("Le modèle face au réel", "/previsions-passees", [
        ("archive_previsions.csv", "data/forecast_archive.csv",
         "Archive des prévisions", "Chaque prévision, horizon par horizon : publiée le "
         "jour même (kind = archive, jamais réécrite) ou rétro-simulée (retro), avec la "
         "prévision naïve à côté. Le réalisé n'y est pas : il se lit dans "
         "ventes_ancien.csv.", "modèle du site"),
        ("archive_holt_winters.csv", "data/archive_holt_winters.csv",
         "Archive de la méthode de Holt-Winters",
         "La première prévision de chaque millésime de données, jamais réécrite.",
         "calcul du site"),
        ("comparaison_modeles.csv", "data/comparaison_modeles.csv",
         "Comparaison des modèles", "Instantané daté (colonne mesure_le) des "
         "prévisions rétro-simulées d'autres méthodes.", "calcul du site"),
        ("archive.json", "web/observable/src/data/archive.json",
         "La page Le modèle face au réel", "Erreurs par horizon et par épisode.",
         "modèle du site"),
    ]),
    ("Départements", "/carte", [
        ("dvf.csv", "data/dvf.csv", "Ventes et prix des logements par département",
         "Semestriel puis trimestriel : nombre de ventes, prix médian et prix médian au "
         "m², par type de logement. Absents : Moselle, Bas-Rhin, Haut-Rhin, Mayotte.",
         "DGFiP (DVF)"),
        ("logements_departements.csv", "data/logements_departements.csv",
         "Logements autorisés et commencés par département",
         "Mensuel, données brutes, individuel et collectif, en logements et en m².",
         "SDES (SIT@DEL)"),
        ("locaux_departements.csv", "data/locaux_departements.csv",
         "Locaux autorisés et commencés par département",
         "Mensuel, données brutes, en m², par destination ; une valeur peut être "
         "négative (annulations).", "SDES (SIT@DEL)"),
        ("territoires.csv", "data/territoires.csv", "Profil des départements",
         "Population, âge, résidences principales, propriétaires, vacance, emploi : "
         "recensement, par millésime.", "INSEE"),
        ("carte.json", "web/observable/src/data/carte.json", "La carte des départements",
         "Les indicateurs comparés par la carte.", "DGFiP, SDES, INSEE"),
    ]),
]


def _decrire(source: str) -> dict:
    """Colonnes, lignes et dernière date d'un CSV ; taille seule pour un JSON."""
    chemin = os.path.join(REPO_ROOT, source)
    if not os.path.exists(chemin):
        raise FileNotFoundError(f"telechargements : {source} annoncé mais absent")
    info = {"octets": os.path.getsize(chemin)}
    if not source.endswith(".csv"):
        return info
    with open(chemin, encoding="utf-8", newline="") as f:
        lecteur = csv.reader(f)
        colonnes = next(lecteur)
        i = next((colonnes.index(c) for c in _COLONNES_DATE if c in colonnes), None)
        lignes, dernier = 0, None
        for ligne in lecteur:
            lignes += 1
            if i is not None and ligne[i] and (dernier is None or ligne[i] > dernier):
                dernier = ligne[i]
    info.update(colonnes=colonnes, lignes=lignes,
                dernier=dernier[:10] if dernier else None)
    return info


def manifeste() -> dict:
    pages = []
    for page, chemin, fichiers in CATALOGUE:
        pages.append({"page": page, "chemin": chemin, "fichiers": [
            {"nom": nom, "source": source, "titre": titre, "contenu": contenu,
             "producteurs": producteurs, "format": nom.rsplit(".", 1)[1],
             **_decrire(source)}
            for nom, source, titre, contenu, producteurs in fichiers]})
    return {"generated_at": horodatage(), "pages": pages}


def ecrire() -> bool:
    return ecrire_si_change(CHEMIN, manifeste())
