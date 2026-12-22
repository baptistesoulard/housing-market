"""Les faits partagés entre plusieurs pages — calculés UNE fois, lus par toutes.

Un même pont affiché sur deux pages (le taux de transformation sur la Synthèse et sur
« Marché du neuf », le stock de logements neufs sur la Synthèse) doit tomber sur la même
valeur des deux côtés : deux calculs séparés finiraient par ne plus s'accorder. Ces
fonctions ne produisent que des nombres ; la façon de les dire reste aux pages.
"""
from __future__ import annotations


def stock_neuf(df_ecln):
    """Stock de logements neufs à vendre, et le temps qu'il met à s'écouler.

    ⚠️ `DelaiEcoulement` est publié en TRIMESTRES (voir data_manager.py) : 7,5 se lit
    22 mois, pas 7,5. La confusion est facile et retourne le diagnostic — sept mois de
    stock est sain, vingt-deux ne l'est pas. La conversion est faite ici, une fois, et
    les deux surfaces lisent le résultat.

    Le statut se lit à l'ENVERS des autres cartes : un stock qui s'écoule lentement est
    ce qui fait reculer les mises en vente, donc les chantiers de demain. Il vient donc
    du délai comparé à sa moyenne longue, jamais de la variation du stock lui-même.
    """
    if df_ecln is None or df_ecln.empty:
        return None
    sd = df_ecln.dropna(subset=["Encours", "DelaiEcoulement"]).sort_values("Date")
    if len(sd) < 5:
        return None
    enc = sd["Encours"].astype(float)
    dl_t = sd["DelaiEcoulement"].astype(float)
    mois, moy = float(dl_t.iloc[-1]) * 3, float(dl_t.mean()) * 3
    return {
        "encours": float(enc.iloc[-1]),
        "mois": mois, "moy_mois": moy,
        "ecart_pct": (mois / moy - 1) * 100 if moy else None,
        "seq": (float(enc.iloc[-1]) / float(enc.iloc[-2]) - 1) * 100,
        "since": int(sd["Date"].iloc[0].year),
        "status": "down" if mois > moy * 1.1 else ("up" if mois < moy * 0.9 else "flat"),
    }


def decomposition_surface(par_type, compte, surface, ref=("2010", "2019"), fenetre=12):
    """Pourquoi les m² reculent plus que les logements : VOLUME, MIX et TAILLE.

    `par_type` est la frame mensuelle SIT@DEL par type [Date, Type, <compte>, <surface>].
    On compare les `fenetre` derniers mois à la moyenne annuelle de la période `ref`.
    Avec N le nombre de logements, w_t la part du type t et s_t sa surface moyenne,
    M = N × Σ w_t s_t, et le rapport des surfaces se factorise EXACTEMENT :

        M1/M0 = (N1/N0) × (Σ w1 s0 / Σ w0 s0) × (Σ w1 s1 / Σ w1 s0)
                 volume      mix (à tailles figées)   taille (à mix actuel)

    Les trois facteurs sont convertis en POINTS enchaînés, qui s'additionnent au recul
    total : volume = N1/N0 − 1, mix = (N1/N0)(mix − 1), taille = (N1/N0) × mix × (taille − 1).

    Pourquoi publier la décomposition et pas seulement l'écart : l'explication intuitive
    (« les logements rétrécissent ») est la MAUVAISE. Mesuré le 2026-08-31 puis revérifié le
    2026-09-26 : de l'écart entre le recul des m² et celui des logements, la taille ne pèse
    qu'un tiers ; les deux tiers viennent du MIX — moins de maisons individuelles (environ
    120 m² par logement), plus de résidences gérées (moins de 50 m²).
    Un écart agrégé plus grand que tous les écarts à type figé EST la signature d'un effet
    de mix (voir journal 05). Pour un fabricant de matériaux, ce n'est pas la même
    nouvelle : un parc qui rétrécit touche tout le monde, un mix qui bascule déplace la
    demande d'une ligne de produits à l'autre.

    Renvoie {"total", "volume", "mix", "taille"} en points de %, plus `types` (part et
    surface moyenne de chaque type, période de référence contre fenêtre récente) et
    `surface_moyenne` (m² par logement, les deux périodes). None si l'historique manque.
    """
    p = par_type.pivot_table(index="Date", columns="Type", values=[compte, surface])
    N, M = p[compte], p[surface]
    periode = N.loc[ref[0]:ref[1]]
    if len(N) < fenetre or periode.empty:
        return None
    annees = periode.index.year.nunique()
    N1, M1 = N.iloc[-fenetre:].sum(), M.iloc[-fenetre:].sum()
    N0, M0 = N.loc[ref[0]:ref[1]].sum() / annees, M.loc[ref[0]:ref[1]].sum() / annees
    if (N0 <= 0).any() or (N1 <= 0).any():
        return None
    w0, w1 = N0 / N0.sum(), N1 / N1.sum()
    s0, s1 = M0 / N0, M1 / N1
    volume = N1.sum() / N0.sum()
    mix = float((w1 * s0).sum() / (w0 * s0).sum())
    taille = float((w1 * s1).sum() / (w1 * s0).sum())
    return {
        "total": (M1.sum() / M0.sum() - 1) * 100,
        "volume": (volume - 1) * 100,
        "mix": volume * (mix - 1) * 100,
        "taille": volume * mix * (taille - 1) * 100,
        "ref_label": f"{ref[0]}-{ref[1][-2:]}",
        "surface_moyenne": {"ref": float(M0.sum() / N0.sum()),
                            "recent": float(M1.sum() / N1.sum())},
        "types": [{"type": t, "part_ref": float(w0[t]) * 100, "part_recent": float(w1[t]) * 100,
                   "m2_ref": float(s0[t]), "m2_recent": float(s1[t])}
                  for t in N.columns],
    }


def taux_transformation(flux):
    """Rapport chantiers / permis, en cumuls 12 mois.

    Un rapport de deux FLUX de la même période, pas la part des permis menés à terme (rien
    ne suit les cohortes) : il monte quand les chantiers rattrapent des permis plus anciens
    et baisse quand ils tardent — de 68,8 % à 85,5 % en un an entre octobre 2025 et
    octobre 2026, ce qu'aucune part réelle de projets abandonnés ne fait. Libellé en
    conséquence partout (revue du 2026-12-06).

    UNE seule implémentation, appelée par la Synthèse et par la page « Marché du neuf » :
    c'est le chiffre qui fait le pont entre les deux cartes « permis » et « chantiers »,
    et deux calculs séparés du même pont finiraient par ne plus tomber sur la même valeur.
    `flux` est la frame mensuelle indexée par Date (colonnes Permis / MisesEnChantier).
    """
    p12 = flux["Permis"].dropna().rolling(12).sum()
    m12 = flux["MisesEnChantier"].dropna().rolling(12).sum()
    return (m12 / p12).dropna()


def percentiles(valeurs: dict) -> dict:
    """Part des AUTRES territoires renseignés strictement en dessous (0-100).

    Même définition que `queries.territoires_profil` (percent_rank) : un rang « plus haut
    que 81 % des autres » doit vouloir dire la même chose sur la carte et sur la page du
    département — d'où une seule fonction, lue par les deux."""
    presents = {k: v for k, v in valeurs.items() if v is not None}
    n = len(presents)
    tri = sorted(presents.values())
    out = {}
    for k, v in presents.items():
        dessous = sum(1 for w in tri if w < v)
        out[k] = int(round(100 * dessous / (n - 1))) if n > 1 else None
    return out


def locaux_indicateurs(territoires: list[dict], population: dict) -> dict:
    """Les trois repères « locaux » d'un territoire, calculés une fois pour la carte et
    pour les pages départementales : m² commencés sur 12 mois pour 1 000 habitants,
    écart de ce cumul à son niveau 2010-19, m² d'entrepôts commencés pour 1 000 habitants.

    `territoires` vient de `queries.locaux_territoires`, `population` est {code: habitants}.
    La référence France est un RAPPORT DE SOMMES sur les territoires dont la population est
    connue (Mayotte n'a pas de recensement dans ces jeux) — jamais une moyenne de ratios,
    qu'un département peu peuplé tirerait autant que le Nord.

    Renvoie {"par_code": {code: {...}}, "france": {...}}.
    """
    par_code, som = {}, {"com": 0.0, "ent": 0.0, "pop": 0.0, "com_all": 0.0, "ref_all": 0.0}
    for t in territoires:
        com, ref = t.get("Chantiers_Ensemble_12m"), t.get("Chantiers_Ensemble_ref")
        ent, pop = t.get("Chantiers_Entrepots_12m"), population.get(t["code"])
        par_code[t["code"]] = {
            "hab": round(1000 * com / pop, 1) if com is not None and pop else None,
            "ecart": round((com / ref - 1) * 100, 1) if com is not None and ref else None,
            "ent_hab": round(1000 * ent / pop, 1) if ent is not None and pop else None,
        }
        if com is not None and ref:
            som["com_all"] += com
            som["ref_all"] += ref
        if com is not None and ent is not None and pop:
            som["com"] += com
            som["ent"] += ent
            som["pop"] += pop
    france = {
        "hab": round(1000 * som["com"] / som["pop"], 1) if som["pop"] else None,
        "ecart": round((som["com_all"] / som["ref_all"] - 1) * 100, 1) if som["ref_all"] else None,
        "ent_hab": round(1000 * som["ent"] / som["pop"], 1) if som["pop"] else None,
    }
    return {"par_code": par_code, "france": france}


def logements_commences(t: dict, suffixe: str = "12m") -> float | None:
    """Logements mis en chantier d'un territoire, ses deux types additionnés : `12m` (douze
    derniers mois), `prec` (les douze précédents) ou `ref` (niveau 2010-19)."""
    a, b = t.get(f"Chantiers_Individuel_{suffixe}"), t.get(f"Chantiers_Collectif_{suffixe}")
    return None if a is None or b is None else a + b


def evolution(recent: float | None, avant: float | None) -> float | None:
    """Variation en %, None sans base."""
    return round((recent / avant - 1) * 100, 1) if recent is not None and avant else None


def logements_indicateurs(territoires: list[dict], population: dict) -> dict:
    """Les repères « logements neufs » d'un territoire, calculés une fois pour la carte et
    pour les pages départementales : logements mis en chantier sur 12 mois pour 1 000
    habitants, écart de ce cumul à son niveau 2010-19 (la référence des pages nationales
    du logement), et part des maisons individuelles dans ces mises en chantier — le
    marché d'un artisan ou d'un poseur n'est pas le même dans un département de maisons
    et dans un département d'immeubles.

    `territoires` vient de `queries.logements_territoires`, `population` est
    {code: habitants}. Les références France sont des RAPPORTS DE SOMMES (même règle que
    `locaux_indicateurs`), jamais des moyennes de ratios.

    Renvoie {"par_code": {code: {...}}, "france": {...}}.
    """
    total = logements_commences
    par_code = {}
    som = {"com": 0.0, "pop": 0.0, "com_all": 0.0, "ref_all": 0.0, "ind": 0.0, "com_ind": 0.0}
    for t in territoires:
        com, ref, pop = total(t, "12m"), total(t, "ref"), population.get(t["code"])
        ind = t.get("Chantiers_Individuel_12m")
        par_code[t["code"]] = {
            "hab": round(1000 * com / pop, 2) if com is not None and pop else None,
            "ecart": round((com / ref - 1) * 100, 1) if com is not None and ref else None,
            "ind": round(100 * ind / com, 1) if ind is not None and com else None,
        }
        if com is not None and ref:
            som["com_all"] += com
            som["ref_all"] += ref
        if com is not None and pop:
            som["com"] += com
            som["pop"] += pop
        if com and ind is not None:
            som["ind"] += ind
            som["com_ind"] += com
    france = {
        "hab": round(1000 * som["com"] / som["pop"], 2) if som["pop"] else None,
        "ecart": round((som["com_all"] / som["ref_all"] - 1) * 100, 1) if som["ref_all"] else None,
        "ind": round(100 * som["ind"] / som["com_ind"], 1) if som["com_ind"] else None,
    }
    return {"par_code": par_code, "france": france}
