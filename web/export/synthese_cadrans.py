"""Synthèse — les cadrans par marché, la prévision de l'ancien et la carte de chaleur.

Maquette validée le 2026-12-13 (journal 05). Ce module ne lit AUCUNE donnée de l'entrepôt :
tout est dérivé des payloads déjà construits (`synthese`, `macro`), donc il ne peut pas
diverger d'eux, et `synthese_cadrans.json` reste hors du compteur « n/8 » (un JSON dérivé
bouge quand ses entrées bougent ; l'alarme reste celle des neuf constructeurs).

Le code de l'écart : une valeur est rapportée à la moyenne et à l'écart-type de la période
normale (2010-19) de SA série, à fréquence mensuelle. L'aiguille et les cases se lisent en
écarts-types (`BORNES_Z`), donc des séries d'unités différentes (m², k, points) se
comparent. Les cumuls 12 mois ne sont pas des observations indépendantes : l'écart-type
est une ÉCHELLE de lecture, pas une probabilité, et la page ne le dit pas autrement.

Le crédit se lit en EFFET sur l'activité (un taux au-dessus de sa normale freine) : les bouts
de sa jauge le disent (« favorable à l'activité » / « défavorable »).

Depuis le 2026-12-22 (audit, points 6 à 10) : le neuf s'y lit en MISES EN CHANTIER, le seul
indicateur du neuf que nous prévoyons ET qu'une fédération chiffre (la FFB) ; les ventes sont
dites dans sa phrase. La rénovation est la cinquième ligne. L'ancien et le neuf portent, sous
notre projection, les chiffres des autres prévisionnistes (`autres`), sourcés.
"""
from __future__ import annotations

import re
import statistics

from commun import milliers, mois_annee, pt

#: Bords des 7 classes de couleur, en écarts-types (le cadran va de -3 à +3).
BORNES_Z = (-2.0, -1.2, -0.4, 0.4, 1.2, 2.0)
NB_MOIS = 12
NB_MOIS_TENDANCE = 24
HISTORIQUE_DEPUIS = "2010-01-01"
REF = (2010, 2019)
MOIS = ("janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.",
        "nov.", "déc.")

#: Les quatre cadrans : (clé, nom, précision, indice dans `synthese["marches"]`, renvoi).
_CADRANS = (
    # Les m² du neuf ne s'affichent plus sur la Synthèse (2026-12-14 : la ligne du neuf y est
    # en VENTES, comme l'ancien) ; ils restent sur la page Neuf, sous « Aller plus loin ».
    ("neuf_m2", "Logement neuf", "de logements commencés sur un an", 0, ("Logement neuf", "/neuf")),
    ("locaux", "Non résidentiel", "de locaux commencés sur un an", 1,
     ("Non résidentiel", "/non-residentiel")),
    ("ancien", "Logement ancien", "ventes sur un an", 2, ("Logement ancien", "/ancien")),
)


def classe(z: float) -> int:
    """Index de couleur 0-6 d'un écart en écarts-types."""
    return sum(z >= b for b in BORNES_Z)


def _fr(x: float, n: int) -> str:
    return f"{abs(x):.{n}f}".replace(".", ",")


def _signe(x: float, n: int, unite: str) -> str:
    """« +16 % », « −0,6 pt » : signe typographique, jamais de zéro signé."""
    arrondi = round(x, n)
    s = "" if arrondi == 0 else ("+" if arrondi > 0 else "−")
    return f"{s}{_fr(x, n)}{unite}"


def _ecarts_types(z: float) -> str:
    """« +1,1 écart-type », « −2,8 écarts-types » (pluriel dès 2 en valeur absolue)."""
    pluriel = "s" if abs(round(z, 1)) >= 2 else ""
    return f"{_signe(z, 1, '')} écart{pluriel}-type{pluriel}"


def _mois(date: str) -> str:
    return f"{MOIS[int(date[5:7]) - 1]} {date[2:4]}"


def _serie(paires) -> dict[str, float]:
    return {d: float(v) for d, v in paires}


def _normale(serie: dict[str, float]) -> tuple[float, float]:
    ref = [v for d, v in serie.items() if REF[0] <= int(d[:4]) <= REF[1]]
    return statistics.mean(ref), statistics.pstdev(ref)


def _ecart_affiche(niveau: str) -> str | None:
    """« 26 % sous la normale 2010-19 » → « −26 % » : l'écart de la fiche est celui de la phrase,
    pas un second calcul (moyenne des cumuls, pas celle de `level_context`) qui disait −27 %."""
    m = re.match(r"(\d+) % (sous|au-dessus)", niveau or "")
    return m and f"{'−' if m[2] == 'sous' else '+'}{m[1]} %"


def _tendance(serie: dict[str, float]) -> list[list]:
    return [[d, serie[d]] for d in sorted(serie)[-(NB_MOIS_TENDANCE + 1):]]


# ---- Les phrases générées (maquette « Quatre pages plus directes », 2026-12-14) ------------
#: Le mot du sens récent, lu sur la pastille de la Synthèse (`marches[i]["status"]`).
_SENS = {"up": "En hausse", "down": "En baisse", "flat": "Stable"}


def phrase_marche(status: str | None, rythme: str, niveau: str) -> str:
    """La ligne d'un marché : son sens récent, puis son niveau face à la normale.

    « En hausse (+11,9 % sur 3 mois), mais 26 % sous la normale 2010-19. » Le « mais » ne
    vient que quand le sens et le niveau tirent en sens contraire. Un rythme déjà rédigé
    (« au plateau depuis novembre 2025 ») est repris tel quel, avec sa capitale.
    """
    rythme = re.sub(r" vs les \d+ précédents", "", rythme or "").strip()
    if rythme[:1] in "+−-" and rythme:
        tete = f"{_SENS.get(status, 'Stable')} ({rythme})"
    else:
        tete = rythme[:1].upper() + rythme[1:] if rythme else _SENS.get(status, "Stable")
    if not niveau:
        return f"{tete}."
    contraire = ((status == "up" and " sous " in f" {niveau}")
                 or (status == "down" and "au-dessus" in niveau))
    # Insécable avant « % » : « 16 » et « % » ne se séparent pas en fin de ligne.
    return f"{tete}, {'mais ' if contraire else ''}{niveau}.".replace(" %", "\u00a0%")


def phrase_ventes_neuf(vn: dict | None, st_chantiers: str | None) -> str:
    """Les ventes du neuf, dites après les chantiers : « Les ventes, elles, reculent :
    117 000 sur un an tous acheteurs, 35 % sous 2018-19. » Vide sans ECLN tous acquéreurs.
    Le périmètre se nomme : la page Neuf prévoit par ailleurs les ventes aux seuls
    particuliers."""
    if not vn or not vn.get("spark"):
        return ""
    sv = _serie((p["date"], p["v"]) for p in vn["spark"])
    ref = [v for d, v in sv.items() if vn["ref"][0] <= d[:4] <= vn["ref"][1]]
    x = sv[max(sv)]
    ecart = (x / statistics.mean(ref) - 1) * 100
    verbe = {"up": "progressent", "down": "reculent"}.get(vn["status"], "stagnent")
    sujet = "Les ventes aussi" if vn["status"] == st_chantiers else "Les ventes, elles,"
    return (f" {sujet} {verbe} : {milliers(round(x) * 1000).replace(' ', chr(160))} sur un an tous acheteurs, {abs(ecart):.0f} % "
            f"{'sous' if ecart < 0 else 'au-dessus de'} {vn['ref'][0]}-{vn['ref'][1][2:]}.")\
        .replace(" %", "\u00a0%").replace(" :", "\u00a0:")


def phrase_renovation(v: float, moyenne: float) -> str:
    """Un solde d'opinion se lit en mots : il compte des entreprises, pas des travaux."""
    tete = ("Autant d'entreprises signalent une hausse d'activité qu'une baisse." if round(v) == 0
            else "Plus d'entreprises signalent une baisse d'activité qu'une hausse." if v < 0
            else "Plus d'entreprises signalent une hausse d'activité qu'une baisse.")
    return f"{tete} En moyenne sur 2010-19\u00a0: {_signe(moyenne, 0, '')}."


def _clause_credit(c: dict) -> str:
    p = c.get("projection")
    if p:
        delta = p["valeur"] - c["dernier"]
        if delta >= 0.1:
            return "le crédit devrait renchérir"
        if delta <= -0.1:
            return "le crédit devrait baisser"
    an = c.get("variation_an")
    if an is None or abs(an) < 0.1:
        return "le crédit est stable"
    return "le crédit renchérit" if an > 0 else "le crédit baisse"


def _clause_ancien(c: dict) -> str:
    return {"up": "l'ancien progresse", "down": "l'ancien recule"}.get(c.get("status"),
                                                                          "l'ancien plafonne")


def _clause_neuf(c: dict, quoi: str = "les chantiers de logements") -> str:
    """Ventes ou chantiers : le sujet est NOMMÉ (les chantiers, sur la Synthèse). Les deux peuvent aller en sens contraire, et
    « le neuf recule » (Synthèse) contredisait « le neuf repart » (page Neuf)."""
    st, z = c.get("status"), c.get("z_niveau", 0)
    if st == "up":
        return f"{quoi} repartent de très bas" if z <= -2 else f"{quoi} repartent"
    if st == "down":
        return f"{quoi} reculent encore" if z <= -1.2 else f"{quoi} reculent"
    return f"{quoi} restent au plus bas" if z <= -2 else f"{quoi} stagnent"


def titre(cadrans: list[dict]) -> str:
    """Le titre de la Synthèse : une proposition par marché, dans l'ordre des lignes.

    « Le crédit devrait renchérir, l'ancien plafonne, et les chantiers de logements repartent. » Titre
    générique si un des trois marchés manque : jamais un titre à moitié vrai.
    """
    par = {c["cle"]: c for c in cadrans}
    if not all(k in par for k in ("credit", "ancien", "neuf")):
        return "Le marché du logement ce mois-ci"
    a, b, c = _clause_credit(par["credit"]), _clause_ancien(par["ancien"]), _clause_neuf(par["neuf"])
    return f"{a[0].upper()}{a[1:]}, {b}, et {c}."


def _clause_locaux(c: dict) -> str:
    st, z = c.get("status"), c.get("z_niveau", 0)
    if st == "up":
        return "le non résidentiel repart de très bas" if z <= -2 else "le non résidentiel repart"
    if st == "down":
        return "le non résidentiel recule"
    return "le non résidentiel stagne"


def titres_pages(cadrans: list[dict]) -> dict:
    """Le titre et le sous-titre des pages Neuf, Non résidentiel et Crédit (2026-12-14) :
    la même lecture que leur ligne de la Synthèse, dite en tête de page. Une page dont la
    ligne manque n'a pas de titre généré : elle garde son titre statique."""
    par = {c["cle"]: c for c in cadrans}
    out = {}
    # Le neuf titre en LOGEMENTS mis en chantier, comme l'accueil (choix de Baptiste, 2026-12-23).
    if "neuf" in par:
        c = par["neuf"]
        out["neuf"] = {"titre": f"{c['valeur']} logements commencés sur un an : "
                                f"{_clause_neuf(c, 'les chantiers')}.", "sous_titre": c["phrase"]}
    if "locaux" in par:
        c = par["locaux"]
        out["locaux"] = {"titre": f"{c['valeur']} de locaux commencés sur un an : "
                                  f"{_clause_locaux(c)}.", "sous_titre": c["phrase"]}
    if "credit" in par:
        c = par["credit"]
        verbe = _clause_credit(c).removeprefix("le crédit ")
        p = c.get("projection")
        out["credit"] = {"titre": f"Le crédit immobilier est à {c['valeur']} et {verbe}.",
                         "sous_titre": c["phrase"] + (f" {p['court']}" if p else "")}
    return {k: {c: v.replace(" %", "\u00a0%").replace(" :", "\u00a0:") for c, v in d.items()} for k, d in out.items()}


def _mois_long(date: str) -> str:
    noms = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
            "septembre", "octobre", "novembre", "décembre")
    return f"{noms[int(date[5:7]) - 1]} {date[:4]}"


def _ligne(groupe, nom, sous, serie, genre, fmt_dernier, colonnes):
    mu, sd = _normale(serie)
    dernier = max(serie)
    cellules = []
    for d in colonnes:
        if d not in serie or not sd:
            cellules.append({"t": "—", "b": None})
            continue
        x = serie[d]
        z = (x - mu) / sd
        if genre == "vol":
            t = _signe((x / mu - 1) * 100, 0, " %")
        elif genre == "taux":
            t = _signe(x - mu, 1, " pt")
        else:
            t = _signe(x - mu, 0, " pt")
        # La couleur dit l'EFFET sur l'activité : un taux au-dessus de sa normale freine.
        cellules.append({"t": t, "b": classe(-z if genre == "taux" else z)})
    return {"groupe": groupe, "nom": nom, "sous": sous, "dernier": fmt_dernier(serie[dernier]),
            "date": _mois(dernier), "cellules": cellules}


def _autre(r: dict, mu: float, sd: float, texte: str) -> dict:
    """Le chiffre d'un autre prévisionniste, posé sous la jauge (en milliers comme la série)."""
    v = (r["lo"] + r["hi"]) / 2 / 1000
    return {"court": r["court"], "url": r["url"], "annee": r["annee"], "z": (v - mu) / sd, "texte": texte}


def construire(synthese: dict, macro: dict, chantiers: dict | None = None,
               reperes_ancien: list | None = None, repere_neuf: dict | None = None,
               fin_ancien: dict | None = None) -> dict:
    marches = synthese["marches"]
    ventes = _serie((p["date"], p["v"]) for p in marches[2]["spark"])
    fin = max(ventes)
    annee, mois = int(fin[:4]), int(fin[5:7])
    colonnes = []
    for k in range(NB_MOIS - 1, -1, -1):
        m = (annee * 12 + mois - 1) - k
        colonnes.append(f"{m // 12}-{m % 12 + 1:02d}-01")

    def niveaux(cle):
        return _serie((r["date"], r["level_k"]) for r in synthese["chart"]["rows"] if r["key"] == cle)

    def taux(nom):
        return _serie((r["date"], r["value"]) for r in macro["rates"]["rows"]
                      if r["series"].startswith(nom))

    # ---- les cadrans « aujourd'hui » : dernier chiffre publié, pas une estimation ------
    cadrans = []
    for cle, nom, note, i, (label, path) in _CADRANS:
        m = marches[i]
        serie = _serie((p["date"], p["v"]) for p in m["spark"])
        mu, sd = _normale(serie)
        z = (serie[max(serie)] - mu) / sd
        # L'ancien en nombre entier (« 947 000 », pas « 947 k ») : l'unité se lit dessous.
        valeur = (milliers(round(serie[max(serie)]) * 1000) if cle == "ancien" else m["valeur"])
        cadrans.append({"cle": cle, "nom": nom, "note": note, "valeur": valeur,
                        "rythme": m["rythme"], "niveau": m["niveau"], "z": z, "z_niveau": z,
                        "status": m.get("status"),
                        "phrase": phrase_marche(m.get("status"), m["rythme"], m["niveau"]),
                        "ecart_types": _ecarts_types(z),
                        "ecart_court": _ecart_affiche(m["niveau"])
                                       or _signe((serie[max(serie)] / mu - 1) * 100, 0, " %"),
                        "tendance": _tendance(serie), "normale": mu,
                        "lien": {"label": label, "path": path}})
    # ---- le neuf en MISES EN CHANTIER (cumul 12 mois), les ventes dans la phrase ---------
    mises = niveaux("mises")
    if mises:
        mu_n, sd_n = _normale(mises)
        d_n = max(mises)
        x = mises[d_n]
        avant = mises.get(f"{int(d_n[:4]) - 1}{d_n[4:]}")
        an_n = (x / avant - 1) * 100 if avant else None
        st = None if an_n is None else "up" if an_n > 2 else "down" if an_n < -2 else "flat"
        ecart = (x / mu_n - 1) * 100
        niveau = f"{abs(ecart):.0f} % {'sous' if ecart < 0 else 'au-dessus de'} la normale 2010-19"
        rythme = "" if an_n is None else f"{_signe(an_n, 0, ' %')} sur un an"
        z = (x - mu_n) / sd_n
        cadrans.append({"cle": "neuf", "nom": "Logement neuf",
                        "note": "logements commencés sur un an", "valeur": milliers(round(x) * 1000),
                        "rythme": rythme, "niveau": niveau, "z": z, "z_niveau": z, "status": st,
                        "phrase": phrase_marche(st, rythme, niveau)
                                  + phrase_ventes_neuf(synthese.get("ventes_neuf"), st),
                        "ecart_types": _ecarts_types(z), "ecart_court": _signe(ecart, 0, " %"),
                        "tendance": _tendance(mises), "normale": mu_n, "mois": _mois_long(d_n),
                        "lien": {"label": "Logement neuf", "path": "/neuf"}})
    # ---- la rénovation : un solde d'opinion, pas un volume (rien de public en volume) -----
    reno = _serie((p["date"], p["v"]) for p in marches[3]["spark"])
    if reno:
        mu_r, sd_r = _normale(reno)
        d_r = max(reno)
        z = (reno[d_r] - mu_r) / sd_r
        cadrans.append({"cle": "renovation", "nom": "Rénovation", "note": "artisans du second œuvre : hausses d'activité moins baisses",
                        "valeur": _signe(reno[d_r], 0, ""), "rythme": "", "niveau": "",
                        "z": z, "z_niveau": z, "status": marches[3].get("status"),
                        "phrase": phrase_renovation(reno[d_r], mu_r),
                        "ecart_types": _ecarts_types(z), "ecart_court": f"{_signe(mu_r, 0, '')} en moyenne",
                        "pied": f"Enquête INSEE, {_mois_long(d_r)}\u00a0: une opinion d'entreprises, "
                                "pas un volume de travaux.",
                        "tendance": _tendance(reno), "normale": mu_r,
                        "lien": {"label": "Crédit et conjoncture", "path": "/macro"}})

    credit = taux("Taux Cr")
    mu, sd = _normale(credit)
    dernier = max(credit)
    an = f"{int(dernier[:4]) - 1}{dernier[4:]}"
    ecart = credit[dernier] - mu
    cadrans.append({
        "cle": "credit", "nom": "Crédit", "note": "taux moyen, toutes durées",
        "valeur": f"{_fr(credit[dernier], 2)} %",
        "rythme": f"{pt(credit[dernier] - credit[an])} sur un an" if an in credit else "",
        "niveau": f"{pt(ecart)} vs la normale {REF[0]}-{str(REF[1])[2:]} : "
                  + ("le taux freine l'activité" if ecart > 0 else "le taux porte l'activité"),
        # Cadran lu en EFFET : l'aiguille penche à gauche quand le taux est haut.
        "z": -(ecart / sd), "z_niveau": ecart / sd, "ecart_types": _ecarts_types(ecart / sd),
        "dernier": credit[dernier],
        "variation_an": credit[dernier] - credit[an] if an in credit else None,
        "phrase": (f"{_fr(ecart, 1)} pt {'au-dessus' if ecart > 0 else 'au-dessous'} de la "
                   f"normale {REF[0]}-{str(REF[1])[2:]} : il "
                   f"{'freine' if ecart > 0 else 'porte'} l'activité.").replace(" :", "\u00a0:"),
        "ecart_court": _signe(ecart, 1, " pt"),
        "gauche": "favorable à l'activité", "droite": "défavorable", "tendance": _tendance(credit), "normale": mu,
        "lien": {"label": "Crédit et conjoncture", "path": "/macro"}})

    # ---- la prévision (ancien seulement) et la courbe ----------------------------------
    mu, sd = _normale(ventes)
    tr = synthese.get("trajectoire")
    courbe = {"historique": [[d, v] for d, v in sorted(ventes.items()) if d >= HISTORIQUE_DEPUIS],
              "normale": mu, "ref": list(REF), "prevision": []}
    prevision = horizon = None
    if tr:
        pred, lo, hi = (tr[c] / 1000 for c in ("predicted", "lo", "hi"))
        prevision = {"date": tr["target_date"], "mois": tr["target_month"], "valeur": pred,
                     "ecart_pct": (pred / mu - 1) * 100, "z": (pred - mu) / sd,
                     "z_bas": (lo - mu) / sd, "z_haut": (hi - mu) / sd,
                     "ecart_types": _ecarts_types((pred - mu) / sd),
                     "fourchette": f"{_signe((lo - mu) / sd, 1, '')} à {_signe((hi - mu) / sd, 1, '')}"}
        courbe["prevision"] = [{"date": t["date"], "v": t["predicted"] / 1000,
                                "bas": t["lo"] / 1000, "haut": t["hi"] / 1000} for t in tr["trajet"]]
        # La phrase de fiabilité est celle de la Synthèse (horizon 7-12), pas une réécriture.
        plages = (synthese.get("horizons") or {}).get("plages") or []
        horizon = next(({"titre": p["titre"], "texte": p["texte"]} for p in plages
                        if p["plage"] == "7-12"), None)

    # ---- les projections posées sur les lignes de marché (ancien et crédit seulement) ---
    par = {c["cle"]: c for c in cadrans}
    if fin_ancien:
        # À la fin de l'année, l'échéance des titres et celle des autres prévisionnistes
        # (2026-12-22) ; l'autre chemin de crédit dans le texte, jamais sur la jauge.
        mu_a, sd_a = _normale(_serie((p["date"], p["v"]) for p in marches[2]["spark"]))
        F = fin_ancien
        niveau = f"{milliers(round(F['v'], -3))} {F['quand']}"
        autre = ("" if F["v_oat"] is None else
                 f", {milliers(round(F['v_oat'], -4))} s'il suit les taux de marché")
        par["ancien"]["projection"] = {
            "z": (F["v"] / 1000 - mu_a) / sd_a, "mois": F["label"],
            "texte": f"Baromètre\u00a0: {niveau} à taux de crédit inchangé{autre}", "fiche": niveau}
        par["ancien"]["autres"] = [
            _autre(r, mu_a, sd_a, f"{milliers(r['lo'])} en {r['annee']}"
                   + (f", {r['hypothese']}" if r.get("hypothese") else ""))
            for r in reperes_ancien or []]
    if chantiers and "neuf" in par:
        fin_n = chantiers["prevision"][-1]
        mu_n, sd_n = _normale(mises)
        mois_fin = mois_annee(fin_n["date_fin"])
        par["neuf"]["projection"] = {
            "z": (fin_n["pred"] / 1000 - mu_n) / sd_n, "mois": mois_fin,
            "texte": f"Baromètre\u00a0: {milliers(round(fin_n['pred'], -3))} à fin {mois_fin}",
            "fiche": f"{milliers(round(fin_n['pred'], -3))} à fin {mois_fin}"}
        if repere_neuf:
            par["neuf"]["autres"] = [_autre(repere_neuf, mu_n, sd_n,
                f"{milliers(repere_neuf['lo'])} pour l'année {repere_neuf['annee']}")]
    projete = ((synthese.get("signal") or {}).get("courbe") or {}).get("projete") or []
    if projete:
        fin_p = projete[-1]
        mu_c, sd_c = _normale(credit)
        # Un chemin plus rapide que tout ce que le crédit a connu : le niveau, pas la date.
        quand = "au plus tôt en" if synthese["signal"].get("date_incertaine") else "en"
        par["credit"]["projection"] = {
            "z": (fin_p["v"] - mu_c) / sd_c, "valeur": fin_p["v"], "mois": _mois_long(fin_p["date"]),
            "texte": f"vers {_fr(fin_p['v'], 2)} %, {quand} {_mois_long(fin_p['date'])}",
            "fiche": f"vers {_fr(fin_p['v'], 2)} %, {quand} {_mois_long(fin_p['date'])}",
            "court": f"Attendu vers {_fr(fin_p['v'], 2)} %, {quand} {_mois_long(fin_p['date'])}."}
    # Ordre de lecture validé le 2026-12-14 (la rénovation, cinquième, le 2026-12-22).
    cadrans = [par[k] for k in ("credit", "ancien", "neuf", "locaux", "renovation") if k in par]
    par["locaux"]["pied"] = "Le Baromètre ne publie pas de prévision sur ce marché."
    # Ce que la FFB attend de l'ACTIVITÉ (un volume de travaux) : dit sous la jauge, sans point
    # dessus, parce que ce n'est ni notre série ni son unité.
    for x in (repere_neuf or {}).get("marches", []):
        if x.get("cle") in par:
            evo = _signe(x["evolution_pct"], 0 if x["evolution_pct"] == int(x["evolution_pct"]) else 1, " %")
            par[x["cle"]]["autres"] = [{
                "court": repere_neuf["court"], "url": repere_neuf["url"], "annee": repere_neuf["annee"],
                "texte": (f"activité {evo} en {repere_neuf['annee']}"
                          + (f", {x['detail']}" if x.get("detail") else "")).replace(" %", "\u00a0%")}]

    # ---- la carte : ce que les cadrans ne montrent pas ---------------------------------
    lignes = [
        _ligne("Neuf", "Mises en chantier", "logements sur 12 mois", niveaux("mises"), "vol",
               lambda v: f"{v:.0f} k", colonnes),
        _ligne("Neuf", "Permis de construire", "logements sur 12 mois", niveaux("permis"), "vol",
               lambda v: f"{v:.0f} k", colonnes),
        _ligne("Crédit et taux", "OAT 10 ans", "", taux("OAT 10"), "taux",
               lambda v: f"{_fr(v, 2)} %", colonnes),
        _ligne("Rénovation", "Second œuvre", "solde d'opinion INSEE",
               _serie((p["date"], p["v"]) for p in marches[3]["spark"]), "solde",
               lambda v: _signe(v, 0, ""), colonnes),
    ]
    return {"bornes_z": list(BORNES_Z), "ref_label": f"{REF[0]}-{str(REF[1])[2:]}",
            "titre": titre(cadrans), "pages": titres_pages(list(par.values())), "cadrans": cadrans,
            # Hors des lignes affichées : la fiche du mois le reprend (2026-12-22).
            "neuf_m2": par.get("neuf_m2"), "prevision": prevision, "courbe": courbe, "horizon": horizon,
            "carte": {"colonnes": [_mois(d) for d in colonnes], "lignes": lignes}}
