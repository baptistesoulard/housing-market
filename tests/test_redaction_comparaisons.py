"""Les phrases « Baromètre face aux autres » (`redaction_comparaisons`), sur des faits fabriqués,
et l'arithmétique publiée dans comparaisons.json : un lecteur doit pouvoir la refaire."""
import json
import sys
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "web" / "export"))

import redaction_comparaisons as R  # noqa: E402

DATA = RACINE / "web" / "observable" / "src" / "data"
NB = "\u00a0"


def test_le_titre_de_l_ancien_couvre_les_deux_chemins():
    assert R.titre_ancien(-8.1, -17.2, "avril 2028") == \
        f"Les ventes reculent, de 8 à 17{NB}% d'ici avril 2028 selon le crédit."
    assert R.titre_ancien(-8.1, None, "avril 2028") == f"Les ventes reculent de 8{NB}% d'ici avril 2028."
    assert R.titre_ancien(3, -5, "avril 2028") == \
        f"Les ventes iraient de −5{NB}% à +3{NB}% d'ici avril 2028 selon le crédit."
    assert "stables" in R.titre_ancien(0.2, None, "avril 2028")


def test_le_titre_de_la_prevision_ne_parle_du_credit_que_s_il_change_quelque_chose():
    assert R.titre_prevision(-8.1, "fin 2027", -9.6) == (
        f"Les ventes anciennes devraient reculer de 8{NB}à{NB}10{NB}% d'ici fin 2027, selon le taux du crédit.")
    for oat in (None, -8.3):
        assert R.titre_prevision(-8.1, "fin 2027", oat) == \
            f"Les ventes anciennes devraient reculer de 8{NB}% d'ici fin 2027."
    assert f"iraient de −3{NB}% à +4{NB}% d'ici" in R.titre_prevision(4, "fin 2027", -3)
    assert "rester stables d'ici fin 2027." in R.titre_prevision(0.3, "fin 2027", None)
    assert f"rester stables ou reculer de 2{NB}% d'ici" in R.titre_prevision(0.3, "fin 2027", -2)


def test_les_deux_chemins_de_credit_en_un_chiffre():
    assert R.couple(-8.1, -9.6) == f"−8 à −10{NB}%"
    assert R.couple(-8.1, None) == R.couple(-8.1, -8.4) == f"−8{NB}%"
    assert R.couple(4, -3) == f"−3 à +4{NB}%"
    assert R.couple(0.2, -2) == f"0 à −2{NB}%"


def test_le_sens_annonce_dit_ce_qu_il_vaut():
    """« Probable, pas acquis » seulement si la fourchette contient le niveau d'aujourd'hui, et
    un taux de bon sens s'arrondit vers le bas."""
    b = {"pct": -8.1, "pct_oat": -9.6, "lo": 770_000, "hi": 960_000, "sens": 0.79}
    t = R.sous_titre_prevision(947_000, b)
    assert "Le recul est probable, pas acquis" in t and "le bon sens 7 fois sur 10" in t
    assert "pas acquis" not in R.sous_titre_prevision(980_000, b)
    assert "bon sens" not in R.sous_titre_prevision(947_000, {**b, "pct_oat": 2.0})
    assert "La hausse est probable, pas acquise" in R.sous_titre_prevision(
        900_000, {**b, "pct": 4, "pct_oat": 3})


def test_le_titre_des_chantiers_dit_l_accord_comme_le_desaccord():
    assert R.titre_chantiers(2.5, "FFB", -10.1) == \
        f"Les chantiers{NB}: le Baromètre voit un palier, la FFB une rechute."
    assert "voient tous deux" in R.titre_chantiers(-9, "FFB", -10)
    assert "FFB" not in R.titre_chantiers(5, None, None)


def test_le_titre_de_la_page_situe_le_barometre():
    rep = [{"court": "SAFTI", "lo": 900_000}, {"court": "BPCE", "lo": 840_000}]
    assert R.titre_comparees(2027, (328, 275), "FFB", 871_000, rep) == (
        "Pour 2027, le Baromètre est entre BPCE et SAFTI sur les ventes anciennes, et plus haut "
        "que la FFB sur les chantiers.")
    assert "plus bas que BPCE et SAFTI" in R.titre_comparees(2027, None, "FFB", 800_000, rep)
    assert "au même niveau que la FFB" in R.titre_comparees(2027, (277, 275), "FFB", None, [])


def test_l_hypothese_de_credit_de_chacun_se_dit():
    rep = [{"court": "BPCE", "lo": 840_000, "hi": 840_000, "annee": 2027, "hypothese": "crédit à 3,8 %"},
           {"court": "SAFTI", "lo": 900_000, "hi": 900_000, "annee": 2027}]
    t = R.texte_ancien("3,23 %", rep, 861_000)
    assert "BPCE suppose un crédit à 3,8" in t and "entre les deux" in t
    assert "sous ces chiffres" in R.texte_ancien("3,23 %", rep, 800_000)
    assert "OAT" not in R.texte_ancien("3,23 %", rep, None)


def test_un_cumul_peut_tenir_quand_les_mois_ralentissent():
    t = R.phrase_mensuel(28_900, 26_900, "3e trimestre 2026", "3e trimestre 2027", True)
    assert "ralentit déjà" in t and "en remplacent de plus faibles" in t
    assert "remplacent" not in R.phrase_mensuel(28_900, 26_900, "a", "b", False)
    assert "accélère" in R.phrase_mensuel(26_900, 28_900, "a", "b", True)
    assert "tient" in R.phrase_mensuel(28_900, 28_800, "a", "b", True)


def test_la_phrase_de_la_fiche_oppose_seulement_ce_qui_s_oppose():
    assert ", mais le crédit devrait peser" in R.phrase_fiche("les chantiers repartent", "up", "septembre 2027", -9, "x")
    assert ", et le crédit devrait peser" in R.phrase_fiche("les chantiers reculent", "down", "septembre 2027", -9, "x")
    assert R.phrase_fiche("les chantiers repartent", "up", None, None, "repli") == "repli"
    assert "d'août" in R.phrase_fiche("les chantiers repartent", "up", "août 2027", -9, "x")


def test_l_accueil_dit_l_hypothese_de_credit_avant_les_niveaux():
    b = {"v": 870_128, "pct": -8.1, "v_oat": 855_950, "pct_oat": -9.6, "lo": 770_000, "hi": 960_000,
         "sens": 0.8, "label": "fin 2027"}
    t = R.phrase_accueil_ancien(947_000, b, "3,23 %")
    # Deux chemins : le titre donne le scénario, la phrase reste sur lui.
    assert t.startswith(f"856{NB}000 ventes sur douze mois, contre 947{NB}000 aujourd'hui.")
    assert f"de 770{NB}000 à 960{NB}000, huit fois sur dix.</strong>" in t
    assert "<strong>À crédit inchangé, l'incertitude" in t  # la fourchette n'est pas celle des 856 000
    for seul in ({**b, "v_oat": None, "pct_oat": None}, {**b, "v_oat": 869_000, "pct_oat": -8.2}):
        t1 = R.phrase_accueil_ancien(947_000, seul, "3 %")
        assert t1.startswith(f"Le modèle du site{NB}: 870{NB}000") and "<strong>L'incertitude" in t1
        assert " ou " not in R.fiche_ancien(seul)
    assert R.fiche_ancien(b).startswith(f"−8 à −10{NB}% d'ici fin 2027, soit 870{NB}000 ou 856{NB}000")


def test_l_accueil_du_neuf_dit_l_echeance_et_la_fourchette():
    t = R.phrase_accueil_neuf(320_000, 328_000, "décembre 2027", 280_000, 370_000)
    assert t.startswith(f"De 320{NB}000 à 328{NB}000 sur douze mois d'ici fin 2027.")
    assert "Huit fois sur dix" in t and "FFB" not in t
    assert "d'ici septembre 2027" in R.phrase_accueil_neuf(320_000, 328_000, "septembre 2027")


def test_les_cases_de_l_accueil():
    assert R.phrase_prix(-1.0, -1.2, -6.4, "4e trimestre 2022") == (
        f"Appartements −1,0{NB}%, maisons −1,2{NB}%. 6,4{NB}% sous le sommet du 4e trimestre 2022.")
    assert R.phrase_prix(None, None, 0, "x") == "Au plus haut de la série."
    assert R.phrase_case("15 % sous la normale", None, None, None) == f"15{NB}% sous la normale."


def test_les_trois_blocs_du_neuf_suivent_les_faits():
    f, v = {"v": 328_000, "label": "fin septembre 2027"}, {"v": 334_000, "label": "fin juin 2027"}
    m = {"depart": 28_900, "fin": 26_900, "trim_depart": "a", "trim_fin": "b"}
    e = {"modele": 5.5, "naive": 8.5}
    a, b, c = R.blocs_neuf(f, v, 322_000, m, e, 2.7, {"court": "FFB", "lo": 275_000})
    assert a["titre"].startswith("Un palier") and "ramènerait" in a["texte"]
    assert b["titre"] == "Le rythme ralentit déjà" and "FFB" in c["texte"]
    a, b, c = R.blocs_neuf(f, f, 340_000, {**m, "fin": 28_900}, e, 9, None)
    assert a["titre"].startswith("Une hausse") and "porterait" in a["texte"]
    assert b["titre"] == "Le rythme tient" and c["vers"] == "#fiabilite-neuf"


def test_le_risque_apres_l_echeance_ne_se_dit_que_s_il_existe():
    assert R.risque_apres("2027", "septembre 2027", 860_000, -9, "avril 2028", -8.1) is None
    t = R.risque_apres("2027", "septembre 2027", 785_700, -17, "avril 2028", -8.1)
    assert "tomberaient" in t and "en avril 2028" in t


# ------------------------------------------------------------------ le fichier publié
@pytest.fixture(scope="module")
def comp():
    return json.loads((DATA / "comparaisons.json").read_text(encoding="utf-8"))


def test_l_ecart_avec_la_ffb_s_additionne(comp):
    """Les deux parts affichées, arrondies au millier, font le total affiché."""
    e = (comp.get("chantiers") or {}).get("ecart")
    if not e:
        pytest.skip("pas de repère FFB comparable")
    mille = lambda v: round(v / 1000)
    assert mille(e["depart"]) + mille(e["trajectoire"]) == mille(e["total"])
    c = comp["chantiers"]
    assert mille(c["fin"]["v"]) - mille(c["reperes"][0]["lo"]) == mille(e["total"])


def test_le_meme_horizon_partout(comp):
    """Le titre de l'accueil, de la Synthèse, de Prévision et la fiche visent la même échéance."""
    a, c = comp["ancien"], comp["chantiers"]
    assert a["bout"]["date"] >= a["cible"]["date"]
    for t in (a["titre_carte"], a["titre_page"]):
        assert a["bout"]["label"] in t and a["fin"]["mois"] not in t
    ancien = next(x for x in comp["fiche"]["lignes"] if x["nom"] == "Ancien")
    assert a["bout"]["label"] in ancien["ensuite"] and a["bout"]["couple"] in ancien["ensuite"]
    assert a["bout"]["date"] in {p["date"] for p in a["prevision"]}
    assert c["fin"]["date"] >= c["vise"]["date"]


def test_le_scenario_ne_porte_jamais_de_fourchette(comp):
    """Le crédit projeté n'entre pas dans la prévision centrale : le second chemin n'a pas été
    jugé sur le passé, une fourchette lui en donnerait l'air."""
    a = comp["ancien"]
    assert all(len(p) == 2 for p in a["scenario"])
    assert all(p["lo"] <= p["v"] <= p["hi"] for p in a["prevision"])


def test_aucune_phrase_publiee_ne_garde_un_trou(comp):
    def textes(x):
        if isinstance(x, str):
            yield x
        elif isinstance(x, dict):
            for v in x.values():
                yield from textes(v)
        elif isinstance(x, list):
            for v in x:
                yield from textes(v)
    for t in textes(comp):
        assert "None" not in t and "nan" not in t.split() and "-0" not in t.split(), t


def test_la_fiche_ne_retarde_pas_l_effet_du_credit():
    """Audit du 2026-12-22 : la fiche datait de septembre un effet déjà compté dès juin."""
    t = R.phrase_fiche("les chantiers repartent", "up", "septembre 2027", -9, "x", deja=-18_000)
    assert t.endswith("peser sur l'ancien, et davantage à partir de septembre 2027 s'il suit les taux de marché.")
    assert "davantage" not in R.phrase_fiche("les chantiers repartent", "up", "septembre 2027", -9, "x", deja=-1_000)
    assert "davantage" not in R.phrase_fiche("les chantiers repartent", "up", "septembre 2027", -9, "x", deja=9_000)


def test_le_scenario_ne_se_montre_que_face_a_un_credit_plus_cher(comp):
    for b in comp["comparables"]:
        assert b["notre_prevision"] and (b.get("hypothese") or b["notre_scenario"] is None)


def test_les_tuiles_disent_le_realise_puis_l_attendu():
    cadrans = {"ancien": {"valeur": "947 000", "phrase": "Au plateau, au-dessus de la normale. Suite."},
               "credit": {"valeur": "3,23 %", "phrase": "0,6 pt au-dessus : il freine l'activité."}}
    ancien = {"depart": {"mois": "octobre 2026"}, "bout": {"v": 870_000, "v_oat": 856_000, "pct": -8.1,
              "pct_oat": -9.6, "quand": "fin 2027"}, "credit": {"projete": "4,15 %", "quand": "en mai 2027"}}
    a, c = R.tuiles(cadrans, ancien, None, None)
    assert a["prevu_note"] == f"attendues fin 2027 (−8 à −10{NB}%)"
    assert a["prevu"] == f"856{NB}000 à 870{NB}000" and a["note"].startswith(f"856{NB}000 si le crédit")
    assert a["unite"] == "sur un an, à fin octobre" and a["contexte"] == "Au plateau, au-dessus de la normale."
    assert c["note"] == "Il freine l'activité"
