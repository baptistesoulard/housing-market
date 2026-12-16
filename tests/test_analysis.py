

# ------------------------------------------------- statut confirmé sur deux mois
def test_etat_confirme_ne_bascule_pas_sur_un_seul_mois():
    import analysis as ana
    assert ana.etat_confirme([0, 0, 5, 0, 0]) == "flat"        # un pic isolé : on ne bouge pas
    assert ana.etat_confirme([0, 0, 5, 6]) == "up"             # deux mois de suite : on bascule
    assert ana.etat_confirme([5, 6, 0, 0, 0]) == "flat"


def test_etat_confirme_un_retour_isole_ne_defait_pas_l_etat():
    import analysis as ana
    assert ana.etat_confirme([5, 6, 7, 0, 8]) == "up"
    assert ana.etat_confirme([5, 6, 7, 0, -3, -4]) == "down"   # up -> down, confirmé


def test_etat_confirme_sans_donnee_est_stable():
    import analysis as ana
    assert ana.etat_confirme([]) == "flat"


def test_momentum_porte_le_statut_confirme_et_le_pilier_le_prefere():
    import analysis as ana
    # Le dernier chiffre seul dirait « up » (+10), le statut confirmé dit encore « flat ».
    pilier = ana.pillar_neuf({"last3_seq": 10.0, "status_seq": "flat"},
                             {"last3_seq": 10.0, "status_seq": "flat"})
    assert pilier["status"] == "flat"
    # Sans statut confirmé (faits fabriqués d'anciens tests), on lit le dernier chiffre.
    assert ana.pillar_neuf({"last3_seq": 10.0}, {"last3_seq": 10.0})["status"] == "up"


def test_headline_momentum_seq_expose_le_statut():
    import analysis as ana
    h = ana.headline_momentum({"last3_seq": 1.0, "status_seq": "up"}, ana.ADJUSTED_SEQUENTIAL)
    assert h["status"] == "up"
