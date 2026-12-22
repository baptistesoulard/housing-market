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
    """Le titre de la carte « ancien » : les deux chemins en fin de projection."""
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
            morceaux.append(f"S'il suivait l'OAT, elle finirait {annee} vers {k(oat_dec, 10000)}, {ou}.")
    return propre(" ".join(morceaux))


def titre_prevision(direction: str, pct: float, mois: str, ecart_final: float | None) -> str:
    """Le titre de la page Prévision : le verdict, puis ce que changerait un crédit qui suit
    l'OAT (`ecart_final` : points de % entre les deux chemins en fin de projection)."""
    if direction == "stable" or round(pct) == 0:
        tete = f"Les ventes anciennes devraient rester stables d'ici {mois}"
    else:
        tete = (f"Les ventes anciennes devraient {'reculer' if pct < 0 else 'progresser'} de "
                f"{fr(pct)} % d'ici {mois}")
    if ecart_final is None or abs(ecart_final) < 2:
        suite = ""
    elif ecart_final < 0:
        suite = (", et davantage ensuite si le crédit suit les taux de marché" if pct < 0
                 and direction != "stable" else ", avec un repli ensuite si le crédit suit les taux de marché")
    else:
        suite = (", et moins ensuite si le crédit suit les taux de marché" if pct < 0
                 and direction != "stable" else ", et davantage ensuite si le crédit suit les taux de marché")
    return propre(f"{tete}{suite}.")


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
    """« Pour 2027, le Baromètre est plus haut que la FFB sur les chantiers, et entre BPCE et
    SAFTI sur les ventes anciennes. » `chantiers` = (nous, eux)."""
    def place(nous, eux):
        r = nous / eux - 1
        return "au même niveau que" if abs(r) < 0.02 else "plus haut que" if r > 0 else "plus bas que"
    morceaux = []
    if chantiers:
        morceaux.append(f"{place(*chantiers)} la {noms_neuf} sur les chantiers")
    if ancien is not None and reperes:
        tri = sorted(reperes, key=lambda r: r["lo"])
        noms = [r["court"] for r in tri]
        if len(tri) > 1 and tri[0]["lo"] < ancien < tri[-1]["lo"]:
            morceaux.append(f"entre {tri[0]['court']} et {tri[-1]['court']} sur les ventes anciennes")
        else:
            ref = tri[0]["lo"] if ancien <= tri[0]["lo"] else tri[-1]["lo"]
            morceaux.append(f"{place(ancien, ref)} {liste(noms)} sur les ventes anciennes")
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


def phrase_accueil_ancien(depart: float, cible: float, bout: dict) -> str:
    """Le trajet du titre, puis la fin d'année (`bout` : v, v_oat, label). « environ » : à cette
    échéance la projection répète sa dernière valeur, c'est un ordre de grandeur."""
    a, b = k(bout["v"], 10000), None if bout["v_oat"] is None else k(bout["v_oat"], 10000)
    t = (f"De {k(depart)} à {k(cible)} ventes sur douze mois, à taux de crédit inchangé. "
         f"{bout['label'][0].upper()}{bout['label'][1:]} : environ {a} ventes")
    if b == a:
        return propre(t + ", même si le crédit suit les taux de marché.")
    return propre(t + (f", ou {b} si le crédit suit les taux de marché." if b else "."))


def phrase_accueil_neuf(depart: float, cible: float, fin: float, fin_label: str,
                        repere: dict | None) -> str:
    t = f"De {k(depart)} à {k(cible)} sur douze mois"
    t += f", puis {k(fin)} à {fin_label}." if round(fin / 1000) != round(cible / 1000) else "."
    if repere:
        r = repere["lo"] / fin - 1
        mot = ("est plus prudente" if r < -0.02 else "est plus optimiste" if r > 0.02 else
               "attend à peu près autant")
        t += f" La {repere['court']} {mot} : {k(repere['lo'])} pour l'année {repere['annee']}."
    return propre(t)
