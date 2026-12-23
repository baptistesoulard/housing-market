"""Export des données du site : du dépôt vers les JSON statiques que lit le front Observable.

Usage :
    python web/export/web_export.py

Ce fichier n'est plus que l'ORCHESTRATION : charger les données, appeler un constructeur
par page, écrire ce qui a changé. Chaque page a son module :

    page_synthese.py      Synthèse — faits, puis rédaction
    page_marches.py       Logement neuf, Logement ancien
    page_comparaisons.py  Le Baromètre face aux autres prévisionnistes (dérivé, hors compteur)
    page_neuf_prevision.py  Prévision des ventes neuves (dérivé, hors compteur)
    page_locaux.py        Construction non résidentielle (surfaces de locaux)
    page_contexte.py      Crédit & conjoncture
    page_previsions.py    Prévision & Scénarios
    page_archive.py       Le modèle face au réel (/previsions-passees)
    page_departements.py  les 101 pages départementales + l'annuaire
    page_carte.py         Carte des départements (les 101 côte à côte)

et les briques qu'elles partagent :

    commun.py      chemins, palette, mise en forme française (%, milliers, mois)
    mesures.py     faits calculés une fois pour plusieurs pages (stock neuf, transformation)
    verdict.py     le verdict du modèle et sa fiabilité (Synthèse, Prévision, accueil)
    reperes.py     ce que RIEN ne régénère : repères saisis à la main, mesures datées
    ecriture.py    le point d'écriture unique (arrondi, garde de contenu)
    sources_table.py, accueil.py   texte statique réécrit entre marqueurs (À propos, accueil)

La sortie doit annoncer « 0/8 fichier(s) modifié(s) » quand aucune donnée n'a bougé : un
diff inattendu signale une divergence de calcul, pas du bruit (voir CLAUDE.md).
"""
from __future__ import annotations

import os

import pandas as pd

import accueil                                  # chiffres de l'accueil (index.md)
import changements                              # journal « ce qui a changé » + flux RSS
import telechargements                          # catalogue de /telecharger et /donnees/
from commun import DATA_DIR
from ecriture import ecrire_si_change
import page_archive                             # noqa: E402
import page_carte                               # noqa: E402
import page_contexte                            # noqa: E402
import page_departements                        # noqa: E402
import page_locaux                              # noqa: E402
import page_marches                             # noqa: E402
import page_comparaisons                        # noqa: E402
import page_neuf_prevision                      # noqa: E402
import page_previsions                          # noqa: E402
import page_synthese                            # noqa: E402
import synthese_cadrans                          # noqa: E402
import synthese_tableau                          # noqa: E402
import sources_table                            # noqa: E402  (tableau de la page À propos)
import theme                                    # noqa: E402  (palette partagée web/theme.json)

import queries as q                             # noqa: E402  (couche SQL DuckDB partagée)
from data_manager import DataManager            # noqa: E402

#: Un constructeur par JSON national. L'ordre est celui des messages, rien d'autre.
_BUILDERS = {"synthese": page_synthese.build_synthese,
             "neuf": page_marches.build_neuf,
             "ancien": page_marches.build_ancien,
             "locaux": page_locaux.build_locaux,
             "macro": page_contexte.build_macro,
             "archive": page_archive.build_archive,
             "previsions": page_previsions.build_previsions,
             "carte": page_carte.build_carte}


# ============================ chargement partagé des frames =======================
def load_frames() -> dict:
    """Charge les datasets une seule fois (réutilisé par tous les builders de pages)."""
    dm = DataManager()
    dm.load_or_generate_all()
    df_sitadel, df_ventes_ancien, df_macro, df_ecln = dm.read_frames()
    frames = {"sitadel": df_sitadel, "ventes_ancien": df_ventes_ancien, "macro": df_macro,
              "ecln": df_ecln}
    # Les datasets hors du tuple (prix DVF, profil INSEE, locaux non résidentiels) ne
    # servent ici qu'au tableau des sources d'À propos (dernier point publié) : les pages,
    # elles, les lisent par SQL. Hors du tuple de read_frames() — voir CLAUDE.md.
    for cle in ("dvf", "territoires", "locaux"):
        chemin = dm.paths.get(cle)
        if chemin and os.path.exists(chemin):
            df = pd.read_csv(chemin, dtype={"Department": str})
            if "Date" in df.columns:
                df["Date"] = pd.to_datetime(df["Date"])
            frames[cle] = df
    return frames


def _period_bounds(frames: dict) -> dict:
    """Bornes du curseur d'années partagé par tout le front (barre latérale).

    Union de SIT@DEL, des ventes anciennes et de la macro. Publiée dans tous les payloads
    pour que la frise ait exactement le même domaine sur toutes les pages, quelle que soit
    l'étendue des séries de la page affichée."""
    dates = pd.concat([frames[k]["Date"] for k in ("sitadel", "ventes_ancien", "macro")
                       if frames.get(k) is not None and not frames[k].empty]).dropna()
    return {"min": int(dates.dt.year.min()), "max": int(dates.dt.year.max())}


def main():
    os.makedirs(DATA_DIR, exist_ok=True)
    theme.write_theme_js()  # régénère components/theme.js depuis web/theme.json
    frames = load_frames()  # rafraîchit les CSV + miroirs Parquet validés
    con = q.open_warehouse(refresh=False)  # vue DuckDB sur les Parquet déjà à jour
    period = _period_bounds(frames)        # domaine de la frise de la barre latérale
    changed, payloads = [], {}
    # La publication PRÉCÉDENTE, telle que commitée, avant que la boucle ne l'écrase : le
    # journal des changements se calcule par différence avec elle.
    precedent = {n: changements.lire(os.path.join(DATA_DIR, f"{n}.json"))
                 for n in ("synthese", "previsions")}
    for name, builder in _BUILDERS.items():
        path = os.path.join(DATA_DIR, f"{name}.json")
        payload = builder(con, frames)
        payload["period"] = period
        payloads[name] = payload
        if ecrire_si_change(path, payload):
            changed.append(name)
            print(f"[web_export] écrit {name}.json")
        else:
            print(f"[web_export] {name}.json inchangé")
    print(f"[web_export] {len(changed)}/{len(_BUILDERS)} fichier(s) modifié(s)"
          + (f" ({', '.join(changed)})" if changed else " — rien de neuf."))
    # La prévision des ventes et des chantiers de logements neufs : dérivée d'une source hors
    # tuple (ECLN brut depuis 1995), donc hors compteur. Sans modèle estimable, pas de fichier :
    # les pages n'affichent pas la section.
    ventes_neuf = page_neuf_prevision.construire(frames)
    chantiers = page_neuf_prevision.construire_chantiers(frames)
    for nom, construit in (("neuf_prevision", ventes_neuf), ("neuf_chantiers_prevision", chantiers)):
        if construit is not None:
            construit["period"] = period
            if ecrire_si_change(os.path.join(DATA_DIR, f"{nom}.json"), construit):
                print(f"[web_export] {nom}.json mis à jour (dérivé, hors compteur)")
    # Les cadrans de la Synthèse et la comparaison aux autres prévisionnistes : dérivés des
    # payloads ci-dessus, donc hors compteur — il garde son pouvoir d'alerte sur les neuf
    # constructeurs. Après les chantiers, que la Synthèse projette (2026-12-22).
    cadrans = synthese_cadrans.construire(
        payloads["synthese"], payloads["macro"], chantiers,
        page_comparaisons.reperes_ancien(payloads["previsions"]),
        page_comparaisons.repere_neuf_vivant(chantiers),
        page_comparaisons.fin_ancien(payloads["previsions"]))
    comparaisons = page_comparaisons.construire(payloads["synthese"], payloads["previsions"],
                                                chantiers, cadrans, payloads["archive"], payloads["ancien"])
    # Le tableau de bord de la Synthèse : les cinq séries mois par mois, d'après les deux précédents.
    tableau = synthese_tableau.construire(cadrans, comparaisons, payloads["macro"], payloads["locaux"])
    for nom, derive in (("synthese_cadrans", cadrans), ("comparaisons", comparaisons)):
        derive["period"] = period
        if ecrire_si_change(os.path.join(DATA_DIR, f"{nom}.json"), derive):
            print(f"[web_export] {nom}.json mis à jour (dérivé, hors compteur)")
    if ecrire_si_change(os.path.join(DATA_DIR, "synthese_tableau.json"), tableau, compact=True):
        print("[web_export] synthese_tableau.json mis à jour (dérivé, hors compteur)")
    # La série d'exemple de « Confronter vos ventes » (production de matériaux, INSEE) :
    # une copie de l'entrepôt, donc hors compteur.
    exemple = {"exemple": {"rows": [
        {"date": r.Date.strftime("%Y-%m-%d"), "value": float(r.value)}
        for r in q.macro_frame(con, "IPI_Materiaux").itertuples()]}}
    if ecrire_si_change(os.path.join(DATA_DIR, "confronter.json"), exemple, compact=True):
        print("[web_export] confronter.json mis à jour (dérivé, hors compteur)")
    # Les 101 pages départementales, comptées à part (voir page_departements).
    page_departements.build_departements(con, payloads["carte"])
    # Le tableau des sources de la page « À propos », lui aussi hors du compteur ci-dessus :
    # ce n'est pas un JSON du front mais du Markdown complété sur place, et le compteur
    # « n/8 » vaut par sa capacité d'alerte sur une divergence de calcul (voir CLAUDE.md).
    if sources_table.ecrire(frames):
        print("[web_export] a-propos.md : dates du tableau des sources mises à jour")
    else:
        print("[web_export] a-propos.md : tableau des sources inchangé")
    # Les deux affirmations chiffrées de l'accueil (erreur du modèle, horizon de bascule),
    # même régime que le tableau des sources : Markdown réécrit entre marqueurs, hors compteur.
    if accueil.ecrire(payloads["previsions"], payloads["archive"], payloads["synthese"], comparaisons):
        print("[web_export] index.md : chiffres de l'accueil mis à jour")
    else:
        print("[web_export] index.md : chiffres de l'accueil inchangés")
    # Le journal « ce qui a changé » (accueil, flux RSS), lui aussi hors compteur : il ne
    # s'écrit que si cette publication diffère de la précédente. Sans journal sur le
    # disque, le premier passage pose une ligne d'état comme point de départ.
    chemin = os.path.join(DATA_DIR, "changements.json")
    journal = changements.lire(chemin)
    lignes = changements.evenements(None if journal is None else precedent["synthese"],
                                    payloads["synthese"], precedent["previsions"],
                                    payloads["previsions"])
    if lignes and ecrire_si_change(chemin, changements.ajouter(journal, lignes,
                                                               changements.aujourd_hui())):
        print(f"[web_export] changements.json : {len(lignes)} ligne(s) ajoutée(s)")
    else:
        print("[web_export] changements.json : rien de neuf")
    # Le catalogue des téléchargements, hors compteur : un inventaire, pas un calcul.
    if telechargements.ecrire():
        print("[web_export] telechargements.json : catalogue mis à jour")
    else:
        print("[web_export] telechargements.json : inchangé")


if __name__ == "__main__":
    main()
