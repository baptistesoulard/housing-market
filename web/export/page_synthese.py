"""Page « Synthèse » : des FAITS, puis leur RÉDACTION — deux étapes qui ne se mélangent pas.

`faits()` interroge l'entrepôt et ne rend que des nombres (momentum, niveaux, stock, taux,
verdict…). `rediger()` ne reçoit que ce dictionnaire et n'accède à aucune donnée : il
choisit les pastilles et écrit les phrases. La séparation n'est pas cosmétique — c'est ce
qui permet de tester la rédaction sur des faits fabriqués (un écart négatif, un zéro, un
modèle non calibrable) sans construire l'entrepôt, et donc de verrouiller des règles comme
« le signe arithmétique et le signe ressenti pointent dans le même sens »
(voir tests/test_redaction.py).
"""
from __future__ import annotations

import pandas as pd

from commun import (COLOR_INK, COLOR_GREEN, COLOR_TEXT, abrege, arrondi_millier, horodatage,
                    jalons_a_venir, veille_a_jour, ligne_momentum, ligne_niveau, milliers, mois_annee,
                    pastille, pct, pt, renvoi, statut_annuel, statut_seq, statut_tete, surface)
from mesures import stock_neuf, taux_transformation
from reperes import BPCE_TX_ANCIEN_2026
from accueil import chiffre_projection, par_les_indicateurs
from verdict import blocs_horizon, partage
from page_locaux import REF_LOCAUX
from page_marches import reservations_totales
import theme

import actualites as actu                       # noqa: E402
import analysis as ana                          # noqa: E402
import queries as q                             # noqa: E402
from api import engine                          # noqa: E402  (moteur de prévision, sans Flask)
from housing_data.schema import LOCAUX_DESTINATIONS  # noqa: E402


def build_synthese(con, frames: dict) -> dict:
    f = faits(con, frames)
    texte = rediger(f)
    return {
        "generated_at": horodatage(),
        "title": "🧭 Synthèse — vue d'ensemble du marché",
        "caption": ("L'état du marché immobilier en un coup d'œil : tendance par pilier, "
                    "chiffres clés et implication pour la demande second œuvre."),
        "pillars": texte["pillars"],
        "takeaways": texte["takeaways"],
        "freshness": texte["freshness"],
        # Lus par l'accueil (accueil.py les recopie dans index.md) : la réponse à sa question
        # et le dernier mois publié par les sources.
        "resume": texte["resume"],
        "dernier_mois": texte["dernier_mois"],
        "how_to_read": COMMENT_LIRE,
        "blocks": texte["blocks"],
        # Les marchés finaux du bâtiment, le signal du mois, le mix et les horizons
        # (refonte « industriel » du 2026-12-11, journal 05) : la tête de la page.
        "signal": texte["signal"],
        "marches": texte["marches"],
        # Le neuf en VENTES (réservations ECLN, tous acquéreurs) : la ligne « Logement
        # neuf » de la Synthèse depuis le 2026-12-14 (synthese_cadrans).
        "ventes_neuf": texte["ventes_neuf"],
        "mix": texte["mix"],
        "horizons": texte["horizons"],
        "chart": f["graphique"],
        # Lue par la courbe du bandeau de l'accueil, qui trace déjà les ventes réalisées
        # depuis `chart` : la prévision jusqu'au mois du verdict, sans charger
        # previsions.json (près d'un quart de mégaoctet) sur la page la plus visitée.
        "trajectoire": _trajectoire(f["verdict"]),
    }


def _trajectoire(verdict: dict | None) -> dict | None:
    if not verdict or not verdict.get("trajet"):
        return None
    # `deux_lectures` et `reliability` servent aussi la fiche du mois (/fiche), qui ne
    # charge que synthese.json.
    traj = {k: verdict.get(k) for k in ("target_month", "target_date", "direction",
                                        "change_pct", "from_value", "predicted", "lo", "hi",
                                        "trajet", "deux_lectures", "reliability")}
    # Le chiffre de tête tel que l'accueil l'écrit : la fiche le reprend au lieu de
    # l'arrondir en JavaScript (Math.round(6,5) = 7 quand Python écrit 6).
    traj["chiffre"] = (chiffre_projection(verdict) or [None])[0]
    return traj


# =================================== FAITS ===========================================
def faits(con, frames: dict) -> dict:
    """Tous les nombres de la page, sans une phrase. Seule fonction qui lit l'entrepôt."""
    df_ecln = frames["ecln"]
    macro_cols = q.macro_data_columns(con)

    # --- Momentum & niveaux 12 m (SQL, national plein, indépendant de tout filtre) ---
    roll_sit = q.monthly(con, "sitadel", ["Permis", "MisesEnChantier"], (12,))
    roll_va = q.monthly(con, "ventes_ancien", ["Transactions"], (12,))
    m_permis = ana.momentum_metrics(roll_sit, "Permis")
    m_mises = ana.momentum_metrics(roll_sit, "MisesEnChantier")
    m_tx = ana.momentum_metrics(roll_va, "Transactions")
    k_permis = ana.calculate_kpis(roll_sit, "Permis")
    k_mises = ana.calculate_kpis(roll_sit, "MisesEnChantier")
    k_tx = ana.calculate_kpis(roll_va, "Transactions")

    def _last_prev(col, months=12):
        if col not in macro_cols:
            return None, None
        return q.macro_last_and_year_ago(con, col, months)

    def _ecart(now, before):
        return None if (now is None or before is None) else now - before

    # --- Taux de transformation permis → chantiers ------------------------------------
    # La référence du taux de conversion est la MÊME décennie que celle des niveaux
    # (ana.LEVEL_REF_YEARS), et c'est un correctif : la moyenne sur tout l'historique
    # (84,8 %) englobe la rupture de 2023-2026 qu'on cherche justement à mesurer —
    # l'anomalie diluait sa propre référence et se faisait paraître plus petite. Le
    # taux tenait entre 85 et 88 % sur les quatre sous-périodes de 2001 à 2022, crise
    # de 2008 comprise, donc le choix de fenêtre ne change presque rien au niveau
    # (85,3 % contre 84,8 %) mais rend la comparaison honnête et auditable. La fenêtre
    # est NOMMÉE partout où le chiffre apparaît, jamais laissée implicite.
    taux_tr = taux_transformation(roll_sit.set_index("Date").sort_index())
    tr = None
    if not taux_tr.empty:
        ref = taux_tr.loc[ana.LEVEL_REF_YEARS[0]:ana.LEVEL_REF_YEARS[1]]
        if not ref.empty:
            tr_now, tr_moy = float(taux_tr.iloc[-1]) * 100, float(ref.mean()) * 100
            implied = k_permis["current_12m"] * tr_moy / 100.0
            tr = {"now": tr_now, "moy": tr_moy, "implied": implied,
                  "ecart": implied - k_mises["current_12m"],
                  "ref_label": f"{ana.LEVEL_REF_YEARS[0]}-{ana.LEVEL_REF_YEARS[1][-2:]}"}

    # --- Réservations ECLN : lecture séquentielle (série CVS-CJO, comme SIT@DEL) --------
    ecln = None
    if df_ecln is not None and not df_ecln.empty:
        se = df_ecln.dropna(subset=["Reservations"]).sort_values("Date")
        if len(se) >= 8:
            r = reservations_totales(se)
            ecln = {"dernier": float(r.iloc[-1]),
                    "seq": (float(r.iloc[-1]) / float(r.iloc[-2]) - 1) * 100,
                    "tendance": (float(r.iloc[-4:].sum()) / float(r.iloc[-8:-4].sum()) - 1) * 100}

    # --- Financement --------------------------------------------------------------------
    r_now, r_yr = _last_prev("Credit_Logement_Taux_Interet")
    bls_now, _ = _last_prev("Demande_Credit_Perspectives")
    # Indice d'accessibilité (capacité d'emprunt ÷ prix, base 100 = 2015, prêt 25 ans).
    acces = None
    if "Prix_Ancien_Ensemble" in macro_cols:
        _acc_df = q.capacity_accessibility(con, 25)
        if not _acc_df.empty:
            acc_s = _acc_df.set_index("Date")["access"].dropna()
            if not acc_s.empty:
                a_last = float(acc_s.iloc[-1])
                older = acc_s[acc_s.index <= acc_s.index[-1] - pd.DateOffset(months=12)]
                acces = {"now": a_last,
                         "sur_un_an": (a_last - float(older.iloc[-1])) if not older.empty else None}

    # --- Perspective --------------------------------------------------------------------
    renovation = None
    if "Reno_Activite_Batiment" in macro_cols:
        rn_last, rn_prev = _last_prev("Reno_Activite_Batiment")
        if rn_last is not None:
            renovation = {"now": rn_last, "delta": _ecart(rn_last, rn_prev)}
    # Une veille trop ancienne ne nourrit plus la carte « Prochaine échéance » (commun).
    jalons = jalons_a_venir(actu.items_sorted()) if veille_a_jour(actu.MAJ) else []
    tx12 = roll_va.set_index("Date")["Transactions_12M"].dropna()

    # --- Fraîcheur ----------------------------------------------------------------------
    def _last_valid(df, col):
        valid = df.dropna(subset=[col])
        return valid["Date"].max() if not valid.empty else pd.NaT

    ecln_date = None
    if df_ecln is not None and not df_ecln.empty:
        e_last = df_ecln.dropna(subset=["Reservations"])["Date"].max()
        ecln_date = e_last if pd.notna(e_last) else None

    mom_ip = ana.momentum_metrics(
        q.monthly(con, "sitadel", ["MisesEnChantier"], (12,), types=ana.SITADEL_INDIVIDUEL_PUR),
        "MisesEnChantier")

    return {
        "kpi": {"permis": k_permis, "mises": k_mises, "tx": k_tx},
        # Momentum publié : séquentiel sur SIT@DEL (CVS-CJO), 12 mois sur l'IGEDD. Le
        # régime dépend de la série, pas du goût : voir analysis.headline_momentum.
        "momentum": {"permis": ana.headline_momentum(m_permis, ana.ADJUSTED_SEQUENTIAL),
                     "mises": ana.headline_momentum(m_mises, ana.ADJUSTED_SEQUENTIAL),
                     "tx": ana.headline_momentum(m_tx, ana.RAW_TWELVE_MONTHS)},
        # Le pilier « Neuf » ne moyenne plus ses deux étages : quand l'amont (permis) et
        # l'aval (chantiers) divergent, c'est la divergence qui est l'information.
        "pilier_neuf": ana.pillar_neuf(m_permis, m_mises),
        "plateau_tx": ana.plateau_months(roll_va, "Transactions"),
        # Confirmation du taux annuel par le cumul des six derniers mois (effet de base).
        "tx_6m": ana.evolution_cumul(roll_va, "Transactions"),
        # Altitude du niveau — l'autre moitié de la question (voir ana.level_context).
        "niveau": {"permis": ana.level_context(roll_sit, "Permis"),
                   "mises": ana.level_context(roll_sit, "MisesEnChantier"),
                   "tx": ana.level_context(roll_va, "Transactions")},
        "individuel_pur": {"seq": mom_ip.get("last3_seq"), "annuel": mom_ip.get("roll12_yoy")},
        "stock": stock_neuf(df_ecln),
        "transformation": tr,
        "ecln": ecln,
        "taux": None if r_now is None else {"now": r_now, "sur_un_an": _ecart(r_now, r_yr)},
        "bls": bls_now,
        "accessibilite": acces,
        "verdict": partage(con),
        "tx12_dernier": float(tx12.iloc[-1]) if not tx12.empty else None,
        "renovation": renovation,
        # Le dispositif ET ce qui s'y passe : « 11/2026 · PTZ » seul se lisait comme la
        # fin du PTZ, alors que l'échéance était le vote du PLF qui le modifie.
        "prochain_jalon": ({"date": jalons[0][0],
                            "libelle": f"{jalons[0][1]['court']['FR']} — {jalons[0][2]}"}
                           if jalons else None),
        "fraicheur": {"sitadel": _last_valid(roll_sit, "Permis"),
                      "igedd": _last_valid(roll_va, "Transactions"),
                      "ecln": ecln_date},
        "graphique": graphique(roll_sit, roll_va),
        "bls_precedent": (_last_prev("Demande_Credit_Perspectives", 3)[1]
                          if bls_now is not None else None),
        "marches": _faits_marches(con, roll_va, macro_cols),
        "ventes_neuf": _faits_ventes_neuf(df_ecln),
        "mix": _faits_mix(con),
        "credit_engage": credit_engage(con, macro_cols),
        "horizons": _faits_horizons(con),
    }


# ------------------------- Faits des marchés finaux (2026-12-11) ----------------------
#: Début des mini-courbes des tuiles : assez tôt pour que la décennie de référence
#: (2010-2019) y soit visible en entier, puisque chaque tuile la cite.
SPARK_DEPUIS = "2010-01-01"


def _spark(roll, col, echelle=1.0) -> list:
    s = roll.dropna(subset=[col]).sort_values("Date")
    s = s[s["Date"] >= SPARK_DEPUIS]
    return [{"date": d.strftime("%Y-%m-%d"), "v": round(float(v) / echelle, 3)}
            for d, v in zip(s["Date"], s[col])]


def _normale(ctx, echelle=1.0):
    """Le niveau moyen de la période de référence, reconstitué depuis l'écart publié :
    la même définition que la ligne « X % sous la normale » de la carte."""
    if not ctx:
        return None
    return ctx["level"] / (1.0 + ctx["gap_pct"] / 100.0) / echelle


def _faits_marches(con, roll_va, macro_cols) -> dict:
    """Les quatre marchés finaux d'un industriel : m² de logements et de locaux
    commencés, ventes anciennes, activité du second œuvre. Chaque série garde SON régime
    de lecture (CVS-CJO séquentiel pour les logements, 12 mois pour les locaux et l'IGEDD)
    et SA référence de niveau (2010-19, locaux compris)."""
    out = {}
    m2 = q.monthly(con, "sitadel", ["SurfaceChantiers"], (12,))
    if not m2["SurfaceChantiers"].dropna().empty:
        ctx = ana.level_context(m2, "SurfaceChantiers")
        out["logements_m2"] = {
            "kpi": ana.calculate_kpis(m2, "SurfaceChantiers"),
            "momentum": ana.headline_momentum(ana.momentum_metrics(m2, "SurfaceChantiers"),
                                              ana.ADJUSTED_SEQUENTIAL),
            "niveau": ctx, "normale": _normale(ctx, 1e6),
            "ref": list(ana.LEVEL_REF_YEARS),
            "spark": _spark(m2, "SurfaceChantiers_12M", 1e6)}
    loc = q.monthly(con, "locaux", ["SurfaceChantiers"], (12,), types=LOCAUX_DESTINATIONS)
    if not loc.empty and not loc["SurfaceChantiers"].dropna().empty:
        ctx = ana.level_context(loc, "SurfaceChantiers", ref=REF_LOCAUX)
        out["locaux_m2"] = {
            "kpi": ana.calculate_kpis(loc, "SurfaceChantiers"),
            "momentum": ana.headline_momentum(ana.momentum_metrics(loc, "SurfaceChantiers"),
                                              ana.RAW_TWELVE_MONTHS),
            "niveau": ctx, "normale": _normale(ctx, 1e6), "ref": list(REF_LOCAUX),
            "spark": _spark(loc, "SurfaceChantiers_12M", 1e6)}
    ctx = ana.level_context(roll_va, "Transactions")
    out["ventes"] = {"niveau": ctx, "normale": _normale(ctx, 1e3),
                     "ref": list(ana.LEVEL_REF_YEARS),
                     "spark": _spark(roll_va, "Transactions_12M", 1e3)}
    if "Reno_Activite_Batiment" in macro_cols:
        rn = q.macro_frame(con, "Reno_Activite_Batiment", "v")
        out["renovation"] = {"spark": _spark(rn, "v")}
    return out


#: Les ventes de logements neufs ne se lisent TOUS ACQUÉREURS qu'à partir de 2018 (l'ECLN
#: publie depuis lors les ventes aux bailleurs sociaux et aux institutionnels) : leur
#: normale est 2018-19, pas 2010-19 (choix de Baptiste, 2026-12-14, journal 05).
REF_VENTES_NEUF = ("2018", "2019")


def _faits_ventes_neuf(df_ecln) -> dict | None:
    """Les ventes de logements neufs, tous acquéreurs, en cumul de quatre trimestres : la
    ligne « Logement neuf » de la Synthèse, lue comme l'ancien (en ventes). Un cumul n'est
    gardé que si ses quatre trimestres connaissent tous les acquéreurs."""
    if df_ecln is None or df_ecln.empty or "Resa_Sociaux" not in df_ecln.columns:
        return None
    e = df_ecln.dropna(subset=["Reservations"]).sort_values("Date").reset_index(drop=True)
    tot = reservations_totales(e)
    complet = e["Resa_Sociaux"].notna() & e["Resa_Institutionnels"].notna()
    cumul = tot.rolling(4).sum().where(complet.rolling(4).sum() == 4)
    pts = [{"date": d.strftime("%Y-%m-%d"), "v": round(float(v) / 1e3, 3)}
           for d, v in zip(pd.to_datetime(e["Date"]), cumul) if pd.notna(v)]
    if len(pts) < 8:
        return None
    return {"spark": pts, "dernier_trimestre": float(tot.iloc[-1]),
            "seq": (float(tot.iloc[-1]) / float(tot.iloc[-2]) - 1) * 100,
            "ref": list(REF_VENTES_NEUF)}


def _faits_mix(con) -> list:
    """Surface commencée de chaque type de logement face à sa normale 2010-19, et sa
    surface moyenne par logement sur les douze derniers mois."""
    types = [r["Type"] for r in q.rows(con, "SELECT DISTINCT Type FROM sitadel ORDER BY Type")]
    out = []
    for t in types:
        r = q.monthly(con, "sitadel", ["SurfaceChantiers", "MisesEnChantier"], (12,), types=[t])
        ctx = ana.level_context(r, "SurfaceChantiers")
        last = r.dropna(subset=["SurfaceChantiers_12M", "MisesEnChantier_12M"]).tail(1)
        if ctx is None or last.empty or not float(last["MisesEnChantier_12M"].iloc[0]):
            continue
        out.append({"type": t, "gap_pct": ctx["gap_pct"], "ref_label": ctx["ref_label"],
                    "m2_par_logement": float(last["SurfaceChantiers_12M"].iloc[0])
                    / float(last["MisesEnChantier_12M"].iloc[0])})
    return out


def credit_engage(con, macro_cols) -> dict | None:
    """Le crédit DÉJÀ engagé par les taux de marché publiés : la projection de l'étage 1
    (le même chemin que la page Méthode), l'OAT et l'écart entre les deux."""
    if not {"OAT_10ans", "Credit_Logement_Taux_Interet"} <= macro_cols:
        return None
    engine.reset()
    try:
        rm = engine.rate_model()
    except engine.EngineUnavailable:
        return None
    finally:
        engine.reset()
    proj = rm.get("projected") or []
    if not proj:
        return None
    c_now, c_prev = q.macro_last_and_year_ago(con, "Credit_Logement_Taux_Interet")
    o_now, o_prev = q.macro_last_and_year_ago(con, "OAT_10ans")
    ec = q.frame(con, """
        SELECT Date, Credit_Logement_Taux_Interet - OAT_10ans AS e FROM macro
        WHERE Credit_Logement_Taux_Interet IS NOT NULL AND OAT_10ans IS NOT NULL
        ORDER BY Date""")
    ecart = float(ec["e"].iloc[-1])
    courbe = q.frame(con, """
        SELECT Date, Credit_Logement_Taux_Interet AS credit, OAT_10ans AS oat FROM macro
        WHERE Date >= DATE '2019-01-01'
          AND (Credit_Logement_Taux_Interet IS NOT NULL OR OAT_10ans IS NOT NULL)
        ORDER BY Date""")
    # La plus forte variation sur deux mois : ce que le crédit a déjà fait, et ce que le chemin
    # projeté lui demande. L'étage 1 traduit l'OAT au pas de son décalage, sans frein ; les
    # barèmes, eux, n'ont jamais suivi aussi vite. Au-delà du record, la DATE ne vaut plus rien.
    vu = q.frame(con, """
        SELECT Date, Credit_Logement_Taux_Interet AS c FROM macro
        WHERE Credit_Logement_Taux_Interet IS NOT NULL ORDER BY Date""")["c"].astype(float)
    chemin = pd.Series([float(vu.iloc[-1])] + [float(p["rate"]) for p in proj])
    vitesse_max = float(vu.diff(2).abs().max())
    vitesse_projetee = float(chemin.diff(2).abs().max())
    d_oat = q.scalar(con, "SELECT MAX(Date) FROM macro WHERE OAT_10ans IS NOT NULL")
    avant = ec.iloc[:-1]
    plus_bas = avant[avant["e"] < ecart]
    return {"now": c_now, "sur_un_an": None if c_prev is None else c_now - c_prev,
            "oat": o_now, "oat_sur_un_an": None if o_prev is None else o_now - o_prev,
            "ecart": ecart, "ecart_moyen": float(ec["e"].mean()),
            # Dernier mois où l'écart était plus bas qu'aujourd'hui ; None = jamais depuis
            # le début de la série, dont l'année est `ecart_depuis`.
            "ecart_plus_bas_avant": (None if plus_bas.empty
                                     else pd.Timestamp(plus_bas["Date"].iloc[-1])),
            "ecart_depuis": int(pd.Timestamp(ec["Date"].iloc[0]).year),
            "lag": int(rm["lag"]),
            "oat_date": pd.Timestamp(d_oat),
            "vitesse_max": vitesse_max, "vitesse_projetee": vitesse_projetee,
            "date_incertaine": vitesse_projetee > vitesse_max,
            "projete": float(proj[-1]["rate"]),
            "projete_date": pd.Timestamp(proj[-1]["date"]),
            "premier_mois": pd.Timestamp(proj[0]["date"]),
            # La courbe du bandeau : crédit et OAT observés depuis 2019, puis le chemin de
            # l'étage 1 (le même que la page Méthode).
            "courbe": {"credit": [{"date": d.strftime("%Y-%m-%d"), "v": float(v)}
                                  for d, v in zip(courbe["Date"], courbe["credit"]) if pd.notna(v)],
                       "oat": [{"date": d.strftime("%Y-%m-%d"), "v": float(v)}
                               for d, v in zip(courbe["Date"], courbe["oat"]) if pd.notna(v)],
                       "projete": [{"date": p["date"], "v": float(p["rate"])} for p in proj]}}


def _faits_horizons(con) -> dict | None:
    """Fiabilité par plage d'horizon (archive) et étendue informative de la projection."""
    engine.reset()
    try:
        pr = engine.projection()
    except engine.EngineUnavailable:
        return None
    finally:
        engine.reset()
    serie = pr.get("series") or []
    if not serie:
        return None
    return {"blocs": blocs_horizon(con)["blocks"],
            "premier_mois": pd.Timestamp(serie[0]["date"]),
            "informatif_jusqu_a": pd.Timestamp(serie[max(0, pr["informative_months"] - 1)]["date"]),
            "dernier_observe": pr.get("last_observed")}


def graphique(roll_sit, roll_va) -> dict:
    """Neuf vs ancien, en cumul 12 mois : niveaux (en milliers) et base 100."""
    merged = pd.merge(
        roll_sit[["Date", "Permis_12M", "MisesEnChantier_12M"]],
        roll_va[["Date", "Transactions_12M"]],
        on="Date", how="outer").sort_values("Date")
    idx_cols = ["Permis_12M", "MisesEnChantier_12M", "Transactions_12M"]
    # Base 100 = moyenne annuelle 2015, comme les indices de prix affichés ailleurs sur le
    # site (voir analysis.BASE_YEAR).
    base = ana.base_100(merged, idx_cols)

    series_defs = [
        # Trois réalisés, trois traits pleins (code des données) ; les permis en gris de
        # comparaison, comme sur la page Neuf.
        ("Permis_12M", "permis", "Permis de construire", theme.DONNEES["comparaison"], None),
        ("MisesEnChantier_12M", "mises", "Mises en chantier", COLOR_INK, None),
        ("Transactions_12M", "transactions", "Ventes anciennes", COLOR_GREEN, None),
    ]
    chart_rows = []
    for col, key, name, color, dash in series_defs:
        sub = merged[["Date", col]].dropna()
        for _, row in sub.iterrows():
            lvl = float(row[col])
            idx = (lvl / base[col] * 100.0) if base.get(col) else None
            chart_rows.append({
                "date": row["Date"].strftime("%Y-%m-%d"),
                "series": name, "key": key,
                "level_k": round(lvl / 1000.0, 2),
                "index_100": round(idx, 2) if idx is not None else None})

    return {
        "base_label": ana.BASE_LABEL if any(base.values()) else None,
        "series_meta": [{"key": k, "name": n, "color": c, "dash": d}
                        for _c, k, n, c, d in series_defs],
        "rows": chart_rows,
        "source": "Source : SIT@DEL (SDES) · IGEDD (CGEDD) — cumul 12 mois glissant",
    }


# ================================= RÉDACTION =========================================
def _statut_taux(delta_pt) -> str:
    """Pour un taux, « + » (vent favorable) veut dire des conditions qui s'améliorent, donc un taux qui BAISSE."""
    if delta_pt is None:
        return "flat"
    return "down" if delta_pt > 0.1 else ("up" if delta_pt < -0.1 else "flat")


def _statut_bls(v) -> str:
    return "up" if v > 0 else ("down" if v < -10 else "flat")


def rediger(f: dict) -> dict:
    """Pastilles, puces, fraîcheur et blocs de cartes, depuis les seuls `faits`."""
    head, pn, plateau_tx, taux = f["momentum"], f["pilier_neuf"], f["plateau_tx"], f["taux"]
    dr_yr = taux["sur_un_an"] if taux else None

    # ---------------------------- Pastilles par pilier ----------------------------
    pill_neuf = pn["status"]
    # Ancien : un plateau EST un état stable, et il se lit sur le niveau — plus fiable
    # qu'un taux de croissance annuel dont la base est basse (voir plateau_months).
    # Un taux annuel ne fait « reprise » (ou « repli ») que si les six derniers mois le
    # confirment : un +1,3 % sur un an dont toute la hausse date d'il y a dix mois est un
    # effet de base, pas une reprise (octobre 2026 : cumul 947 k, 959 k en juillet).
    pill_ancien = "flat" if plateau_tx else statut_annuel(head["tx"]["value"])
    tx_6m = f.get("tx_6m")
    if pill_ancien != "flat" and tx_6m is not None:
        if (pill_ancien == "up" and tx_6m < 0.5) or (pill_ancien == "down" and tx_6m > -0.5):
            pill_ancien = "flat"
    pill_fin = _statut_taux(dr_yr)

    # Des mots de tous les jours (2026-10-04) : « amont en repli » et « en durcissement »
    # demandaient de savoir que l'amont, ce sont les permis, et qu'un crédit « durcit »
    # quand son taux monte. Le pilier du financement s'appelle « Crédit », comme la page.
    w_market = {"up": "en reprise", "flat": "stable", "down": "en repli"}
    w_fin = {"up": "moins cher", "flat": "stable", "down": "plus cher"}
    w_ancien = f"au plateau depuis {plateau_tx['months']} mois" if plateau_tx else w_market[pill_ancien]
    if plateau_tx and plateau_tx.get("recul_pct", 0) <= -1.0:
        w_ancien += ", en léger recul"
    pillars = [
        {"key": "neuf", "label": "Neuf", "status": pill_neuf, "word": pn["word"]},
        {"key": "ancien", "label": "Ancien", "status": pill_ancien, "word": w_ancien},
        {"key": "fin", "label": "Crédit", "status": pill_fin, "word": w_fin[pill_fin]},
    ]

    return {
        "pillars": pillars,
        "takeaways": _puces(f, pill_ancien, pill_fin),
        "freshness": _fraicheur(f["fraicheur"]),
        "blocks": _blocs(f, pill_ancien),
        "resume": _resume(f, pill_ancien, pill_fin),
        "dernier_mois": mois_annee(max(d for d in (f["fraicheur"]["sitadel"],
                                                   f["fraicheur"]["igedd"]) if d is not None)),
        "signal": _signal(f),
        "marches": _marches(f, pill_ancien),
        "ventes_neuf": _ventes_neuf(f.get("ventes_neuf")),
        "mix": _mix(f.get("mix")),
        "horizons": _horizons(f),
    }


# ------------------------- Rédaction des marchés finaux (2026-12-11) ------------------
#: Écart, en points, entre le crédit projeté par l'étage 1 et le crédit d'aujourd'hui à
#: partir duquel le mouvement devient LE signal du mois. En deçà, c'est du bruit de barème
#: (l'erreur type de l'étage 1 est de l'ordre de 0,3 pt).
SIGNAL_CREDIT_PT = 0.3


def _taux(v) -> str:
    return f"{v:.2f} %".replace(".", ",")


def _un(v) -> str:
    return f"{v:.1f}".replace(".", ",")


def _ajoute_mois(d, n):
    return pd.Timestamp(d) + pd.DateOffset(months=int(n))


def _lag_credit_ventes(f) -> int | None:
    v = f.get("verdict") or {}
    for e in (v.get("pourquoi") or {}).get("entrees", []):
        if e.get("cle") == "kr":
            return int(e["lag"])
    return None


def _signal(f: dict) -> dict | None:
    """Le bandeau du mois : aujourd'hui, le crédit DÉJÀ engagé par les taux de marché.

    Il ne s'affiche que si l'étage 1 éloigne le crédit de son niveau actuel d'au moins
    `SIGNAL_CREDIT_PT` : un bandeau qui parlerait chaque mois ne signalerait plus rien. Ce
    n'est pas une prévision de plus : c'est la même projection que la page Méthode, tirée
    des seules OAT publiées, sans hypothèse sur les mois suivants."""
    ce = f.get("credit_engage")
    if not ce or ce["now"] is None:
        return None
    mouvement = ce["projete"] - ce["now"]
    if abs(mouvement) < SIGNAL_CREDIT_PT:
        return None
    monte = mouvement > 0
    # Chemin plus rapide que le record de la série : le niveau tient, le mois non.
    vite = bool(ce.get("date_incertaine"))
    quand = f"{'au plus tôt en' if vite else 'en'} {mois_annee(ce['projete_date'])}"
    titre = (f"Le crédit devrait {'renchérir' if monte else 'baisser'} : vers "
             f"{_taux(ce['projete'])}, {quand}, "
             f"contre {_taux(ce['now'])} aujourd'hui")
    texte = (f"L'OAT 10 ans, que le crédit suit avec environ {ce['lag']} mois de retard, "
             f"est à {_taux(ce['oat'])}")
    if ce["oat_sur_un_an"] is not None:
        texte += (f" en {mois_annee(ce['oat_date'])}" if ce.get("oat_date") is not None else "")
        texte += f" ({pt(ce['oat_sur_un_an'])} sur un an)"
    texte += f" ; le crédit est à {_taux(ce['now'])}"
    if ce["sur_un_an"] is not None:
        texte += f" ({pt(ce['sur_un_an'])} sur un an)"
    texte += ". "
    if ce["ecart_plus_bas_avant"] is None:
        texte += (f"L'écart entre les deux, {pt(ce['ecart'])}, est le plus bas de la série, "
                  f"qui commence en {ce['ecart_depuis']}. ")
    texte += ("Le modèle de taux du site, appliqué aux seules OAT déjà publiées, mène le "
              f"crédit à {_taux(ce['projete'])} en {mois_annee(ce['projete_date'])}.")
    if vite:
        texte += (f" Retenez le niveau, pas le mois : ce chemin suppose un mouvement de "
                  f"{_un(ce['vitesse_projetee'])} pt en deux mois, quand la série n'a jamais "
                  f"dépassé {_un(ce['vitesse_max'])} pt depuis {ce['ecart_depuis']}.")
    lag_tx, v = _lag_credit_ventes(f), f.get("verdict")
    if lag_tx:
        effet = _ajoute_mois(ce["premier_mois"], lag_tx)
        texte += (f" Le crédit pèse sur les ventes anciennes avec environ {lag_tx} mois de "
                  f"décalage : l'effet commence vers {mois_annee(effet)}")
        if v and effet > pd.Timestamp(v["target_date"]):
            texte += f", après le mois visé par la prévision ({v['target_month']})"
        texte += "."
    return {"status": "down" if monte else "up", "pastille": pastille("down" if monte else "up"),
            "titre": titre, "texte": texte, "date_incertaine": vite, "courbe": ce.get("courbe"),
            "lien": renvoi("Crédit et conjoncture", "/macro")}


def _tuile(titre, valeur, status, rythme, niveau, spark, normale=None, ref=None, unite="",
           pivot=None, lien=None) -> dict:
    return {"titre": titre, "valeur": valeur, "status": status, "pastille": pastille(status),
            "rythme": rythme, "niveau": niveau, "spark": spark, "normale": normale,
            "ref": ref, "unite": unite, "pivot": pivot, "lien": lien}


def _ecart_normale(ctx) -> str:
    if not ctx:
        return ""
    sens = "sous" if ctx["gap_pct"] < 0 else "au-dessus de"
    return f"{abs(ctx['gap_pct']):.0f} % {sens} la normale {ctx['ref_label']}"


def _marches(f: dict, pill_ancien: str) -> list:
    """Quatre tuiles, une par marché final : un chiffre, UNE ligne de rythme dans le
    régime de la série, l'écart à la normale, et la mini-courbe où cette normale se voit.
    Le centile et le total exact restent sur les cartes de détail : ici, ils redisaient
    l'écart à la normale."""
    m, out = f.get("marches") or {}, []
    lg = m.get("logements_m2")
    if lg:
        h = lg["momentum"]
        out.append(_tuile("Logement neuf commencé, m² sur 12 mois",
                           surface(lg["kpi"]["current_12m"]), statut_seq(h["value"]),
                           f"{pct(h['value'])} {h['window']}", _ecart_normale(lg["niveau"]),
                           lg["spark"], lg["normale"], lg["ref"], "M m²",
                           lien=renvoi("Logement neuf", "/neuf")))
    lc = m.get("locaux_m2")
    if lc:
        h = lc["momentum"]
        out.append(_tuile("Locaux non résidentiels commencés, m² sur 12 mois",
                          surface(lc["kpi"]["current_12m"]), statut_annuel(h["value"]),
                          f"{pct(h['value'])} {h['window']}", _ecart_normale(lc["niveau"]),
                          lc["spark"], lc["normale"], lc["ref"], "M m²",
                          lien=renvoi("Non résidentiel", "/non-residentiel")))
    vt, k = m.get("ventes"), f["kpi"]["tx"]
    if vt:
        pl = f.get("plateau_tx")
        rythme = (f"au plateau depuis {mois_annee(pl['since'])}" if pl
                  else f"{pct(f['momentum']['tx']['value'])} {f['momentum']['tx']['window']}")
        out.append(_tuile("Ventes de logements anciens, sur 12 mois", abrege(k["current_12m"]),
                          pill_ancien, rythme, _ecart_normale(vt["niveau"]), vt["spark"],
                          vt["normale"], vt["ref"], "k",
                          lien=renvoi("Logement ancien", "/ancien")))
    rn, rv = m.get("renovation"), f.get("renovation")
    if rn and rv:
        st = "flat" if rv["delta"] is None else ("up" if rv["delta"] > 0
                                                  else ("down" if rv["delta"] < 0 else "flat"))
        mot = ("activité en baisse" if rv["now"] < 0
               else ("activité en hausse" if rv["now"] > 0 else "activité stable"))
        out.append(_tuile("Rénovation : activité du second œuvre", f"{rv['now']:+.0f}".replace("-", "−"),
                          st, f"solde d'opinion INSEE, {mot}",
                          "0 = autant d'entreprises en hausse qu'en baisse ; pas de mesure "
                          "publique en volume", rn["spark"], pivot=0,
                          lien=renvoi("Crédit et conjoncture", "/macro")))
    return out


def _ventes_neuf(v: dict | None) -> dict | None:
    """La ligne des ventes neuves : série CVS-CJO, donc lue au trimestre (séquentiel)."""
    if not v:
        return None
    return {**v, "status": statut_seq(v["seq"]), "rythme": f"{pct(v['seq'])} sur un trimestre"}


#: Le nom d'un type dans une phrase, avec son article, et s'il est pluriel (accord du verbe).
_NOMS = {"Maison Individuelle Pure": ("la maison individuelle pure", False),
         "Maison Individuelle Groupée": ("la maison individuelle groupée", False),
         "Logement Collectif": ("le logement collectif", False),
         "Logement en Résidence": ("les résidences gérées", True)}


def _libelle(t: str) -> str:
    return {"Logement en Résidence": "Résidences gérées"}.get(t, t[:1] + t[1:].lower())


def _mix(mix: list | None) -> dict | None:
    """L'écart de chaque type à sa normale, en m² commencés, et la phrase qui nomme le
    type le plus consommateur de surface par logement. Le sens est porté par le mot
    (« sous », « au-dessus de »), jamais par un signe seul."""
    if not mix:
        return None
    lignes = [{"type": m["type"], "label": _libelle(m["type"]), "gap_pct": round(m["gap_pct"], 1),
               # l'entier affiché, arrondi comme les cartes du neuf (« :.0f ») : la barre, la
               # phrase et la page Neuf disent le même nombre
               "ecart_entier": int(f"{m['gap_pct']:.0f}"),
               "m2_par_logement": round(m["m2_par_logement"])} for m in mix]
    lignes.sort(key=lambda r: r["gap_pct"])
    grand = max(lignes, key=lambda r: r["m2_par_logement"])
    haut = max(lignes, key=lambda r: r["gap_pct"])

    def _dit(r, note=""):
        nom, pluriel = _NOMS.get(r["type"], (r["label"].lower(), False))
        sens = "sous" if r["gap_pct"] < 0 else "au-dessus de"
        return (f"{nom} ({r['m2_par_logement']} m² par logement{note}) "
                f"{'sont' if pluriel else 'est'} {abs(r['ecart_entier'])} % {sens} "
                f"{'leur' if pluriel else 'sa'} normale")

    phrase = _dit(grand, ", le plus grand")
    phrase = phrase[:1].upper() + phrase[1:]
    if haut is not grand:
        phrase += " ; à l'autre bout, " + _dit(haut)
    phrase += "."
    return {"ref_label": mix[0]["ref_label"], "lignes": lignes, "phrase": phrase,
            "lien": renvoi("Logement neuf", "/neuf")}


def _skill(blocs, *noms):
    vals = [b["skill_pct"] for b in blocs if b["bloc"] in noms and b.get("skill_pct") is not None]
    return min(vals) if vals else None


def _horizons(f: dict) -> dict | None:
    """Ce que le site sait de chaque plage d'horizon, en mois NOMMÉS. Les plages sont
    celles de l'archive (1-6, 7-12, 13-18 mois), comptées depuis le dernier mois de ventes
    publié — convention que la légende nomme."""
    h, v = f.get("horizons"), f.get("verdict")
    if not h:
        return None
    d0, blocs = h["premier_mois"], h["blocs"]
    plages = [("1-6", 0, 5), ("7-12", 6, 11), ("13-18", 12, 17)]
    vh = v["horizon"] if v else None
    out = []
    for nom, a, b in plages:
        debut, fin = _ajoute_mois(d0, a), _ajoute_mois(d0, b)
        titre = (f"Jusqu'à {mois_annee(fin)}" if a == 0
                 else f"De {mois_annee(debut)} à {mois_annee(fin)}")
        morceaux = []
        if a == 0:
            sk_court, sk = _skill(blocs, "1-3"), _skill(blocs, "1-3", "4-6")
            if sk is not None and sk < 5:
                morceaux.append("Le modèle ne fait pas mieux que de prolonger le dernier "
                                "chiffre connu" + (", et moins bien à un ou trois mois"
                                                   if sk_court is not None and sk_court < 0 else "")
                                + " : pour ces mois-là, partez du niveau d'aujourd'hui.")
            elif sk is not None:
                morceaux.append(f"Le modèle évite {sk:.0f} % de l'erreur de la référence naïve.")
        else:
            sk = _skill(blocs, nom)
            if sk is not None:
                morceaux.append(f"{sk:.0f} % d'erreur en moins que la référence naïve, en "
                                f"moyenne des prévisions passées à {nom.replace('-', ' à ')} mois."
                                if sk > 0 else
                                "Le modèle n'y fait pas mieux que la référence naïve.")
        if v and vh is not None and a + 1 <= vh <= b + 1:
            rel = v.get("reliability") or {}
            phr = (f"Ventes anciennes prévues à {abrege(v['predicted'])} sur 12 mois en "
                   f"{v['target_month']}, {pct(v['change_pct'])} (fourchette "
                   f"{abrege(v['lo'])} – {abrege(v['hi'])}).")
            if rel.get("direction") is not None:
                phr += f" Le sens annoncé a été juste {rel['direction'] * 100:.0f} % du temps."
            morceaux.insert(0, phr)
        inf = h["informatif_jusqu_a"]
        if debut <= _ajoute_mois(inf, 1) <= fin:
            morceaux.append(f"Après {mois_annee(inf)}, la trajectoire se répète : le modèle "
                            "n'a plus d'indicateur nouveau.")
        sig, lag_tx = f.get("credit_engage"), _lag_credit_ventes(f)
        if (sig and lag_tx and abs(sig["projete"] - (sig["now"] or 0)) >= SIGNAL_CREDIT_PT
                and debut <= _ajoute_mois(sig["projete_date"], lag_tx) <= fin):
            morceaux.append(f"C'est là que pèse le crédit à {_taux(sig['projete'])}, que la "
                            "prévision centrale ne compte pas : elle reporte le dernier taux "
                            "connu à plat.")
        out.append({"plage": nom, "titre": titre, "texte": " ".join(morceaux)})
    return {"plages": out, "depuis": mois_annee(_ajoute_mois(d0, -1)),
            "lien": renvoi("Prévision et scénarios", "/previsions")}


def _resume(f: dict, pill_ancien: str, pill_fin: str) -> str:
    """L'état du marché en UNE phrase, sans jargon : la réponse que l'accueil donne à sa
    propre question, juste sous le titre (recopiée dans index.md par accueil.py).

    Les puces « à retenir » parlent à qui lit déjà la Synthèse ; cette phrase parle à qui
    arrive d'un lien et ne sait encore rien du site. Pas de pourcentage ici, hormis le
    taux de crédit : la projection, chiffrée, la précède sur l'accueil."""
    plateau_tx, pn, taux = f["plateau_tx"], f["pilier_neuf"], f["taux"]
    if plateau_tx:
        ancien = f"les ventes de logements anciens plafonnent depuis {plateau_tx['months']} mois"
        if plateau_tx.get("recul_pct", 0) <= -1.0 and plateau_tx.get("haut_date") is not None:
            ancien += f" (en léger recul depuis {mois_annee(plateau_tx['haut_date'])})"
    else:
        ancien = {"up": "les ventes de logements anciens progressent",
                  "flat": "les ventes de logements anciens sont stables",
                  "down": "les ventes de logements anciens reculent"}[pill_ancien]
    neuf = {"reprise": "les permis de construire et les mises en chantier repartent",
            "stable": "la construction neuve est stable",
            "repli": "les permis de construire et les mises en chantier reculent",
            "amont_repli": "les permis de construire reculent",
            "amont_reprise": "les permis de construire repartent",
            "aval_hausse": "les mises en chantier progressent",
            "aval_repli": "les mises en chantier reculent"}.get(pn["kind"], "la construction neuve hésite")
    credit = {"down": "le crédit renchérit", "up": "le crédit devient moins cher",
              "flat": "le coût du crédit est stable"}[pill_fin]
    if taux is not None:
        credit += f" ({taux['now']:.2f} %".replace(".", ",")
        credit += f", {pt(taux['sur_un_an'])} sur un an)" if taux["sur_un_an"] is not None else ")"
    phrase = f"Aujourd'hui, {ancien}, {neuf} et {credit}."
    # Le présent ne doit pas contredire sans le dire la projection affichée au-dessus :
    # quand le modèle va dans l'autre sens que l'état des ventes, la phrase le nomme.
    # À l'échéance des titres (`fin_annee`), la même que le chiffre du dessus.
    verdict = (f.get("verdict") or {}).get("fin_annee") or f.get("verdict")
    if verdict and verdict["direction"] == "baisse" and pill_ancien != "down":
        phrase += f" Le modèle prévoit pourtant un repli d'ici {verdict['target_month']}."
    elif verdict and verdict["direction"] == "hausse" and pill_ancien != "up":
        phrase += f" Le modèle prévoit pourtant une hausse d'ici {verdict['target_month']}."
    return phrase


def _puces(f: dict, pill_ancien: str, pill_fin: str) -> list:
    """« À retenir » : le niveau de lecture le plus CHER de la page.

    Trois pastilles pour un coup d'œil, quatre puces pour trente secondes, douze cartes
    pour le détail. Un lecteur qui s'arrête après les puces doit y trouver les faits les
    plus tranchants, pas seulement ceux qui existaient quand ce générateur a été écrit :
    le stock, le taux de transformation et la projection y montent donc aussi.
    """
    k, head, niv = f["kpi"], f["momentum"], f["niveau"]
    pn, plateau_tx, stock, tr = f["pilier_neuf"], f["plateau_tx"], f["stock"], f["transformation"]
    verdict, taux, bls_now = f["verdict"], f["taux"], f["bls"]
    takeaways = []

    # --- Puce 1 : AUJOURD'HUI — l'ancien d'abord, puis le neuf ---------------------
    # Les deux marchés sont séparés à l'intérieur de la puce plutôt que fondus : ils
    # n'alimentent pas les mêmes lignes de produits, et ils ne disent pas la même chose
    # en ce moment — l'ancien est haut mais figé, le neuf est bas et sous stock.
    # Chaque moitié tient en une phrase : niveau, altitude, et le fait qui pique. Le
    # détail (taux annuel, percentile, explication du plateau) reste sur les cartes —
    # une puce qui déborde annule la marche entre le résumé et le détail.
    def _altitude(ctx):
        return ("" if not ctx else
                (", " + f"{abs(ctx['gap_pct']):.0f} %".replace(".", ",")
                 + (" sous" if ctx["gap_pct"] < 0 else " au-dessus de")
                 + f" la normale {ctx['ref_label']}"))

    anc = f"**Ancien** : {abrege(k['tx']['current_12m'])} ventes sur 12 mois" + _altitude(niv["tx"])
    if plateau_tx:
        anc += f", mais au plateau depuis {mois_annee(plateau_tx['since'])}"
        if plateau_tx.get("recul_pct", 0) <= -1.0:
            anc += f" et en léger recul depuis {mois_annee(plateau_tx['haut_date'])}"
    neu = f"**Neuf** : {abrege(k['mises']['current_12m'])} chantiers" + _altitude(niv["mises"])
    if stock:
        neu += (f", sur un stock de {milliers(stock['encours'])} invendus qui met "
                f"{stock['mois']:.0f} mois à s'écouler contre {stock['moy_mois']:.0f} "
                "habituellement")
    # Statut de la puce : les deux VOLUMES du présent. Le stock est un avertissement à
    # l'intérieur de la puce, pas de quoi peindre tout le présent en rouge.
    _now = {statut_tete(head["mises"]), pill_ancien}
    st_now = "down" if "down" in _now else ("up" if _now == {"up"} else "flat")
    takeaways.append(f"{pastille(st_now)} **Aujourd'hui** — {anc}. {neu}.")

    # --- Puce 2 : LE CARNET — ce qui est déjà autorisé ------------------------------
    # Nomme la divergence quand il y en a une : c'est le seul endroit où le mécanisme
    # peut être écrit en toutes lettres, puis le taux de conversion qui dit combien
    # s'ouvriront vraiment.
    p3, m3 = pct(head["permis"]["value"]), pct(head["mises"]["value"])
    m12 = pct(k["mises"]["yoy_12m_pct"])
    if pn["kind"] == "amont_repli":
        # Pas « tiennent sur le stock d'autorisations » : le site MESURE ce lien
        # (lag_profile dans page_marches._transformation) et le RÉFUTE — le R² de
        # chantiers(t) ~ permis(t−k) est maximal à k=0 et décroît, signe qu'il n'y a pas
        # d'avance mesurable. Affirmer une courroie de transmission contredirait la page
        # « Marché du neuf ». On ne rapporte que le fait : les chantiers ralentissent
        # moins vite que les permis, sans en attribuer la cause au stock de permis.
        # « plus vite que les chantiers » supposait que les chantiers reculent aussi ; ce
        # cas couvre aussi des chantiers stables ou en légère hausse (+0,1 % le
        # 2026-10-19), d'où « tandis que ». Et « après une forte année » n'est écrit que
        # si l'année l'a été.
        y12 = k["mises"]["yoy_12m_pct"]
        apres = " après une forte année" if y12 is not None and y12 >= 5 else ""
        corps = (f"les permis reculent ({p3} sur 3 mois) tandis que les chantiers "
                 f"marquent le pas{apres} ({m3} sur 3 mois, {m12} sur 12 mois)")
    elif pn["kind"] == "amont_reprise":
        # Pas « l'effet se verra dans 12 à 18 mois » : le site a mesuré que les permis
        # n'annoncent pas les chantiers (page Neuf, REFUTATIONS). On rapporte l'ordre des
        # mouvements, sans lui prêter d'avance.
        corps = (f"les permis repartent ({p3} sur 3 mois) avant les chantiers "
                 f"({m3} sur 3 mois, {m12} sur 12 mois)")
    elif pn["kind"] == "reprise":
        corps = (f"les deux étages accélèrent — permis {p3} et chantiers {m3} sur 3 mois "
                 f"({m12} sur 12 mois)")
    elif pn["kind"] == "repli":
        corps = (f"les deux étages reculent — permis {p3} et chantiers {m3} sur 3 mois "
                 f"({m12} sur 12 mois)")
    else:
        corps = f"permis {p3} et chantiers {m3} sur 3 mois (chantiers {m12} sur 12 mois)"
    l2 = f"{pastille(pn['amont'])} **Les autorisations** — {corps}"
    if tr:
        # La puce porte les DEUX TAUX et rien d'autre. Le volume contrefactuel qui s'y
        # trouvait (« 25 794 manquent à l'appel ») avait trois défauts à ce niveau de
        # lecture : c'est la seule quantité des puces qui ne s'est jamais produite ;
        # l'écart-type du taux (4,9 pt) la déplace de ±18 000 logements, donc cinq
        # chiffres significatifs sur une grandeur connue à un près ; et sa valeur dépend
        # de la fenêtre de référence (25,8 k / 27,7 k / 30,0 k selon le choix), ce qui
        # ne se voit pas. La paire de taux se suffit — c'est la RUPTURE qui parle.
        # Formulation NEUTRE, juste quel que soit le sens : « Et seulement 85 % … contre
        # 85 % » s'est publié le 2026-12-06, l'adverbe datant de l'époque où le rapport
        # était à 69 %. Une décimale, sans quoi deux valeurs voisines s'écrivent pareil.
        l2 += (". Les chantiers des 12 derniers mois valent "
               + f"{tr['now']:.1f} %".replace(".", ",")
               + " des permis de la même période, contre "
               + f"{tr['moy']:.1f} %".replace(".", ",")
               + f" en moyenne sur {tr['ref_label']}")
    ip = f["individuel_pur"]
    if ip["seq"] is not None:
        l2 += (f". La maison individuelle pure reste le segment porteur "
               f"({pct(ip['seq'])} sur 3 mois, {pct(ip['annuel'])} sur 12 mois).")
    else:
        l2 += "."
    takeaways.append(l2)

    # --- Puce 3 : FINANCEMENT -----------------------------------------------------------
    l3_parts = []
    if taux is not None:
        part = f"taux de crédit à {taux['now']:.2f} %".replace(".", ",")
        if taux["sur_un_an"] is not None:
            part += f" ({pt(taux['sur_un_an'])} sur un an)"
        l3_parts.append(part)
    if bls_now is not None:
        bls_word = ("en hausse" if bls_now > 0 else ("en baisse" if bls_now < -10 else "stable"))
        l3_parts.append(f"les banques anticipent une demande de crédit {bls_word}")
    if l3_parts:
        takeaways.append(f"{pastille(pill_fin)} **Financement** — " + " ; ".join(l3_parts) + ".")

    # --- Puce 4 : CE QUE ÇA IMPLIQUE ----------------------------------------------------
    # L'horizon 12-18 mois est piloté par l'AMONT — les permis —, pas par la pastille du
    # pilier : c'est l'autorisation d'aujourd'hui qui devient le chantier de l'an
    # prochain. Lire ici le statut agrégé laisserait l'aval, qui décrit le présent,
    # masquer le signal du futur — le défaut même que la fin de la moyenne corrige.
    # Aucune famille de produits nommée (2026-10-04) : « (fermetures & menuiseries) »,
    # « (sécurité & domotique) » étaient des restes des familles de l'ancien jeu de ventes
    # synthétique, et le site parle à toute la filière, pas à un catalogue.
    # Aucun horizon prêté aux permis (revue du 2026-12-06) : « signal à 12-18 mois »
    # contredisait la mesure publiée sur la page Neuf — le R² permis → chantiers est
    # maximal à décalage nul. On dit ce que font les permis, et ce qu'ils ne disent pas.
    impl_neuf = {"up": "côté neuf, les permis repartent",
                 "flat": "côté neuf, les permis ne bougent pas",
                 "down": "côté neuf, les permis reculent"}[pn["amont"]]
    impl_neuf += " (des autorisations, pas une prévision des chantiers)"
    # Le second membre porte la PROJECTION quand elle existe : c'est le seul chiffre
    # prospectif du site, il n'avait aucune raison de rester cantonné aux cartes. Repli
    # sur l'état des transactions quand le modèle n'est pas calibrable.
    if verdict:
        ampleur = f"{abs(verdict['change_pct']):.0f} %".replace(".", ",")
        mouvement = {"hausse": f"en hausse d'environ {ampleur}",
                     "baisse": f"en recul d'environ {ampleur}",
                     "stable": "à peu près stables"}[verdict["direction"]]
        impl_ancien = (f"ventes anciennes projetées {mouvement} d'ici "
                       f"{verdict['target_month']}")
        # Le second chiffre, quand la résorption de l'écart en porte l'essentiel (audit du
        # 2026-12-07) : le même que sous le chiffre de tête de l'accueil.
        if par_les_indicateurs(verdict):
            impl_ancien += f" ({par_les_indicateurs(verdict)})"
    else:
        impl_ancien = ("transactions au plateau, pas de relais à court terme" if plateau_tx
                       else {"up": "soutien à court terme (~2 mois) via les transactions",
                             "flat": "transactions neutres à court terme",
                             "down": "prudence à court terme (~2 mois) sur l'activité liée "
                                     "aux déménagements"}[pill_ancien])
    takeaways.append(f"{pastille(None)} **Ce que ça implique** — {impl_neuf} ; {impl_ancien}.")
    return takeaways


def _fraicheur(fr: dict) -> list:
    """Le dernier point publié de chaque source, nommé par ce qu'elle compte et non par
    son sigle : « SIT@DEL : juillet 2026 » ne disait rien à qui ne connaît pas le SDES."""
    out = [f"permis et mises en chantier : {mois_annee(fr['sitadel'])}",
           f"ventes de logements anciens : {mois_annee(fr['igedd'])}"]
    if fr["ecln"] is not None:
        e = fr["ecln"]
        t = (e.month - 1) // 3 + 1
        out.append(f"commercialisation du neuf : {t}{'er' if t == 1 else 'e'} trimestre {e.year}")
    return out


def _blocs(f: dict, pill_ancien: str) -> list:
    """Les quatre blocs de cartes, rangés par HORIZON et non par source de données.

    « Activité / Financement / Perspective » était le plan mental du producteur — il
    regroupait ce qui vient du même fichier. Un lecteur qui décide, lui, va du présent vers
    l'avenir : ce qui se consomme maintenant, ce qui est déjà engagé, ce qui pilote la
    suite, puis où le modèle voit le marché. Les conditions de financement passent juste
    AVANT la projection : ce sont ses entrées, on lit les causes avant le résultat.

    `links` : le front en fait de vrais liens. On exporte le CHEMIN CANONIQUE (« /neuf »),
    celui de la barre latérale, et non un href : c'est le front qui sait où il se trouve.
    """
    k, head, niv = f["kpi"], f["momentum"], f["niveau"]
    stock, tr = f["stock"], f["transformation"]

    # ---------------------- Bloc 1 : aujourd'hui ----------------------------------
    cards_act = [
        {"pastille": pastille(statut_tete(head["mises"])), "title": "Mises en chantier, sur 12 mois",
         "value": abrege(k["mises"]["current_12m"]),
         "sub": ligne_momentum(head["mises"], trend_12m=k["mises"]["yoy_12m_pct"]),
         "level": ligne_niveau(niv["mises"])},
        {"pastille": pastille(pill_ancien), "title": "Ventes de logements anciens, sur 12 mois",
         "value": abrege(k["tx"]["current_12m"]),
         "sub": ligne_momentum(head["tx"], plateau=f["plateau_tx"]),
         "level": ligne_niveau(niv["tx"])},
    ]
    # L'ENCOURS ferme le bloc « aujourd'hui » : c'est le stock de logements neufs déjà
    # construits ou en cours qui attendent un acheteur. Un fournisseur le lit à l'envers
    # des autres cartes — un stock qui grossit ou qui s'écoule lentement est ce qui FAIT
    # reculer les mises en vente, donc les chantiers de demain. D'où un statut piloté par
    # le délai d'écoulement comparé à sa moyenne longue, et non par la variation du stock.
    if stock:
        cards_act.append({
            "pastille": pastille(stock["status"]), "title": "Stock de logements neufs à vendre",
            "value": milliers(stock["encours"]),
            "sub": (f"{stock['mois']:.0f} mois pour l'écouler au rythme actuel · "
                    f"{pct(stock['seq'])} vs le trimestre précédent"),
            "level": (f"{stock['moy_mois']:.0f} mois en moyenne depuis {stock['since']} — "
                      f"il faut aujourd'hui {abs(stock['ecart_pct']):.0f} % de temps de "
                      "plus pour écouler le stock")})

    # ------------ Bloc 2 : le carnet — ce qui est déjà autorisé (12-18 mois) ----------
    cards_carnet = [
        {"pastille": pastille(statut_tete(head["permis"])), "title": "Permis de construire, sur 12 mois",
         "value": abrege(k["permis"]["current_12m"]),
         "sub": ligne_momentum(head["permis"], trend_12m=k["permis"]["yoy_12m_pct"]),
         "level": ligne_niveau(niv["permis"])},
    ]
    # Le TAUX DE TRANSFORMATION est le pont entre les deux cartes de permis et de
    # chantiers : sans lui, « 376 k permis » se lit comme 376 k chantiers à venir. Il ne
    # prévoit rien — il décrit ce que les promoteurs font réellement de leurs autorisations.
    if tr:
        tr_status = ("down" if tr["now"] < tr["moy"] - 2
                     else ("up" if tr["now"] > tr["moy"] + 2 else "flat"))
        cards_carnet.append({
            "pastille": pastille(tr_status), "title": "Chantiers rapportés aux permis, sur 12 mois",
            "value": f"{tr['now']:.1f} %".replace(".", ","),
            "sub": ("rapport de deux flux de 12 mois, pas un suivi des permis · "
                    + f"contre {tr['moy']:.1f} %".replace(".", ",")
                    + f" en moyenne sur {tr['ref_label']}"),
            "level": phrase_contrefactuel(tr, k["mises"]["current_12m"])})
    # ECLN est elle aussi publiée CVS-CJO : même lecture séquentielle que SIT@DEL — d'un
    # trimestre au précédent, sans repasser par le même trimestre de l'an dernier. La
    # tendance sur quatre trimestres joue ici le rôle du cumul 12 mois.
    e = f["ecln"]
    if e:
        cards_carnet.append({
            "pastille": pastille(statut_seq(e["seq"])),
            "title": "Logements neufs réservés, tous acquéreurs, au trimestre",
            "value": milliers(e["dernier"]),
            "sub": (pct(e["seq"]) + " vs le trimestre précédent · tendance 4 trimestres : "
                    + pct(e["tendance"])),
            "level": "la demande qui décide des mises en vente, donc des chantiers suivants"})

    # ---------------------- Bloc 3 : conditions de financement ----------------------
    cards_fin = []
    taux = f["taux"]
    if taux is None:
        cards_fin.append({"pastille": pastille(None), "title": "Taux de crédit habitat (toutes durées)", "value": "—", "sub": ""})
    else:
        dr = taux["sur_un_an"]
        r_sub = "toutes durées confondues · sur un an : " + (pt(dr) if dr is not None else "—")
        ce = f.get("credit_engage")
        if ce and abs(ce["projete"] - taux["now"]) >= SIGNAL_CREDIT_PT:
            r_sub += (f" · projeté vers {_taux(ce['projete'])}, "
                      f"{'au plus tôt ' if ce.get('date_incertaine') else ''}en {mois_annee(ce['projete_date'])}, "
                      "par les OAT déjà publiées")
        cards_fin.append({"pastille": pastille(_statut_taux(dr)), "title": "Taux de crédit habitat",
                          "value": f"{taux['now']:.2f} %".replace(".", ","), "sub": r_sub})
    bls = f["bls"]
    if bls is None:
        cards_fin.append({"pastille": pastille(None), "title": "Demande de crédit (banques)", "value": "—", "sub": ""})
    else:
        bls_word = ("attendue en hausse" if bls > 0
                    else ("attendue en baisse" if bls < -10 else "attendue stable"))
        # L'unité et la taille de l'échantillon : « −88 » seul se lisait comme une chute
        # de 88 %. C'est un solde net de banques interrogées, et le panel français est
        # petit — un trimestre peut passer de −12 à −88 sans que le marché ait basculé.
        bls_sub = (bls_word + " par les banques · solde net, en % des banques interrogées "
                   "(enquête BLS, 3 prochains mois) ; petit panel, un trimestre peut basculer fort")
        if f.get("bls_precedent") is not None:
            bls_sub += f" · trimestre précédent : {f['bls_precedent']:+.0f}".replace("-", "−")
        cards_fin.append({"pastille": pastille(_statut_bls(bls)), "title": "Demande de crédit (banques)",
                          "value": f"{bls:+.0f}", "sub": bls_sub})
    acc = f["accessibilite"]
    if acc:
        da = acc["sur_un_an"]
        a_status = "flat" if da is None else ("up" if da > 1 else ("down" if da < -1 else "flat"))
        gap15 = 100.0 - acc["now"]
        if gap15 > 0.5:
            a_txt = f"logement ≈ {gap15:.0f} % moins accessible qu'en 2015"
        elif gap15 < -0.5:
            a_txt = f"logement ≈ {-gap15:.0f} % plus accessible qu'en 2015"
        else:
            a_txt = "accessibilité au niveau de 2015"
        # La mensualité de référence suit le revenu disponible par habitant (2026-12-07) :
        # l'indice compare deux ménages au même effort, pas la même somme qu'en 2015.
        a_sub = (a_txt + " pour la même part du revenu · sur un an : "
                 + (pt(da) if da is not None else "—"))
        cards_fin.append({"pastille": pastille(a_status), "title": "Accessibilité du logement ancien",
                          "value": f"{acc['now']:.0f}", "sub": a_sub})

    # ---------------------- Bloc 4 : où va le marché ------------------------------
    cards_persp, persp_verdict = _cartes_perspective(f)
    if f["renovation"]:
        rn = f["renovation"]
        rn_last, rn_d = rn["now"], rn["delta"]
        rn_status = "flat" if rn_d is None else ("up" if rn_d > 0 else ("down" if rn_d < 0 else "flat"))
        rn_word = ("activité en baisse" if rn_last < 0
                   else ("activité en hausse" if rn_last > 0 else "activité stable"))
        cards_persp.append({"pastille": pastille(rn_status), "title": "Activité rénovation (second œuvre)",
                            "value": f"{rn_last:+.0f}", "sub": f"solde d'opinion INSEE — {rn_word}",
                            "level": ""})
    if f["prochain_jalon"]:
        j = f["prochain_jalon"]
        cards_persp.append({"pastille": pastille(None), "title": "Prochaine échéance aides",
                            "value": mois_annee(j["date"]),
                            "sub": j["libelle"], "level": ""})

    return [
        {"cle": "aujourdhui", "title": "Aujourd'hui — ce qui se construit et se vend", "cards": cards_act,
         "links": [renvoi("Logement neuf", "/neuf"),
                   renvoi("Logement ancien", "/ancien")]},
        {"cle": "autorisations", "title": "Les autorisations — les permis délivrés, et ce qu'il en advient",
         "cards": cards_carnet,
         "links": [renvoi("Logement neuf", "/neuf")]},
        {"cle": "financement", "title": "Ce qui pilote la suite — conditions de financement", "cards": cards_fin,
         "links": [renvoi("Crédit et conjoncture", "/macro"),
                   renvoi("Logement ancien", "/ancien")]},
        {"cle": "perspective", "title": "Où va le marché" + (f" — {persp_verdict}" if persp_verdict else ""),
         "cards": cards_persp,
         "links": [renvoi("Prévision et scénarios", "/previsions"),
                   renvoi("Aides & dispositifs", "/actualites")]},
    ]


def phrase_contrefactuel(tr: dict, chantiers_12m: float) -> str:
    """Ce que les permis auraient donné au taux de transformation habituel.

    La carte est l'endroit où un contrefactuel a sa place — le lecteur descendu jusque-là a
    le temps de le lire comme tel — à deux conditions : que la fenêtre de référence soit
    NOMMÉE, et que le nombre soit arrondi à la précision qu'il a vraiment (±18 000 à un
    écart-type du taux, donc le millier au mieux).

    Le SENS doit aussi sauter aux yeux. La formulation d'origine — « les permis donneraient
    321 k chantiers, soit 28 000 de PLUS qu'aujourd'hui » — se lisait comme une bonne
    nouvelle : l'œil accroche « de plus » et comprend croissance, alors que le fait est un
    MANQUE causé par un taux de conversion dégradé. Le signe arithmétique et le signe
    ressenti doivent pointer dans le même sens (tests/test_redaction.py).
    """
    manque = "manquent à l'appel" if tr["ecart"] > 0 else "de plus"
    return (f"au taux des années 2010, les permis des 12 derniers mois auraient "
            f"donné {abrege(tr['implied'])} chantiers au lieu de "
            f"{abrege(chantiers_12m)} — environ "
            f"{milliers(arrondi_millier(abs(tr['ecart'])))} {manque}")


def _cartes_perspective(f: dict):
    """La première carte du bloc porte la PRÉVISION DU SITE, pas la cible d'un tiers.

    Le bloc affichait « ventes 12 m vs cible BPCE 2026 » : le même 954 k que la carte
    d'activité, en vert parce qu'il dépasse la cible d'une banque, à un écran de la même
    valeur en orange. Un seul nombre, deux jugements. Le site A une prévision, backtestée
    et publiée sur « Le modèle face au réel » : ne pas la montrer ici revenait à garder son
    seul actif prospectif hors de sa porte d'entrée.

    Repli si le modèle n'est pas calibrable (macro incomplète) : la comparaison BPCE, qui
    ne dépend que de la série publiée. Le bloc ne reste jamais vide.
    """
    verdict = f["verdict"]
    cards = []
    if verdict:
        v_status = {"hausse": "up", "stable": "flat", "baisse": "down"}[verdict["direction"]]
        rel = verdict.get("reliability") or {}
        bits = [f"{pct(verdict['change_pct'])} vs les 12 derniers mois",
                f"fourchette {abrege(verdict['lo'])} – {abrege(verdict['hi'])}"]
        if par_les_indicateurs(verdict):
            bits.insert(1, par_les_indicateurs(verdict))
        if rel.get("direction") is not None:
            bits.append(f"sens juste {rel['direction'] * 100:.0f} % du temps à cet horizon "
                        f"(sur {rel['n']} prévisions passées)")
        # Construit depuis les CHAMPS du verdict, jamais par découpe de sa phrase :
        # `sentence` est destinée à être lue, sa forme peut changer.
        # Le titre NOMME la série projetée : sans elle, un lecteur du bâtiment y lit « le
        # marché », donc le sien, alors que le modèle ne projette QUE les ventes de
        # logements anciens. Il n'existe pas de projection des mises en chantier sur ce
        # site, et c'est délibéré (le lien permis → chantiers a été mesuré puis réfuté).
        ampleur = f"{abs(verdict['change_pct']):.0f} %".replace(".", ",")
        persp_verdict = {
            "hausse": f"ventes anciennes en hausse d'environ {ampleur} d'ici {verdict['target_month']}",
            "baisse": f"ventes anciennes en recul d'environ {ampleur} d'ici {verdict['target_month']}",
            "stable": f"ventes anciennes à peu près stables d'ici {verdict['target_month']}",
        }[verdict["direction"]]
        cards.append({
            "pastille": pastille(v_status),
            "title": f"Ventes anciennes sur 12 mois, prévues pour {verdict['target_month']}",
            "value": abrege(verdict["predicted"]),
            "sub": " · ".join(bits),
            "level": "prévision du modèle du site, ajustée sur les taux, les intentions "
                     "d'achat et le chômage — voir « Le modèle face au réel » pour ses erreurs"})
        return cards, persp_verdict

    last_tx = f["tx12_dernier"]
    gap = (None if last_tx is None
           else (last_tx - BPCE_TX_ANCIEN_2026) / BPCE_TX_ANCIEN_2026 * 100.0)
    if gap is None:
        cards.append({"pastille": pastille(None), "title": "Ventes anciennes sur 12 mois, face à la cible BPCE 2026",
                      "value": "—", "sub": "", "level": ""})
        return cards, ""
    persp_verdict = ("marché au-dessus de la cible BPCE 2026" if gap > 3
                     else ("marché aligné sur la cible BPCE 2026" if gap >= -3
                           else "marché sous la cible BPCE 2026"))
    cards.append({
        "pastille": pastille("up" if gap > 3 else ("flat" if gap > -3 else "down")),
        "title": "Ventes anciennes sur 12 mois, face à la cible BPCE 2026", "value": abrege(last_tx),
        "sub": pct(gap) + (" au-dessus de la cible BPCE 2026 (890 k)" if gap >= 0
                           else " sous la cible BPCE 2026 (890 k)"),
        "level": "modèle non calibrable à cette publication — repli sur la cible BPCE"})
    return cards, persp_verdict


COMMENT_LIRE = (
    "+ vent favorable à l'activité · = stable ou signaux partagés · − vent contraire. Pour "
    "les taux et l'accessibilité, + signifie des conditions qui s'améliorent (taux en "
    "baisse), pas une valeur qui monte. Sur les variations, la flèche dit le sens du "
    "chiffre et la couleur son effet : un taux qui monte s'affiche ▲ en brique.\n\n"
    "Les blocs vont du présent vers l'avenir : ce qui se construit et se vend aujourd'hui, "
    "puis ce qui est déjà autorisé, puis les conditions de crédit, qui pilotent la "
    "prévision, et enfin la prévision elle-même.\n\n"
    "Chaque carte porte deux lignes. La première dit si le rythme tourne : sur les 3 "
    "derniers mois comparés aux 3 précédents pour les permis et les mises en chantier, "
    "publiés corrigés des variations saisonnières ; sur douze mois pour les ventes "
    "anciennes, trop heurtées d'un mois sur l'autre, avec la date depuis laquelle leur "
    "niveau ne bouge plus. La seconde situe le NIVEAU : l'écart à la moyenne 2010-2019, une "
    "décennie de marché ordinaire, sans la bulle de crédit de 2004-2007 ni l'après-2020. "
    "Une pente ne dit rien de l'altitude : un marché qui progresse vite depuis un creux "
    "profond reste un petit marché.\n\n"
    "Le pilier « Neuf » ne fait pas la moyenne des permis et des chantiers : quand les deux "
    "divergent, la pastille le dit.\n\n"
    "Le bloc « Où va le marché » publie la prévision du site à six mois, avec sa fourchette "
    "et la part de fois où le sens annoncé s'est avéré juste ; ses erreurs passées sont sur "
    "« Le modèle face au réel ». Chiffres nationaux.")
