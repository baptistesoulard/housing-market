"""Garde de fraîcheur des sources, lancée par le job du lundi après le commit.

Le job hebdomadaire sort en succès quand « rien n'a bougé » : c'est voulu (écriture gardée
par le contenu), mais une source qui change de format ou cesse de publier produit alors le
même silence qu'une semaine calme. Ce script compare le dernier mois de chaque CSV de
`data/` à la date du jour et échoue au-delà d'un retard de publication normal.

Les seuils (en mois) sont le retard habituel de chaque source plus une marge de deux mois
environ : ils signalent une panne, pas un retard d'une semaine. Bibliothèque standard
seulement : aucune dépendance, aucun entrepôt, lisible sur n'importe quel runner.

    python verifier_fraicheur.py [--aujourdhui AAAA-MM-JJ]   # sort 1 si une source est périmée
"""
import argparse
import csv
import datetime as dt
import os
import sys

RACINE = os.path.dirname(os.path.abspath(__file__))

# fichier -> (colonne de date, retard maximal toléré en mois entre le dernier mois publié
# et aujourd'hui). SDES et IGEDD publient avec ~2-3 mois de retard, ECLN (trimestriel)
# avec ~5 mois.
SEUILS = {
    "ventes_ancien.csv": ("Date", 6),
    "sitadel.csv": ("Date", 5),
    "ecln.csv": ("Date", 9),
    # DVF (trimestres datés de leur premier jour) : la DGFiP publie en avril l'année
    # précédente complète et en octobre le premier semestre. Juste avant une publication,
    # le dernier trimestre a donc 11 mois ; 13 laisse deux mois de marge. Ajouté le
    # 2026-12-06, quand les pages départementales avaient un an de retard sans alerte.
    "dvf.csv": ("Date", 13),
}

# Une série à part dans un fichier partagé : (fichier, colonne de valeur) -> retard maximal.
# La production de matériaux (IPI, ~2 mois de retard) figerait la page Neuf sans rien dire.
SEUILS_COLONNES = {("macro.csv", "IPI_Materiaux"): 5}


def dernier_mois(chemin, colonne, valeur=None):
    """Plus grande date d'une colonne `AAAA-MM-JJ`, ou None si le fichier est vide. Avec
    `valeur`, seules comptent les lignes où cette colonne est renseignée."""
    plus_grande = None
    with open(chemin, encoding="utf-8", newline="") as f:
        for ligne in csv.DictReader(f):
            d = (ligne.get(colonne) or "")[:10]
            if valeur is not None and not ligne.get(valeur):
                continue
            if d and (plus_grande is None or d > plus_grande):
                plus_grande = d
    return dt.date.fromisoformat(plus_grande) if plus_grande else None


def retard_en_mois(derniere, aujourdhui):
    return (aujourdhui.year - derniere.year) * 12 + (aujourdhui.month - derniere.month)


def verifier(dossier, aujourdhui, seuils=SEUILS, colonnes=None):
    """Liste des problèmes (vide si tout est frais), un message par source."""
    problemes = []
    for fichier, (colonne, max_mois) in seuils.items():
        chemin = os.path.join(dossier, fichier)
        if not os.path.exists(chemin):
            problemes.append(f"{fichier} : fichier absent")
            continue
        derniere = dernier_mois(chemin, colonne)
        if derniere is None:
            problemes.append(f"{fichier} : aucune date lisible")
            continue
        retard = retard_en_mois(derniere, aujourdhui)
        if retard > max_mois:
            problemes.append(f"{fichier} : dernier mois {derniere:%Y-%m}, "
                             f"{retard} mois de retard (seuil {max_mois})")
    for (fichier, valeur), max_mois in (colonnes or {}).items():
        chemin = os.path.join(dossier, fichier)
        derniere = dernier_mois(chemin, "Date", valeur) if os.path.exists(chemin) else None
        if derniere is None:
            problemes.append(f"{fichier} [{valeur}] : aucune valeur")
        elif retard_en_mois(derniere, aujourdhui) > max_mois:
            problemes.append(f"{fichier} [{valeur}] : dernier mois {derniere:%Y-%m} (seuil {max_mois} mois)")
    return problemes


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--aujourdhui", type=dt.date.fromisoformat, default=dt.date.today())
    args = p.parse_args(argv)
    problemes = verifier(os.path.join(RACINE, "data"), args.aujourdhui, colonnes=SEUILS_COLONNES)
    for m in problemes:
        print(f"PÉRIMÉ  {m}")
    if not problemes:
        print("Sources fraîches.")
    return 1 if problemes else 0


if __name__ == "__main__":
    sys.exit(main())
