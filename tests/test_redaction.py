"""La rédaction de la Synthèse, testée sur des FAITS FABRIQUÉS — sans entrepôt ni données.

C'est ce que la séparation `faits()` / `rediger()` de `web/export/page_synthese.py` rend
possible : `rediger()` ne lit aucune donnée, donc on peut lui présenter les cas qui ne se
produisent pas d'eux-mêmes dans la série du moment (un écart qui change de signe, un
modèle non calibrable, une variation qui s'arrondit à zéro) et vérifier ce qu'il en écrit.

Les règles verrouillées ici sont des règles de SENS, qu'aucun test sur les JSON publiés ne
peut attraper tant que la donnée courante ne les met pas à l'épreuve.
"""
import pathlib
import re
import sys

import pandas as pd

RACINE = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "web" / "export"))
sys.path.insert(0, str(RACINE))

import commun                                                           # noqa: E402
import page_synthese as ps                                              # noqa: E402


def _kpi(courant, annuel):
    return {"current_val": courant // 12, "current_12m": courant, "yoy_12m_pct": annuel,
            "yoy_monthly_pct": 0.0, "trend": "Stable"}


def _head(v, annuel=False):
    if annuel:
        return {"value": v, "key": "roll12_yoy", "window": "sur 12 mois vs les 12 précédents"}
    return {"value": v, "key": "last3_seq", "window": "sur 3 mois vs les 3 précédents"}


def _niveau(ecart, rang):
    return {"level": 0.0, "gap_pct": ecart, "rank_pct": rang, "below": ecart < 0,
            "ref_label": "2010-19", "since_year": 2000}


def _faits(**maj):
    """Un jeu de faits complet et plausible ; chaque test ne change que ce qu'il éprouve."""
    f = {
        "kpi": {"permis": _kpi(370_673, 5.8), "mises": _kpi(296_131, 17.9),
                "tx": _kpi(956_000, 4.3)},
        "momentum": {"permis": _head(-3.6), "mises": _head(-0.5), "tx": _head(4.3, True)},
        "pilier_neuf": {"status": "flat", "kind": "amont_repli", "amont": "down",
                        "aval": "flat", "word": "permis en recul"},
        "plateau_tx": {"months": 7, "since": pd.Timestamp("2025-12-01"), "level": 956_000,
                       "haut": 956_000, "haut_date": pd.Timestamp("2026-07-01"), "recul_pct": 0.0},
        "tx_6m": 3.0,
        "niveau": {"permis": _niveau(-18.0, 9.0), "mises": _niveau(-23.0, 10.0),
                   "tx": _niveau(17.0, 74.0)},
        "individuel_pur": {"seq": 8.3, "annuel": 22.8},
        "stock": {"encours": 124_027.0, "mois": 22.0, "moy_mois": 15.0, "ecart_pct": 53.0,
                  "seq": 1.6, "since": 2017, "status": "down"},
        "transformation": {"now": 79.9, "moy": 85.3, "implied": 316_000.0,
                           "ecart": 20_000.0, "ref_label": "2010-19"},
        "ecln": {"dernier": 16_112.0, "seq": -4.8, "tendance": -4.3},
        "taux": {"now": 3.18, "sur_un_an": 0.2},
        "bls": -12.0,
        "accessibilite": {"now": 73.0, "sur_un_an": -1.4},
        "verdict": {"direction": "baisse", "change_pct": -7.8, "target_month": "mars 2027",
                    "predicted": 882_000, "lo": 798_000, "hi": 959_000,
                    "reliability": {"direction": 0.75, "n": 203}},
        "tx12_dernier": 956_000.0,
        "renovation": {"now": -14.0, "delta": -2.0},
        "prochain_jalon": {"date": "2026-12-01", "libelle": "Citizens Energy Package"},
        "fraicheur": {"sitadel": pd.Timestamp("2026-07-01"),
                      "igedd": pd.Timestamp("2026-07-01"),
                      "ecln": pd.Timestamp("2026-04-01")},
        "graphique": {},
    }
    f.update(maj)
    return f


def _carte(texte, titre):
    return next(c for b in texte["blocks"] for c in b["cards"] if c["title"] == titre)


def _tout_le_texte(texte):
    morceaux = list(texte["takeaways"]) + list(texte["freshness"])
    for b in texte["blocks"]:
        morceaux.append(b["title"])
        for c in b["cards"]:
            morceaux += [c.get("value", ""), c.get("sub", ""), c.get("level", "")]
    morceaux += [p["word"] for p in texte["pillars"]]
    return "\n".join(morceaux)


_TR = "Chantiers rapportés aux permis, sur 12 mois"


def test_un_manque_se_dit_comme_un_manque():
    """Le signe arithmétique et le signe RESSENTI pointent dans le même sens.

    Quand le taux de transformation est dégradé, les permis auraient dû donner PLUS de
    chantiers qu'il n'y en a : c'est un manque, et la phrase doit le dire comme tel. La
    première version écrivait « soit 28 000 de plus qu'aujourd'hui » — exact, et lu comme
    une bonne nouvelle.
    """
    ligne = _carte(ps.rediger(_faits()), _TR)["level"]
    assert "manquent à l'appel" in ligne and "au lieu de" in ligne
    assert "de plus" not in ligne


def test_un_surplus_ne_se_dit_pas_comme_un_manque():
    """Contre-épreuve : sans elle, le test précédent passerait même si la phrase disait
    « manquent à l'appel » quel que soit le signe."""
    tr = {"now": 90.0, "moy": 85.3, "implied": 280_000.0, "ecart": -16_000.0,
          "ref_label": "2010-19"}
    ligne = _carte(ps.rediger(_faits(transformation=tr)), _TR)["level"]
    assert "manquent à l'appel" not in ligne
    assert "de plus" in ligne


def test_le_contrefactuel_est_arrondi_au_millier():
    """Précision réelle d'un écart dérivé d'un taux dont l'écart-type vaut ~5 points."""
    tr = {"now": 79.9, "moy": 85.3, "implied": 316_000.0, "ecart": 19_734.0,
          "ref_label": "2010-19"}
    ligne = _carte(ps.rediger(_faits(transformation=tr)), _TR)["level"]
    assert "environ 20 000" in ligne and "19 734" not in ligne


def test_la_page_tient_sans_modele():
    """Modèle non calibrable : le bloc « Où va le marché » retombe sur la cible BPCE au
    lieu de rester vide, et aucune puce n'invente de projection."""
    texte = ps.rediger(_faits(verdict=None))
    bloc = texte["blocks"][-1]
    assert bloc["cards"], "le bloc de perspective ne doit jamais être vide"
    assert "BPCE" in bloc["title"]
    assert "projetées" not in texte["takeaways"][-1]


def test_une_serie_absente_donne_un_tiret_pas_une_erreur():
    texte = ps.rediger(_faits(taux=None, bls=None, accessibilite=None, stock=None,
                              ecln=None, renovation=None, prochain_jalon=None))
    assert _carte(texte, "Taux de crédit habitat (toutes durées)")["value"] == "—"
    assert _carte(texte, "Demande de crédit (banques)")["value"] == "—"
    assert "None" not in _tout_le_texte(texte)


# --- Typographie des variations ----------------------------------------------------------
# La Synthèse publiait « -3,6% » et « 17 % » dans la même puce, et « sur un an : -0,0 pt »
# sur la carte d'accessibilité. Les deux règles vivent dans commun._variation ; ces tests
# les éprouvent sur la page entière, là où un nouveau format écrit à la main les
# contournerait.
def test_une_variation_nulle_n_a_pas_de_signe():
    assert commun.pct(-0.03) == "0,0 %" and commun.pct(0.04) == "0,0 %"
    assert commun.pt(-0.049) == "0,0 pt"
    texte = ps.rediger(_faits(accessibilite={"now": 73.0, "sur_un_an": -0.03},
                              taux={"now": 3.18, "sur_un_an": 0.02}))
    assert not re.search(r"[+\-−]0,0\b", _tout_le_texte(texte))


def test_le_signe_pourcent_est_toujours_precede_d_une_espace():
    assert commun.pct(4.26) == "+4,3 %" and commun.pct(-3.6) == "-3,6 %"
    texte = _tout_le_texte(ps.rediger(_faits()))
    colles = re.findall(r"\d%", texte)
    assert not colles, f"« % » collé au nombre : {colles}"


# --- Le résumé de l'accueil et la fraîcheur en clair -----------------------------------

def test_le_resume_de_l_accueil_parle_sans_jargon():
    """La phrase que l'accueil place sous son titre : ni « amont », ni sigle de source."""
    resume = ps.rediger(_faits())["resume"]
    assert resume.startswith("Aujourd'hui, ")
    assert "plafonnent depuis 7 mois" in resume
    assert "les permis de construire reculent" in resume
    assert "amont" not in resume and "SIT@DEL" not in resume


def test_un_taux_qui_monte_se_dit_un_credit_qui_rencherit():
    """Le signe du taux et le sens ressenti pointent dans le même sens : +0,2 pt est un
    crédit plus cher, pastille comprise ; contre-épreuve avec un taux qui baisse."""
    texte = ps.rediger(_faits())
    assert "le crédit renchérit (3,18 %, +0,2 pt sur un an)" in texte["resume"]
    assert next(p for p in texte["pillars"] if p["key"] == "fin")["word"] == "plus cher"
    baisse = ps.rediger(_faits(taux={"now": 2.9, "sur_un_an": -0.4}))
    assert "moins cher" in baisse["resume"]
    assert next(p for p in baisse["pillars"] if p["key"] == "fin")["word"] == "moins cher"


def test_la_fraicheur_nomme_ce_que_la_source_compte():
    texte = ps.rediger(_faits())
    assert texte["freshness"] == ["permis et mises en chantier : juillet 2026",
                                  "ventes de logements anciens : juillet 2026",
                                  "commercialisation du neuf : 2e trimestre 2026"]
    assert texte["dernier_mois"] == "juillet 2026"


def test_aucune_famille_de_produits_n_est_nommee():
    """Les puces parlent à toute la filière : pas de « (fermetures & menuiseries) » ni de
    « (sécurité & domotique) », restes de l'ancien jeu de ventes synthétique. Éprouvé sur
    les branches que la donnée du moment n'active pas (permis qui repartent, modèle non
    calibrable, transactions en hausse ou en baisse)."""
    reprise = {"status": "flat", "kind": "amont_reprise", "amont": "up", "aval": "flat",
               "word": "permis en reprise"}
    cas = [_faits(pilier_neuf=reprise)]
    for annuel in (12.0, -12.0):
        cas.append(_faits(verdict=None, plateau_tx=None,
                          momentum={"permis": _head(-3.6), "mises": _head(-0.5),
                                    "tx": _head(annuel, True)}))
    for f in cas:
        texte = _tout_le_texte(ps.rediger(f))
        for mot in ("fermetures", "menuiseries", "sécurité", "domotique"):
            assert mot not in texte, mot


def test_ancien_ne_dit_pas_reprise_quand_la_hausse_annuelle_est_un_effet_de_base():
    """Octobre 2026 : +1,3 % sur un an, mais cumul à −0,1 % sur six mois et sous son haut."""
    plateau = {"months": 11, "since": pd.Timestamp("2025-11-01"), "level": 947_000,
               "haut": 959_000, "haut_date": pd.Timestamp("2026-07-01"), "recul_pct": -1.25}
    r = ps.rediger(_faits(momentum={**_faits()["momentum"], "tx": _head(1.3, True)},
                          plateau_tx=plateau, tx_6m=-0.1))
    anc = next(p for p in r["pillars"] if p["key"] == "ancien")
    assert anc["status"] == "flat" and "plateau" in anc["word"] and "recul" in anc["word"]
    assert "progressent" not in r["resume"] and "juillet 2026" in r["resume"]
    # sans plateau détecté, un taux annuel non confirmé ne fait pas « reprise » non plus
    r2 = ps.rediger(_faits(momentum={**_faits()["momentum"], "tx": _head(1.3, True)},
                           plateau_tx=None, tx_6m=-0.1))
    assert next(p for p in r2["pillars"] if p["key"] == "ancien")["status"] == "flat"
    # confirmé : « reprise » reste possible
    r3 = ps.rediger(_faits(momentum={**_faits()["momentum"], "tx": _head(5.0, True)},
                           plateau_tx=None, tx_6m=3.0))
    assert next(p for p in r3["pillars"] if p["key"] == "ancien")["status"] == "up"


def test_resume_nomme_la_projection_quand_elle_contredit_le_present():
    r = ps.rediger(_faits(plateau_tx=None, tx_6m=3.0,
                          momentum={**_faits()["momentum"], "tx": _head(5.0, True)}))
    assert "Le modèle prévoit pourtant un repli d'ici mars 2027." in r["resume"]
    r = ps.rediger(_faits(verdict=None))
    assert "pourtant" not in r["resume"]


# ---------------- Marchés finaux, signal du mois, mix, horizons (2026-12-11) ----------------
def _credit(projete, now=3.23):
    return {"now": now, "sur_un_an": 0.2, "oat": 4.89, "oat_sur_un_an": 1.45, "ecart": -1.66,
            "ecart_moyen": 0.6, "ecart_plus_bas_avant": None, "ecart_depuis": 2003, "lag": 7,
            "projete": projete, "projete_date": pd.Timestamp("2027-05-01"),
            "premier_mois": pd.Timestamp("2026-11-01"), "courbe": None}


def _verdict_lag(**maj):
    v = {"direction": "baisse", "change_pct": -6.5, "target_month": "juin 2027",
         "target_date": "2027-06-01", "horizon": 8, "predicted": 885_000, "lo": 805_000,
         "hi": 961_000, "reliability": {"direction": 0.75, "n": 206},
         "pourquoi": {"entrees": [{"cle": "kr", "lag": 10}]}}
    v.update(maj)
    return v


def test_signal_credit_se_tait_sous_le_seuil():
    """Un bandeau qui parle chaque mois ne signale plus rien : sous 0,3 pt d'écart entre le
    crédit projeté et le crédit observé, pas de signal."""
    assert ps.rediger(_faits(credit_engage=_credit(3.40)))["signal"] is None
    assert ps.rediger(_faits())["signal"] is None          # faits sans la clé : pas d'erreur


def test_signal_credit_dit_le_sens_et_le_mois_de_l_effet():
    s = ps.rediger(_faits(credit_engage=_credit(4.15), verdict=_verdict_lag()))["signal"]
    assert s["status"] == "down" and "renchérir" in s["titre"] and "4,15 %" in s["titre"]
    # Premier mois projeté (novembre 2026) + 10 mois de décalage : septembre 2027, après
    # le mois visé par la prévision, et la phrase le dit.
    assert "septembre 2027" in s["texte"] and "après le mois visé" in s["texte"]
    baisse = ps.rediger(_faits(credit_engage=_credit(2.70), verdict=_verdict_lag()))["signal"]
    assert baisse["status"] == "up" and "baisser" in baisse["titre"]


def test_signal_credit_un_chemin_plus_rapide_que_le_record_ne_date_pas():
    rapide = {**_credit(4.15), "oat_date": pd.Timestamp("2026-11-01"), "vitesse_projetee": 0.66,
              "vitesse_max": 0.36, "date_incertaine": True}
    s = ps.rediger(_faits(credit_engage=rapide, verdict=_verdict_lag()))["signal"]
    assert "au plus tôt en mai 2027" in s["titre"] and s["date_incertaine"] is True
    assert "0,7 pt en deux mois" in s["texte"] and "0,4 pt depuis 2003" in s["texte"]
    assert "en novembre 2026 (+1,4 pt" in s["texte"] or "en novembre 2026 (+1,5 pt" in s["texte"]
    lent = ps.rediger(_faits(credit_engage=_credit(4.15), verdict=_verdict_lag()))["signal"]
    assert "au plus tôt" not in lent["titre"] and "Retenez" not in lent["texte"]


def test_mix_accorde_et_porte_le_sens_par_le_mot():
    mix = [{"type": "Maison Individuelle Pure", "gap_pct": -43.3, "ref_label": "2010-19", "m2_par_logement": 113},
           {"type": "Logement en Résidence", "gap_pct": 78.5, "ref_label": "2010-19", "m2_par_logement": 48},
           {"type": "Logement Collectif", "gap_pct": -16.1, "ref_label": "2010-19", "m2_par_logement": 63}]
    m = ps.rediger(_faits(mix=mix))["mix"]
    assert m["phrase"].startswith("La maison individuelle pure (113 m² par logement, le plus grand) est 43 % sous sa normale")
    assert "les résidences gérées (48 m² par logement) sont 78 % au-dessus de leur normale" in m["phrase"]
    assert not re.search(r"[-−]\d", m["phrase"])        # le sens est dit, jamais signé
    assert [l["gap_pct"] for l in m["lignes"]] == sorted(l["gap_pct"] for l in m["lignes"])


def test_horizons_nomment_les_mois_et_placent_le_verdict():
    h = {"blocs": [{"bloc": "1-3", "skill_pct": -50.0}, {"bloc": "4-6", "skill_pct": 1.5},
                   {"bloc": "7-12", "skill_pct": 27.8}, {"bloc": "13-18", "skill_pct": 40.1}],
         "premier_mois": pd.Timestamp("2026-11-01"),
         "informatif_jusqu_a": pd.Timestamp("2027-08-01"), "dernier_observe": 947_000.0}
    r = ps.rediger(_faits(horizons=h, verdict=_verdict_lag(), credit_engage=_credit(4.15)))["horizons"]
    p = r["plages"]
    assert [x["titre"] for x in p] == ["Jusqu'à avril 2027", "De mai 2027 à octobre 2027",
                                       "De novembre 2027 à avril 2028"]
    assert "moins bien à un ou trois mois" in p[0]["texte"]          # la naïve y gagne
    assert "885 k" in p[1]["texte"] and "après août 2027" in p[1]["texte"].lower()
    assert "4,15 %" in p[2]["texte"]       # l'effet du crédit (mai 2027 + 10 mois) tombe ici
    assert r["depuis"] == "octobre 2026"
