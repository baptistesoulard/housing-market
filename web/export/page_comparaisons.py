"""« 2027 : ce que nous prévoyons, ce que d'autres attendent » — `comparaisons.json`.

Maquette validée le 2026-12-22 (points 6 à 10 de l'audit, journal 05). Un seul fichier pour la
Synthèse, Prévision, Prévisions comparées, l'accueil, la fiche et la page Neuf : le même chiffre
et la même phrase partout. DÉRIVÉ des payloads déjà construits et des repères saisis à la main
(`reperes.py`) : il ne lit pas l'entrepôt et reste hors du compteur « n/8 », comme
`synthese_cadrans.json`. Les phrases sont dans `redaction_comparaisons`.
"""
from __future__ import annotations

import pandas as pd

import redaction_comparaisons as R
from commun import jour_mois_annee, mois_annee, trimestre_annee
from reperes import BENCHMARK_FFB

#: En deçà de cet écart (en ventes), les deux chemins de l'ancien se confondent.
SEUIL_SEPARATION = 5_000

#: La clé du taux de crédit dans la décomposition de la prévision (`engine.decomposition`).
CLE_CREDIT = "kr"


def _iso(d) -> str:
    return pd.Timestamp(d).strftime("%Y-%m-%d")


def repere_neuf_vivant(chantiers: dict | None, repere: dict = BENCHMARK_FFB) -> dict | None:
    """Le repère FFB tant que son année n'est pas entièrement observée ; None ensuite."""
    if not chantiers:
        return None
    return repere if chantiers["dernier"]["date"] < f"{repere['annee']}-10-01" else None


def reperes_ancien(previsions: dict) -> list[dict]:
    """Les repères de l'ancien pour l'année la plus lointaine chiffrée (celle qu'on compare)."""
    r = [previsions.get(c) for c in ("benchmark", "benchmark_bpce", "benchmark_safti")]
    r = [x for x in r if x]
    if not r:
        return []
    annee = max(x["annee"] for x in r)
    return sorted((x for x in r if x["annee"] == annee), key=lambda x: x["lo"])


def fin_ancien(previsions: dict) -> dict | None:
    """L'échéance des titres pour les ventes anciennes (`verdict.fin_annee`, « fin 2027 »), sur les
    deux chemins de crédit. `quand` se pose tel quel dans une phrase (« 870 000 fin 2027 »)."""
    F = (previsions.get("verdict") or {}).get("fin_annee")
    if not F:
        return None
    base = {p["date"]: p["predicted"] for p in previsions["projection"]["series"]}
    oat = {p["date"]: p["predicted"] for p in (previsions.get("scenario_oat") or {}).get("series", [])}
    depart = float(previsions["projection"]["last_observed"])
    # Les deux chemins se séparent quelque part : sinon le second n'apprend rien.
    v_oat = (oat.get(F["target_date"])
             if any(abs(oat.get(d, v) - v) >= SEUIL_SEPARATION for d, v in base.items()) else None)
    label = F["target_month"]
    return {"date": F["target_date"], "v": base[F["target_date"]], "pct": F["change_pct"],
            "lo": F["lo"], "hi": F["hi"], "v_oat": v_oat,
            "pct_oat": None if v_oat is None else (v_oat / depart - 1) * 100,
            "couple": R.couple(F["change_pct"], None if v_oat is None else (v_oat / depart - 1) * 100),
            "sens": (F.get("reliability") or {}).get("direction"),
            "label": label, "quand": label if label.startswith("fin ") else f"en {label}"}


def _ancien(synthese: dict, previsions: dict) -> dict | None:
    P, V = previsions.get("projection") or {}, previsions.get("verdict")
    bout = fin_ancien(previsions)
    if not V or not P.get("series") or not bout:
        return None
    hist = [[r["date"], r["level_k"] * 1000] for r in synthese["chart"]["rows"]
            if r["key"] == "transactions" and r["level_k"] is not None]
    depart = float(P["last_observed"])
    base = [{"date": p["date"], "v": p["predicted"], "lo": p["lo"], "hi": p["hi"]} for p in P["series"]]
    # Au-delà des mois que les indicateurs déjà publiés informent, le niveau n'est qu'un ordre de
    # grandeur : la phrase de confiance le dit à côté du sens (même borne que la page Prévision).
    n = P.get("informative_months")
    bout["au_dela"] = bool(n) and [p["date"] for p in P["series"]].index(bout["date"]) + 1 > n
    oat = {p["date"]: p["predicted"] for p in (previsions.get("scenario_oat") or {}).get("series", [])}
    ecarts = [i for i, p in enumerate(base) if abs(oat.get(p["date"], p["v"]) - p["v"]) >= SEUIL_SEPARATION]
    sep = ecarts[0] if ecarts else None
    fin = base[-1]
    pct = lambda v: (v / depart - 1) * 100
    v_oat = oat.get(fin["date"]) if sep is not None else None
    cible = V["target_date"]
    v_cible_oat = oat.get(cible, V["predicted"])
    reperes = reperes_ancien(previsions)
    oat_dec = oat.get(f"{reperes[0]['annee']}-12-01") if reperes else None
    chemin = (previsions.get("scenario_oat") or {}).get("credit")
    lent = (synthese.get("signal") or {}).get("date_incertaine")
    actuel = previsions["scenario_baseline"]["rate_now"]
    taux = lambda v: R.propre(f"{v:.2f} %".replace(".", ","))
    credit = {"actuel": taux(actuel)}
    if chemin:
        credit.update(projete=taux(chemin["rate"]), mois=mois_annee(chemin["date"]),
                      quand=f"{'au plus tôt en' if lent else 'en'} {mois_annee(chemin['date'])}")
    pct_fin, pct_oat = pct(fin["v"]), None if v_oat is None else pct(v_oat)
    mois_fin = mois_annee(fin["date"])
    rel, rel_fin = V.get("reliability"), V["fin_annee"].get("reliability")
    separation = mois_annee(base[sep]["date"]) if sep is not None else None
    return {
        "historique": hist, "prevision": base, "depart": {"date": hist[-1][0], "v": depart,
                                                         "mois": mois_annee(hist[-1][0])},
        # Le scénario part du dernier mois commun aux deux chemins.
        "scenario": [] if sep is None else
                    [[p["date"], oat[p["date"]]] for p in base[max(sep - 1, 0):]],
        "commun_jusque": mois_annee(base[sep - 1]["date"]) if sep else None,
        "separation": separation,
        "cible": {"date": cible, "mois": V["target_month"], "v": V["predicted"], "pct": V["change_pct"],
                  "v_oat": v_cible_oat, "pct_oat": pct(v_cible_oat)},
        "fin": {"date": fin["date"], "mois": mois_fin, "v": fin["v"], "pct": pct_fin,
                "v_oat": v_oat, "pct_oat": pct_oat},
        "bout": bout,
        "credit": credit, "reperes": reperes, "decembre_oat": oat_dec,
        "decalage_credit": int(previsions["transactions"]["lags"]["kr"]),
        "titre_carte": R.titre_ancien(bout["pct"], bout["pct_oat"], bout["label"]),
        "texte_carte": R.texte_ancien(credit["actuel"], reperes, oat_dec),
        "titre_page": R.titre_prevision(bout["pct"], bout["label"], bout["pct_oat"]),
        "sous_titre_page": R.sous_titre_prevision(depart, bout),
        "phrase_fiabilite": rel_fin and R.phrase_fiabilite(bout["label"], rel_fin, V["target_month"], rel),
        # Avril 2028 ne se lit plus que sur la page Prévision : c'est un risque, pas une échéance.
        "risque": (None if v_oat is None or fin["date"] <= bout["date"] else
                   {"titre": f"Le risque, après {bout['date'][:4]}",
                    "texte": R.risque_apres(bout["date"][:4], separation, v_oat, pct_oat, mois_fin, pct_fin)}),
    }


def ecart_neuf(chantiers: dict, repere: dict, cumul: float, cumul_date: str) -> dict | None:
    """D'où vient l'écart entre notre prévision et celle de la FFB : le point de départ (le niveau
    de l'année qui précède), puis la trajectoire. Les deux s'additionnent à l'écart affiché."""
    annee = repere["annee"]
    q4 = f"{annee - 1}-10-01"
    observe = {h["date"]: h["value"] for h in chantiers["historique"]}
    prevu = {p["date"]: p for p in chantiers["prevision"]}
    if q4 not in observe and q4 not in prevu:
        return None
    ouverture = observe.get(q4, prevu.get(q4, {}).get("pred"))
    fin = prevu.get(f"{annee}-10-01", chantiers["prevision"][-1])
    base_autre = repere["lo"] / (1 + repere["evolution_pct"] / 100)
    mens = chantiers["mensuel"]
    depart = [m for m in mens if not m["prevu"]][-1]
    arrivee = next(m for m in mens if m["date"] == fin["date"])
    # Au millier AVANT la différence : 53 = 21 + 32 doit se refaire de tête.
    m = lambda v: int(round(v / 1000)) * 1000
    total = m(fin["pred"]) - m(repere["lo"])
    part = m(ouverture) - m(base_autre)
    e = {"autre": repere["court"], "annee": annee, "annee_base": annee - 1, "base_autre": base_autre,
         "evolution": repere["evolution_pct"], "cumul": cumul, "cumul_mois": mois_annee(cumul_date),
         "notre_fin": ouverture, "fin_observee": q4 in observe,
         "mensuel_autre": repere["lo"] / 12, "mensuel_depart": depart["v"], "mensuel_fin": arrivee["v"],
         "trim_depart": trimestre_annee(depart["date"]), "trim_fin": trimestre_annee(arrivee["date"]),
         "cumul_tient": fin["pred"] >= chantiers["dernier"]["valeur"] * 0.98}
    t = repere.get("tendance")
    if t and t["annee"] == annee - 1:
        e["tendance"] = {"valeur": t["valeur"], "le": jour_mois_annee(t["publie_le"]).rsplit(" ", 1)[0],
                         "arretee_a": t["arretee_a"]}
    # Un titre « D'où viennent les N logements d'écart » n'a de sens que si les deux parts tirent
    # du même côté ; sinon elles se compensent et le total ne se décompose pas ainsi.
    if abs(total) < 5_000 or part * (total - part) < 0:
        return None
    return {"total": abs(total), "depart": abs(part), "trajectoire": abs(total - part),
            "titre": R.propre(f"D'où viennent les {R.k(abs(total))} logements d'écart"),
            "texte_depart": R.ecart_depart(e), "texte_trajectoire": R.ecart_trajectoire(e),
            "tendance_url": t["url"] if e.get("tendance") else None,
            "note": R.note_echeance(repere["court"], repere["lo"], f"fin {mois_annee(fin['date_fin'])}",
                                    fin["lo"], fin["hi"], fin["date"] == f"{annee}-10-01")}


def _blocs_neuf(chantiers: dict, prev: list, vise: dict, loin: dict, v0: float,
                ffb: dict | None) -> list[dict]:
    """Les trois blocs sous le premier graphique de la page Neuf (audit du 2026-12-22, point 9)."""
    mens, fin = chantiers["mensuel"], prev[-1]
    depart = [m for m in mens if not m["prevu"]][-1]
    s = chantiers.get("sensibilite_oat")
    lib = lambda p: {"v": p["v"], "label": f"fin {mois_annee(p['date'])}"}
    # La même règle que `redaction_neuf.phrase_oat_recente` : sous 0,25 pt d'écart, rien à dire.
    avec = (s["pred"] if s and abs(s["ecart"]) >= 0.25
            and round(s["pred"] / 1000) != round(fin["v"] / 1000) else None)
    return R.blocs_neuf(lib(fin), lib(vise), avec,
                        {"depart": depart["v"], "fin": mens[-1]["v"],
                         "trim_depart": trimestre_annee(depart["date"]),
                         "trim_fin": trimestre_annee(mens[-1]["date"])},
                        {"modele": loin["erreur"], "naive": loin["erreur_naive"]},
                        (fin["v"] / v0 - 1) * 100, ffb)


def _cases(par: dict, ancien: dict | None, activite: dict, ffb: dict | None) -> list[dict]:
    """Les quatre cases de l'accueil : le prix de l'ancien, le crédit, le non résidentiel et la
    rénovation. Mêmes chiffres que la Synthèse et la page Ancien, une phrase chacune."""
    out = []
    prix = (ancien or {}).get("prix") or {}
    if prix.get("available"):
        niveaux = [(r["date"], r["value"]) for r in prix["price_levels"] if r["key"] == "ensemble"]
        an = {c: max((r["date"], r["value"]) for r in prix["price_yoy"] if r["key"] == c)[1]
              for c in {r["key"] for r in prix["price_yoy"]}}
        haut = max(niveaux, key=lambda x: x[1])
        out.append({"cle": "prix", "picto": "ancien", "nom": "Prix de l'ancien",
                    "valeur": R.signe(an["ensemble"], 1),
                    "note": f"sur un an, {trimestre_annee(niveaux[-1][0])}",
                    "phrase": R.phrase_prix(an.get("appartements"), an.get("maisons"),
                                            (niveaux[-1][1] / haut[1] - 1) * 100,
                                            trimestre_annee(haut[0])),
                    "lien": {"path": "/ancien"}})
    for cle in ("credit", "locaux", "renovation"):
        c = par.get(cle)
        if not c:
            continue
        if cle == "credit":
            phrase = (c.get("projection") or {}).get("court") or c["phrase"]
        else:
            x = activite.get(cle) or {}
            niveau = (c["niveau"] if cle == "locaux" else
                      f"en moyenne sur 2010-19 : {c['ecart_court'].removesuffix(' en moyenne')}")
            phrase = R.phrase_case(niveau, ffb and ffb["court"], x.get("evolution"), ffb and ffb["annee"])
        # Un chiffre sans son mois ne se date pas : le dernier point de la série, s'il est connu.
        dernier = (c.get("tendance") or [[None]])[-1][0]
        note = f"{c['note']}, {mois_annee(dernier)}" if dernier and cle != "renovation" else c["note"]
        out.append({"cle": cle, "picto": cle, "nom": c["nom"], "note": note, "valeur": c["valeur"],
                    "phrase": phrase, "lien": c["lien"]})
    return out


def _chantiers(synthese: dict, chantiers: dict | None, cible: str | None) -> dict | None:
    hist = [[r["date"], r["level_k"] * 1000] for r in synthese["chart"]["rows"]
            if r["key"] == "mises" and r["level_k"] is not None]
    if not chantiers or not hist:
        return None
    dernier, v0 = hist[-1]
    # Seuls les trimestres qui finissent APRÈS le dernier mois publié restent à prévoir.
    prev = [{"date": p["date_fin"], "v": p["pred"], "lo": p["lo"], "hi": p["hi"]}
            for p in chantiers["prevision"] if p["date_fin"] > dernier]
    if not prev:
        return None
    fin = prev[-1]
    ffb = repere_neuf_vivant(chantiers)
    # Le chiffre de l'accueil vise le même mois que celui de l'ancien, s'il finit un trimestre.
    vise = [p for p in prev if cible is None or p["date"] <= cible] or [prev[0]]
    vise = vise[-1]
    # Des niveaux affichés : « de 320 000 à 334 000 » se recompte sans surprise.
    m = lambda v: round(v / 1000)
    pct_vise = (m(vise["v"]) / m(v0) - 1) * 100
    fin_label = f"fin {mois_annee(fin['date'])}"
    loin = chantiers["fiabilite"][-1]            # la mesure à l'échéance la plus lointaine publiée
    return {
        "historique": hist, "prevision": prev, "depart": {"date": dernier, "v": v0, "mois": mois_annee(dernier)},
        "fin": {**fin, "label": fin_label, "mois": mois_annee(fin["date"]),
                "pct": (fin["v"] / v0 - 1) * 100}, "vise": {"date": vise["date"], "v": vise["v"], "pct": pct_vise,
                                                     "mois": mois_annee(vise["date"])},
        "reperes": [ffb] if ffb else [],
        "titre_carte": R.titre_chantiers((fin["v"] / v0 - 1) * 100, ffb and ffb["court"],
                                         ffb and ffb["evolution_pct"]),
        "texte_carte": R.propre((f"La {ffb['court']} retient {ffb['raisons']}. " if ffb else "")
                                + "Notre modèle ne voit que les ventes, les taux et l'inertie des chantiers."),
        "erreur": {"modele": loin["erreur"], "naive": loin["erreur_naive"]},
        "blocs": _blocs_neuf(chantiers, prev, vise, loin, v0, ffb),
        "mensuel": [x for x in chantiers["mensuel"] if x["date"] >= "2015-01-01"],
        "phrase_mensuel": chantiers["phrase_mensuel"],
        "ecart": ecart_neuf(chantiers, ffb, v0, dernier) if ffb else None,
    }


def _score(archive: dict | None) -> str | None:
    """Le score des prévisions PUBLIÉES (jamais mêlé aux rétro-simulées), pour la fiche."""
    hs = (((archive or {}).get("kinds") or {}).get("archive") or {}).get("horizons") or []
    n = sum(h["n"] for h in hs)
    if n < 5:
        return None
    a, b = (sum(h["n"] * h[c] for h in hs) / n for c in ("mape", "naive_mape"))
    return R.propre(f"Sur les {n} échéances jugées en direct, la prévision des ventes anciennes s'est "
                    f"trompée de {R.fr(a, 1)} %, contre {R.fr(b, 1)} % pour la simple reconduction "
                    "du dernier chiffre.")


def _effet_credit(previsions: dict) -> float:
    """L'effet du taux de crédit dans la prévision centrale, en ventes au mois du verdict."""
    entrees = (((previsions.get("verdict") or {}).get("pourquoi") or {}).get("entrees")) or []
    return next((float(e.get("effet") or 0) for e in entrees if e["cle"] == CLE_CREDIT), 0.0)


def points_a_surveiller(ancien: dict | None, previsions: dict, dernier_trim_ventes: str | None,
                        ffb: dict | None) -> list[dict]:
    """Ce qui, dans les prochaines publications, trancherait entre les scénarios."""
    out = []
    proj = (previsions.get("rate") or {}).get("projected") or []
    if ancien and ancien["scenario"] and len(proj) >= 3:
        p = proj[-3]
        actuel = previsions["scenario_baseline"]["rate_now"]
        if abs(p["rate"] - actuel) >= 0.15:
            # Le second scénario se nomme par son chiffre : la fiche n'en montre pas la liste.
            v_oat = (ancien.get("bout") or {}).get("v_oat")
            suite = f"les ventes suivent le scénario à {R.k(v_oat)}" if v_oat else "il suit le second scénario"
            out.append({"titre": f"Le taux de crédit de {mois_annee(p['date'])}.",
                        "texte": R.propre(f"S'il atteint {R.fr(p['rate'], 2)} %, {suite}.")})
    if dernier_trim_ventes:
        suivant = pd.Timestamp(dernier_trim_ventes) + pd.DateOffset(months=3)
        out.append({"titre": f"Les ventes de logements neufs du {trimestre_annee(suivant)}.",
                    "texte": "Elles précèdent les chantiers d'un à deux trimestres."})
    if ffb and ffb.get("permis"):
        sens = "recul" if ffb["permis_evolution_pct"] < 0 else "hausse"
        out.append({"titre": "Les permis de construire.",
                    "texte": R.propre(f"La {ffb['court']} en attend {R.k(ffb['permis'])} en {ffb['annee']}, "
                                      f"en {sens} de {R.fr(ffb['permis_evolution_pct'])} %.")})
    return out


def _normale(trajet: dict) -> float | None:
    """La moyenne 2010-19 de la série tracée : la ligne grise des deux courbes de la fiche."""
    v = [x for d, x in trajet.get("historique") or [] if "2010" <= d < "2020"]
    return sum(v) / len(v) if v else None


def construire(synthese: dict, previsions: dict, chantiers: dict | None, cadrans: dict,
               archive: dict | None = None, ancien: dict | None = None) -> dict:
    A = _ancien(synthese, previsions) if previsions.get("available") else None
    C = _chantiers(synthese, chantiers, A and A["cible"]["date"])
    ffb = C["reperes"][0] if C and C["reperes"] else None
    par = {c["cle"]: c for c in cadrans["cadrans"]}
    ra = A["reperes"] if A else []
    annee = max([r["annee"] for r in ra] + ([ffb["annee"]] if ffb else []), default=None)
    out = {"annee": annee, "ancien": A, "chantiers": C}
    out["titre_section"] = (R.propre(f"{annee} : ce que nous prévoyons, ce que d'autres attendent")
                            if annee else "Ce que nous prévoyons")
    # Le point de décembre de l'année comparée : la même règle que `page_previsions._benchmark`.
    out["titre_comparees"] = R.titre_comparees(
        annee, (C["fin"]["v"], ffb["lo"]) if C and ffb else None, ffb["court"] if ffb else "",
        ra[0]["notre_prevision"] if ra else None, ra) if annee else "Les prévisions du logement, côte à côte."
    out["marches_ffb"] = ({"annee": ffb["annee"], "url": ffb["url"], "source": ffb["source"],
                           "publie_le": jour_mois_annee(ffb["publie_le"]), "note": ffb.get("note_activite"),
                           "lignes": [{**x, "evolution": R.signe(x["evolution_pct"],
                                       0 if x["evolution_pct"] == int(x["evolution_pct"]) else 1)}
                                      for x in ffb["marches"]]} if ffb else None)
    # Face à qui suppose un crédit plus cher, notre scénario « crédit suivant l'OAT » est le point
    # comparable : montré en plus de la prévision, jamais à sa place (audit, 2026-12-22).
    out["comparables"] = [
        {**b, "notre_scenario": (A["decembre_oat"] if A and b.get("hypothese") and A["reperes"]
                                 and b["annee"] == A["reperes"][0]["annee"] else None)}
        for b in (previsions.get(c) for c in ("benchmark", "benchmark_bpce", "benchmark_safti")) if b]
    if A:
        out["accueil_ancien"] = R.phrase_accueil_ancien(A["depart"]["v"], A["bout"], A["credit"]["actuel"])
    if C:
        out["accueil_neuf"] = R.phrase_accueil_neuf(C["depart"]["v"], C["fin"]["v"], C["fin"]["mois"], C["fin"]["lo"], C["fin"]["hi"])
    # ---- la fiche pour comité de direction ---------------------------------------------
    activite = {x.get("cle"): x for x in (out["marches_ffb"] or {}).get("lignes", [])}
    out["cases"] = _cases(par, ancien, activite, ffb)
    lignes = []
    noms = {"ancien": "Ancien", "neuf": "Neuf", "neuf_m2": "Neuf, en m²"}
    # Des notes courtes : six lignes et les scénarios tiennent sur une page A4.
    notes = {"credit": "taux moyen", "neuf": "chantiers sur un an", "neuf_m2": "commencés sur un an",
             "locaux": "commencés sur un an", "renovation": "solde d'opinion des entreprises"}
    if cadrans.get("neuf_m2"):
        par["neuf_m2"] = cadrans["neuf_m2"]
    for cle in ("credit", "ancien", "neuf", "neuf_m2", "locaux", "renovation"):
        c = par.get(cle)
        if not c:
            continue
        ensuite = (c.get("projection") or {}).get("fiche") or ""
        if cle == "ancien" and A:
            ensuite = R.fiche_ancien(A["bout"])
        if cle == "neuf" and ffb:
            ensuite += f" ; {ffb['court']} : {R.k(ffb['lo'])} pour {ffb['annee']}"
        if cle == "neuf_m2":
            ensuite = f"{c['rythme'].split(' vs ')[0]} ; pas de prévision en m²"
        if cle in activite:
            ensuite = f"activité {activite[cle]['evolution']} en {ffb['annee']} selon la {ffb['court']}"
        lignes.append({"cle": cle, "nom": noms.get(cle, c["nom"]), "valeur": c["valeur"],
                       "note": notes.get(cle, c["note"]),
                       "ecart": R.propre(c["ecart_court"]), "ensuite": R.propre(ensuite or "—")})
    from synthese_cadrans import _clause_neuf
    fin = A["fin"] if A else None
    out["fiche"] = {
        "phrase": R.phrase_fiche(_clause_neuf(par["neuf"]) if "neuf" in par else "",
                                 par.get("neuf", {}).get("status"), A and A["separation"],
                                 None if not fin or fin["pct_oat"] is None else fin["pct_oat"] - fin["pct"],
                                 cadrans["titre"], _effet_credit(previsions)) if "neuf" in par else cadrans["titre"],
        "lignes": lignes,
        "tuiles": R.tuiles(par, A, C, ffb),
        "normales": {nom: _normale(x) for nom, x in (("ancien", A), ("chantiers", C)) if x},
        "surveiller": points_a_surveiller(A, previsions,
                                          (synthese.get("ventes_neuf") or {}).get("spark", [{}])[-1].get("date"),
                                          ffb),
        "score": _score(archive)}
    return out
