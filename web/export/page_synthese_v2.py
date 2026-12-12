"""Synthèse V2 — jauges et carte de chaleur (maquette validée le 2026-12-12).

Une page JUMELLE de la Synthèse, pas son remplacement : Baptiste compare les deux avant de
choisir les meilleurs éléments de chacune. Elle ne lit AUCUNE donnée de l'entrepôt : tout
est dérivé des payloads déjà construits (`synthese`, `macro`), donc elle ne peut pas
diverger d'eux. Elle n'entre pas dans le compteur « n/9 » (un JSON dérivé bouge quand ses
entrées bougent ; l'alarme reste celle des neuf constructeurs).

Le code de l'écart : une valeur est rapportée à la moyenne et à l'écart-type de la période
normale (2010-19) de SA série, à fréquence mensuelle. L'aiguille et les cases se lisent en
écarts-types (`BORNES_Z`), donc des séries d'unités différentes (m², k, points) se
comparent. Les cumuls 12 mois ne sont pas des observations indépendantes : l'écart-type
est une ÉCHELLE de lecture, pas une mesure de probabilité, et la page ne le dit pas autrement.
"""
from __future__ import annotations

import statistics

#: Bords des 7 classes de couleur, en écarts-types (le cadran va de -3 à +3).
BORNES_Z = (-2.0, -1.2, -0.4, 0.4, 1.2, 2.0)
NB_MOIS = 12
HISTORIQUE_DEPUIS = "2010-01-01"
REF = (2010, 2019)
MATERIAUX = {"groupe": "Matériaux", "nom": "Activité des industries de matériaux",
             "sous": "indice de production, non publié", "type": "absent",
             "dernier": "—", "date": "", "normale": "—", "cellules": []}
MOIS = ("janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.",
        "nov.", "déc.")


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


def _mois(date: str) -> str:
    return f"{MOIS[int(date[5:7]) - 1]} {date[2:4]}"


def _serie(paires) -> dict[str, float]:
    return {d: float(v) for d, v in paires}


def _normale(serie: dict[str, float]) -> tuple[float, float]:
    ref = [v for d, v in serie.items() if REF[0] <= int(d[:4]) <= REF[1]]
    return statistics.mean(ref), statistics.pstdev(ref)


def _ligne(groupe, nom, sous, serie, genre, fmt_dernier, colonnes):
    mu, sd = _normale(serie)
    dernier = max(serie)
    cellules = []
    for d in colonnes:
        if d not in serie or not sd:
            cellules.append({"t": "—", "b": None, "br": None})
            continue
        x = serie[d]
        z = (x - mu) / sd
        if genre == "vol":
            t = _signe((x / mu - 1) * 100, 0, " %")
        elif genre == "taux":
            t = _signe(x - mu, 1, " pt")
        else:
            t = _signe(x - mu, 0, " pt")
        # `b` : la couleur dit l'EFFET sur l'activité (un taux au-dessus de sa normale
        # freine) ; `br` : l'écart brut. Le bouton de la page choisit.
        cellules.append({"t": t, "b": classe(-z if genre == "taux" else z), "br": classe(z)})
    return {"groupe": groupe, "nom": nom, "sous": sous, "type": genre,
            "dernier": fmt_dernier(serie[dernier]), "date": _mois(dernier),
            "normale": f"{fmt_dernier(mu)} ({REF[0]}-{str(REF[1])[2:]})", "cellules": cellules}


def construire(synthese: dict, macro: dict) -> dict:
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

    def m2(v): return f"{_fr(v, 1)} M m²"
    def k(v): return f"{v:.0f} k".replace(".", ",")
    def pc2(v): return f"{_fr(v, 2)} %"
    def solde(v): return _signe(v, 0, "")

    lignes = [
        _ligne("Neuf", "Logements commencés", "m² sur 12 mois",
               _serie((p["date"], p["v"]) for p in marches[0]["spark"]), "vol", m2, colonnes),
        _ligne("Neuf", "Mises en chantier", "logements sur 12 mois", niveaux("mises"), "vol", k, colonnes),
        _ligne("Neuf", "Permis de construire", "logements sur 12 mois", niveaux("permis"), "vol", k, colonnes),
        _ligne("Non résidentiel", "Locaux commencés", "m² sur 12 mois",
               _serie((p["date"], p["v"]) for p in marches[1]["spark"]), "vol", m2, colonnes),
        _ligne("Ancien", "Ventes de logements", "sur 12 mois", ventes, "vol", k, colonnes),
        _ligne("Crédit et taux", "Taux du crédit habitat", "toutes durées", taux("Taux Cr"),
               "taux", pc2, colonnes),
        _ligne("Crédit et taux", "OAT 10 ans", "", taux("OAT 10"), "taux", pc2, colonnes),
        _ligne("Rénovation", "Second œuvre", "solde d'opinion INSEE",
               _serie((p["date"], p["v"]) for p in marches[3]["spark"]), "solde", solde, colonnes),
        MATERIAUX,
    ]

    mu, sd = _normale(ventes)
    tr = synthese.get("trajectoire")
    jauges = {"aujourdhui": {"date": fin, "valeur": ventes[fin],
                             "ecart_pct": (ventes[fin] / mu - 1) * 100,
                             "z": (ventes[fin] - mu) / sd}}
    courbe = {"historique": [[d, v] for d, v in sorted(ventes.items()) if d >= HISTORIQUE_DEPUIS],
              "normale": mu, "ref": list(REF), "prevision": []}
    horizon = None
    if tr:
        pred, lo, hi = (tr[c] / 1000 for c in ("predicted", "lo", "hi"))
        jauges["prevision"] = {"date": tr["target_date"], "mois": tr["target_month"],
                               "valeur": pred, "ecart_pct": (pred / mu - 1) * 100,
                               "z": (pred - mu) / sd, "z_bas": (lo - mu) / sd,
                               "z_haut": (hi - mu) / sd, "variation_pct": tr["change_pct"]}
        courbe["prevision"] = [{"date": t["date"], "v": t["predicted"] / 1000,
                                "bas": t["lo"] / 1000, "haut": t["hi"] / 1000} for t in tr["trajet"]]
        # La phrase de fiabilité est celle de la Synthèse (horizon 7-12), pas une réécriture.
        plages = (synthese.get("horizons") or {}).get("plages") or []
        horizon = next(({"titre": p["titre"], "texte": p["texte"]} for p in plages
                        if p["plage"] == "7-12"), None)
    return {"bornes_z": list(BORNES_Z), "ref_label": f"{REF[0]}-{str(REF[1])[2:]}",
            "jauges": jauges, "courbe": courbe, "horizon": horizon,
            "carte": {"colonnes": [_mois(d) for d in colonnes], "lignes": lignes}}
