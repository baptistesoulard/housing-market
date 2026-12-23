"""Le Baromètre face aux autres prévisionnistes : les phrases (maquette du 2026-12-22, journal 05).

Comme `redaction_neuf`, ce module NE LIT AUCUNE DONNÉE : il reçoit des faits calculés par
`page_comparaisons` et rend des phrases (`tests/test_redaction_comparaisons.py`). Chaque phrase
suit les faits : une branche par situation, jamais la phrase du jour figée.
"""
from __future__ import annotations

_NBSP = "\u00a0"
_NOMBRES = {" %": _NBSP + "%", " :": _NBSP + ":", " ;": _NBSP + ";"}


def propre(texte: str) -> str:
    """Espaces insécables avant « % », « : » et « ; »."""
    for a, b in _NOMBRES.items():
        texte = texte.replace(a, b)
    return texte


def k(v: float, pas: int = 1000) -> str:
    """Un effectif arrondi (au millier, ou à la dizaine de milliers) : « 328 000 »."""
    return f"{int(round(v / pas)) * pas:,}".replace(",", _NBSP)


def fr(x: float, n: int = 0) -> str:
    return f"{abs(x):.{n}f}".replace(".", ",")


def signe(x: float, n: int = 0) -> str:
    """« −8 % », « +4 % », « 0 % » : signe typographique, jamais de zéro signé."""
    s = "" if round(x, n) == 0 else ("+" if x > 0 else "−")
    return f"{s}{fr(x, n)}{_NBSP}%"


def liste(noms: list[str]) -> str:
    return noms[0] if len(noms) == 1 else ", ".join(noms[:-1]) + " et " + noms[-1]


# ------------------------------------------------------------------- les ventes anciennes
def titre_ancien(pct_base: float, pct_oat: float | None, mois: str) -> str:
    """Le titre de la carte « ancien » : les deux chemins à l'échéance des titres (« fin 2027 »)."""
    a = round(pct_base)
    b = a if pct_oat is None else round(pct_oat)
    lo, hi = sorted((abs(a), abs(b)))
    if a == b:
        if a == 0:
            return propre(f"Les ventes resteraient stables d'ici {mois}.")
        return propre(f"Les ventes {'reculent' if a < 0 else 'progressent'} de {abs(a)} % d'ici {mois}.")
    if a <= 0 and b <= 0:
        return propre(f"Les ventes reculent, de {lo} à {hi} % d'ici {mois} selon le crédit.")
    if a >= 0 and b >= 0:
        return propre(f"Les ventes progressent, de {lo} à {hi} % d'ici {mois} selon le crédit.")
    return propre(f"Les ventes iraient de {signe(min(a, b))} à {signe(max(a, b))} d'ici {mois} "
                  "selon le crédit.")


def texte_ancien(credit: str, reperes: list[dict], oat_dec: float | None) -> str:
    """Pourquoi les autres diffèrent : l'hypothèse de crédit de chacun."""
    morceaux = []
    hyp = [f"{r['court']} suppose un {r['hypothese']}" for r in reperes if r.get("hypothese")]
    if hyp:
        morceaux.append(" ; ".join(hyp) + ".")
    morceaux.append(f"Notre prévision garde le crédit à {credit}.")
    if oat_dec is not None and reperes:
        lo, hi = min(r["lo"] for r in reperes), max(r["hi"] for r in reperes)
        annee = reperes[0]["annee"]
        ou = ("entre les deux" if lo <= oat_dec <= hi
              else "sous " + ("ces chiffres" if len(reperes) > 1 else "ce chiffre") if oat_dec < lo
              else "au-dessus de " + ("ces chiffres" if len(reperes) > 1 else "ce chiffre"))
        if lo != hi or oat_dec != lo:
            morceaux.append(f"S'il suivait les taux de marché, elle finirait {annee} vers {k(oat_dec)}, {ou}.")
    return propre(" ".join(morceaux))


def couple(pct: float, pct_oat: float | None) -> str:
    """Les deux chemins de crédit en un seul chiffre : « −8 à −10 % ». Un seul nombre s'ils
    s'arrondissent pareil ou s'il n'y a qu'un chemin."""
    a = round(pct)
    b = a if pct_oat is None else round(pct_oat)
    if a == b:
        return signe(a)
    x, y = sorted((a, b)) if a * b < 0 else sorted((a, b), key=abs)
    return f"{signe(x)[:-2] if x else '0'} à {signe(y)}"


def titre_prevision(pct: float, quand: str, pct_oat: float | None) -> str:
    """Le titre de la page Prévision : les deux chemins de crédit à la même échéance.

    « Les ventes anciennes devraient reculer de 8 à 10 % d'ici fin 2027, selon le taux du
    crédit. » (maquette du 2026-12-22 : un seul chiffre au dixième masquait l'incertitude)."""
    a = round(pct)
    b = a if pct_oat is None else round(pct_oat)
    tete = "Les ventes anciennes devraient "
    if a == b:
        return propre(tete + (f"rester stables d'ici {quand}." if a == 0 else
                              f"{'reculer' if a < 0 else 'progresser'} de {abs(a)} % d'ici {quand}."))
    lo, hi = sorted((abs(a), abs(b)))
    if a * b > 0:
        return propre(f"{tete}{'reculer' if a < 0 else 'progresser'} de {lo}{_NBSP}à{_NBSP}{hi} % d'ici {quand}, "
                      "selon le taux du crédit.")
    if a * b == 0:
        return propre(f"{tete}rester stables ou {'reculer' if a + b < 0 else 'progresser'} de {hi} % "
                      f"d'ici {quand}, selon le taux du crédit.")
    return propre(f"Les ventes anciennes iraient de {signe(min(a, b))} à {signe(max(a, b))} "
                  f"d'ici {quand}, selon le taux du crédit.")


def _confiance(depart: float, bout: dict) -> str:
    """Ce que vaut le sens annoncé : la fourchette contient-elle le niveau d'aujourd'hui, et
    combien de fois sur dix le modèle rejoué sur le passé a-t-il donné le bon sens ? Vide si les
    deux chemins de crédit ne vont pas dans le même sens."""
    a = round(bout["pct"])
    b = a if bout["pct_oat"] is None else round(bout["pct_oat"])
    if bout.get("sens") is None or a * b <= 0:
        return ""
    # Arrondi vers le bas : 0,79 ne se dit pas « 8 fois sur 10 ».
    fois = f"à cette échéance, le modèle annonce le bon sens {int(bout['sens'] * 10 + 1e-9)} fois sur 10."
    if bout.get("au_dela"):
        fois = fois[:-1] + ", mais son niveau n'est qu'un ordre de grandeur."
    if bout["lo"] <= depart <= bout["hi"]:
        nom = ("Le recul" if a < 0 else "La hausse")
        return f" {nom} est probable, pas {'acquis' if a < 0 else 'acquise'} : {fois}"
    return f" {fois[0].upper()}{fois[1:]}"


def sous_titre_prevision(depart: float, bout: dict) -> str:
    return propre(f"Fourchette probable : de {k(bout['lo'], 10000)} à {k(bout['hi'], 10000)} ventes, "
                  f"huit fois sur dix, contre {k(depart)} aujourd'hui." + _confiance(depart, bout))


# ------------------------------------------------------------------ les mises en chantier
def _mouvement(pct: float) -> str:
    """Le mot d'un mouvement : sous ±4 %, il est plus petit que l'erreur de la prévision."""
    if pct <= -8:
        return "une rechute"
    if pct <= -4:
        return "un recul"
    if pct < 4:
        return "un palier"
    return "une hausse"


def titre_chantiers(pct_ici: float, autre: str | None, pct_autre: float | None) -> str:
    ici = _mouvement(pct_ici)
    if not autre or pct_autre is None:
        return propre(f"Les chantiers : le Baromètre voit {ici}.")
    la = _mouvement(pct_autre)
    if ici == la:
        return propre(f"Les chantiers : le Baromètre et la {autre} voient tous deux {ici}.")
    return propre(f"Les chantiers : le Baromètre voit {ici}, la {autre} {la}.")


def titre_comparees(annee: int, chantiers: tuple[float, float] | None, noms_neuf: str,
                    ancien: float | None, reperes: list[dict]) -> str:
    """« Pour 2027, le Baromètre est entre BPCE et SAFTI sur les ventes anciennes, et plus haut
    que la FFB sur les chantiers. » L'ancien d'abord, comme la page. `chantiers` = (nous, eux)."""
    def place(nous, eux):
        r = nous / eux - 1
        return "au même niveau que" if abs(r) < 0.02 else "plus haut que" if r > 0 else "plus bas que"
    morceaux = []
    if ancien is not None and reperes:
        tri = sorted(reperes, key=lambda r: r["lo"])
        noms = [r["court"] for r in tri]
        if len(tri) > 1 and tri[0]["lo"] < ancien < tri[-1]["lo"]:
            morceaux.append(f"entre {tri[0]['court']} et {tri[-1]['court']} sur les ventes anciennes")
        else:
            ref = tri[0]["lo"] if ancien <= tri[0]["lo"] else tri[-1]["lo"]
            morceaux.append(f"{place(ancien, ref)} {liste(noms)} sur les ventes anciennes")
    if chantiers:
        morceaux.append(f"{place(*chantiers)} la {noms_neuf} sur les chantiers")
    if not morceaux:
        return "Les prévisions du logement, côte à côte."
    return propre(f"Pour {annee}, le Baromètre est {', et '.join(morceaux)}.")


def ecart_depart(e: dict) -> str:
    """D'où part chacun. `e` : base_autre, evolution, tendance (facultative), cumul, cumul_mois,
    notre_fin, annee_base, fin_observee."""
    t = (f"La {e['autre']} part d'environ {k(e['base_autre'])} en {e['annee_base']} (déduit de son "
         f"évolution annoncée, {signe(e['evolution'], 1)})")
    if e.get("tendance"):
        t += (f", proche des {k(e['tendance']['valeur'])} qu'elle annonçait le {e['tendance']['le']}, "
              f"avec des chiffres arrêtés à {e['tendance']['arretee_a']}")
    t += (f". L'année s'est close à {k(e['notre_fin'])}." if e["fin_observee"] else
          f". Le cumul publié est à {k(e['cumul'])} à fin {e['cumul_mois']} ; le Baromètre finit "
          f"l'année vers {k(e['notre_fin'])}.")
    return propre(t)


def ecart_trajectoire(e: dict) -> str:
    """Le rythme mensuel que chacun suppose, et pourquoi un cumul tient quand le mois ralentit."""
    t = (f"La {e['autre']} suppose environ {k(e['mensuel_autre'], 100)} chantiers par mois en "
         f"{e['annee']}. ")
    a, b = e["mensuel_depart"], e["mensuel_fin"]
    trajet = (f"de {k(a, 100)} par mois au {e['trim_depart']} à {k(b, 100)} au {e['trim_fin']}")
    if b < a * 0.98:
        t += (f"Le Baromètre prévoit {'aussi ' if e['mensuel_autre'] < a else ''}un ralentissement"
              f"{', plus doux' if e['mensuel_autre'] < b else ''} : {trajet}.")
        if e["cumul_tient"]:
            t += (" Le cumul sur douze mois se maintient, parce que ces mois en remplacent de plus "
                  "faibles.")
    elif b > a * 1.02:
        t += f"Le Baromètre prévoit une accélération : {trajet}."
    else:
        t += f"Le Baromètre prolonge le rythme actuel : {trajet}."
    return propre(t)


def note_echeance(autre: str, valeur: float, fin_label: str, lo: float, hi: float,
                  annee_civile: bool) -> str:
    dedans = lo <= valeur <= hi
    t = ("" if annee_civile else
         f"L'échéance diffère aussi : année civile pour la {autre}, douze mois à {fin_label} pour le "
         "Baromètre, qui ne va pas plus loin. ")
    return propre(f"{t}Sa fourchette, {k(lo, 10000)} à {k(hi, 10000)}, "
                  f"{'contient' if dedans else 'ne contient pas'} le chiffre de la {autre}.").replace(
                      "Sa fourchette", "La fourchette du Baromètre" if annee_civile else "Sa fourchette")


def phrase_mensuel(depart: float, fin: float, trim_depart: str, trim_fin: str,
                   cumul_tient: bool) -> str:
    """Le rythme mensuel derrière le cumul (question de Baptiste, 2026-12-22) : un cumul sur
    douze mois peut tenir alors que les mois ralentissent déjà."""
    if fin < depart * 0.98:
        t = f"Le rythme mensuel ralentit déjà : {k(depart, 100)} logements commencés par mois au {trim_depart}, {k(fin, 100)} prévus au {trim_fin}."
        return propre(t + (" Le cumul sur douze mois tient encore, parce que ces mois en remplacent de "
                           "plus faibles." if cumul_tient else ""))
    if fin > depart * 1.02:
        return propre(f"Le rythme mensuel accélère : de {k(depart, 100)} logements commencés par mois au {trim_depart} à {k(fin, 100)} prévus au {trim_fin}.")
    return propre(f"Le rythme mensuel tient : {k(depart, 100)} logements commencés par mois au {trim_depart}, {k(fin, 100)} prévus au {trim_fin}.")


# ------------------------------------------------------------------- la fiche et l'accueil
def phrase_fiche(clause_neuf: str, status_neuf: str | None, separation: str | None,
                 ecart_final: float | None, repli: str, deja: float = 0.0) -> str:
    """La phrase d'ouverture de la fiche : le neuf, puis ce que le crédit ferait à l'ancien.

    `deja` : l'effet du crédit déjà compté dans la prévision centrale, en ventes. `separation`
    n'est que le mois où les deux chemins se séparent : dire que le crédit pèse « à partir de »
    ce mois contredirait la page Prévision quand il pèse avant (audit, 2026-12-22)."""
    if not separation or ecart_final is None or abs(ecart_final) < 2:
        return repli
    pese = ecart_final < 0
    lien = "mais" if (status_neuf == "up") == pese else "et"
    tete = (f"{clause_neuf[0].upper()}{clause_neuf[1:]}, {lien} le crédit devrait "
            f"{'peser sur' if pese else 'soutenir'} l'ancien")
    quand = f"à partir {_de(separation)} s'il suit les taux de marché"
    if abs(deja) >= SEUIL_DEJA and (deja < 0) == pese:
        return propre(f"{tete}, et davantage {quand}.")
    return propre(f"{tete} {quand}.")


#: Sous ce nombre de ventes, l'effet du crédit dans la prévision centrale ne se dit pas.
SEUIL_DEJA = 5_000


def _de(mois: str) -> str:
    return ("d'" if mois[:1] in "ao" else "de ") + mois


def phrase_accueil_ancien(depart: float, bout: dict, credit: str) -> str:
    """Sous le titre de l'accueil : les niveaux et l'hypothèse de crédit qui les sépare, puis la
    fourchette et ce que vaut le sens annoncé (maquette du 2026-12-22). `bout` : v, v_oat, pct,
    pct_oat, lo, hi, sens."""
    large = "L'incertitude"
    if bout["v_oat"] is not None and round(bout["pct_oat"]) != round(bout["pct"]):
        # Le titre de l'accueil donne alors le scénario (choix de Baptiste, 2026-12-23) : la phrase
        # reste sur lui, et la fourchette qui suit, celle de la prévision, se nomme.
        large = "À crédit inchangé, l'incertitude"
        t = f"{k(bout['v_oat'])} ventes sur douze mois, contre {k(depart)} aujourd'hui."
    else:
        t = (f"Le modèle du site : {k(bout['v'])} ventes sur douze mois si le crédit reste à {credit}, "
             f"contre {k(depart)} aujourd'hui.")
    t += (f" <strong>{large} est plus large : de {k(bout['lo'], 10000)} à "
          f"{k(bout['hi'], 10000)}, huit fois sur dix.</strong>")
    return propre(t + _confiance(depart, bout))


def fiche_ancien(bout: dict) -> str:
    """La colonne « Et ensuite » de la fiche : l'évolution, les niveaux, la fourchette."""
    a, b = k(bout["v"]), None if bout["v_oat"] is None else k(bout["v_oat"])
    niveaux = f"{a} ou {b}" if b and round(bout["pct_oat"]) != round(bout["pct"]) else a
    return propre(f"{couple(bout['pct'], bout['pct_oat'])} d'ici {bout['label']}, soit {niveaux} ; de "
                  f"{k(bout['lo'], 10000)} à {k(bout['hi'], 10000)}, huit fois sur dix")


def _phrase_1(texte: str) -> str:
    """La première phrase d'un cadran de la Synthèse : ce qui a bougé, sans le reste."""
    return texte if ". " not in texte else texte.split(". ")[0] + "."


def tuiles(cadrans: dict, ancien: dict | None, chantiers: dict | None, ffb: dict | None) -> list[dict]:
    """Les trois chiffres clés de la fiche et de l'e-mail du mois : le réalisé, puis ce que nous
    attendons. `cadrans` : les lignes de la Synthèse par clé. Une tuile sans ses faits disparaît."""
    out = []

    def tuile(cle, nom, unite, prevu, prevu_note, note):
        c = cadrans[cle]
        out.append({"cle": cle, "nom": nom, "valeur": c["valeur"], "unite": unite, "prevu": propre(prevu),
                    "prevu_note": propre(prevu_note), "note": propre(note), "contexte": propre(_phrase_1(c["phrase"]))})

    def a_fin(depart):
        return f"sur un an, à fin {depart['mois'].rsplit(' ', 1)[0]}"

    if ancien and "ancien" in cadrans:
        b = ancien["bout"]
        autre = b["v_oat"] is not None and round(b["pct_oat"]) != round(b["pct"])
        # Les deux chemins de crédit en une fourchette, comme les titres du site ; la note dit
        # lequel est lequel.
        prevu, note = k(b["v"]), ""
        if autre:
            avec = k(b["v_oat"])
            prevu = " à ".join(sorted((prevu, avec)))
            note = f"{avec} si le crédit suit les taux de marché, {k(b['v'])} s'il ne bouge pas"
        tuile("ancien", "Ventes anciennes", a_fin(ancien["depart"]), prevu,
              f"attendues {b['quand']} ({couple(b['pct'], b['pct_oat'] if autre else None)})", note)
    if chantiers and "neuf" in cadrans:
        fin = chantiers["fin"]
        tuile("neuf", "Logements commencés", a_fin(chantiers["depart"]), k(fin["v"]), f"attendus à {fin['label']}",
              f"La {ffb['court']} en attend {k(ffb['lo'])} pour {ffb['annee']}" if ffb else "")
    credit = (ancien or {}).get("credit")
    if credit and "credit" in cadrans:
        # « … : il freine l'activité. » : la conclusion du cadran, sans la recalculer.
        verdict = cadrans["credit"]["phrase"].rsplit(":", 1)[-1].strip().rstrip(".")
        tuile("credit", "Taux de crédit", "taux moyen", credit["projete"], credit["quand"],
              verdict[:1].upper() + verdict[1:])
    return out


def echeance(mois: str) -> str:
    """« fin 2027 » pour décembre 2027, le mois lui-même sinon."""
    return mois.replace("décembre ", "fin ", 1) if mois.startswith("décembre ") else mois


def phrase_accueil_neuf(depart: float, fin: float, mois: str, lo: float | None = None,
                        hi: float | None = None) -> str:
    """Le trajet jusqu'à l'échéance, puis la fourchette. Le chiffre de la fédération se lit sur
    le graphique (choix de Baptiste, 2026-12-23)."""
    t = f"De {k(depart)} à {k(fin)} sur douze mois d'ici {echeance(mois)}."
    if lo is not None and hi is not None:
        t += f" Huit fois sur dix, entre {k(lo, 10000)} et {k(hi, 10000)}."
    return propre(t)


# ------------------------------------------------------------------- les cases de l'accueil
def phrase_prix(appartements: float | None, maisons: float | None, ecart_sommet: float,
                sommet: str) -> str:
    """Sous le prix : ses deux moitiés, puis sa distance au plus haut (`sommet` : « 4e trimestre
    2022 »)."""
    t = ""
    if appartements is not None and maisons is not None:
        t = f"Appartements {signe(appartements, 1)}, maisons {signe(maisons, 1)}. "
    if ecart_sommet > -0.05:
        return propre(t + "Au plus haut de la série.")
    return propre(f"{t}{fr(ecart_sommet, 1)} % sous le sommet du {sommet}.")


def phrase_case(niveau: str, autre: str | None, evolution: str | None, annee: int | None) -> str:
    """Le niveau face à la normale, puis l'activité qu'attend la fédération."""
    t = f"{niveau[:1].upper()}{niveau[1:]}."
    if autre and evolution:
        t += f" La {autre} attend {evolution} d'activité en {annee}."
    return propre(t)


# ------------------------------------------------------- les trois blocs de la page Neuf
def blocs_neuf(fin: dict, vise: dict, avec_oat: float | None, mensuel: dict, erreur: dict,
               pct: float, autre: dict | None) -> list[dict]:
    """Sous le premier graphique du neuf : où il mène, son rythme, jusqu'où s'y fier. `fin` et
    `vise` : v, label ; `mensuel` : depart, fin, trim_depart, trim_fin ; `avec_oat` : le même
    calcul avec l'OAT publiée depuis (None si elle n'y change rien)."""
    m = _mouvement(pct)
    rond = k(fin["v"], 10000)
    titre = {"un palier": f"Un palier autour de {rond}", "une hausse": f"Une hausse, vers {rond}",
             "un recul": f"Un recul, vers {rond}", "une rechute": f"Une rechute, vers {rond}"}[m]
    if vise["label"] != fin["label"] and round(vise["v"] / 1000) != round(fin["v"] / 1000):
        t = f"{k(vise['v'])} à {vise['label']}, puis {k(fin['v'])} à {fin['label']}."
    else:
        t = f"{k(fin['v'])} logements commencés sur douze mois à {fin['label']}."
    if avec_oat is not None:
        sens = "montée depuis, ramènerait" if avec_oat < fin["v"] else "descendue depuis, porterait"
        t += f" L'OAT, {sens} ce chiffre à {k(avec_oat)} environ."
    a, b = mensuel["depart"], mensuel["fin"]
    rythme = ("Le rythme ralentit déjà" if b < a * 0.98 else "Le rythme accélère" if b > a * 1.02
              else "Le rythme tient")
    e = (f"{fr(erreur['modele'], 1)} % d'erreur moyenne à cette échéance, contre "
         f"{fr(erreur['naive'], 1)} % en reconduisant le dernier chiffre.")
    if autre:
        e += f" La {autre['court']} attend {k(autre['lo'])}."
    return [
        {"titre": propre(titre), "texte": propre(t)},
        {"titre": rythme, "texte": propre(
            f"{k(a, 100)} logements commencés par mois au {mensuel['trim_depart']}, {k(b, 100)} "
            f"prévus au {mensuel['trim_fin']}."),
         "lien": "La courbe mois par mois", "vers": "#rythme-mensuel"},
        {"titre": "Jusqu'où s'y fier", "texte": propre(e),
         **({"lien": "Pourquoi cet écart", "vers": "./previsions-comparees#ecart-ffb"} if autre else
            {"lien": "Le détail par échéance", "vers": "#fiabilite-neuf"})}]


# ------------------------------------------------------------------- la page Prévision
def risque_apres(annee: str, separation: str, v_oat: float, pct_oat: float, mois: str,
                 pct_base: float) -> str | None:
    """Ce que l'échéance du titre ne montre pas : l'écart entre les deux chemins continue de se
    creuser après elle. None s'il reste sous deux points."""
    if abs(pct_oat - pct_base) < 2:
        return None
    pire = pct_oat < pct_base
    return propre(
        f"L'essentiel d'un crédit plus {'cher' if pire else 'bas'} se verrait après {annee}, à cause du "
        f"décalage entre les taux et les ventes : les deux chemins se séparent en {separation}. S'il "
        f"suit l'OAT, les ventes {'tomberaient' if pire else 'iraient'} vers {k(v_oat)} en {mois}, "
        f"soit {signe(pct_oat)}.")


def phrase_fiabilite(quand: str, rel: dict, mois: str, rel_mois: dict | None) -> str:
    t = (f"À une échéance comme {quand}, le modèle rejoué sur le passé s'est trompé de "
         f"{fr(rel['mape'], 1)} % en moyenne, contre {fr(rel['naive_mape'], 1)} % pour une prévision "
         "naïve, qui reconduit le dernier chiffre.")
    if rel_mois:
        t += (f" À celle {_de(mois)} : {fr(rel_mois['mape'], 1)} %, contre "
              f"{fr(rel_mois['naive_mape'], 1)} %.")
    return propre(t)
