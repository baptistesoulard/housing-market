"""Page « Carte des départements » : les 101 départements côte à côte, en DESCRIPTION.

Ce que la page montre, et ce qu'elle s'interdit :

* une mesure par carte, OBSERVÉE et datée — prix, évolutions, ventes, profil INSEE —,
  chacune avec son rang parmi les départements renseignés et sa valeur de référence ;
* aucun score, aucun classement de « gagnants » : la porte du module Territoires a été
  manquée (docs/mesure-territoires-2026-09-20.md), c'est-à-dire qu'aucun croisement de ces
  mesures n'a su dire où les prix iraient. La page le montre au lieu de le taire : la
  section « retournement » trace la relation âge du parc → prix sur les deux fenêtres de
  la mesure, et la pente s'y inverse.

Le fond de carte n'est PAS produit ici : il est construit une fois par
`web/export/fond_de_carte.py` et versionné (les limites des départements ne bougent pas).
Ce module n'écrit que les valeurs, colonnaires par indicateur pour tenir le poids bas.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from commun import horodatage, mois_annee, trimestre_annee
from mesures import (evolution, locaux_indicateurs, logements_commences, logements_indicateurs,
                     percentiles as _percentiles)
from page_departements import DUREE_REF_ANS, MENSUALITE_REF

import departements                             # noqa: E402
import dvf_clean                                # noqa: E402
import queries as q                             # noqa: E402

#: Les deux fenêtres de la mesure Territoires, FIGÉES comme la mesure elle-même : le
#: recensement dont on part, puis les deux années de prix comparées (voir
#: mesure_territoires.FENETRES). Ce sont les mêmes départements, les mêmes calculs, sur
#: les données du jour — le graphique ne réinterprète rien.
FENETRES_RETOURNEMENT = [
    {"millesime": 2012, "debut": 2014, "fin": 2019},
    {"millesime": 2017, "debut": 2019, "fin": 2025},
]

#: Le catalogue des mesures cartographiables. `echelle` : « sequentielle » pour une
#: grandeur (une teinte, du clair au foncé), « divergente » pour un écart de part et
#: d'autre d'un pivot (deux teintes, gris au pivot). `ref` dit ce que vaut la référence
#: affichée — la France quand un ratio national existe, sinon le département médian, et
#: la page le nomme. Aucune mesure n'est « meilleure » vers le haut : les couleurs ne
#: portent pas de jugement, seulement une intensité ou un sens.
INDICATEURS = [
    # --- Prix et marché (DVF) -----------------------------------------------------------
    {"key": "prix_m2", "groupe": "Prix et ventes", "label": "Prix médian au m²",
     "unite": "euro", "echelle": "sequentielle", "source": "DVF (DGFiP)"},
    {"key": "evol_1an", "groupe": "Prix et ventes", "label": "Évolution du prix au m² sur un an",
     "unite": "pct_signe", "echelle": "divergente", "source": "DVF (DGFiP)"},
    {"key": "evol_5ans", "groupe": "Prix et ventes",
     "label": "Évolution du prix au m² sur cinq ans",
     "unite": "pct_signe", "echelle": "divergente", "source": "DVF (DGFiP)"},
    {"key": "m2_accessibles", "groupe": "Prix et ventes",
     "label": f"m² achetés avec {MENSUALITE_REF:,} € par mois sur {DUREE_REF_ANS} ans".replace(",", " "),
     "unite": "m2", "echelle": "sequentielle",
     "source": "DVF (DGFiP) et taux de crédit (Banque de France)"},
    {"key": "ventes_hab", "groupe": "Prix et ventes",
     "label": "Ventes sur un an, pour 1 000 habitants",
     "unite": "decimal", "echelle": "sequentielle", "source": "DVF (DGFiP) et recensement (INSEE)"},
    {"key": "evol_ventes", "groupe": "Prix et ventes",
     "label": "Évolution des ventes sur un an",
     "unite": "pct_signe", "echelle": "divergente", "source": "DVF (DGFiP)",
     "seuils": [-12, -5, -1, 1, 5, 12]},
    # --- Habitants (recensement INSEE, mêmes libellés que les pages départementales) ------
    {"key": "part_rp_65", "groupe": "Habitants et logements",
     "label": "Résidences principales détenues par un ménage de 65 ans ou plus",
     "unite": "pct", "echelle": "sequentielle", "source": "recensement (INSEE)"},
    {"key": "part_65", "groupe": "Habitants et logements", "label": "Habitants de 65 ans et plus",
     "unite": "pct", "echelle": "sequentielle", "source": "recensement (INSEE)"},
    {"key": "part_maisons", "groupe": "Habitants et logements",
     "label": "Part de maisons parmi les résidences principales",
     "unite": "pct", "echelle": "sequentielle", "source": "recensement (INSEE)"},
    {"key": "taux_vacance", "groupe": "Habitants et logements", "label": "Logements vacants",
     "unite": "pct", "echelle": "sequentielle", "source": "recensement (INSEE)"},
    {"key": "taux_arrivee", "groupe": "Habitants et logements",
     "label": "Habitants arrivés d'un autre département dans l'année",
     "unite": "pct", "echelle": "sequentielle", "source": "recensement (INSEE)"},
    {"key": "solde_migratoire", "groupe": "Habitants et logements",
     "label": "Solde migratoire apparent, par an",
     "unite": "pct_signe", "echelle": "divergente", "source": "recensement et état civil (INSEE)",
     "note": ("arrivées moins départs, rapportés à la population, entre deux recensements "
              "— il mesure autant la pénurie de logements que l'attrait : Paris y est "
              "dernier")},
    {"key": "niveau_vie", "groupe": "Habitants et logements", "label": "Niveau de vie médian",
     "unite": "euro_an", "echelle": "sequentielle", "source": "Filosofi (INSEE)"},
    # --- Logements neufs (SIT@DEL2, séries brutes par département) -----------------------
    # La déclinaison locale de la page « Marché du neuf ». Rapportés aux habitants pour la
    # même raison que les locaux ; la part de l'individuel dit QUEL neuf se construit — un
    # département de maisons et un département d'immeubles n'occupent pas les mêmes
    # métiers. Référence 2010-19, celle des pages nationales du logement.
    {"key": "log_evol", "groupe": "Logements neufs",
     "label": "Logements mis en chantier, évolution sur un an",
     "unite": "pct_signe", "echelle": "divergente", "source": "SIT@DEL (SDES), données brutes",
     # Des classes FIXES, comme celles des ventes : le gris ne dit que « stable ».
     "seuils": [-20, -10, -2, 2, 15, 30],
     "note": "un gros programme suffit à faire bouger un petit département"},
    {"key": "log_hab", "groupe": "Logements neufs",
     "label": "Logements mis en chantier sur 12 mois, pour 1 000 habitants",
     "unite": "decimal", "echelle": "sequentielle", "source": "SIT@DEL (SDES) et recensement (INSEE)"},
    {"key": "log_ecart", "groupe": "Logements neufs",
     "label": "Logements mis en chantier sur 12 mois, écart à la moyenne 2010-19",
     "unite": "pct_signe", "echelle": "divergente", "source": "SIT@DEL (SDES)"},
    {"key": "log_ind", "groupe": "Logements neufs",
     "label": "Part des maisons individuelles dans les logements mis en chantier",
     "unite": "pct", "echelle": "sequentielle", "source": "SIT@DEL (SDES)"},
    # --- Construction non résidentielle (SIT@DEL2, séries brutes par département) --------
    # Rapportées aux habitants : en valeur absolue, la carte ne dirait que la taille des
    # départements. L'écart à 2010-19, lui, se lit sans dénominateur — mais il est BRUITÉ à
    # cette maille : un seul grand entrepôt suffit à doubler le chiffre d'un département
    # peu construit, d'où la note affichée.
    {"key": "loc_hab", "groupe": "Construction non résidentielle",
     "label": "Locaux mis en chantier sur 12 mois, en m² pour 1 000 habitants",
     "unite": "m2", "echelle": "sequentielle", "source": "SIT@DEL (SDES) et recensement (INSEE)"},
    {"key": "loc_ecart", "groupe": "Construction non résidentielle",
     "label": "Locaux mis en chantier sur 12 mois, écart à la moyenne 2010-19",
     "unite": "pct_signe", "echelle": "divergente", "source": "SIT@DEL (SDES)",
     "note": ("à l'échelle d'un département, un seul grand projet — un entrepôt, une usine "
              "— peut faire basculer ce chiffre d'une année sur l'autre")},
    {"key": "ent_hab", "groupe": "Construction non résidentielle",
     "label": "Entrepôts mis en chantier sur 12 mois, en m² pour 1 000 habitants",
     "unite": "m2", "echelle": "sequentielle", "source": "SIT@DEL (SDES) et recensement (INSEE)"},
]
#: Les mesures « locaux », dont la référence est la FRANCE (rapport de sommes, voir
#: mesures.locaux_indicateurs) et non le département médian.
_LOCAUX = {"loc_hab": "hab", "loc_ecart": "ecart", "ent_hab": "ent_hab"}
#: Les mesures « logements neufs », même régime (mesures.logements_indicateurs).
_LOGEMENTS = {"log_evol": "evol", "log_hab": "hab", "log_ecart": "ecart", "log_ind": "ind"}
#: Les mesures tirées de DVF.
_DVF = {"prix_m2", "evol_1an", "evol_5ans", "m2_accessibles", "ventes_hab", "evol_ventes"}
_PROFIL = {"part_rp_65", "part_65", "part_maisons", "taux_vacance", "taux_arrivee",
           "solde_migratoire", "niveau_vie"}


def vues(con) -> set:
    """Les datasets présents dans l'entrepôt : une mesure dont la source manque (fichier
    jamais collecté) laisse la carte hachurée plutôt que de casser l'export."""
    return {r[0] for r in q._cur(con).execute(
        "SELECT view_name FROM duckdb_views() WHERE NOT internal").fetchall()}


def _mediane(valeurs):
    xs = [v for v in valeurs if v is not None]
    return float(np.median(xs)) if xs else None


def _spearman(x, y):
    """ρ de Spearman, rangs moyens en cas d'égalité — la définition de la mesure."""
    return float(np.corrcoef(pd.Series(x).rank(), pd.Series(y).rank())[0, 1])


def _libelle_trimestre(date_iso):
    """« 4e trimestre 2025 » (voir commun.trimestre_annee)."""
    if not date_iso:
        return None
    return trimestre_annee(date_iso)


def build_carte(con, frames: dict) -> dict:
    codes = sorted(departements.DEPARTEMENTS)
    couverts = {c: c not in dvf_clean.DEPARTEMENTS_SANS_DVF for c in codes}
    dernier = {d["code"]: d for d in q.dvf_departements(con)}
    ventes = {r["code"]: r for r in q.dvf_ventes_annuelles(con)}
    pop = q.territoires_colonnes(con, ["Population"])

    val = {ind["key"]: {} for ind in INDICATEURS}
    france = {}
    millesime = None
    for c in codes:
        d = dernier.get(c)
        if couverts[c] and d:
            val["prix_m2"][c] = d["prix_m2"]
            val["evol_1an"][c] = q.dvf_evolution(con, c, 1)
            val["evol_5ans"][c] = q.dvf_evolution(con, c, 5)
            cap = q.dvf_surface_accessible(con, c, MENSUALITE_REF, DUREE_REF_ANS)
            val["m2_accessibles"][c] = cap["m2_aujourdhui"] if cap else None
            v = ventes.get(c) or {}
            habitants = (pop.get(c) or {}).get("Population")
            val["ventes_hab"][c] = (round(1000 * v["ventes"] / habitants, 2)
                                    if v.get("ventes") and habitants else None)
            val["evol_ventes"][c] = (round((v["ventes"] / v["ventes_prec"] - 1) * 100, 1)
                                     if v.get("ventes") and v.get("ventes_prec") else None)
        profil = q.territoires_profil(con, c)
        if profil:
            millesime = profil["millesime"]
            for it in profil["items"]:
                val[it["key"]][c] = it["v"]
                france.setdefault(it["key"], it["fr"])

    # Les locaux : trois repères par département, calculés par la même fonction que pour
    # les pages départementales (un chiffre, un calcul), référence FRANCE.
    habitants = {c: (pop.get(c) or {}).get("Population") for c in codes}
    terr_locaux = q.locaux_territoires(con) if "locaux_departements" in vues(con) else []
    loc = locaux_indicateurs(terr_locaux, habitants)
    for k, champ in _LOCAUX.items():
        for c in codes:
            val[k][c] = (loc["par_code"].get(c) or {}).get(champ)
        france[k] = loc["france"].get(champ)
    date_locaux = terr_locaux[0]["date"] if terr_locaux else None

    terr_lg = q.logements_territoires(con) if "logements_departements" in vues(con) else []
    lg = logements_indicateurs(terr_lg, habitants)
    # L'évolution sur un an est propre à la carte : les fiches ont leur courbe.
    for t in terr_lg:
        lg["par_code"][t["code"]]["evol"] = evolution(logements_commences(t),
                                                       logements_commences(t, "prec"))
    lg["france"]["evol"] = evolution(
        *(sum(logements_commences(t, s) or 0 for t in terr_lg) for s in ("12m", "prec")))
    for k, champ in _LOGEMENTS.items():
        for c in codes:
            val[k][c] = (lg["par_code"].get(c) or {}).get(champ)
        france[k] = lg["france"].get(champ)
    commences = {t["code"]: logements_commences(t) for t in terr_lg}
    date_lg = terr_lg[0]["date"] if terr_lg else None

    # Référence des mesures DVF : le département MÉDIAN, jamais une moyenne que
    # l'Île-de-France écraserait (même convention que `queries.dvf_national_median`).
    for ind in INDICATEURS:
        if ind["key"] not in _PROFIL and ind["key"] not in _LOCAUX and ind["key"] not in _LOGEMENTS:
            med = _mediane(val[ind["key"]].get(c) for c in codes)
            france[ind["key"]] = round(med, 2) if med is not None else None

    # Les références du profil sont des ratios France quand le recensement le permet, le
    # département médian sinon — exactement comme sur les pages départementales.
    ref_mediane = {"solde_migratoire", "niveau_vie"}
    date_dvf = max((d["date"] for d in dernier.values()), default=None)
    periode_dvf = _libelle_trimestre(date_dvf)
    # Les départements dont le dernier trimestre est incomplet dans DVF sont lus sur leur
    # dernier trimestre complet : la carte le dit au lieu de les dater comme les autres.
    en_retard = sum(1 for d in dernier.values() if d["date"] < (date_dvf or ""))
    note_retard = (f"pour {en_retard} département{'s' if en_retard > 1 else ''}, dernier "
                   "trimestre complet : la source n'a pas encore toutes les ventes du suivant")
    indicateurs = []
    for ind in INDICATEURS:
        k = ind["key"]
        profil = k in _PROFIL
        if profil:
            periode = f"recensement {millesime}" if millesime else None
            if k == "niveau_vie" and millesime:
                periode = f"Filosofi {millesime}"
        elif k in ("evol_1an", "evol_5ans"):
            recul = "un an" if k == "evol_1an" else "cinq ans"
            periode = (f"{periode_dvf}, comparé au même trimestre {recul} plus tôt"
                       if periode_dvf else None)
        elif k in ("ventes_hab", "evol_ventes"):
            periode = (f"quatre trimestres jusqu'au {periode_dvf}"
                       + (" contre les quatre précédents" if k == "evol_ventes" else ""))
        elif k == "m2_accessibles":
            periode = f"prix du {periode_dvf}, taux de crédit du dernier mois publié"
        elif k in _LOGEMENTS:
            periode = (f"douze mois jusqu'à {mois_annee(date_lg)}"
                       + (" contre les douze précédents" if k == "log_evol" else "")
                       + (" ; population du recensement " + str(millesime)
                          if k == "log_hab" and millesime else "")
                       if date_lg else None)
        elif k in _LOCAUX:
            periode = (f"douze mois jusqu'à {mois_annee(date_locaux)}, date d'enregistrement"
                       + (" ; population du recensement " + str(millesime)
                          if k != "loc_ecart" and millesime else "")
                       if date_locaux else None)
        else:
            periode = periode_dvf
        if k in _DVF and en_retard:
            ind = {**ind, "note": note_retard}
        indicateurs.append({
            **ind, "periode": periode, "ref": france.get(k),
            "ref_libelle": ("France" if k in _LOCAUX or k in _LOGEMENTS
                            else "département médian" if (not profil or k in ref_mediane)
                            else "France"),
            "n": sum(1 for c in codes if val[k].get(c) is not None)})

    lignes = []
    pcts = {k: _percentiles({c: val[k].get(c) for c in codes}) for k in val}
    for c in codes:
        lignes.append({
            "code": c, "nom": departements.nom(c), "couvert": couverts[c],
            # Le nombre derrière l'évolution : une forte hausse sur quelques centaines de
            # logements ne se lit pas comme la même hausse sur dix mille.
            "logements": commences.get(c),
            "v": [val[ind["key"]].get(c) for ind in INDICATEURS],
            "p": [pcts[ind["key"]].get(c) for ind in INDICATEURS]})

    fenetres = []
    for f in FENETRES_RETOURNEMENT:
        pts = q.territoires_retournement(con, f["millesime"], f["debut"], f["fin"])
        if len(pts) < 10:
            continue
        rho = _spearman(np.array([p["x"] for p in pts]), np.array([p["y"] for p in pts]))
        fenetres.append({**f, "n": len(pts), "rho": round(rho, 2),
                         "points": [{"code": p["code"], "nom": departements.nom(p["code"]),
                                     "x": p["x"], "y": p["y"]} for p in pts]})

    return {
        "generated_at": horodatage(),
        "periode_dvf": periode_dvf,
        "date_dvf": date_dvf,
        "date_dvf_libelle": mois_annee(date_dvf) if date_dvf else None,
        "millesime_rp": millesime,
        "indicateurs": indicateurs,
        "departements": lignes,
        "retournement": {
            "x_label": "Indice d'âge du parc (part de propriétaires × part des 65 ans et plus)",
            "y_label": "Croissance du prix au m², en écart au département médian (points)",
            "fenetres": fenetres,
        },
    }
