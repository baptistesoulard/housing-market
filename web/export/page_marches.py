"""Pages « Logement neuf » et « Logement ancien » — deux pages jumelles.

Elles partagent un socle (chiffres clés, courbes d'évolution) et la même carte KPI
(`_yoy_kpi`) : momentum selon le régime de la série, niveau, dernier mois. Le neuf ajoute
la segmentation par type, individuel contre collectif, l'ECLN et le taux de
transformation ; l'ancien, les prix Notaires-INSEE et l'accessibilité.
"""
from __future__ import annotations

import itertools

import pandas as pd

from commun import (COLOR_BLUE, COLOR_INK, COLOR_GREEN, COLOR_TERRACOTTA, COLOR_TEXT,
                    derniere_date, horodatage, iso_mois, ligne_niveau, lignes, milliers,
                    mois_annee, pct, pt, surface, trimestre_annee)
import redaction_ancien
import redaction_neuf
import theme
from mesures import (decomposition_surface, evolution, logements_commences,
                     taux_transformation)
from page_carte import vues
from reperes import NEUF_GATE

import analysis as ana                          # noqa: E402
import queries as q                             # noqa: E402


# Codes courts et stables pour les quatre types SIT@DEL (clés de `by_type` / `kpis_by_type`).
_TYPE_CODES = {"Maison Individuelle Pure": "ip", "Maison Individuelle Groupée": "ig",
               "Logement Collectif": "co", "Logement en Résidence": "re"}


def _libelle_type(t: str) -> str:
    """« Maison individuelle pure » : l'intitulé de l'entrepôt, en minuscules après
    l'initiale. Le site écrit « Maison Individuelle Pure » dans ses cases à cocher et ses
    tableaux, alors que ses légendes disaient déjà « Maison individuelle pure »."""
    return t[:1] + t[1:].lower()


def _yoy_kpi(kpis, mom, label, month_label, regime=ana.ADJUSTED_SEQUENTIAL,
             level=None, plateau=None, fmt=milliers):
    """Carte KPI d'une page de marché.

    Alignée sur la Synthèse, et pour les mêmes raisons mesurées :

    * le momentum suit le RÉGIME de la série (`ana.headline_momentum`). Les cartes
      portaient « 3 derniers mois vs n-1 » sur SIT@DEL, c'est-à-dire sur une série déjà
      corrigée des variations saisonnières — le chiffre qui affichait +28,4 % sur les
      mises en chantier au moment exact où le rythme séquentiel disait −2,0 % ;
    * le sous-titre « Mensuel : X (Y % YoY) » perd son YoY. Sur ces séries CVS, il saute
      de 11,2 points par mois sur les permis et de 9,0 sur les chantiers (six dernières
      valeurs des chantiers : +21 +19 +49 +32 +46 +12) : c'est du bruit affiché en carte
      de tête. Le NIVEAU du dernier mois, lui, reste un fait et il est conservé ;
    * une ligne de NIVEAU s'ajoute — une pente ne dit rien de l'altitude. C'est le
      correctif qui a le plus changé la lecture de la Synthèse et il manquait ici.

    Le badge `delta` garde la croissance 12 mois : quand le régime EST le 12 mois
    (l'IGEDD), la ligne de momentum est donc omise pour ne pas répéter le badge, et la
    place revient au plateau — la seule chose que le taux annuel ne peut pas dire.

    `fmt` met en forme les deux niveaux de la carte (cumul et dernier mois) : `milliers`
    pour un compte de logements, `surface` pour des m².
    """
    head = ana.headline_momentum(mom, regime)
    subs = []
    if head["key"] != "roll12_yoy" and head["value"] is not None:
        subs.append(pct(head["value"]) + " " + head["window"])
    if plateau:
        subs.append(f"au plateau depuis {mois_annee(plateau['since'])} "
                    f"({plateau['months']} mois)")
        if plateau.get("recul_pct", 0) <= -1.0:
            subs.append(f"en léger recul depuis {mois_annee(plateau['haut_date'])}")
    if level:
        subs.append(ligne_niveau(level))
    subs.append(f"Dernier mois ({month_label}) : {fmt(kpis['current_val'])}")
    return {
        "label": label,
        "value": fmt(kpis["current_12m"]),
        "delta": pct(kpis["yoy_12m_pct"]) + " sur un an",
        "subs": subs,
    }


def reservations_totales(ecln):
    """Réservations de logements neufs, tous acquéreurs : particuliers, plus bailleurs
    sociaux et institutionnels quand l'ECLN les publie (depuis 2018). Avant, ou si un
    trimestre manque, la série retombe sur les seuls particuliers — sans le dire serait
    une marche ; la comparaison séquentielle ne franchit donc jamais cette frontière, les
    huit derniers trimestres étant tous postérieurs à 2018."""
    autres = ecln[["Resa_Sociaux", "Resa_Institutionnels"]].fillna(0).sum(axis=1) \
        if {"Resa_Sociaux", "Resa_Institutionnels"} <= set(ecln.columns) else 0
    return ecln["Reservations"].astype(float) + autres


def _regions(con) -> dict | None:
    """Les mises en chantier par région : un dirigeant ne vend pas « en France » (audit du
    2026-12-22, point 8). Cumuls bruts des départements, exacts (`queries._cumuls_territoires`) ;
    l'écart à 2010-19 a la définition des pages nationales."""
    if "logements_departements" not in vues(con):
        return None
    lignes = []
    for t in q.logements_territoires(con, "region"):
        n = logements_commences(t)
        evol, ecart = evolution(n, logements_commences(t, "prec")), evolution(n, logements_commences(t, "ref"))
        if n is None or evol is None or ecart is None:
            continue
        lignes.append({"nom": t["code"], "n": int(n), "evol": evol, "ecart": ecart,
                       # Des volumes de quelques milliers : repliés sous le tableau.
                       "replie": t["code"] in REGIONS_REPLIEES, "date": t["date"]})
    if not lignes:
        return None
    lignes.sort(key=lambda x: -x["n"])
    jusqua = mois_annee(lignes[0].pop("date"))
    for x in lignes[1:]:
        x.pop("date")
    return {"titre": redaction_neuf.titre_regions([(x["nom"], x["evol"]) for x in lignes]),
            "phrase": redaction_neuf.phrase_regions([(x["nom"], x["evol"], x["ecart"]) for x in lignes]),
            "jusqua": jusqua, "source": "SIT@DEL (SDES), données brutes", "lignes": lignes}


#: Corse et outre-mer : des volumes où un programme fait la variation.
REGIONS_REPLIEES = {"Corse", "Guadeloupe", "Guyane", "La Réunion", "Martinique", "Mayotte"}


#: Début du graphique « chantiers et production de matériaux », et début de la période sur
#: laquelle la proximité des deux courbes est comptée (avant mi-2009, les chantiers montaient
#: bien plus haut que la production : bench/mesure_materiaux.py, journal 05).
MATERIAUX_DEBUT = "2003-01-01"
MATERIAUX_PROCHE_DEPUIS = ("2009-07-01", "mi-2009")
_COVID = ("2020-03-01", "2021-06-01")


def _materiaux(con) -> dict | None:
    """m² commencés et production de matériaux en écart à 2010-19, et ce qu'on en dit."""
    df = q.chantiers_materiaux(con)
    df["Date"] = pd.to_datetime(df["Date"])
    df = df.set_index("Date")
    if len(df) < 25:
        return None
    d, avant = df.iloc[-1], df.iloc[-13]
    ch, mat = float(d["Chantiers"]), float(d["Materiaux"])
    yoy = lambda col: ((100 + float(d[col])) / (100 + float(avant[col])) - 1) * 100
    ecart_avant = float(avant["Chantiers"] - avant["Materiaux"])
    j = df[MATERIAUX_PROCHE_DEPUIS[0]:]
    j = j[(j.index < _COVID[0]) | (j.index > _COVID[1])]
    part = float(((j["Chantiers"] - j["Materiaux"]).abs() < redaction_neuf.ECART_NOTABLE).mean())
    courbe = df[MATERIAUX_DEBUT:]
    return {
        "titre": redaction_neuf.titre_materiaux(ch, mat, ecart_avant),
        "phrase": redaction_neuf.phrase_materiaux(yoy("Chantiers"), yoy("Materiaux"), ch, mat, ecart_avant),
        "fiabilite": redaction_neuf.fiabilite_materiaux(part, MATERIAUX_PROCHE_DEPUIS[1]),
        "jusqua": mois_annee(df.index[-1]),
        "rows": [{"date": i.strftime("%Y-%m-%d"), "chantiers": round(float(r.Chantiers), 1),
                  "materiaux": round(float(r.Materiaux), 1)} for i, r in courbe.iterrows()],
    }


def build_neuf(con, frames: dict) -> dict:
    df_ecln = frames["ecln"]

    # --- Série principale SIT@DEL (national, tous types) : brut + 12M + 6M + 3M (SQL) --
    roll = q.monthly(con, "sitadel", ["Permis", "MisesEnChantier"], (12, 6, 3))
    series_meta = [
        # Code des données (charte du 2026-12-07) : deux RÉALISÉS, donc deux traits pleins.
        # Le pointillé est réservé à la prévision ; il marquait ici les mises en chantier.
        # Les chantiers, ce que consomme la filière, en encre ; les permis, qui les
        # encadrent, en gris de comparaison (2026-12-11).
        {"key": "permis", "name": "Permis de construire", "color": theme.DONNEES["comparaison"], "dash": None,
         "raw": "Permis", "r12": "Permis_12M", "r6": "Permis_6M", "r3": "Permis_3M"},
        {"key": "mises", "name": "Mises en chantier", "color": COLOR_INK, "dash": None,
         "raw": "MisesEnChantier", "r12": "MisesEnChantier_12M", "r6": "MisesEnChantier_6M",
         "r3": "MisesEnChantier_3M"},
    ]
    main_rows = []
    for m in series_meta:
        sub = roll[["Date", m["raw"], m["r12"], m["r6"], m["r3"]]].dropna(subset=[m["raw"]])
        for _, r in sub.iterrows():
            main_rows.append({
                "date": r["Date"].strftime("%Y-%m-%d"), "series": m["name"], "key": m["key"],
                "raw": round(float(r[m["raw"]]), 3),
                "roll12": None if pd.isna(r[m["r12"]]) else round(float(r[m["r12"]]), 3),
                "roll6": None if pd.isna(r[m["r6"]]) else round(float(r[m["r6"]]), 3),
                "roll3": None if pd.isna(r[m["r3"]]) else round(float(r[m["r3"]]), 3)})

    # --- KPIs (national plein, dernier mois) ------------------------------------------
    kpi_permis = ana.calculate_kpis(roll, "Permis")
    kpi_mises = ana.calculate_kpis(roll, "MisesEnChantier")
    mom_permis = ana.momentum_metrics(roll, "Permis")
    mom_mises = ana.momentum_metrics(roll, "MisesEnChantier")
    _sit_month = mois_annee(derniere_date(roll, "Permis"))
    kpis = [
        _yoy_kpi(kpi_permis, mom_permis, "Logements autorisés (permis), sur 12 mois",
                 _sit_month, level=ana.level_context(roll, "Permis")),
        _yoy_kpi(kpi_mises, mom_mises, "Logements commencés, sur 12 mois",
                 _sit_month, level=ana.level_context(roll, "MisesEnChantier")),
    ]
    # ECLN est publiée CVS-CJO comme SIT@DEL : même régime de lecture, donc séquentiel
    # d'un trimestre au précédent, et la tendance sur quatre trimestres dans le rôle du
    # cumul 12 mois. Le « vs même trimestre n-1 » qui figurait ici est le défaut que la
    # Synthèse a déjà retiré (voir _yoy_kpi).
    if df_ecln is not None and not df_ecln.empty:
        ke = df_ecln.dropna(subset=["Reservations"]).sort_values("Date")
        if len(ke) >= 8:
            tot = reservations_totales(ke)
            e_seq = (float(tot.iloc[-1]) / float(tot.iloc[-2]) - 1) * 100
            e_trend = (float(tot.iloc[-4:].sum()) / float(tot.iloc[-8:-4].sum()) - 1) * 100
            kd = ke["Date"].iloc[-1]
            der = ke.iloc[-1]
            # TOUS les acquéreurs (2026-12-11) : un logement acheté en bloc par un bailleur
            # social ou un institutionnel se construit aussi, et ces deux-là pesaient 41 %
            # des réservations du 3e trimestre 2026. La part des particuliers reste dite.
            detail = [f"{milliers(der['Reservations'])} par des particuliers"]
            if pd.notna(der.get("Resa_Sociaux")):
                detail.append(f"{milliers(der['Resa_Sociaux'])} par des bailleurs sociaux")
            if pd.notna(der.get("Resa_Institutionnels")):
                detail.append(f"{milliers(der['Resa_Institutionnels'])} par des institutionnels")
            kpis.append({
                "label": "Logements neufs réservés, tous acquéreurs (trimestre)",
                "value": milliers(tot.iloc[-1]),
                "delta": pct(e_trend) + " sur 4 trimestres",
                "subs": [pct(e_seq) + " vs le trimestre précédent",
                         "dont " + ", ".join(detail),
                         f"Dernier trimestre disponible : {trimestre_annee(kd)}"]})

    # --- Segmentation par type de logement ------------------------------------------
    # Le sélecteur de la page laisse ne retenir qu'un sous-ensemble des quatre types
    # SIT@DEL, ce qui rejoue AUSSI les deux KPI de la page. Pour ne pas réimplémenter les statistiques
    # côté front (et risquer qu'elles divergent), on exporte :
    #   - `by_type` : les séries par type, en colonnaire (un tableau de valeurs aligné sur
    #     `dates`). Le front additionne les types sélectionnés, ce qui est exact : le cumul
    #     glissant d'une somme est la somme des cumuls glissants, et les quatre types
    #     commencent le même mois, donc leurs trous initiaux coïncident.
    #   - `kpis_by_type` : les KPI PRÉ-CALCULÉS pour chacun des 15 sous-ensembles non
    #     vides, produits ici par les mêmes fonctions `analysis` que le reste de l'app.
    sit_types = sorted(r[0] for r in con.execute('SELECT DISTINCT Type FROM sitadel').fetchall())
    codes = {t: _TYPE_CODES.get(t, t[:2].lower()) for t in sit_types}
    date_axis = [d.strftime("%Y-%m-%d") for d in roll["Date"]]

    def _arr(col):
        return [None if pd.isna(v) else round(float(v), 3) for v in col]

    # Séries par type en UNE requête (monthly_by_group), réindexées sur l'axe commun.
    bt = q.monthly_by_group(con, "sitadel", {codes[t]: [t] for t in sit_types},
                            ["Permis", "MisesEnChantier"], (12, 6, 3))
    by_type_series = []
    for t in sit_types:
        sub = bt[bt["Groupe"] == codes[t]].set_index("Date").reindex(roll["Date"])
        for m in series_meta:
            by_type_series.append({
                "type": codes[t], "key": m["key"], "raw": _arr(sub[m["raw"]]),
                "roll12": _arr(sub[m["r12"]]), "roll6": _arr(sub[m["r6"]]),
                "roll3": _arr(sub[m["r3"]])})

    kpis_by_type = {}
    for size in range(1, len(sit_types) + 1):
        for combo in itertools.combinations(sit_types, size):
            roll_c = q.monthly(con, "sitadel", ["Permis", "MisesEnChantier"], (12,), types=list(combo))
            month_c = mois_annee(derniere_date(roll_c, "Permis"))
            kpis_by_type["+".join(sorted(codes[t] for t in combo))] = [
                _yoy_kpi(ana.calculate_kpis(roll_c, "Permis"),
                         ana.momentum_metrics(roll_c, "Permis"),
                         "Logements autorisés (permis), sur 12 mois", month_c,
                         level=ana.level_context(roll_c, "Permis")),
                _yoy_kpi(ana.calculate_kpis(roll_c, "MisesEnChantier"),
                         ana.momentum_metrics(roll_c, "MisesEnChantier"),
                         "Logements commencés, sur 12 mois", month_c,
                         level=ana.level_context(roll_c, "MisesEnChantier"))]

    # --- Individuel vs collectif -------------------------------------------------------
    # Les résidences gérées (étudiants, seniors, tourisme) sortent du collectif
    # (2026-12-11) : des logements de moins de 50 m², dont la part a doublé depuis les
    # années 2010, qui faisaient passer le rebond du collectif pour celui de l'immeuble
    # classique.
    iv_groups = [
        ("Maison individuelle pure", ana.SITADEL_INDIVIDUEL_PUR, COLOR_INK),
        ("Individuel total (pur + groupé)", ana.SITADEL_INDIVIDUEL, COLOR_TERRACOTTA),
        ("Logement collectif", ["Logement Collectif"], COLOR_BLUE),
        ("Résidences gérées", ["Logement en Résidence"], COLOR_TEXT),
    ]
    # Les 3 groupes (types possiblement chevauchants) en une requête, pour les 2 métriques.
    ivg = q.monthly_by_group(con, "sitadel", {lbl: types for lbl, types, _c in iv_groups},
                             ["MisesEnChantier", "Permis"], (12,))
    iv = {}
    for metric in ("MisesEnChantier", "Permis"):
        g_kpis, g_lines = [], []
        for lbl, types, clr in iv_groups:
            g_roll = ivg[ivg["Groupe"] == lbl].sort_values("Date")
            v12 = g_roll[f"{metric}_12M"].dropna()
            g_mom = ana.momentum_metrics(g_roll, metric)
            # Le NIVEAU par segment est ici plus décisif que partout ailleurs sur le site.
            # Mesuré : la maison individuelle pure affichait « +40,0 % sur 3 mois » —
            # lue comme le segment vedette, et désignée par le chapeau de la section
            # comme « le driver de volume le plus direct » — alors qu'elle est à 42 %
            # SOUS sa normale 2010-19, au 7ᵉ centile de son histoire. C'est un rebond de
            # plancher. Symétriquement, le collectif affichait +25,8 % quand son rythme
            # séquentiel valait −6,9 % : le segment le moins déprimé (−12 %, 36ᵉ centile)
            # est aussi celui qui vient de se retourner. Les deux lectures s'inversent,
            # et c'est un arbitrage de lignes de produits qui se joue dessus.
            g_lvl = ana.level_context(g_roll, metric)
            g_kpis.append({"label": lbl, "color": clr,
                           "val12": milliers(v12.iloc[-1]) if not v12.empty else "—",
                           "roll12_yoy": pct(g_mom["roll12_yoy"]) if g_mom["roll12_yoy"] is not None else None,
                           "last3_seq": pct(g_mom["last3_seq"]) if g_mom["last3_seq"] is not None else "—",
                           "niveau": ligne_niveau(g_lvl)})
            # Courbes : individuel pur, collectif et résidences (pas l'individuel total,
            # qui contient le pur : trois séries au plus par graphique, charte).
            if types != ana.SITADEL_INDIVIDUEL:
                # La clé DOIT s'appeler "value" : c'est ce que `multiLine` trace (y: "value").
                # Elle s'est appelée "value_k" un temps — seule série de tout l'export à
                # diverger — et le graphique « Individuel vs Collectif » rendait ses axes
                # sans aucune courbe, l'ordonnée étant indéfinie pour chaque point.
                for _, r in g_roll[["Date", f"{metric}_12M"]].dropna().iterrows():
                    g_lines.append({"date": r["Date"].strftime("%Y-%m-%d"), "series": lbl,
                                    "color": clr, "value": round(float(r[f"{metric}_12M"]) / 1000.0, 2)})
        iv[metric] = {"kpis": g_kpis, "lines": g_lines}

    # --- ECLN --------------------------------------------------------------------------
    ecln = None
    if df_ecln is not None and not df_ecln.empty:
        e = df_ecln.dropna(subset=["Reservations"]).sort_values("Date").copy()
        e["DelaiMois"] = e["DelaiEcoulement"] * 3.0
        last = e.iloc[-1]
        lastq = trimestre_annee(last["Date"])
        eb = df_ecln.dropna(subset=["Resa_Sociaux"]).sort_values("Date")

        # Chaque KPI reçoit son momentum SÉQUENTIEL (série CVS-CJO) et, pour le délai,
        # sa référence longue. La Synthèse dit désormais « 22 mois · 15 en moyenne — 53 %
        # de temps de plus » quand cette page de DÉTAIL n'affichait que « 22 mois »,
        # sans repère : la page de zoom en disait moins que la page de survol.
        def _eseq(col):
            s = e[col].astype(float)
            return (float(s.iloc[-1]) / float(s.iloc[-2]) - 1) * 100 if len(s) >= 2 else None

        _dl_moy = float(e["DelaiMois"].mean())
        _dl_now = float(last["DelaiMois"])
        _dl_ecart = (_dl_now / _dl_moy - 1) * 100 if _dl_moy else None
        ecln = {
            "last_quarter": lastq,
            "titre": redaction_neuf.titre_ecoulement(_dl_now, _dl_moy),
            "kpis": [
                {"label": "Réservations particuliers (trim.)", "value": milliers(last["Reservations"]),
                 "subs": [pct(_eseq("Reservations")) + " vs le trimestre précédent"]},
                {"label": "Mises en vente (trim.)", "value": milliers(last["MisesEnVente"]),
                 "subs": [pct(_eseq("MisesEnVente")) + " vs le trimestre précédent"]},
                {"label": "Encours à la vente", "value": milliers(last["Encours"]),
                 "subs": [pct(_eseq("Encours")) + " vs le trimestre précédent",
                          "le stock déjà construit ou en cours qui attend un acheteur"]},
                {"label": "Délai d'écoulement", "value": f"{_dl_now:.0f} mois",
                 "subs": [f"{_dl_moy:.0f} mois en moyenne depuis {int(e['Date'].iloc[0].year)}"
                          + (f" — il faut aujourd'hui {abs(_dl_ecart):.0f} % de temps de plus "
                             "pour écouler le stock" if _dl_ecart and _dl_ecart > 0 else "")]},
            ],
            "stock_rows": lignes(e, {"encours": "Encours", "mises_en_vente": "MisesEnVente"}),
            "delai_rows": lignes(e, {"delai_mois": "DelaiMois"}),
            "cat_rows": lignes(eb, {"particuliers": "Reservations", "sociaux": "Resa_Sociaux",
                                        "institutionnels": "Resa_Institutionnels"}),
            "prixm2_rows": lignes(e.dropna(subset=["PrixM2_Collectif"]), {"prix": "PrixM2_Collectif"}),
        }

    return {
        "generated_at": horodatage(),
        "title": "🏗️ Marché du neuf — de l'autorisation à la vente",
        "caption": ("Le tunnel du logement neuf au niveau national : permis de construire et mises "
                    "en chantier (SIT@DEL), dynamique individuel vs collectif, puis commercialisation "
                    "des logements neufs (ECLN)."),
        "how_to_read": (
            "Les permis et les mises en chantier (SIT@DEL) sont publiés corrigés des variations "
            "saisonnières : leur rythme récent se lit donc sur les 3 derniers mois comparés aux 3 "
            "précédents, jamais aux mêmes mois d'un an plus tôt.\n\n"
            "Le cumul sur 12 mois donne le niveau annuel courant ; la vue mensuelle montre le "
            "mois réel, beaucoup plus heurté.\n\n"
            "La maison individuelle pure demande nettement plus de travaux de second œuvre par "
            "logement que l'immeuble collectif : sa dynamique est isolée plus bas.\n\n"
            "Côté commercialisation (ECLN), le délai d'écoulement est le meilleur signal de "
            "tension : il monte quand le stock ne part plus."),
        "kpis": kpis,
        "main_series": {"meta": [{"key": m["key"], "name": m["name"], "color": m["color"], "dash": m["dash"]}
                                 for m in series_meta],
                        "rows": main_rows, "last_month": mois_annee(derniere_date(roll, "Permis")),
                        "source": "Source : SIT@DEL (SDES)"},
        "by_type": {"dates": date_axis,
                    "types": [{"code": codes[t], "name": t, "label": _libelle_type(t)}
                              for t in sit_types],
                    "series": by_type_series},
        "kpis_by_type": kpis_by_type,
        "indiv_collectif": iv,
        "ecln": ecln,
        "transformation": _transformation(con),
        "materiaux": _materiaux(con),
        "surfaces": _surfaces(con),
        "segments_m2": _segments_m2(con),
        "regions": _regions(con),
    }


#: Les quatre types SIT@DEL dans l'ordre de la surface par logement, du plus grand au plus
#: petit, avec le nom que la page leur donne.
SEGMENTS = [("Maison Individuelle Pure", "Maison individuelle pure"),
            ("Maison Individuelle Groupée", "Maison individuelle groupée"),
            ("Logement Collectif", "Logement collectif"),
            ("Logement en Résidence", "Résidences gérées")]


def _segments_m2(con) -> list:
    """La surface commencée de chaque type, en tête de page (2026-12-11) : un fabricant
    vend au m², et c'est par segment que se décide une gamme. Même carte que les autres
    (`_yoy_kpi`) : rythme séquentiel (CVS-CJO), niveau face à 2010-19, dernier mois."""
    out = []
    for t, lib in SEGMENTS:
        r = q.monthly(con, "sitadel", ["SurfaceChantiers"], (12,), types=[t])
        if r["SurfaceChantiers"].dropna().empty:
            continue
        out.append(_yoy_kpi(ana.calculate_kpis(r, "SurfaceChantiers"),
                            ana.momentum_metrics(r, "SurfaceChantiers"),
                            f"{lib}, m² commencés sur 12 mois",
                            mois_annee(derniere_date(r, "SurfaceChantiers")),
                            level=ana.level_context(r, "SurfaceChantiers"), fmt=surface))
    return out


def _surfaces(con) -> dict:
    """Les logements neufs en m² de surface de plancher — ce que les matériaux voient.

    Le compte de logements est l'unité du promoteur ; le fabricant de matériaux, lui, vend
    au m² (de dalle, de toiture, de façade, de cloison). Les deux ne bougent pas ensemble,
    et l'écart n'est pas un détail : sur douze mois, les m² commencés reculent nettement
    plus que les logements par rapport à 2010-19. `mesures.decomposition_surface` dit
    pourquoi — surtout le MIX, pas la taille — et c'est ce que la section publie.

    Tous types confondus, exprès : la section mesure l'effet du mélange des types, elle
    n'a donc pas de sens sur un sous-ensemble — elle ne suit pas le sélecteur de la page.
    Même régime de lecture que les cartes de tête (SIT@DEL est CVS-CJO : séquentiel,
    plus le niveau).
    """
    roll = q.monthly(con, "sitadel",
                     ["Permis", "MisesEnChantier", "SurfacePermis", "SurfaceChantiers"], (12,))
    if roll["SurfaceChantiers"].dropna().empty:
        return {}
    mois = mois_annee(derniere_date(roll, "SurfaceChantiers"))
    types = sorted(r[0] for r in q._cur(con).execute(
        "SELECT DISTINCT Type FROM sitadel").fetchall())
    par_type = q.monthly_by_group(con, "sitadel", {t: [t] for t in types},
                                  ["Permis", "MisesEnChantier", "SurfacePermis",
                                   "SurfaceChantiers"], (12,)).rename(columns={"Groupe": "Type"})
    decomp = {cle: decomposition_surface(par_type, compte, surf)
              for cle, compte, surf in (("chantiers", "MisesEnChantier", "SurfaceChantiers"),
                                        ("permis", "Permis", "SurfacePermis"))}

    kpis = [
        _yoy_kpi(ana.calculate_kpis(roll, "SurfacePermis"),
                 ana.momentum_metrics(roll, "SurfacePermis"),
                 "Surface de logements autorisée, sur 12 mois", mois,
                 level=ana.level_context(roll, "SurfacePermis"), fmt=surface),
        _yoy_kpi(ana.calculate_kpis(roll, "SurfaceChantiers"),
                 ana.momentum_metrics(roll, "SurfaceChantiers"),
                 "Surface de logements commencée, sur 12 mois", mois,
                 level=ana.level_context(roll, "SurfaceChantiers"), fmt=surface),
    ]
    dc = decomp["chantiers"]
    if dc:
        sm = dc["surface_moyenne"]
        if abs(dc["mix"]) > abs(dc["taille"]):
            cause = ("surtout parce que le mélange des types a basculé vers les "
                     + ("petits" if dc["mix"] < 0 else "grands") + " logements")
        else:
            cause = ("surtout parce que chaque type de logement a "
                     + ("rétréci" if dc["taille"] < 0 else "grandi"))
        kpis.append({
            "label": "Surface moyenne d'un logement commencé",
            "value": f"{sm['recent']:.0f} m²",
            "delta": pct((sm["recent"] / sm["ref"] - 1) * 100) + f" vs {dc['ref_label']}",
            "effet": "neutre",   # une surface moyenne ne porte ni ne freine l'activité
            "subs": [f"{sm['ref']:.0f} m² en moyenne {dc['ref_label']}",
                     f"sur les 12 derniers mois — {cause}"]})

    # L'écart entre les deux unités, rendu visible : cumuls 12 mois en base 100 = moyenne
    # 2015 (la convention du site, analysis.base_100). Deux courbes par indicateur, en
    # COLONNES alignées sur `dates` comme `by_type` : une ligne par point triplait le poids
    # de neuf.json pour la même information.
    paires = {"chantiers": [("MisesEnChantier_12M", "Logements commencés"),
                            ("SurfaceChantiers_12M", "Surface commencée (m²)")],
              "permis": [("Permis_12M", "Logements autorisés"),
                         ("SurfacePermis_12M", "Surface autorisée (m²)")]}
    base = roll.dropna(subset=["SurfaceChantiers_12M", "SurfacePermis_12M"])
    indices = {"dates": [iso_mois(d) for d in base["Date"]]}
    for cle, cols in paires.items():
        bases = ana.base_100(roll, [c for c, _ in cols])
        indices[cle] = [{"name": nom,
                         "values": [round(float(v) / bases[col] * 100, 2)
                                    for v in base[col]]}
                        for col, nom in cols if bases.get(col)]

    def _points(d, surface_lib):
        if not d:
            return None
        sm = d["surface_moyenne"]
        return {"titre": redaction_neuf.titre_surface(d["mix"], d["taille"], sm["recent"], sm["ref"]),
                "total": pct(d["total"]), "volume": pt(d["volume"]), "mix": pt(d["mix"]),
                "taille": pt(d["taille"]), "ref_label": d["ref_label"],
                "phrase": _phrase_decomposition(d, surface_lib),
                # En tête de page ; la phrase longue et ses parts sont repliées avec le calcul.
                "courte": redaction_neuf.phrase_surface(d["total"], d["volume"], d["ref_label"]),
                "valeurs": {k: round(d[k], 2) for k in ("total", "volume", "mix", "taille")},
                "types": [{**t, "label": _libelle_type(t["type"]),
                           **{k: round(t[k], 1) for k in
                              ("part_ref", "part_recent", "m2_ref", "m2_recent")}}
                          for t in d["types"]]}

    return {
        "kpis": kpis,
        "last_month": mois,
        "decomposition": {
            "chantiers": _points(decomp["chantiers"], "surface mise en chantier"),
            "permis": _points(decomp["permis"], "surface autorisée")},
        "indices": indices,
        "meta": {"chantiers": [{"name": "Logements commencés", "color": COLOR_TEXT},
                               {"name": "Surface commencée (m²)", "color": COLOR_INK}],
                 "permis": [{"name": "Logements autorisés", "color": COLOR_TEXT},
                            {"name": "Surface autorisée (m²)", "color": COLOR_INK}]},
    }


def build_ancien(con, frames: dict) -> dict:
    macro_cols = q.macro_data_columns(con)

    roll = q.monthly(con, "ventes_ancien", ["Transactions"], (12, 6, 3))
    kpi_tx = ana.calculate_kpis(roll, "Transactions")
    mom_tx = ana.momentum_metrics(roll, "Transactions")
    tx_month = mois_annee(derniere_date(roll, "Transactions"))

    main_rows = []
    for _, r in roll[["Date", "Transactions", "Transactions_12M", "Transactions_6M", "Transactions_3M"]].dropna(subset=["Transactions"]).iterrows():
        main_rows.append({"date": r["Date"].strftime("%Y-%m-%d"), "series": "Transactions Ancien", "key": "tx",
                          "raw": round(float(r["Transactions"]), 3),
                          "roll12": None if pd.isna(r["Transactions_12M"]) else round(float(r["Transactions_12M"]), 3),
                          "roll6": None if pd.isna(r["Transactions_6M"]) else round(float(r["Transactions_6M"]), 3),
                          "roll3": None if pd.isna(r["Transactions_3M"]) else round(float(r["Transactions_3M"]), 3)})

    monthly_rows = lignes(roll, {"tx": "Transactions"})
    last_month_num = int(pd.Timestamp(roll["Date"].max()).month) if not roll.empty else 12

    # --- Prix & accessibilité (SQL) ----------------------------------------------------
    prix = {"available": False}
    if "Prix_Ancien_Ensemble" in macro_cols:
        labels = {"Prix_Ancien_Ensemble": "Ensemble", "Prix_Ancien_Appartements": "Appartements",
                  "Prix_Ancien_Maisons": "Maisons"}
        colors = {"Prix_Ancien_Ensemble": COLOR_INK, "Prix_Ancien_Appartements": COLOR_BLUE,
                  "Prix_Ancien_Maisons": COLOR_GREEN}
        cols = [c for c in labels if c in macro_cols]

        def _long(colmap, yoy=False):
            """Séries longues via SQL : niveaux (macro_series) ou YoY (series_with_lag_pct)."""
            out = []
            for key, (col, name) in colmap.items():
                pts = (q.series_with_lag_pct(con, col, lag=4, digits=3) if yoy
                       else q.macro_series(con, col, digits=3))
                for p in pts:
                    out.append({"date": p["date"], "series": name, "key": key, "value": p["value"]})
            return out

        p_kpis = []
        yoy_num = {}
        for c in cols:
            pts = q.macro_series(con, c, digits=10)
            if len(pts) >= 5:
                last, prev = pts[-1]["value"], pts[-5]["value"]
                p_kpis.append({"label": labels[c], "color": colors[c],
                               "value": f"{last:.1f}".replace(".", ","),
                               "yoy": pct((last / prev - 1) * 100)})
                yoy_num[labels[c]] = (last / prev - 1) * 100
        last_date = q.macro_series(con, "Prix_Ancien_Ensemble")[-1]["date"][:7]
        _pmap = {labels[c].lower(): (c, labels[c]) for c in cols}
        levels = _long(_pmap)
        yoy = _long(_pmap, yoy=True)

        # Capacité d'emprunt & accessibilité, pour 25 et 20 ans (base 100 = 2015).
        cap = {str(term): lignes(q.capacity_accessibility(con, term),
                                     {"capidx": "capidx", "prix": "prix", "access": "access",
                                      "revidx": "revidx"})
               for term in (25, 20)}

        # Repère officiel de l'accessibilité : le rapport prix/revenu de l'OCDE (base 100 =
        # 2015), INVERSÉ en revenu ÷ prix pour se lire dans le sens de l'indice du site.
        # L'écart entre les deux courbes est l'effet des taux de crédit (et de la mesure du
        # revenu : par habitant et net pour l'OCDE, par ménage et brut ici).
        ocde = ([{"date": p["date"], "value": round(10000 / p["value"], 3)}
                 for p in q.macro_series(con, "OCDE_Prix_Revenu") if p["value"]]
                if "OCDE_Prix_Revenu" in macro_cols else [])

        new_vs_old = {"available": False}
        if "Prix_Neuf" in macro_cols:
            _nmap = {"neuf": ("Prix_Neuf", "Neuf"), "ancien": ("Prix_Ancien_Ensemble", "Ancien")}
            new_vs_old = {"available": True, "levels": _long(_nmap), "yoy": _long(_nmap, yoy=True),
                          "series_meta": [{"key": "neuf", "name": "Neuf", "color": COLOR_BLUE},
                                          {"key": "ancien", "name": "Ancien", "color": COLOR_INK}]}

        prix = {"available": True, "kpis": p_kpis,
                "last_date": last_date,
                "price_levels": levels, "price_yoy": yoy, "capacity": cap, "new_vs_old": new_vs_old,
                "ocde_revenu_prix": ocde,
                "series_meta": [{"key": labels[c].lower(), "name": labels[c], "color": colors[c]} for c in cols]}

    # Les titres générés de la page (maquette du 2026-12-14) : faits calculés ici,
    # phrases rédigées par redaction_ancien, qui ne lit aucune donnée.
    plateau = ana.plateau_months(roll, "Transactions")
    niveau = ana.level_context(roll, "Transactions")
    prevision = _prevision_ancien(con)
    faits = {"ventes": kpi_tx.get("current_12m"), "plateau": plateau,
             "yoy_pct": kpi_tx.get("yoy_12m_pct"),
             "ecart_normale_pct": niveau.get("gap_pct") if niveau else None,
             "prevision": prevision}
    if prix.get("available"):
        dernier = prix["capacity"]["25"][-1]
        faits["accessibilite"] = {"indice": dernier["access"], "prix": dernier["prix"],
                                  "capacite": dernier["capidx"]}
        if "Ensemble" in yoy_num:
            faits["prix"] = {"date": prix["last_date"], "yoy_ensemble": yoy_num["Ensemble"]}
    une = redaction_ancien.rediger(faits) if faits["ventes"] else None

    return {
        "generated_at": horodatage(),
        "title": "🏠 Marché de l'ancien — transactions, prix & accessibilité",
        "caption": ("Le marché des logements anciens au niveau national : volumes de transactions "
                    "(IGEDD), puis prix Notaires-INSEE et lecture de l'accessibilité."),
        "how_to_read": (
            "Le cumul sur 12 mois reproduit la série publiée par l'IGEDD (« ventes sur un an ») ; "
            "les ventes mensuelles en sont reconstruites, utiles pour la dynamique récente mais "
            "plus heurtées.\n\n"
            "La capacité d'emprunt est calculée pour une mensualité qui suit le revenu disponible "
            "par ménage (INSEE) : elle monte avec les revenus et baisse quand les "
            "taux montent, quels que soient les prix. L'indice d'accessibilité rapporte cette "
            "capacité aux prix : sous 100, un ménage qui consacre la même part de son revenu au "
            "crédit achète moins de surface qu'en 2015."),
        # L'IGEDD est reconstruite en différenciant un cumul 12 mois : ses flux mensuels
        # sont trop bruités pour un momentum séquentiel (10 pt de saut par mois, mesuré).
        # Régime 12 mois, donc, complété par le plateau — la seule chose qu'un taux
        # annuel à base basse ne peut pas dire — et par le niveau.
        "kpi": _yoy_kpi(kpi_tx, mom_tx, "Ventes de logements anciens, sur 12 mois",
                        tx_month, regime=ana.RAW_TWELVE_MONTHS,
                        level=ana.level_context(roll, "Transactions"),
                        plateau=plateau),
        "main_series": {"meta": [{"key": "tx", "name": "Transactions Ancien", "color": COLOR_GREEN, "dash": None}],
                        "rows": main_rows, "last_month": tx_month, "source": "Source : IGEDD"},
        "monthly": {"rows": monthly_rows, "last_month_num": last_month_num},
        "prix": prix,
        # La prévision du site prolonge la courbe de la page (2026-12-11) : le même chemin
        # que le verdict (verdict.partage), jusqu'au mois visé, avec sa fourchette.
        "prevision": prevision,
        "une": une,
    }


def _prevision_ancien(con) -> dict | None:
    from verdict import partage
    v = partage(con)
    if not v or not v.get("trajet"):
        return None
    # Le sous-titre vise l'échéance des titres du site (`fin_annee`), comme la courbe de la page.
    f = v.get("fin_annee") or v
    return {"target_month": f["target_month"], "trajet": v["trajet"],
            "change_pct": f.get("change_pct"), "chemin": "/previsions"}


def _phrase_decomposition(d, surface_lib):
    """La lecture de la décomposition, dans le sens de la donnée.

    Le total se dit SANS signe, porté par le verbe (« recule de 30,7 % ») : « recule
    de -30,7 % » est une double négation, que la règle du site interdit (le signe
    arithmétique et le signe ressenti pointent dans le même sens). Les trois effets,
    eux, sont des CONTRIBUTIONS qui s'additionnent : ils gardent leur signe, entre
    parenthèses, derrière un verbe neutre. La glose sur la maison individuelle n'est
    dite que si la donnée la porte — sa part a baissé et le mix pèse à la baisse.
    """
    sens = "recule" if d["total"] < 0 else "progresse"
    txt = (f"Par rapport à la moyenne {d['ref_label']}, la {surface_lib} {sens} de "
           f"{abs(d['total']):.1f} %".replace(".", ",")
           + f". Trois effets s'y additionnent exactement : le nombre de logements "
           f"({_moins(d['volume'])}), leur répartition entre les types ({_moins(d['mix'])}) et "
           f"la surface de chaque type ({_moins(d['taille'])}).")
    # Contribution de chaque type à l'effet de mix : (part récente − part de
    # référence) × surface de référence. « D'abord » ne se dit que si la maison
    # individuelle pure porte la contribution la plus négative — vérifié, pas supposé.
    contrib = {t["type"]: (t["part_recent"] - t["part_ref"]) * t["m2_ref"]
               for t in d["types"]}
    pur = next((t for t in d["types"] if t["type"] == "Maison Individuelle Pure"), None)
    if (pur and d["mix"] < 0 and pur["part_recent"] < pur["part_ref"]
            and min(contrib, key=contrib.get) == pur["type"]):
        txt += (f" L'effet de répartition vient d'abord de la maison individuelle pure, "
                f"le type le plus grand : {pur['part_ref']:.0f} % des logements en "
                f"{d['ref_label']}, {pur['part_recent']:.0f} % sur les douze derniers "
                "mois.")
    return txt


def _moins(x: float) -> str:
    """Une contribution dans une phrase : le vrai signe moins, et rien qui se coupe en fin de ligne."""
    return pt(x).replace("-", "−").replace(" ", "\u00a0")


def _transformation(con) -> dict:
    """Permis → mises en chantier : le taux de transformation, et la preuve que les permis
    n'ont PAS d'avance.

    L'intuition — « un permis précède mécaniquement un chantier, donc SIT@DEL donne une
    avance gratuite à qui fabrique du second œuvre » — est fausse dans cette série, et
    `lag_profile` le montre sans commentaire : le R² de chantiers(t) ~ permis(t−k) est
    MAXIMAL à k = 0 et décroît de façon monotone. Une courbe qui descend dès le premier
    mois est exactement l'inverse de ce qu'on attend d'un indicateur avancé.

    Ce que les données soutiennent, en revanche, c'est le TAUX DE TRANSFORMATION : la part
    des logements autorisés qui sont effectivement ouverts en chantier. Il ne prévoit rien
    — il décrit ce que les promoteurs font de leurs autorisations, ce qui est déjà une
    information de premier ordre pour un fournisseur.
    """
    import forecast as _fc

    flux = q.monthly(con, "sitadel", ["Permis", "MisesEnChantier"]).set_index("Date").sort_index()
    permis, chantiers = flux["Permis"].dropna(), flux["MisesEnChantier"].dropna()
    p12, m12 = permis.rolling(12).sum(), chantiers.rolling(12).sum()
    taux = taux_transformation(flux)
    if taux.empty:
        return {}

    profil = []
    for k in range(0, 13):
        X = pd.DataFrame({"x": permis.shift(k)}).join(chantiers.rename("y")).dropna()
        if len(X) < 60:
            continue
        _, r2, _, _ = _fc.ols(X[["x"]].values, X["y"].values)
        profil.append({"lag": k, "r2": round(float(r2), 4)})

    out = {
        "rows": [{"date": iso_mois(d), "taux": round(float(v) * 100, 2)}
                 for d, v in taux.items()],
        "actuel": round(float(taux.iloc[-1]) * 100, 1),
        # Même fenêtre que la Synthèse (ana.LEVEL_REF_YEARS) : la page publiait la moyenne de
        # tout l'historique (84,4 %) à deux clics d'un « 85,0 % en moyenne sur 2010-19 ».
        "moyenne": round(float(taux.loc[ana.LEVEL_REF_YEARS[0]:ana.LEVEL_REF_YEARS[1]].mean())
                         * 100, 1),
        "ref_label": f"{ana.LEVEL_REF_YEARS[0]}-{ana.LEVEL_REF_YEARS[1][-2:]}",
        "min": {"valeur": round(float(taux.min()) * 100, 1), "date": iso_mois(taux.idxmin())},
        "max": {"valeur": round(float(taux.max()) * 100, 1), "date": iso_mois(taux.idxmax())},
        "dernier_permis": int(round(float(p12.dropna().iloc[-1]))),
        "dernier_chantier": int(round(float(m12.dropna().iloc[-1]))),
        "lag_profile": profil,
        "gate": NEUF_GATE,
    }
    out["titre"] = redaction_neuf.titre_transformation(out["actuel"], out["moyenne"], out["ref_label"])
    return out
