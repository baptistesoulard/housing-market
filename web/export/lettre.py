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
#: La comparaison « il y a un mois » : la dernière prévision publiée au moins tant de jours avant.
RECUL_JOURS = 21


def _json(nom: str) -> dict:
    with open(os.path.join(DONNEES, nom), encoding="utf-8") as f:
        return json.load(f)


def nombre(v: float, pas: int = 1000) -> str:
    return f"{int(round(v / pas)) * pas:,}".replace(",", "\u00a0")


def valeur_cadran(cle: str, v: float) -> str:
    """Une valeur de la tendance d'un cadran, dans l'unité affichée."""
    if cle in ("ancien", "neuf"):          # en milliers
        return nombre(v * 1000)
    if cle == "credit":
        return f"{v:.2f}\u00a0%".replace(".", ",")
    if cle == "locaux":                    # en millions de m²
        return f"{v:.1f}\u00a0M\u00a0m²".replace(".", ",")
    return f"{v:.0f}".replace("-", "−")    # solde d'opinion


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
    par = {c["cle"]: c for c in cadrans["cadrans"]}
    fiche = comp["fiche"]
    lignes = {l["cle"]: l for l in fiche["lignes"]}
    marches = []
    for cle, nom in MARCHES:
        if cle not in par:
            continue
        c, tendance = par[cle], par[cle].get("tendance") or []
        marches.append({"cle": cle, "nom": nom, "valeur": c["valeur"], "unite": lignes[cle]["note"],
                        "phrase": c["phrase"],
                        "avant": valeur_cadran(cle, tendance[-2][1]) if len(tendance) > 1 else None})
    bout = (comp.get("ancien") or {}).get("bout")
    precedente = None
    if bout:
        precedente = prevision_precedente(bout["date"], jour - dt.timedelta(days=RECUL_JOURS))
    return {"jour": jour, "titre": cadrans["titre"], "marches": marches, "bout": bout,
            "precedente": precedente, "chantiers": lignes.get("neuf", {}).get("ensuite"),
            "surveiller": fiche["surveiller"], "score": fiche.get("score")}


def mois(jour: dt.date) -> str:
    return f"{MOIS[jour.month - 1]} {jour.year}"


def objet(f: dict) -> str:
    return f"{MOIS[f['jour'].month - 1].capitalize()} : {f['titre'][0].lower()}{f['titre'][1:]}"


def apercu_texte(f: dict) -> str:
    b = f["bout"]
    return f"Ventes anciennes : {nombre(b['v'])} attendues {b['quand']}." if b else f["titre"]


def phrase_prevision(f: dict) -> str:
    b, p = f["bout"], f["precedente"]
    morceaux = []
    if p is not None:
        maintenant = nombre(b["v"])
        if nombre(p) == maintenant:
            morceaux.append("Inchangée par rapport au mois dernier.")
        else:
            sens = "En hausse" if b["v"] > p else "En baisse"
            if abs(b["v"] / p - 1) < 0.01:
                sens = "Presque inchangée"
            morceaux.append(f"{sens} : {nombre(p)} il y a un mois.")
    if b.get("v_oat") is not None:
        morceaux.append(f"Si le crédit suit les taux de marché : {nombre(b['v_oat'], 10000)}.")
    return " ".join(morceaux)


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
{interieur}
</td></tr></table></td></tr></table></body></html>"""


def lettre_html(f: dict, base_images: str = SITE, desinscription: str = "{{ unsubscribe }}",
                mot: str = "") -> str:
    rangs = []
    for m in f["marches"]:
        avant = (f'<div style="font-size:14px;color:{MUT}">{_e(m["avant"])} un mois plus tôt</div>'
                 if m["avant"] else "")
        rangs.append(
            f'<tr><td width="56" valign="top" style="padding:12px 10px 12px 0;border-bottom:1px solid {BORD}">'
            f'{_image(m["cle"], 48, base_images)}</td>'
            f'<td width="128" valign="top" style="padding:12px 12px 12px 0;border-bottom:1px solid {BORD}">'
            f'<div style="font-family:{SERIF};font-size:21px;font-weight:600;white-space:nowrap">{_e(m["valeur"])}</div>'
            f'<div style="font-size:13px;color:{MUT}">{_e(m["unite"])}</div></td>'
            f'<td valign="top" style="padding:12px 0;border-bottom:1px solid {BORD}">'
            f'<div style="font-weight:700">{_e(m["nom"])}</div><div>{_e(m["phrase"])}</div>{avant}</td></tr>')

    prevision = ""
    b = f["bout"]
    if b:
        chantiers = (f'<div style="border-top:1px solid {BORD};margin-top:12px;padding-top:12px">'
                     f'Chantiers : {_e(f["chantiers"])}.</div>') if f["chantiers"] else ""
        prevision = (
            _h2("Notre prévision, et ce qu'elle est devenue")
            + f'<div style="background:#ffffff;border:1px solid {BORD};padding:16px 18px">'
            f'{_image("previsions", 48, base_images)}'
            f'<div style="font-size:14px;color:{MUT}">Ventes anciennes à {_e(b["quand"])}, crédit inchangé</div>'
            f'<div style="font-family:{SERIF};font-size:36px;font-weight:600;color:{ACC}">{nombre(b["v"])}</div>'
            f'<div>{_e(phrase_prevision(f))}</div>'
            f'<div style="font-size:14px;color:{MUT};margin-top:6px">Huit fois sur dix, le réel devrait tomber entre '
            f'{nombre(b["lo"], 10000)} et {nombre(b["hi"], 10000)}.</div>{chantiers}</div>'
            + _lien("Comprendre la prévision", "/previsions"))

    surveiller = ""
    if f["surveiller"]:
        # La fiche numérote ses deux scénarios ; la lettre nomme le second par son chiffre.
        second = (f"les ventes suivent le scénario à {nombre(b['v_oat'], 10000)}"
                  if b and b.get("v_oat") is not None else "il suit le second scénario")
        points = "".join(f'<li style="margin-bottom:6px"><strong>{_e(p["titre"])}</strong> '
                         f'{_e(p["texte"].replace("il suit le second scénario", second))}</li>'
                         for p in f["surveiller"])
        surveiller = _h2("À surveiller") + f'<ol style="margin:0;padding-left:20px">{points}</ol>'

    interieur = (
        f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td>{_marque(base_images)}</td>'
        f'<td align="right" style="font-size:14px;color:{MUT}">La lettre de {mois(f["jour"])}</td></tr></table>'
        f'<div style="border-top:2px solid {INK};margin-top:10px"></div>'
        + (f'<p style="margin:16px 0 0">{_e(mot)}</p>' if mot else "") +
        f'<h1 style="margin:18px 0 0;font-family:{SERIF};font-size:26px;line-height:1.2">{_e(f["titre"])}</h1>'
        f'<div style="width:104px;height:6px;background:{BRIQUE};margin-top:14px;font-size:0;line-height:0">&nbsp;</div>'
        + _h2("Ce qui a bougé ce mois-ci")
        + f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0">{"".join(rangs)}</table>'
        + _lien("Voir la synthèse", "/synthese")
        + prevision + surveiller
        + f'<p style="margin:22px 0 0">{_bouton("La fiche d’une page, à transmettre", SITE + "/fiche")}</p>'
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
    lignes += [f"• {m['nom']} : {m['valeur']} ({m['unite']})" for m in f["marches"]
               if m["cle"] in ("ancien", "neuf", "credit")]
    b = f["bout"]
    if b:
        lignes += ["", f"Notre modèle attend {nombre(b['v'])} ventes anciennes {b['quand']} "
                       f"(entre {nombre(b['lo'], 10000)} et {nombre(b['hi'], 10000)}, huit fois sur dix)."]
    lignes += ["", "Le détail en une page, lien en premier commentaire.", "", f"Lien : {SITE}/fiche"]
    return "\n".join(lignes)


def image_linkedin_html(f: dict, base_images: str = SITE) -> str:
    """La carte qui accompagne le post (1080 px de large, à capturer)."""
    cases = "".join(
        f'<div style="flex:1">{_image(m["cle"], 96, base_images)}<div style="font-family:{SERIF};font-size:50px;'
        f'font-weight:600;white-space:nowrap">{_e(m["valeur"])}</div><div style="font-size:24px;color:{MUT}">'
        f'{_e(m["unite"])}</div></div>' for m in f["marches"] if m["cle"] in ("ancien", "neuf", "credit"))
    b = f["bout"]
    bas = (f'<div style="border-top:2px solid {BORD};margin-top:36px;padding-top:24px;font-size:28px">Notre prévision : '
           f'<strong style="color:{ACC}">{nombre(b["v"])} ventes</strong> anciennes {_e(b["quand"])}</div>') if b else ""
    return (f'<!DOCTYPE html><meta charset="utf-8"><body style="margin:0;width:1080px;background:{BG};color:{INK};'
            f'font-family:{SANS}"><div style="padding:64px">{_marque(base_images, 34)}'
            f'<div style="font-family:{SERIF};font-size:50px;font-weight:600;line-height:1.2;margin-top:40px">{_e(f["titre"])}</div>'
            f'<div style="width:190px;height:11px;background:{BRIQUE};margin-top:26px"></div>'
            f'<div style="display:flex;gap:28px;margin-top:40px">{cases}</div>{bas}</div></body>')
