"""La lettre mensuelle chez Brevo. Ce script ne l'ENVOIE jamais aux abonnés : il prépare un
brouillon et s'en envoie un essai ; l'envoi se décide dans Brevo, après lecture.

    python envoyer_lettre.py --apercu DOSSIER   # écrit les fichiers, sans réseau
    python envoyer_lettre.py --modele           # crée le modèle de confirmation (une fois)
    python envoyer_lettre.py --bienvenue        # met à jour le modèle de bienvenue
    python envoyer_lettre.py --brouillon        # bienvenue à jour, brouillon du mois + essai

L'e-mail de bienvenue part d'une automatisation réglée dans Brevo (contact ajouté à la
liste) ; ce script ne fait que tenir son modèle aux chiffres du mois.

Variables : BREVO_API_KEY, BREVO_LIST_ID, LETTRE_EXPEDITEUR (adresse validée chez Brevo),
LETTRE_TEST (votre adresse, pour l'essai). Sans BREVO_API_KEY, rien n'est fait.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import urllib.error
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "web", "export"))
import lettre as L  # noqa: E402

API = "https://api.brevo.com/v3"
NOM_EXPEDITEUR = "Baromètre du Logement"
#: « Rien de neuf, pas d'e-mail » : des données publiées depuis moins de tant de jours.
FRAICHEUR_JOURS = 35
#: Le nom par lequel le modèle de bienvenue se retrouve chez Brevo : ne pas le changer.
MODELE_BIENVENUE = "Lettre : bienvenue"


def appel(chemin: str, corps: dict | None = None, methode: str | None = None) -> dict:
    req = urllib.request.Request(
        API + chemin, data=None if corps is None else json.dumps(corps).encode(), method=methode,
        headers={"api-key": os.environ["BREVO_API_KEY"], "content-type": "application/json",
                 "accept": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        texte = r.read()
    return json.loads(texte) if texte else {}


def du_neuf(jour: dt.date) -> bool:
    limite = (jour - dt.timedelta(days=FRAICHEUR_JOURS)).isoformat()
    return any(e["date"] >= limite and any(i.startswith("Nouvelles données") for i in e["items"])
               for e in L._json("changements.json")["entrees"])


def nom_campagne(jour: dt.date) -> str:
    return f"Lettre {jour:%Y-%m}"


def expediteur() -> dict:
    return {"name": NOM_EXPEDITEUR, "email": os.environ["LETTRE_EXPEDITEUR"]}


def apercu(dossier: str, base_images: str) -> None:
    os.makedirs(dossier, exist_ok=True)
    f = L.faits()
    for nom, texte in [("lettre.html", L.lettre_html(f, base_images, "#desinscription")),
                       ("confirmation.html", L.confirmation_html()),
                       ("linkedin.txt", L.post_linkedin(f)),
                       ("linkedin.html", L.image_linkedin_html(f, base_images))]:
        with open(os.path.join(dossier, nom), "w", encoding="utf-8") as sortie:
            sortie.write(texte)
    print(f"Objet : {L.objet(f)}")


def modele() -> None:
    r = appel("/smtp/templates", {
        "templateName": "Lettre : confirmation d'inscription", "sender": expediteur(),
        "subject": "Confirmez votre inscription à la lettre du Baromètre du Logement",
        "htmlContent": L.confirmation_html(), "tag": "optin", "isActive": True})
    print(f"BREVO_TEMPLATE_ID = {r['id']}")


def bienvenue() -> None:
    """Crée ou rafraîchit le modèle de l'e-mail de bienvenue : la lettre du mois, précédée d'un mot."""
    f = L.faits()
    corps = {"templateName": MODELE_BIENVENUE, "sender": expediteur(), "isActive": True,
             "subject": "Bienvenue au Baromètre du Logement",
             "htmlContent": L.lettre_html(f, mot=L.MOT_BIENVENUE)}
    modeles = appel("/smtp/templates?limit=100&sort=desc").get("templates") or []
    existant = next((m["id"] for m in modeles if m["name"] == MODELE_BIENVENUE), None)
    if existant:
        appel(f"/smtp/templates/{existant}", corps, "PUT")
    else:
        existant = appel("/smtp/templates", corps)["id"]
    print(f"Modèle de bienvenue n° {existant} aux chiffres du mois.")


def retirer_les_desinscrits() -> None:
    """Le lien de désinscription de l'e-mail de bienvenue bloque l'adresse sans la sortir de la
    liste : sans ce passage, la lettre du mois lui parviendrait encore."""
    expediteur_ = os.environ["LETTRE_EXPEDITEUR"]
    partis, debut = [], 0
    while True:
        r = appel(f"/smtp/blockedContacts?limit=100&offset={debut}&senders={expediteur_}").get("contacts") or []
        partis += [c["email"] for c in r if c.get("senderEmail") == expediteur_
                   and str((c.get("reason") or {}).get("code", "")).startswith("unsubscribed")]
        if len(r) < 100:
            break
        debut += 100
    for i in range(0, len(partis), 150):
        try:
            appel(f"/contacts/lists/{int(os.environ['BREVO_LIST_ID'])}/contacts/remove",
                  {"emails": partis[i:i + 150]})
        except urllib.error.HTTPError as e:
            if e.code != 400:          # 400 : aucune de ces adresses n'est (plus) dans la liste
                raise
    if partis:
        print(f"{len(partis)} désinscription(s) par e-mail reportée(s) sur la liste.")


def brouillon(jour: dt.date) -> None:
    bienvenue()
    retirer_les_desinscrits()
    if not du_neuf(jour):
        print("Rien de neuf depuis un mois : pas de lettre.")
        return
    nom = nom_campagne(jour)
    existantes = appel("/emailCampaigns?limit=50&sort=desc&excludeHtmlContent=true").get("campaigns") or []
    deja = next((c for c in existantes if c["name"] == nom), None)
    if deja and deja.get("status") != "draft":
        print(f"« {nom} » est déjà partie ou programmée : rien à faire.")
        return
    f = L.faits()
    corps = {"name": nom, "subject": L.objet(f), "previewText": L.apercu_texte(f), "sender": expediteur(),
             "htmlContent": L.lettre_html(f),
             "recipients": {"listIds": [int(os.environ["BREVO_LIST_ID"])]}}
    # Un brouillon pas encore envoyé suit la lettre : la relance le réécrit au lieu d'en laisser un vieux.
    if deja:
        cid = deja["id"]
        appel(f"/emailCampaigns/{cid}", corps, "PUT")
    else:
        cid = appel("/emailCampaigns", corps)["id"]
    if os.environ.get("LETTRE_TEST"):
        appel(f"/emailCampaigns/{cid}/sendTest", {"emailTo": [os.environ["LETTRE_TEST"]]})
    print(f"Brouillon « {nom} » {'mis à jour' if deja else 'créé'} : à relire puis envoyer dans Brevo.")


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--apercu", metavar="DOSSIER")
    g.add_argument("--modele", action="store_true")
    g.add_argument("--bienvenue", action="store_true")
    g.add_argument("--brouillon", action="store_true")
    p.add_argument("--images", default=L.SITE, help="adresse des images (aperçu seulement)")
    a = p.parse_args(argv)
    if a.apercu:
        apercu(a.apercu, a.images)
    elif not os.environ.get("BREVO_API_KEY"):
        print("BREVO_API_KEY absente : la lettre n'est pas configurée, rien à faire.")
    elif a.modele:
        modele()
    elif a.bienvenue:
        bienvenue()
    else:
        brouillon(dt.date.today())


if __name__ == "__main__":
    main()
