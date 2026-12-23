"""Les affirmations CHIFFRÉES de l'accueil qui bougent, réécrites dans `index.md`.

L'accueil doit rester du HTML rendu au build : c'est, avec À propos, le seul texte du site
que lisent les robots d'aperçu de partage, qui n'exécutent aucun JavaScript. Deux de ses
affirmations dépendent pourtant des données :

* l'erreur moyenne du modèle dans le bandeau de chiffres ;
* l'horizon en deçà duquel le modèle fait moins bien qu'une prévision naïve ;
* depuis le 2026-10-04, la RÉPONSE à la question du titre (« Où en est le marché du
  logement en France ? ») : la projection des ventes, l'état du marché en une phrase et
  le dernier mois publié par les sources. La question restait sans réponse à l'écran — la
  réponse vivait sur la Synthèse, à un clic — et c'est le texte qui décide un visiteur
  arrivé d'un lien à rester. Aucune page n'avait la prévision elle-même dans son HTML.

Écrites à la main, elles ont dérivé toutes les deux : le bandeau citait l'erreur à six
mois du MILLÉSIME (5,7 % contre 5,9 %) pendant que la Synthèse annonçait sa prévision
« dans six mois » du LECTEUR (rang 9, 6,3 % contre 8,3 %) — deux « six mois » qui ne
désignaient pas le même horizon —, et « à moins de quatre mois » était resté écrit alors
que l'archive plaçait la bascule à six. Un test les attrapait, mais seulement quand
quelqu'un lançait les tests ; le job hebdomadaire, lui, publiait sans.

D'où le même sens de génération que le tableau des sources d'À propos : la chaîne Python
ÉCRIT ces deux passages entre des marqueurs, et `index.md` ainsi complété est commité par
le job hebdomadaire comme les JSON du front. La page reste 100 % statique et ne dérive
plus. Tout le reste de la page est écrit à la main et n'est jamais touché.

Le module ne dépend que de la bibliothèque standard : le test qui verrouille l'accueil
(tests/test_web_links.py) l'importe sans construire l'entrepôt.
"""
from __future__ import annotations

import os

from reperes import ECARTS_LONGS                # constante datée, sans dépendance
from redaction_comparaisons import echeance    # « fin 2027 » ou le mois, comme la phrase

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
INDEX = os.path.join(_REPO_ROOT, "web", "observable", "src", "index.md")

#: (début, fin) de chaque passage régénéré.
MARQUEURS = {
    "erreur": ("<!-- hm:erreur:début — régénéré par web/export/accueil.py -->",
               "<!-- hm:erreur:fin -->"),
    "bascule": ("<!-- hm:bascule — régénéré par web/export/accueil.py -->",
                "<!-- hm:bascule:fin -->"),
    "reponse": ("<!-- hm:reponse:début — régénéré par web/export/accueil.py -->",
                "<!-- hm:reponse:fin -->"),
}

#: Les passages qui sont des BLOCS (retours à la ligne autour) ; la bascule est en ligne.
_BLOCS = ("erreur", "reponse")

_LETTRES = ("zéro", "un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf",
            "dix", "onze", "douze", "treize", "quatorze", "quinze", "seize", "dix-sept",
            "dix-huit")


def en_lettres(n: int) -> str:
    """Un petit nombre en toutes lettres — un chiffre au milieu d'une phrase se lit mal."""
    return _LETTRES[n] if 0 <= n < len(_LETTRES) else str(n)


def _pct(v: float) -> str:
    return f"{v:.1f} %".replace(".", ",")


def episode_perdant(episodes: list | None) -> dict | None:
    """L'épisode en cours (le dernier du tableau), s'il est de ceux où le modèle perd
    contre la naïve. La moyenne depuis 2009 ne doit pas être le seul score montré quand le
    régime actuel est un régime perdant (revue du 2026-12-06)."""
    if not episodes:
        return None
    e = episodes[-1]
    skill = e.get("skill")
    return e if skill is not None and skill <= -0.01 else None


def bandeau_erreur(verdict: dict | None, depuis: str | None,
                   episodes: list | None = None, direct: dict | None = None) -> str | None:
    """La ligne de preuve sous le bandeau : l'erreur à l'horizon du VERDICT, pas à un rang de millésime.

    C'est le même horizon que la prévision publiée sur la Synthèse et sur « Prévision &
    Scénarios » — « dans six mois » veut dire six mois pour qui lit, partout. Le chiffre
    vient de prévisions RÉTRO-SIMULÉES (recalculées après coup), et l'item le dit : la page
    « Prévisions passées » refuse d'agréger rétro-simulées et publiées, l'accueil n'a pas
    à les confondre non plus. L'erreur naïve est citée à côté : seul, le chiffre du modèle
    laisserait croire qu'il bat la référence à tous les horizons.

    None si le modèle n'a pas de verdict à cette publication : l'appelant garde alors
    la ligne en place plutôt que de publier un trou.
    """
    rel = (verdict or {}).get("reliability")
    if not rel or rel.get("mape") is None or rel.get("naive_mape") is None:
        return None
    periode = f" depuis {depuis}" if depuis else ""
    return (
        '<p class="hm-preuve">'
        f'<span class="n">{_pct(rel["mape"])}</span> '
        f'<span class="c">contre {_pct(rel["naive_mape"])} en reconduisant le dernier chiffre</span> '
        # L'échéance est NOMMÉE (« pour une échéance comme avril 2027 ») : « à six mois »
        # se lisait comme l'horizon « six mois » de la page « Le modèle face au réel », qui
        # se compte depuis le dernier chiffre publié et donne un autre chiffre.
        f'<span class="d">d\'erreur moyenne pour une échéance comme '
        f'{verdict["target_month"]} (<abbr title="recalculées après coup en tronquant les '
        f'données au mois visé">prévisions rétro-simulées</abbr>{periode}) ; '
        f"{_pct(rel['naive_mape'])} pour une prévision naïve{_suite_episode(episodes)}."
        f"{score_direct(direct)}</span> "
        '<a href="/previsions-passees">Le modèle face au réel</a></p>')


#: En deçà, l'archive en direct ne porte pas même une moyenne.
DIRECT_MIN = 5


def _notes_direct(kind: dict | None) -> tuple[int, float, float] | None:
    """(échéances jugées, erreur du modèle, erreur de la naïve) de l'archive en direct."""
    hs = (kind or {}).get("horizons") or []
    n = sum(h["n"] for h in hs)
    if n < DIRECT_MIN:
        return None
    return n, *(sum(h["n"] * h[c] for h in hs) / n for c in ("mape", "naive_mape"))


def direct_perd(kind: dict | None) -> bool:
    """Les prévisions publiées font-elles, à ce jour, moins bien que la naïve ?"""
    notes = _notes_direct(kind)
    return bool(notes) and notes[1] > notes[2]


def score_direct(kind: dict | None) -> str:
    """Le score des prévisions PUBLIÉES, à côté du score rétro-simulé (audit du 2026-12-21) :
    ne citer que le second, meilleur, quand le premier existe serait le taire. Les deux
    natures ne s'additionnent jamais, chacune a sa phrase. Vide sous DIRECT_MIN échéances."""
    notes = _notes_direct(kind)
    if not notes:
        return ""
    n, mod, nai = notes
    hs = kind["horizons"]
    juge = ("il fait pour l'instant moins bien que cette référence" if mod > nai else
            "il fait aussi mieux que cette référence" if mod < nai else "il fait jeu égal avec elle")
    loin = max(h["horizon"] for h in hs)
    return (f" Sur les {n} échéances déjà jugées depuis la publication en direct (à {loin} mois "
            f"au plus), {juge} : {_pct(mod)} d'erreur, contre {_pct(nai)}.")


def _suite_episode(episodes: list | None) -> str:
    e = episode_perdant(episodes)
    if not e:
        return ""
    libelle = e["label"].split(" · ")[0]
    return f" ; mais dans l'épisode en cours ({libelle}), il fait moins bien qu'elle"


def phrase_bascule(crossover: int | None, perd: bool = False) -> str:
    """Où le modèle perd contre une prévision naïve, compté depuis le dernier chiffre publié.

    `crossover` est le premier horizon (en mois après le dernier mois de données) où le
    modèle fait mieux que la naïve — la même définition que la page « Prévisions
    passées ». L'horizon se compte ici depuis le dernier chiffre PUBLIÉ, et la phrase le
    dit : c'est l'autre convention du site, et elle doit se nommer.
    """
    if perd and crossover is not None:
        # Les deux scores se lisent l'un sous l'autre : chacun dit d'où il vient (2026-12-22).
        return ("rejoué sur le passé, le modèle bat une prévision naïve "
                + ("dès le premier mois" if crossover <= 1 else f"à partir du {crossover}e mois")
                + " ; en direct, il ne l'a pas encore fait")
    if crossover is None:
        return "sur le passé, à aucun horizon, le modèle ne fait mieux qu'une prévision naïve"
    if crossover <= 1:
        return "sur le passé, le modèle fait mieux qu'une prévision naïve dès le premier mois"
    if crossover == 2:
        return ("sur le passé, le premier mois qui suit le dernier chiffre publié, le modèle fait moins "
                "bien qu'une prévision naïve")
    return (f"sur le passé, dans les {en_lettres(crossover - 1)} premiers mois qui suivent le dernier "
            "chiffre publié, le modèle fait moins bien qu'une prévision naïve")


def _milliers(v: float) -> str:
    return f"{int(round(float(v), -3)):,}".replace(",", " ")


def chiffre_projection(verdict: dict | None) -> tuple[str, str] | None:
    """La projection des ventes en UN chiffre, puis sa légende : (« −5 % », « de ventes de
    logements anciens d'ici avril 2027 »).

    Le chiffre est ce qu'un visiteur retient du premier écran. Le sens est porté par le signe
    (un vrai signe moins, pas un tiret) ; l'horizon est un mois NOMMÉ.
    """
    if not verdict or verdict.get("direction") not in ("hausse", "baisse", "stable"):
        return None
    mois = f"d'ici {verdict['target_month']}"
    if verdict["direction"] == "stable":
        return "Stable", f"pour les ventes de logements anciens {mois}"
    return _signe_pct(verdict["change_pct"]).replace("\u00a0", " "), f"de ventes de logements anciens {mois}"


#: Sans projection, il n'y a pas de chiffre à expliquer.
ACTIONS_SANS_CHIFFRE = ('<p class="hm-actions"><a class="hm-lien-fort" href="/synthese">'
                        "Voir tout le marché →</a></p>")


_MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
         "septembre", "octobre", "novembre", "décembre")


def _signe_pct(v: float) -> str:
    """« −3 % », « +2 % » : vrai signe moins, sans décimale, jamais de zéro signé."""
    # Espace insécable : sur téléphone, « −3 » finissait une ligne et « % » ouvrait la
    # suivante (aperçu du 2026-12-07).
    if round(v) == 0:
        return "0\u00a0%"
    return f"{'−' if v < 0 else '+'}{abs(v):.0f}\u00a0%"


def _deux_parts(verdict: dict | None) -> tuple[float, float] | None:
    """(variation par les seuls indicateurs, variation publiée), en %, ou None si la
    résorption de l'écart pèse moins de 40 % du mouvement ou va contre lui."""
    d = (verdict or {}).get("pourquoi") or {}
    try:
        depart, cible = float(d["depuis"]["valeur"]), float(d["cible"]["valeur"])
        resorption = float(d["resorption"])
        effets = sum(float(e["effet"]) for e in d.get("entrees", []))
    except (KeyError, TypeError, ValueError):
        return None
    total = cible - depart
    if not depart or not total or resorption * total <= 0 or abs(resorption) < 0.4 * abs(total):
        return None
    return effets / depart * 100, total / depart * 100


def par_les_indicateurs(verdict: dict | None) -> str:
    """Le second chiffre en incise courte (« −3 % par les seuls indicateurs »), pour la
    Synthèse ; vide dans les mêmes cas que `deux_lectures`."""
    parts = _deux_parts(verdict)
    return "" if parts is None else f"{_signe_pct(parts[0])} par les seuls indicateurs"


def deux_lectures(verdict: dict | None) -> str:
    """Les DEUX chiffres du verdict, en une phrase : ce que disent les indicateurs seuls, et
    ce qu'ajoute l'hypothèse que l'écart actuel au modèle se résorbe (audit du 2026-12-07).

    Le chiffre publié additionne deux choses de nature différente — l'effet mesuré des
    indicateurs et la résorption supposée de l'écart entre le marché et l'équation. En
    décembre 2026, la seconde faisait 60 % du −8 % annoncé, alors que l'écart tenait du
    même côté depuis plus d'un an. La phrase ne s'écrit que si la résorption pèse au moins
    40 % du mouvement et va dans le même sens : en deçà, le chiffre se lit tel quel. La
    durée de l'écart ne se dit qu'à partir de douze mois.

    Fonction pure : elle ne lit que le `pourquoi` du verdict.
    """
    parts = _deux_parts(verdict)
    if parts is None:
        return ""
    seuls, complet = parts
    # Le chiffre publié se dit comme sous le titre (`change_pct` du verdict, même arrondi) :
    # recalculé ici depuis la décomposition, −6,5 % donnait « −7 % » à côté d'un « −6 % ».
    if verdict.get("change_pct") is not None:
        complet = float(verdict["change_pct"])
    d = verdict["pourquoi"]
    cote = "au-dessus" if complet < 0 else "en dessous"
    tete = (f"Les indicateurs seuls donnent {_signe_pct(seuls)}" if abs(seuls) >= 0.5 else
            "Les indicateurs seuls ne font presque pas bouger les ventes")
    phrase = (f"{tete} ; le {_signe_pct(complet)} suppose en plus que le marché, aujourd'hui "
              f"{cote} de ce qu'ils expliquent, s'en rapproche.")
    try:
        (a0, m0), (a1, m1) = ((int(x[:4]), int(x[5:7]))
                              for x in (d["ecart_depuis"], d["depuis"]["mois"]))
    except (KeyError, TypeError, ValueError):
        return phrase
    if (a1 - a0) * 12 + m1 - m0 + 1 >= 12:
        phrase += (f" Il s'y tient {cote} sans interruption depuis {_MOIS[m0 - 1]} {a0}"
                   + (" ; par le passé, des écarts aussi longs se sont pourtant refermés "
                      "comme supposé." if ECARTS_LONGS["refermes"] else "."))
    return phrase


def part_expliquee(verdict: dict | None) -> str:
    """Les deux chiffres du verdict, dits SOUS le chiffre de tête, là où il est lu (revue
    du 2026-12-06, puis audit du 2026-12-07) : la phrase vient de `verdict.deux_lectures`,
    la même que sur la Synthèse et la page Prévision. Vide si la résorption de l'écart
    pèse peu : le chiffre se lit alors tel quel.
    """
    phrase = deux_lectures(verdict)
    return f" {phrase}" if phrase else ""


def _echeance(verdict: dict | None) -> dict | None:
    """Le verdict à l'échéance que l'accueil met en titre : la fin de l'année (`fin_annee`, mêmes
    champs), depuis le 2026-12-22. Le chiffre, son explication et son erreur se lisent à la même
    échéance."""
    return (verdict or {}).get("fin_annee") or verdict


def bloc_reponse(previsions: dict, synthese: dict, comparaisons: dict | None = None) -> str | None:
    """La réponse sous le titre, en deux bandes pleine largeur (maquette éditoriale du 2026-12-22) :
    l'ancien et le neuf, chacun avec son chiffre, sa courbe, sa phrase et un lien ; repliés sous
    l'ancien, ce que le chiffre suppose, l'état du marché et le dernier mois publié.

    Les `${…}` sont les deux courbes de la page : un APERÇU, le texte dit tout sans elles.
    None si la Synthèse n'a pas de résumé : le passage reste alors tel quel."""
    resume = (synthese or {}).get("resume")
    if not resume:
        return None
    verdict = _echeance((previsions or {}).get("verdict"))
    comp = comparaisons or {}
    lignes = []
    projection = chiffre_projection(verdict)
    explication = part_expliquee(verdict).strip()
    titre = "Ce que la prévision des ventes suppose" if explication else "Le marché aujourd'hui"
    repli = [f'<details class="hm-reponse-pourquoi"><summary>{titre}</summary>',
             f"<p>{explication}</p>" if explication else "", f"<p>{resume}</p>"]
    if synthese.get("dernier_mois"):
        repli.append(
            f'<p class="hm-reponse-maj">Dernier mois publié par les sources : '
            f"{synthese['dernier_mois']} — elles paraissent avec quelques mois de "
            "décalage.</p>")
    repli.append("</details>")
    if projection:
        chiffre, tete = projection
        # Les deux chemins de crédit en un seul chiffre (« −8 à −10 % »), s'il y en a deux.
        bout = (comp.get("ancien") or {}).get("bout") or {}
        if " à " in bout.get("couple", ""):
            # Deux chemins de crédit : le titre donne le scénario et le dit (choix de Baptiste,
            # 2026-12-23) ; la prévision à crédit inchangé reste dans le repli.
            chiffre = _signe_pct(bout["pct_oat"]).replace("\u00a0", " ")
            # Échéance insécable : « fin » et « 2027 » ne se séparent pas au retour à la ligne.
            tete = (f"de ventes de logements anciens d'ici {bout['label'].replace(' ', chr(160))} "
                    "si le crédit suit les taux de marché")
            central = _signe_pct(bout["pct"]).replace("\u00a0", " ")
            repli[1] = f"<p>À crédit inchangé, la prévision donne {central}. {explication}</p>"
        # La phrase de `comparaisons.json` (les deux scénarios de crédit) quand elle existe.
        lignes += _bande("ancien", chiffre, tete, comp.get("accueil_ancien"),
                         "D'où vient la prévision des ventes", "/previsions", repli)
    else:
        lignes += ['<div class="hm-reponse hm-reponse--seule">', ACTIONS_SANS_CHIFFRE, *repli, "</div>"]
    C = comp.get("chantiers")
    if C and comp.get("accueil_neuf"):
        v = C["fin"]      # au plus loin que porte la prévision des chantiers
        pct = _signe_pct(v["pct"]).replace("\u00a0", " ")
        quand = echeance(v["mois"])
        # Sous ±3 %, le mouvement se dit « Stable » et le chiffre passe dessous.
        chiffre = "Stable" if abs(v["pct"]) < 3 else pct
        tete = (f"{pct} de logements mis en chantier d'ici {quand}" if chiffre == "Stable"
                else f"de logements mis en chantier d'ici {quand}")
        lignes += _bande("neuf", chiffre, tete, comp["accueil_neuf"],
                         "D'où vient la prévision des chantiers", "/neuf#prevision-chantiers", [])
    return "\n".join(x for x in lignes if x)


# Le marché de chaque bande, lu avant le chiffre (question de Baptiste, 2026-12-23).
SURTITRES = {"ancien": ("Logement ancien", "/ancien"), "neuf": ("Logement neuf", "/neuf")}


def _bande(marche: str, chiffre: str, tete: str, phrase: str | None, lien: str, vers: str,
           suite: list[str]) -> list[str]:
    """Une bande pleine largeur : le chiffre, la courbe, puis la phrase en deux temps (le trajet ;
    ce qui le nuance, à partir du passage en gras) et le lien."""
    trajet, gras, nuance = (phrase or "").partition(" <strong>")
    nuance = f"<strong>{nuance}" if gras else ""
    # `${courbeAncien}` : cellule de la page, vide sans JavaScript.
    nom, page = SURTITRES[marche]
    return [f'<div class="hm-reponse hm-reponse--{marche}">',
            f'<p class="hm-reponse-chiffre"><span class="s">${{picto("{marche}", {{taille: 64}})}}<a href="{page}">{nom}</a></span> '
            f'<span class="n">{chiffre}</span> '
            f'<span class="l">{tete}</span></p>',
            f'<div class="hm-tete-courbe">${{courbe{marche.capitalize()}}}</div>',
            '<div class="hm-tete-notes">',
            f"<p>{trajet}</p>" if trajet else "", f"<p>{nuance}</p>" if nuance else "",
            f'<p><a class="hm-lien-fort" href="{vers}">{lien}</a></p>', "</div>",
            *(['<div class="hm-tete-suite">', *suite, "</div>"] if any(suite) else []), "</div>"]


def rendu(previsions: dict, archive: dict, synthese: dict | None = None,
          comparaisons: dict | None = None) -> dict:
    """{marqueur: texte à placer entre ses bornes}, ou None pour un passage à laisser tel quel."""
    retro = ((archive or {}).get("kinds") or {}).get("retro") or {}
    premier = retro.get("first_vintage")
    return {
        "erreur": bandeau_erreur(_echeance((previsions or {}).get("verdict")),
                                 premier[:4] if premier else None,
                                 (archive or {}).get("episodes"),
                                 ((archive or {}).get("kinds") or {}).get("archive")),
        "bascule": phrase_bascule((archive or {}).get("crossover_horizon"),
                                  direct_perd(((archive or {}).get("kinds") or {}).get("archive"))),
        "reponse": bloc_reponse(previsions, synthese or {}, comparaisons),
    }


def _bornes(src: str, cle: str, path: str):
    debut, fin = MARQUEURS[cle]
    i, j = src.find(debut), src.find(fin)
    if i < 0 or j < 0:
        raise ValueError(f"marqueurs hm:{cle} introuvables dans {path}")
    return i + len(debut), j


def ecrire(previsions: dict, archive: dict, synthese: dict | None = None,
           comparaisons: dict | None = None, path: str = INDEX) -> bool:
    """Réécrit les passages entre leurs marqueurs. True si le fichier a changé.

    Même garde que les JSON du front : sans changement, aucun octet n'est touché, donc le
    rafraîchissement hebdomadaire ne produit pas de diff pour rien."""
    with open(path, encoding="utf-8") as f:
        avant = f.read()
    apres = avant
    for cle, texte in rendu(previsions, archive, synthese, comparaisons).items():
        if texte is None:
            print(f"[web_export] index.md : pas de valeur pour hm:{cle}, passage laissé tel quel")
            continue
        i, j = _bornes(apres, cle, path)
        # La preuve et la réponse sont des blocs (retours à la ligne autour), la bascule est en ligne.
        corps = (f"\n{texte}\n" if cle in ("erreur", "reponse") else texte)
        apres = apres[:i] + corps + apres[j:]
    if apres == avant:
        return False
    with open(path, "w", encoding="utf-8") as f:
        f.write(apres)
    return True


def passages_du_fichier(path: str = INDEX) -> dict:
    """Les passages actuellement dans le fichier, pour comparaison (tests)."""
    with open(path, encoding="utf-8") as f:
        src = f.read()
    out = {}
    for cle in MARQUEURS:
        i, j = _bornes(src, cle, path)
        out[cle] = src[i:j].strip("\n").rstrip() if cle in _BLOCS else src[i:j]
    return out
