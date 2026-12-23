"""La lettre mensuelle (maquette du 2026-12-22) : e-mail, confirmation et post LinkedIn.

RANGE ce que le site publie déjà, comme la fiche du mois : lignes, scénarios, points à
surveiller et score viennent de `comparaisons.json`, les phrases et le titre de
`synthese_cadrans.json`, la prévision d'il y a un mois de l'archive en direct. Aucune
dépendance hors bibliothèque standard : le job d'envoi n'installe rien.
"""
from __future__ import annotations

import csv
import datetime as dt
import html
import json
import os
import re

_HERE = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.normpath(os.path.join(_HERE, "..", ".."))
DONNEES = os.path.join(RACINE, "web", "observable", "src", "data")
ARCHIVE = os.path.join(RACINE, "data", "forecast_archive.csv")
SITE = "https://barometre-logement.com"

INK, ACC, BRIQUE, MUT, BG, BORD, LIEN = "#1F2A3C", "#A3360F", "#C2410C", "#4A5568", "#FCFBF7", "#E5E0D6", "#1557A8"
SANS = "'Source Sans 3','Segoe UI',Helvetica,Arial,sans-serif"
SERIF = "'Source Serif 4',Georgia,'Times New Roman',serif"

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
        "octobre", "novembre", "décembre"]
#: (clé du cadran, nom affiché), dans l'ordre de la lettre.
MARCHES = [("ancien", "Logement ancien"), ("neuf", "Logement neuf"), ("credit", "Crédit immobilier"),
           ("locaux", "Non résidentiel"), ("renovation", "Rénovation")]
#: La brique pâle de la prévision, sur les barres.
PALE = "#F6DDD0"
#: La comparaison « il y a un mois » : la dernière prévision publiée au moins tant de jours avant.
RECUL_JOURS = 21


def _json(nom: str) -> dict:
    with open(os.path.join(DONNEES, nom), encoding="utf-8") as f:
        return json.load(f)


def nombre(v: float, pas: int = 1000) -> str:
    return f"{int(round(v / pas)) * pas:,}".replace(",", "\u00a0")


def prevision_precedente(cible: str, avant: dt.date, chemin: str = ARCHIVE) -> float | None:
    """La prévision EN DIRECT pour le mois `cible`, telle que publiée au plus tard `avant`."""
    meilleur = None
    with open(chemin, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if (r["kind"] == "archive" and r["target_month"] == cible and r["run_date"] <= avant.isoformat()
                    and (meilleur is None or r["run_date"] > meilleur["run_date"])):
                meilleur = r
    return float(meilleur["predicted"]) if meilleur else None


def faits() -> dict:
    comp, cadrans = _json("comparaisons.json"), _json("synthese_cadrans.json")
    jour = dt.date.fromisoformat(_json("synthese.json")["generated_at"][:10])
    fiche = comp["fiche"]
    par = {c["cle"]: c for c in cadrans["cadrans"]}
    ancien = comp.get("ancien") or {}
    bout = ancien.get("bout")
    precedente = None
    if bout:
        precedente = prevision_precedente(bout["date"], jour - dt.timedelta(days=RECUL_JOURS))
    return {"jour": jour, "titre": cadrans["titre"], "phrase": fiche["phrase"], "tuiles": fiche["tuiles"],
            "aussi": [{"cle": cle, "nom": nom, "phrase": par[cle]["phrase"], "valeur": par[cle]["valeur"],
                       # Un solde d'opinion ne se comprend pas sans son nom.
                       "unite": "solde d'opinion des entreprises" if cle == "renovation" else ""}
                      for cle, nom in (("locaux", "Non résidentiel"), ("renovation", "Rénovation")) if cle in par],
            "barres": barres(ancien), "bout": bout, "precedente": precedente,
            "surveiller": fiche["surveiller"], "score": fiche.get("score")}


def barres(ancien: dict) -> list[dict]:
    """Les ventes anciennes année par année : les années closes, l'année en cours sur douze mois,
    puis l'année visée par la prévision."""
    bout, depart = ancien.get("bout"), ancien.get("depart")
    if not bout or not depart:
        return []
    valeurs = dict((d, v) for d, v in ancien["historique"])
    en_cours = int(depart["date"][:4])
    out = [{"nom": str(a), "v": valeurs[f"{a}-12-01"], "prevu": False}
           for a in range(2019, en_cours) if f"{a}-12-01" in valeurs]
    out.append({"nom": f"{en_cours}*", "v": depart["v"], "prevu": False, "mois": depart["mois"].rsplit(" ", 1)[0]})
    out.append({"nom": bout["date"][:4], "v": bout["v"], "prevu": True})
    return out


def mois(jour: dt.date) -> str:
    return f"{MOIS[jour.month - 1]} {jour.year}"


def objet(f: dict) -> str:
    return f"{MOIS[f['jour'].month - 1].capitalize()} : {f['titre'][0].lower()}{f['titre'][1:]}"


def apercu_texte(f: dict) -> str:
    t = next((t for t in f["tuiles"] if t["cle"] == "ancien"), None)
    return f"Ventes anciennes : {t['prevu']} {t['prevu_note']}." if t else f["titre"]


def phrase_prevision(f: dict) -> str:
    """Ce que la prévision est devenue depuis la lettre d'avant."""
    b, p = f["bout"], f["precedente"]
    if p is None:
        return ""
    if nombre(p) == nombre(b["v"]):
        return "Notre prévision n'a pas bougé depuis le mois dernier."
    sens = "est en hausse" if b["v"] > p else "est en baisse"
    if abs(b["v"] / p - 1) < 0.01:
        sens = "a peu bougé"
    return f"Notre prévision {sens} : elle était de {nombre(p)} il y a un mois."


def _scenario(b: dict) -> str | None:
    """Les ventes si le crédit suit les taux de marché, quand ce chemin mène ailleurs : même règle que le site."""
    if b.get("v_oat") is None or round(b["pct_oat"]) == round(b["pct"]):
        return None
    return nombre(b["v_oat"], 10000)


def _e(s) -> str:
    return html.escape(str(s), quote=False)


def _image(nom: str, taille: int, base: str) -> str:
    return f'<img src="{base}/lettre/{nom}.png" width="{taille}" height="{taille}" alt="" style="display:block;border:0">'


def _marque(base: str, taille: int = 19) -> str:
    return (f'<table role="presentation" cellpadding="0" cellspacing="0"><tr><td style="padding-right:10px">'
            f'{_image("logo", 30, base)}</td><td style="font-family:{SERIF};font-size:{taille}px;font-weight:600;color:{INK}">'
            f'Baromètre du Logement</td></tr></table>')


def _h2(t: str) -> str:
    return f'<h2 style="margin:26px 0 8px;font-family:{SERIF};font-size:20px;line-height:1.25">{_e(t)}</h2>'


def _lien(t: str, chemin: str) -> str:
    return f'<p style="margin:12px 0 0"><a href="{SITE}{chemin}" style="color:{LIEN};font-weight:600">{_e(t)} →</a></p>'


def _bouton(t: str, href: str) -> str:
    return (f'<a href="{href}" style="display:inline-block;background:{ACC};color:#ffffff;font-weight:700;'
            f'padding:11px 18px;border-radius:999px;text-decoration:none">{_e(t)}</a>')


#: Les espaces qu'un retour à la ligne ne doit pas couper.
_COLLEES = re.compile(r" (?=[:;!?%»])|(?<=«) |(?<=\d) (?=(?:pt|M)\b)|(?<=M) (?=m²)")


def _insecables(corps: str) -> str:
    """Espaces insécables dans le texte affiché, jamais dans les balises."""
    return "".join(m if m.startswith("<") else _COLLEES.sub("\u00a0", m)
                   for m in re.split(r"(<[^>]*>)", corps))


def _page(titre: str, preheader: str, interieur: str) -> str:
    """Tables et styles en ligne : ce que les messageries affichent à peu près toutes."""
    return f"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{_e(titre)}</title></head>
<body style="margin:0;padding:0;background:#EDEAE2">
<div style="display:none;max-height:0;overflow:hidden">{_e(preheader)}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td align="center" style="padding:20px 10px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:600px;background:{BG};border:1px solid {BORD}">
<tr><td style="padding:28px 24px;font-family:{SANS};font-size:16px;line-height:1.45;color:{INK};text-align:left">
{_insecables(interieur)}
</td></tr></table></td></tr></table></body></html>"""


def _graphique(barres: list[dict]) -> str:
    """Des barres en tableau : aucune image à fabriquer, et toutes les messageries les affichent."""
    maxi = max(x["v"] for x in barres)
    hauts, noms = [], []
    for x in barres:
        fond = (f"background:{PALE};border:2px dashed {ACC};box-sizing:border-box" if x["prevu"]
                else f"background:{INK}")
        hauts.append(
            f'<td valign="bottom" align="center" style="padding:0 2px">'
            f'<div style="font-size:12px;font-weight:700;color:{ACC if x["prevu"] else INK}">{round(x["v"] / 1000)}</div>'
            f'<div style="height:{round(x["v"] / maxi * 120)}px;{fond};font-size:0;line-height:0">&nbsp;</div></td>')
        noms.append(f'<td align="center" style="padding-top:3px;font-size:12px;color:{MUT}">{x["nom"]}</td>')
    return (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="table-layout:fixed">'
            f'<tr>{"".join(hauts)}</tr><tr>{"".join(noms)}</tr></table>')


def lettre_html(f: dict, base_images: str = SITE, desinscription: str = "{{ unsubscribe }}",
                mot: str = "") -> str:
    """Trois chiffres, les ventes en barres, le reste en deux lignes (maquette v2, 2026-12-22)."""
    rangs = "".join(
        f'<tr><td width="150" valign="top" style="padding:12px 12px 12px 0;border-bottom:1px solid {BORD}">'
        f'{_image(t["cle"], 40, base_images)}<div style="font-family:{SERIF};font-size:28px;font-weight:600;white-space:nowrap">{_e(t["valeur"])}</div>'
        f'<div style="font-size:13px;color:{MUT}">{_e(t["unite"])}</div></td>'
        f'<td valign="top" style="padding:12px 0;border-bottom:1px solid {BORD}">'
        f'<div style="font-weight:700">{_e(t["nom"])}</div><div>{_e(t["contexte"])} '
        f'<span style="color:{ACC};font-weight:700">{"Vers " if t["cle"] == "credit" else ""}'
        f'{_e(t["prevu"])} {_e(t["prevu_note"])}.</span>'
        # La note du crédit redit la fin du contexte.
        + (f' {_e(t["note"])}.' if t["note"] and t["cle"] != "credit" else "")
        + '</div></td></tr>'
        for t in f["tuiles"])

    b, graphique = f["bout"], ""
    if b and f["barres"]:
        mois_en_cours = next((x["mois"] for x in f["barres"] if x.get("mois")), "")
        graphique = (
            _h2("Les ventes anciennes, année par année")
            + f'<div style="font-size:13px;color:{MUT};margin-bottom:8px">en milliers · * sur un an à fin '
              f'{_e(mois_en_cours)} · {f["barres"][-1]["nom"]} : notre prévision</div>'
            + _graphique(f["barres"])
            + f'<p style="margin:10px 0 0;font-size:14px">Huit fois sur dix, {f["barres"][-1]["nom"]} devrait '
              f'finir entre {nombre(b["lo"], 10000)} et {nombre(b["hi"], 10000)}. '
            + (f'Si le crédit suit les taux de marché : {_scenario(b)}. ' if _scenario(b) else "")
            + f'{_e(phrase_prevision(f))}</p>'
            + _lien("Comprendre la prévision", "/previsions"))

    aussi = ""
    if f["aussi"]:
        aussi = _h2("Et aussi") + '<table role="presentation" width="100%" cellpadding="0" cellspacing="0">' + "".join(
            f'<tr><td width="44" valign="top" style="padding:8px 10px 8px 0;border-bottom:1px solid {BORD}">'
            f'{_image(x["cle"], 34, base_images)}</td><td style="padding:8px 0;border-bottom:1px solid {BORD}">'
            f'<strong>{_e(x["nom"])} : {_e(x["valeur"])}{", " + _e(x["unite"]) if x["unite"] else ""}.</strong> '
            f'{_e(x["phrase"])}</td></tr>' for x in f["aussi"]) + "</table>"

    surveiller = ""
    if f["surveiller"]:
        points = "".join(f'<li style="margin-bottom:6px"><strong>{_e(p["titre"])}</strong> {_e(p["texte"])}</li>'
                         for p in f["surveiller"])
        surveiller = _h2("À surveiller") + f'<ol style="margin:0;padding-left:20px">{points}</ol>'

    interieur = (
        f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td>{_marque(base_images)}</td>'
        f'<td align="right" style="font-size:14px;color:{MUT}">La lettre de {mois(f["jour"])}</td></tr></table>'
        f'<div style="border-top:2px solid {INK};margin-top:10px"></div>'
        + (f'<p style="margin:16px 0 0">{_e(mot)}</p>' if mot else "") +
        f'<h1 style="margin:18px 0 0;font-family:{SERIF};font-size:25px;line-height:1.22">{_e(f["phrase"])}</h1>'
        f'<div style="width:104px;height:6px;background:{BRIQUE};margin:14px 0;font-size:0;line-height:0">&nbsp;</div>'
        f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0">{rangs}</table>'
        + graphique + aussi + surveiller
        + f'<p style="margin:22px 0 0">{_bouton("La fiche d’une page, à transmettre", SITE + "/fiche")}</p>'
        + _lien("Toute la synthèse", "/synthese")
        + f'<div style="border-top:1px solid {BORD};margin-top:24px;padding-top:12px;font-size:13px;color:{MUT}">'
        f'<p style="margin:0">Sources : Banque de France, IGEDD, SDES, INSEE, FFB. {_e(f["score"] or "")} '
        f'Pas un conseil en investissement.</p>'
        f'<p style="margin:8px 0 0">Vous recevez cette lettre parce que vous vous êtes inscrit sur '
        f'barometre-logement.com. <a href="{desinscription}" style="color:{LIEN}">Se désinscrire</a></p></div>')
    return _page(objet(f), apercu_texte(f), interieur)


#: En tête de l'e-mail de bienvenue, qui est la lettre du mois.
MOT_BIENVENUE = "Bienvenue. Votre inscription est confirmée : voici la lettre du mois."


def confirmation_html() -> str:
    """Le modèle « double opt-in » chez Brevo : {{ doubleoptin }} est son lien de confirmation."""
    interieur = (
        _marque(SITE, 17)
        + f'<p style="margin:18px 0 14px">Vous avez demandé à recevoir la lettre mensuelle.</p>'
        + f'<p style="margin:0">{_bouton("Confirmer mon inscription", "{{ doubleoptin }}")}</p>'
        + f'<p style="margin:14px 0 0;font-size:14px;color:{MUT}">Si ce n\'est pas vous, ignorez ce message : '
        f'rien ne sera envoyé.</p>')
    return _page("Confirmez votre inscription", "Un clic pour recevoir la lettre.", interieur)


def post_linkedin(f: dict) -> str:
    lignes = [f"Logement, {mois(f['jour'])} : {f['titre'][0].lower()}{f['titre'][1:]}", ""]
    lignes += [f"• {t['nom']} : {t['valeur']} ({t['unite']})" for t in f["tuiles"]]
    b = f["bout"]
    if b:
        lignes += ["", f"Notre modèle attend {nombre(b['v'])} ventes anciennes {b['quand']} "
                       f"(entre {nombre(b['lo'], 10000)} et {nombre(b['hi'], 10000)}, huit fois sur dix)."
                       + (f" Si le crédit suit les taux de marché : {_scenario(b)}." if _scenario(b) else "")]
    lignes += ["", "Le détail en une page, lien en premier commentaire.", "", f"Lien : {SITE}/fiche"]
    return "\n".join(lignes)


def image_linkedin_html(f: dict, base_images: str = SITE) -> str:
    """La carte qui accompagne le post (1080 px de large, à capturer)."""
    cases = "".join(
        f'<div style="flex:1">{_image(m["cle"], 96, base_images)}<div style="font-family:{SERIF};font-size:50px;'
        f'font-weight:600;white-space:nowrap">{_e(m["valeur"])}</div><div style="font-size:24px;color:{MUT}">'
        f'{_e(m["unite"])}</div></div>' for m in f["tuiles"])
    b = f["bout"]
    bas = (f'<div style="border-top:2px solid {BORD};margin-top:36px;padding-top:24px;font-size:28px">Notre prévision : '
           f'<strong style="color:{ACC}">{nombre(b["v"])} ventes</strong> anciennes {_e(b["quand"])}'
           + (f', {_scenario(b)} si le crédit suit les taux de marché' if _scenario(b) else "") + '</div>') if b else ""
    return (f'<!DOCTYPE html><meta charset="utf-8"><body style="margin:0;width:1080px;background:{BG};color:{INK};'
            f'font-family:{SANS}"><div style="padding:64px">{_marque(base_images, 34)}'
            f'<div style="font-family:{SERIF};font-size:50px;font-weight:600;line-height:1.2;margin-top:40px">{_e(f["titre"])}</div>'
            f'<div style="width:190px;height:11px;background:{BRIQUE};margin-top:26px"></div>'
            f'<div style="display:flex;gap:28px;margin-top:40px">{cases}</div>{bas}</div></body>')
