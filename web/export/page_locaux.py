"""Page « Construction non résidentielle » — les locaux que le logement ne dit pas.

Bureaux, entrepôts, commerces, bâtiments agricoles, équipements publics : les surfaces de
locaux mises en chantier pèsent à peu près autant que celles des logements neufs, et le
site n'en disait rien. Pour un fabricant de matériaux, c'est la moitié du marché de la
construction neuve, et une moitié qui ne suit pas le cycle du logement.

Tout ici est en m² de surface de plancher : pour un local, il n'y a pas d'autre unité (un
« nombre de locaux » additionnerait un kiosque et une plateforme logistique).

Quatre choix de lecture, chacun mesuré (voir data_manager.build_locaux_from_manual_input
et le journal 05) :

* **cumul 12 mois comparé aux 12 précédents**, pas le séquentiel à 3 mois des pages
  logement : les m² commencés varient de 19 % d'un mois à l'autre, le séquentiel y vaut
  ±12,5 points — du bruit en carte de tête (ana.RAW_TWELVE_MONTHS) ;
* **niveau rapporté à 2010-2019**, comme les pages logement (voir REF_LOCAUX). Chaque
  ligne de niveau nomme sa période, comme le taux de transformation le fait déjà ;
* **un total se lit sur les DESTINATIONS**, jamais en sommant toutes les lignes : les
  sous-destinations (hôtels, industrie, entrepôts, bureaux) sont déjà comptées dans la
  leur (voir housing_data.schema.LOCAUX) ;
* **aucun taux de transformation** des autorisations en chantiers, contrairement au
  neuf : les m² commencés ne font qu'environ deux tiers des m² autorisés, et ces données ne
  permettent pas de séparer les projets abandonnés des déclarations d'ouverture de
  chantier jamais remontées. Un ratio dont on ne sait pas ce qu'il mesure ne se publie pas.

Les locaux sont en DATE DE PRISE EN COMPTE, les logements en date réelle estimée : la
comparaison des deux se fait en cumul 12 mois, où le décalage compte le moins, et la page
le dit à chaque endroit où elle les met côte à côte.
"""
from __future__ import annotations

import pandas as pd

import redaction_locaux
from commun import (COLOR_BLUE, COLOR_INK, COLOR_GREEN, COLOR_SUNFLOWER, COLOR_TEXT,
                    derniere_date, horodatage, iso_mois, ligne_niveau, mois_annee, pct, pt,
                    surface)
from mesures import locaux_indicateurs
from page_marches import _yoy_kpi

import analysis as ana                          # noqa: E402
import departements                             # noqa: E402
import queries as q                             # noqa: E402
from housing_data.schema import LOCAUX_DESTINATIONS, LOCAUX_SOUS_DESTINATIONS  # noqa: E402

#: Période de référence du NIVEAU : 2010-19, celle des pages logement (un marché
#: ordinaire, avant le Covid et le choc de taux). C'était 2013-19 tant que la série ne
#: remontait qu'à 2013 ; elle remonte à 2002 depuis novembre 2026, et l'alignement a été
#: décidé le 2026-12-12 (journal 05).
REF_LOCAUX = ("2010", "2019")

#: Les deux mesures, dans l'ordre d'affichage : les chantiers d'abord (l'activité qui
#: consomme les matériaux), les autorisations ensuite (le signal le plus frais).
MESURES = {"SurfaceChantiers": "commencées", "SurfacePermis": "autorisées"}

#: Une couleur par destination — la palette du site en a cinq, il en faut quatre.
COULEURS = {
    "Industrie, entrepôts et bureaux": COLOR_BLUE,
    "Exploitation agricole ou forestière": COLOR_GREEN,
    "Commerce et services": COLOR_INK,
    "Équipements publics": COLOR_TEXT,
    "Entrepôts": COLOR_BLUE,
    "Industrie": COLOR_SUNFLOWER,
    "Bureaux": COLOR_TEXT,
    "Hôtels": COLOR_INK,
}
#: La destination qui contient chaque sous-destination (pour le dire, pas pour sommer).
PARENT = {"Hôtels": "Commerce et services", "Industrie": "Industrie, entrepôts et bureaux",
          "Entrepôts": "Industrie, entrepôts et bureaux",
          "Bureaux": "Industrie, entrepôts et bureaux"}


def _arr(col):
    return [None if pd.isna(v) else round(float(v), 1) for v in col]


def _ligne(roll, col, total12=None):
    """Une ligne du tableau par destination : cumul 12 mois, tendance, niveau, part."""
    s = roll.dropna(subset=[col])
    if len(s) < 24:
        return None
    mom = ana.momentum_metrics(s, col)
    lvl = ana.level_context(s, col, ref=REF_LOCAUX)
    v12 = float(s[f"{col}_12M"].iloc[-1])
    return {"val12": v12, "val12_txt": surface(v12),
            "yoy": mom["roll12_yoy"], "yoy_txt": pct(mom["roll12_yoy"]),
            "ecart_ref": lvl["gap_pct"] if lvl else None,
            "ecart_ref_txt": pct(lvl["gap_pct"]) if lvl else "—",
            "niveau": ligne_niveau(lvl),
            "part": round(v12 / total12 * 100, 1) if total12 else None}


#: Les clés des quatre destinations dans `locaux_departements`, dans l'ordre du contrat.
_CLES_DEST = ["Agricole", "Commerce", "Public", "Activites"]


def _regions(con) -> dict | None:
    """Les 18 régions : m² autorisés et commencés sur 12 mois, tendance, niveau 2010-19,
    m² commencés pour 1 000 habitants et par destination.

    Séries BRUTES (le SDES ne publie le détail départemental qu'en brut ; les régions
    s'en déduisent au m² près). En cumul 12 mois, le brut national ne s'écarte du CVS-CJO
    des cartes de tête que de 1,5 % au plus : la page le dit, et ne pose pas de ligne
    « France » qui répéterait, à un dixième près, un chiffre déjà affiché plus haut.
    Le niveau de référence a la définition de la page nationale (voir
    queries.locaux_territoires)."""
    vues = {r[0] for r in q._cur(con).execute(
        "SELECT view_name FROM duckdb_views() WHERE NOT internal").fetchall()}
    if "locaux_departements" not in vues:
        return None
    regs = q.locaux_territoires(con, "region")
    if not regs:
        return None
    pop_dep = q.territoires_colonnes(con, ["Population"])
    pop = {}
    for code, v in pop_dep.items():
        if (v or {}).get("Population"):
            reg = departements.region(code)
            pop[reg] = pop.get(reg, 0) + v["Population"]
    ind = locaux_indicateurs(regs, pop)["par_code"]
    total12 = sum(r["Chantiers_Ensemble_12m"] or 0 for r in regs)

    def _mesure(r, m):
        v12, prec, ref = (r[f"{m}_Ensemble_{s}"] for s in ("12m", "prec", "ref"))
        yoy = (v12 / prec - 1) * 100 if v12 is not None and prec else None
        ecart = (v12 / ref - 1) * 100 if v12 is not None and ref else None
        return {"val12": v12, "val12_txt": surface(v12), "yoy": yoy, "yoy_txt": pct(yoy),
                "ecart_ref": ecart, "ecart_ref_txt": pct(ecart)}

    lignes = []
    for r in sorted(regs, key=lambda r: -(r["Chantiers_Ensemble_12m"] or 0)):
        hab = ind.get(r["code"], {}).get("hab")
        lignes.append({
            "nom": r["code"],
            "SurfaceChantiers": _mesure(r, "Chantiers"),
            "SurfacePermis": _mesure(r, "Permis"),
            "hab": hab, "hab_txt": "—" if hab is None else f"{hab:,.0f} m²".replace(",", " "),
            "part": round(100 * (r["Chantiers_Ensemble_12m"] or 0) / total12, 1) if total12 else None,
            "dest": [r[f"Chantiers_{c}_12m"] for c in _CLES_DEST],
        })
    return {"date": regs[0]["date"], "periode": mois_annee(regs[0]["date"]),
            "destinations": [{"type": t, "color": COULEURS[t]} for t in LOCAUX_DESTINATIONS],
            "lignes": lignes}


def build_locaux(con, frames: dict) -> dict:
    cols = list(MESURES)
    total = q.monthly(con, "locaux", cols, (12,), types=LOCAUX_DESTINATIONS)
    if total.empty or total["SurfaceChantiers"].dropna().empty:
        return {"generated_at": horodatage(), "available": False}
    mois = mois_annee(derniere_date(total, "SurfaceChantiers"))

    # --- Cartes de tête : régime 12 mois, niveau 2010-19 --------------------------------
    kpis = [_yoy_kpi(ana.calculate_kpis(total, col), ana.momentum_metrics(total, col),
                     f"Surfaces de locaux {lib}, sur 12 mois", mois,
                     regime=ana.RAW_TWELVE_MONTHS,
                     level=ana.level_context(total, col, ref=REF_LOCAUX), fmt=surface)
            for col, lib in MESURES.items()]

    # --- Toute la construction neuve en m² : logements et locaux, côte à côte ------------
    # Cumuls 12 mois seulement : c'est là que l'écart entre les deux conventions de date
    # (réelle estimée pour les logements, prise en compte pour les locaux) pèse le moins.
    logts = q.monthly(con, "sitadel", cols, (12,)).set_index("Date")
    loc = total.set_index("Date")
    construction, part = {}, {}
    for col in cols:
        both = pd.DataFrame({"Logements": logts[f"{col}_12M"],
                             "Locaux non résidentiels": loc[f"{col}_12M"]}).dropna()
        construction[col] = [{"date": iso_mois(d), "series": nom, "value": round(v / 1e6, 3)}
                             for d, r in both.iterrows() for nom, v in r.items()]
        if both.empty:
            continue
        dernier = both.iloc[-1]
        ref = both.loc[REF_LOCAUX[0]:REF_LOCAUX[1]]
        # Part moyenne sur la période de référence, en rapport de SOMMES (et non en
        # moyenne de parts mensuelles, qui surpondérerait les mois creux).
        part_ref = (ref["Locaux non résidentiels"].sum()
                    / ref.sum(axis=1).sum() * 100) if not ref.empty else None
        p = float(dernier["Locaux non résidentiels"] / dernier.sum() * 100)
        part[col] = {"part": round(p, 1), "part_ref": round(part_ref, 1) if part_ref else None,
                     "logements": surface(dernier["Logements"]),
                     "locaux": surface(dernier["Locaux non résidentiels"]),
                     "ecart_txt": pt(p - part_ref) if part_ref else "—"}
    pc = part.get("SurfaceChantiers")
    if pc:
        kpis.append({
            "label": "Part des locaux dans la surface neuve commencée",
            "value": f"{pc['part']:.0f} %",
            "delta": f"{pc['ecart_txt']} vs {REF_LOCAUX[0]}-{REF_LOCAUX[1][-2:]}",
            "effet": "neutre",   # une part, pas un volume
            "subs": [f"locaux {pc['locaux']} · logements {pc['logements']} (cumuls 12 mois)",
                     f"{pc['part_ref']:.0f} % en moyenne {REF_LOCAUX[0]}-{REF_LOCAUX[1][-2:]}"
                     .replace(".", ",")]})

    # --- Par destination et sous-destination : séries et tableau -----------------------
    tous = LOCAUX_DESTINATIONS + LOCAUX_SOUS_DESTINATIONS
    bg = q.monthly_by_group(con, "locaux", {t: [t] for t in tous}, cols, (12,))
    axe = list(total["Date"])
    series, tableau = [], []
    for t in tous:
        g = bg[bg["Groupe"] == t].sort_values("Date")
        gi = g.set_index("Date").reindex(axe)
        niveau = "Destination" if t in LOCAUX_DESTINATIONS else "Sous-destination"
        entree = {"type": t, "niveau": niveau, "parent": PARENT.get(t),
                  "color": COULEURS[t]}
        for col in cols:
            series.append({"type": t, "mesure": col, "raw": _arr(gi[col]),
                           "roll12": _arr(gi[f"{col}_12M"])})
            entree[col] = _ligne(g, col, total12=float(total[f"{col}_12M"].dropna().iloc[-1]))
        tableau.append(entree)
    tableau.append({"type": "Ensemble des locaux", "niveau": "Ensemble", "parent": None,
                    "color": None,
                    **{col: _ligne(total, col, total12=float(total[f"{col}_12M"].dropna().iloc[-1]))
                       for col in cols}})

    # Les titres des écrans (2026-12-14) : rédigés par redaction_locaux, sur les m²
    # COMMENCÉS, la mesure que la page montre d'abord.
    def _faits(niveau):
        return [{"type": t["type"], **{k: t["SurfaceChantiers"][k] for k in ("val12", "yoy", "ecart_ref")}}
                for t in tableau if t["niveau"] == niveau and t["SurfaceChantiers"]]
    ens = next(t for t in tableau if t["niveau"] == "Ensemble")["SurfaceChantiers"]
    titres = {"destinations": redaction_locaux.titre_destinations(_faits("Destination"), ens["yoy"]),
              "sous_destinations": redaction_locaux.titre_sous_destinations(
                  _faits("Sous-destination"), f"{REF_LOCAUX[0]}-{REF_LOCAUX[1][-2:]}")}

    return {
        "generated_at": horodatage(),
        "available": True,
        "titres": titres,
        "regions": _regions(con),
        "how_to_read": (
            "Toutes les valeurs sont des surfaces de plancher, en m², cumulées sur 12 mois "
            "glissants.\n\n"
            "La tendance compare les 12 derniers mois aux 12 précédents : d'un mois à "
            "l'autre, ces séries sont trop heurtées pour qu'un rythme sur trois mois veuille "
            "dire quelque chose. Le niveau se lit par rapport à la moyenne 2010-2019.\n\n"
            "Les quatre destinations s'additionnent au total ; les sous-destinations (hôtels, "
            "industrie, entrepôts, bureaux) sont un zoom à l'intérieur de la leur.\n\n"
            "Les m² commencés sont datés du jour où l'administration enregistre la "
            "déclaration, pas du premier coup de pelle : ils arrivent avec retard, et les m² "
            "autorisés sont le signal le plus frais."),
        "last_month": mois,
        "ref_label": f"{REF_LOCAUX[0]}-{REF_LOCAUX[1][-2:]}",
        "mesures": [{"key": k, "label": v} for k, v in MESURES.items()],
        "kpis": kpis,
        "construction": {"rows": construction, "part": part,
                         "meta": [{"name": "Logements", "color": COLOR_TEXT},
                                  {"name": "Locaux non résidentiels", "color": COLOR_BLUE}]},
        "par_type": {"dates": [iso_mois(d) for d in axe], "series": series},
        "tableau": tableau,
        "source": "SDES — SIT@DEL2, locaux non résidentiels (CVS-CJO, date de prise en compte)",
    }
