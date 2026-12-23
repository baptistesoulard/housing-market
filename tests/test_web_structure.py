"""Les pages « Logement neuf » et « Logement ancien » restent parallèles.

Les deux pages partagent trois sections — chiffres clés, courbes d'évolution, comparaison
mensuelle — portant le MÊME titre, dans le MÊME ordre. Ce n'est pas une coïncidence de
rédaction : c'est ce qui permet à un lecteur d'apprendre la page une fois et de la relire
de l'autre côté, et c'est ce que le sommaire de page et les renvois entre sections
jumelles donnent à voir.

Rien dans le build ne protège cette symétrie. Renommer « Courbes d'évolution du
marché » d'un seul côté casserait à la fois l'ancre visée par le renvoi d'en face et le
parallèle des deux sommaires — et le site se construirait quand même : la validation de
liens d'Observable Framework signale un fragment mort (#ancre) par un simple
AVERTISSEMENT (« 1 broken link », observé le 2026-09-26), sans faire échouer le build ;
et elle ne voit rien du parallèle des sommaires.

Ce test ferme ce trou-là, en pur Python : il n'a besoin ni de Node ni d'un build.
"""
import glob
import json
import shutil
import subprocess
import tempfile
import os
import re
import unicodedata

import pytest

_WEB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "web", "observable", "src")


def _composant(nom):
    """Le source d'un module de web/observable/src/components/."""
    with open(os.path.join(_WEB, "components", nom), encoding="utf-8") as f:
        return f.read()


def _page(nom):
    with open(os.path.join(_WEB, f"{nom}.md"), encoding="utf-8") as f:
        return f.read()


def _titres(nom):
    """Les titres de niveau 2, dans l'ordre du fichier."""
    return [t.strip() for t in re.findall(r"^## (.+)$", _page(nom), re.M)]


def _ancre(titre):
    """Le fragment que le framework fabrique pour un titre.

    Reproduit le comportement OBSERVÉ sur le HTML construit : « & » devient « and », les
    diacritiques sautent (décomposition NFD, les combinantes sont retirées), le reste
    des caractères non alphanumériques devient un tiret. Le cas « œ » est instructif —
    il n'a pas de décomposition, il disparaît donc entièrement (« second œuvre » →
    « second-uvre »). Même sort pour « ² » : « En m² » donne « en-m », pas « en-m2 ». La
    décomposition était NFKD, qui change « ² » en « 2 » — et le premier renvoi vers une
    section en m² (2026-09-26) visait une ancre que le build n'a pas. Il l'a signalée :
    les liens internes AVEC fragment sont validés, contrairement à ce qu'on croyait.
    test_l_ancre_reproduit_le_build fige les valeurs relevées sur dist/ : si le framework
    change de règle, c'est là que ça se verra."""
    t = unicodedata.normalize("NFD", titre.replace("&", " and "))
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", t.lower())).strip("-")


def test_l_ancre_reproduit_le_build():
    """Valeurs relevées dans dist/neuf.html et dist/ancien.html après `npm run build`."""
    assert _ancre("🔑 Chiffres clés") == "chiffres-cles"
    assert _ancre("📊 Courbes d'évolution du marché") == "courbes-d-evolution-du-marche"
    assert _ancre("📅 Comparaison Mensuelle par Année") == "comparaison-mensuelle-par-annee"
    assert _ancre("🏷️ Prix des logements & accessibilité") == "prix-des-logements-and-accessibilite"
    assert _ancre("📐 En m² : ce que voient les matériaux") == "en-m-ce-que-voient-les-materiaux"


# L'accueil a des sections et PAS de sommaire, délibérément : c'est une page
# d'atterrissage qui se lit d'un trait, et « Ce que vous pouvez faire ici » y fait déjà
# office d'entrée vers le reste du site.
# La carte et /telecharger ont peu de sections et besoin de toute la largeur (menu horizontal
# partout, 2026-12-23) : leur sommaire leur prenait 14 rem.
SANS_SOMMAIRE = {"index", "carte", "telecharger"}


def test_le_sommaire_de_page_est_actif_la_ou_il_y_a_des_sections():
    """Le sommaire est construit AU BUILD à partir des <h2> du Markdown : une page qui
    l'active sans titre de section afficherait un cadre vide, et une page qui a des
    sections sans l'activer prive le lecteur de la seule vue d'ensemble disponible."""
    for fichier in sorted(f for f in os.listdir(_WEB) if f.endswith(".md")):
        nom = fichier[:-3]
        if nom in SANS_SOMMAIRE:
            continue
        entete = _page(nom).split("---")[1]
        actif = re.search(r"^toc:\s*true\s*$", entete, re.M) is not None
        sections = len(_titres(nom))
        if actif:
            assert sections >= 2, f"{fichier} : toc: true mais {sections} section(s)"
        else:
            assert sections < 2, (
                f"{fichier} : {sections} sections sans sommaire — ajouter toc: true")


# --- Une clôture de bloc de code doit être précédée d'une ligne vide -------------------
# Mode de panne rencontré en insérant les renvois entre jumelles : un ``` collé sous un
# <div> est avalé par le bloc HTML au lieu d'ouvrir une cellule. Le bloc s'affiche alors
# EN TOUT LETTRES au milieu de la page, et les variables qu'il devait définir manquent —
# « RuntimeError: maN is not defined » plus bas. Le build ne dit rien : le Markdown est
# valide, il ne veut simplement plus dire la même chose.

def test_les_blocs_de_code_sont_precedes_d_une_ligne_vide():
    for fichier in sorted(f for f in os.listdir(_WEB) if f.endswith(".md")):
        lignes = _page(fichier[:-3]).split("\n")
        dans_bloc = False
        for i, ligne in enumerate(lignes):
            if not ligne.startswith("```"):
                continue
            if not dans_bloc:                       # ouverture
                assert i == 0 or not lignes[i - 1].strip(), (
                    f"{fichier} ligne {i + 1} : bloc de code collé à « "
                    f"{lignes[i - 1][:60]} » — insérer une ligne vide, sinon la cellule "
                    "s'affiche en toutes lettres")
            dans_bloc = not dans_bloc
        assert not dans_bloc, f"{fichier} : bloc de code non refermé"


# --- Une branche « rien à afficher » ne passe pas par display() ------------------------
# Mode de panne observé sur la page « Données & Sources » du site déployé : trois « null »
# rouges au milieu de la page, sous l'encart d'API injoignable.
#
# La cause tient en une ligne : html`` (gabarit vide) ne rend pas un nœud vide, il rend
# null — htl renvoie null quand le fragment construit n'a pas d'enfant. Or display() ne
# distingue pas « rien » de « la valeur null » : tout ce qui n'est pas un nœud DOM part à
# l'inspecteur, qui affiche fidèlement null. Idem pour la chaîne vide, rendue "" en rouge.
#
# Le build ne dit rien, les tests de liens non plus, et le défaut ne se voit que dans
# l'état où la donnée manque — API éteinte, aucun fichier importé — c'est-à-dire
# précisément l'état d'un visiteur du site public.
#
# La forme correcte est une garde : « if (x) display(…) », qui n'appelle pas display du
# tout quand il n'y a rien à montrer.

def test_display_ne_recoit_jamais_de_valeur_vide():
    motif = re.compile(r'[?:]\s*(html``|"")(\s|,|\)|$)')
    for fichier in sorted(f for f in os.listdir(_WEB) if f.endswith(".md")):
        lignes = _page(fichier[:-3]).split("\n")
        i = 0
        while i < len(lignes):
            if not lignes[i].startswith("display("):
                i += 1
                continue
            bloc = [lignes[i]]
            while not bloc[-1].rstrip().endswith(");") and i + len(bloc) < len(lignes):
                bloc.append(lignes[i + len(bloc)])
            texte = "\n".join(bloc)
            assert not motif.search(texte), (
                f"{fichier} ligne {i + 1} : display() reçoit une valeur vide "
                "(html`` vaut null, \"\" n'est pas un nœud) — la page affichera « null » "
                "en rouge. Écrire « if (condition) display(…) » à la place.")
            i += len(bloc)


# --- Le chapeau indexable des pages de données ------------------------------------------
# Les dix pages de données construisent leur contenu dans le NAVIGATEUR à partir des JSON.
# Un robot d'indexation, comme tout aperçu de partage, n'en voit rien. Leur titre et leur
# chapeau sont donc le seul texte qu'ils lisent — et ils étaient interpolés, `# ${x.title}`,
# ce qui livrait un titre VIDE dans le HTML : la page la plus importante du site pour un
# moteur était une page sans titre.
#
# Ce test empêche la rechute. Il travaille sur la SOURCE Markdown, en pur Python : une
# interpolation se reconnaît à l'œil nu, et le vérifier ici évite d'exiger un build.

# --- Une cellule de tableau par html`…` -------------------------------------------------
# Septième façon de casser une page sans que le build le dise : html`<td>a</td><td>b</td>`
# a PLUSIEURS racines, et htl les emballe alors dans un <span>. Posé dans un <tr>, ce span
# met toutes les valeurs dans une seule case et décale le reste de la ligne — le tableau des
# destinations de « Construction non résidentielle » s'affichait ainsi depuis sa création
# (vu en ligne le 2026-10-03). Une ligne entière (html`<tr>…</tr>`) n'a qu'une racine : sûre.

def test_aucun_gabarit_ne_rend_plusieurs_cellules_sans_leur_ligne():
    motif = re.compile(r"html`\s*<(td|th)\b[^`]*?</\1>\s*<(td|th)\b")
    fautifs = []
    for fichier in sorted(f for f in os.listdir(_WEB) if f.endswith(".md")):
        for m in motif.finditer(_page(fichier[:-3])):
            fautifs.append(f"{fichier} : {m.group(0)[:60]}")
    for nom in ("hm.js",):
        for m in motif.finditer(_composant(nom)):
            fautifs.append(f"components/{nom} : {m.group(0)[:60]}")
    assert not fautifs, ("plusieurs <td>/<th> dans un même html`…` (emballés dans un "
                         "<span>) : " + " ; ".join(fautifs))


PAGES_DE_DONNEES = ["synthese", "neuf", "ancien", "carte", "non-residentiel", "macro",
                    "previsions", "methode-prevision", "previsions-passees", "donnees"]


def _chapeau(nom):
    """Le texte statique entre le titre de niveau 1 et la première section."""
    corps = _page(nom)
    debut = re.search(r"^# .+$", corps, re.M)
    assert debut, f"{nom} n'a pas de titre de niveau 1"
    suite = corps[debut.end():]
    fin = re.search(r"^## ", suite, re.M)
    tete = suite[:fin.start()] if fin else suite
    # On retire tout ce qu'un robot ne lit PAS : commentaires, blocs de code, balises —
    # et les interpolations `${…}`, qui ne sont remplies qu'une fois le JS exécuté. Ce
    # qui reste est exactement le texte présent dans le HTML livré.
    tete = re.sub(r"<!--.*?-->", " ", tete, flags=re.S)
    tete = re.sub(r"^```.*?^```", " ", tete, flags=re.S | re.M)
    tete = re.sub(r"\$\{[^}]*\}", " ", tete)
    tete = re.sub(r"<[^>]+>", " ", tete)
    return re.sub(r"\s+", " ", tete).strip()


@pytest.mark.parametrize("nom", PAGES_DE_DONNEES)
def test_le_titre_de_page_est_statique(nom):
    """`# ${x.title}` produit `<h1></h1>` : le titre n'existe que pour qui exécute le JS."""
    titre = re.search(r"^# (.+)$", _page(nom), re.M)
    assert titre, f"{nom} n'a pas de titre de niveau 1"
    assert "${" not in titre.group(1), (
        f"{nom} : titre interpolé — le HTML livré porterait un <h1> vide")


@pytest.mark.parametrize("nom", PAGES_DE_DONNEES)
def test_chaque_page_de_donnees_a_un_chapeau_statique(nom):
    """Sans lui, la page n'offre à un moteur qu'une poignée de titres de sections.

    Le seuil est bas volontairement : il attrape la page qui n'a RIEN, pas celle qui est
    brève. Ce qui compte est qu'un texte existe et soit rendu au build."""
    chapeau = _chapeau(nom)
    assert len(chapeau.split()) >= 40, (
        f"{nom} : {len(chapeau.split())} mots de chapeau statique — la page est muette "
        "pour un robot d'indexation")


@pytest.mark.parametrize("nom", PAGES_DE_DONNEES)
def test_aucune_page_n_emploie_viewof(nom):
    """`viewof` est de la syntaxe NOTEBOOK : Framework retire la cellule, sans rien dire.

    Rencontré en câblant les boutons de scénario de « Prévision » : `set(viewof dTaux, …)`
    a fait disparaître le bloc entier du build — pas d'erreur, pas d'avertissement, 240
    liens toujours validés, et simplement aucun bouton sur la page. Le défaut ne se voit
    qu'en cherchant le code dans le HTML construit, ce que personne ne fait par réflexe.

    Le motif correct dans Framework est de garder une référence à l'entrée avant de la
    passer à `view()` :

        const monInput = Inputs.range(…);
        const maValeur = view(monInput);        // monInput reste adressable ailleurs
    """
    # Les lignes de COMMENTAIRE sont exclues : la mise en garde ci-dessus vit aussi dans le
    # code des pages, où elle est le plus utile, et se ferait attraper par sa propre règle.
    fautifs = [ligne.strip() for ligne in _page(nom).splitlines()
               if re.search(r"\bviewof\b", ligne)
               and not ligne.strip().startswith(("//", "*", "<!--"))]
    assert not fautifs, (
        f"{nom} emploie `viewof`, que Framework ne connaît pas — la cellule sera retirée "
        f"du build en silence : {fautifs[:2]}")


def test_la_page_neuf_publie_sa_formule_et_ses_limites():
    """La section « Du permis au chantier » doit garder ce qui la rend honnête.

    Elle publie un RÉSULTAT NÉGATIF autant qu'un indicateur : le modèle de prévision du
    neuf qui était prévu à cet endroit a été mesuré, puis écarté — les permis n'ont aucune
    avance exploitable sur les mises en chantier (R² maximal à zéro décalage, décroissant
    ensuite). Une session ultérieure pourrait « alléger » la page en retirant l'aveu et en
    ne gardant que l'indicateur ; ce serait une régression d'honnêteté, pas une
    simplification. Le taux de transformation, lui, n'a de sens que si l'on dit ce qu'il
    n'est PAS — il rapporte deux flux d'une même fenêtre, pas une conversion projet par
    projet, et peut dépasser 100 %.
    """
    src = _page("neuf")
    assert "hm-formula" in src, (
        "neuf.md : la formule du taux de transformation n'est plus affichée — "
        "un ratio publié sans son calcul n'est pas vérifiable")
    for attendu, pourquoi in [
        ("lag_profile", "la preuve que les permis n'ont pas d'avance"),
        ("Pourquoi les permis ne prévoient pas les chantiers", "l'explication du modèle écarté"),
        ("Limites du taux de transformation", "les limites de l'indicateur"),
        ("gate", "le chiffre de la mesure qui a écarté le modèle"),
    ]:
        assert attendu in src, f"neuf.md : « {attendu} » a disparu — {pourquoi}"


@pytest.mark.parametrize("nom", PAGES_DE_DONNEES + ["index", "a-propos"])
def test_chaque_helper_utilise_est_importe(nom):
    """Un helper employé sans être importé ne casse QUE dans le navigateur.

    `observable build` valide les liens, pas les références de cellules : une page qui
    utilise `TIP` sans l'importer se construit sans un mot, 240 liens toujours validés, et
    affiche `RuntimeError: TIP is not defined` en rouge à la place du graphique. Rencontré
    en ajoutant la vignette au modèle de taux — le défaut a été poussé en production parce
    que la vérification portait sur le HTML construit (les textes étaient bien là) et non
    sur l'exécution des cellules.

    On ne regarde que les identifiants employés SEULS : `Plot.tip` ne compte pas (c'est un
    accès à un objet déjà importé) et `legend:` non plus (c'est une clé d'objet). Restent
    les usages qui exigent vraiment l'import.
    """
    src = _page(nom)
    exports = set(re.findall(r"^export (?:function|const) ([A-Za-z_]\w*)",
                             _composant("hm.js"), re.M))
    importes = set()
    for bloc in re.findall(r'import \{([^}]*)\} from "\./components/[^"]+"', src, re.S):
        importes |= {x.strip() for x in bloc.replace("\n", " ").split(",") if x.strip()}

    # Une page a le droit de définir SA propre version d'un helper plutôt que de
    # l'importer — « synthese » le fait pour `legend` et `fmtMonthFR`, qu'elle spécialise.
    locales = set(re.findall(r"\b(?:function|const|let|var)\s+([A-Za-z_]\w*)", src))

    # On cherche les usages NUS. Deux formes doivent être écartées avant la recherche, et
    # l'ordre compte : l'opérateur de décomposition `...TIP` commence par un point, donc
    # une règle naïve « pas précédé d'un point » le confondrait avec un accès de propriété
    # et laisserait passer exactement le défaut que ce test existe pour attraper. On
    # protège donc `...` d'abord, puis on retire les vrais accès `objet.membre`.
    nettoye = re.sub(r"\.\s*\w+", " ", src.replace("...", " ⋯ "))

    manquants = set()
    for nom_export in exports - importes - locales:
        if re.search(rf"(?<![\w-]){re.escape(nom_export)}(?!\s*:)(?![\w-])", nettoye):
            manquants.add(nom_export)
    assert not manquants, (
        f"{nom}.md utilise {sorted(manquants)} sans l'importer depuis hm.js — "
        "la page se construira sans erreur et cassera dans le navigateur")


# Globaux du runtime Observable et du navigateur : ils n'ont ni import ni cellule qui les
# définisse, et ce sont pourtant des entrées légitimes.
_GLOBAUX = {
    "display", "view", "html", "svg", "Plot", "d3", "Inputs", "FileAttachment", "width",
    "Generators", "Mutable", "now", "dark", "resize", "invalidation",
    "Math", "Date", "Object", "Array", "JSON", "Intl", "Set", "Map", "Number", "String",
    "Event", "console", "URL", "document", "window", "fetch", "Promise", "RegExp",
    "parseFloat", "parseInt", "isNaN", "NaN", "undefined", "Boolean", "Error", "Symbol",
    "WeakMap", "Infinity", "FormData", "localStorage", "location", "navigator", "Blob",
    "TextDecoder", "URLSearchParams", "AbortController", "setTimeout",
    "addEventListener", "removeEventListener",
}


def test_aucune_cellule_construite_ne_reference_un_identifiant_inconnu():
    """La preuve structurelle qu'aucun « RuntimeError: X is not defined » ne peut survenir.

    Le test d'imports ci-dessus ne couvre que les helpers de hm.js ; celui-ci couvre TOUT.
    Le HTML construit déclare, pour chaque cellule, ses `inputs` et ses `outputs` : une
    entrée qui n'est ni un global, ni un nom importé, ni la sortie d'une autre cellule est
    un identifiant que le runtime ne pourra pas résoudre — et la page affichera l'erreur en
    rouge à la place du graphique, sans que le build ait bronché.

    Deux pièges dans sa fabrication, rencontrés tous les deux : une cellule qui ne consomme
    rien n'a PAS de clé `inputs` (il faut donc lire les deux clés indépendamment, sinon ses
    sorties sont ignorées et l'on croit à un défaut), et les noms importés sont des entrées
    sans être des sorties.

    Se saute sans `dist/` : il exige un build, que la suite ne lance pas.
    """
    dist = os.path.join(os.path.dirname(_WEB), "dist")
    pages = sorted(glob.glob(os.path.join(dist, "*.html")))
    depart = sorted(glob.glob(os.path.join(dist, "departement", "*.html")))
    if not pages:
        pytest.skip("dist/ absent — lancer `npm run build` pour activer ce test")

    for html in pages + depart[:1]:
        md = os.path.join(_WEB, os.path.basename(html).replace(".html", ".md"))
        if not os.path.exists(md):
            md = os.path.join(_WEB, "departement", "[code].md")
            if os.path.basename(html).replace(".html", "") not in dvf_codes():
                continue
        src, page = open(html, encoding="utf-8", errors="replace").read(), open(md, encoding="utf-8").read()
        blocs = re.findall(r'define\(\{id: "[a-f0-9]+",([^\n]*?)body:', src)
        if not blocs:
            continue
        definis, utilises = set(_GLOBAUX) | _noms_importes(page), set()
        for bloc in blocs:
            sorties = re.search(r"outputs: (\[[^]]*\])", bloc)
            entrees = re.search(r"inputs: (\[[^]]*\])", bloc)
            if sorties:
                definis |= set(json.loads(sorties.group(1).replace("'", '"')))
            if entrees:
                utilises |= set(json.loads(entrees.group(1).replace("'", '"')))
        inconnus = sorted(utilises - definis)
        assert not inconnus, (
            f"{os.path.basename(html)} référence {inconnus} sans que rien ne les définisse — "
            "la page affichera « RuntimeError: … is not defined » à la place du graphique")


def _noms_importes(src):
    out = set()
    for bloc in re.findall(r"import \{([^}]*)\} from", src, re.S):
        out |= {x.strip().split(" as ")[-1].strip()
                for x in bloc.replace("\n", " ").split(",") if x.strip()}
    return out | set(re.findall(r"import (\w+) from", src))


def dvf_codes():
    """Les pages départementales partagent un seul source : n'en vérifier qu'une suffit."""
    return {os.path.basename(p).replace(".html", "") for p in
            glob.glob(os.path.join(os.path.dirname(_WEB), "dist", "departement", "*.html"))}


def test_chaque_cellule_js_est_syntaxiquement_valide():
    """Une cellule qui ne compile pas est RETIRÉE du build, en silence.

    C'est le troisième visage du même angle mort. `observable build` ne signale rien —
    240 liens toujours validés, page construite, taille de page à peine différente — et la
    cellule fautive n'existe simplement plus dans le HTML livré. Rencontré deux fois : avec
    `viewof` (syntaxe notebook) puis avec un saut de ligne réel à l'intérieur d'une chaîne,
    introduit par un script d'édition qui avait converti `\n` en vraie nouvelle ligne.

    Les deux autres tests ne l'attrapent pas, et ne le peuvent pas : une cellule ABSENTE ne
    référence aucun identifiant, donc le contrôle des entrées non résolues la déclare
    saine. Il faut donc vérifier la source, pas le produit.

    `node --check` sur un fichier .mjs parse sans exécuter : les identifiants inconnus, le
    `await` de premier niveau et les `${…}` du framework passent, seule une vraie erreur de
    syntaxe échoue.
    """
    node = shutil.which("node")
    if not node:
        pytest.skip("Node absent — ce contrôle a besoin de son analyseur")

    fautifs = []
    for chemin in sorted(glob.glob(os.path.join(_WEB, "*.md"))
                         + glob.glob(os.path.join(_WEB, "departement", "*.md"))):
        src = open(chemin, encoding="utf-8").read()
        for i, bloc in enumerate(re.findall(r"^```js\n(.*?)^```", src, re.S | re.M), start=1):
            with tempfile.TemporaryDirectory() as d:
                f = os.path.join(d, "cellule.mjs")
                with open(f, "w", encoding="utf-8") as fh:
                    fh.write(bloc)
                r = subprocess.run([node, "--check", f], capture_output=True,
                                   text=True, encoding="utf-8", timeout=60)
            if r.returncode != 0:
                detail = (r.stderr or "").strip().splitlines()
                fautifs.append(f"{os.path.basename(chemin)} bloc #{i} : "
                               + " / ".join(detail[:4]))
    assert not fautifs, (
        "cellule(s) JavaScript invalide(s) — le build les retirerait SANS RIEN DIRE :\n"
        + "\n".join(fautifs))


# --- Le contrat de classes entre hm.js et le thème -------------------------------------
# Mode de panne rencontré le 2026-09-03 : `.hm-legend--static` (cursor: default) était
# déclaré dans le thème ET appliqué sur la légende MANUSCRITE de l'accueil, mais oublié
# dans `legendStatic()`, le helper partagé. Les légendes statiques de « Prévision &
# Scénarios » affichaient donc un curseur en main, promettant un clic inexistant — soit
# exactement ce que le commentaire de ce sélecteur dit vouloir éviter.
#
# C'est le mode de panne ordinaire d'un composant recopié : la copie est juste, le partagé
# ne l'est pas, et rien ne les confronte. Le build ne dit rien — une classe absente n'est
# pas une erreur, juste un style qui ne s'applique pas.

_HM_JS = os.path.join(_WEB, "components", "hm.js")
_THEME = os.path.join(os.path.dirname(_WEB), "observablehq.config.js")


def test_legend_statique_porte_la_classe_que_le_theme_declare():
    with open(_HM_JS, encoding="utf-8") as f:
        hm = f.read()
    with open(_THEME, encoding="utf-8") as f:
        theme = f.read()

    corps = hm[hm.index("export function legendStatic"):]
    corps = corps[:corps.index("\n}")]
    assert "hm-legend--static" in corps, (
        "legendStatic() doit poser hm-legend--static : sans elle, la légende hérite du "
        "cursor: pointer de .hm-legend-item et promet un clic qui n'existe pas")
    assert ".hm-legend--static" in theme, (
        "hm.js pose hm-legend--static mais le thème ne la déclare plus — la classe ne "
        "fait alors plus rien, et le défaut est invisible au build")


def test_multiline_pose_une_legende_des_deux_series():
    """Treize graphiques traçaient 2 ou 3 courbes sans que rien ne les nomme hors survol.

    Le correctif est dans `multiLine` et pas aux appels, précisément pour qu'un nouveau
    graphique ne puisse plus naître muet. Ce test protège le DÉFAUT du paramètre : le
    remettre à `false` rendrait le silence à nouveau possible sans que rien ne le signale.
    """
    with open(_HM_JS, encoding="utf-8") as f:
        hm = f.read()
    signature = hm[hm.index("export function multiLine"):]
    signature = signature[:signature.index(") {")]
    assert re.search(r"legend\s*=\s*[\"']auto[\"']", signature), (
        "multiLine doit garder `legend = \"auto\"` par défaut")
    corps = hm[hm.index("export function multiLine"):]
    assert re.search(r"meta\.length\s*>=\s*2", corps), (
        "la légende automatique doit se déclencher à partir de deux séries")


# --- Le module de thème généré ----------------------------------------------------------
# `src/components/theme.js` est GÉNÉRÉ par web/export/theme.py depuis web/theme.json, et
# commité. Le 2026-09-24, `carte` a été ajouté au thème et importé par hm.js sans que
# theme.js soit régénéré : le build passe (il ne vérifie pas les exports entre modules),
# et TOUTES les pages du site tombent dans le navigateur sur « does not provide an export
# named 'carte' », puisque toutes importent hm.js. Deux gardes, parce que les deux
# défauts sont possibles séparément.
_COMPOSANTS = os.path.join(_WEB, "components")


def test_theme_js_est_a_jour_de_theme_json():
    """Le fichier commité doit être exactement ce que theme.py générerait aujourd'hui."""
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                    "web", "export"))
    import theme
    with tempfile.TemporaryDirectory() as d:
        attendu = theme.write_theme_js(os.path.join(d, "theme.js"))
        with open(attendu, encoding="utf-8") as f:
            regenere = f.read()
    with open(os.path.join(_COMPOSANTS, "theme.js"), encoding="utf-8") as f:
        commite = f.read()
    assert commite == regenere, (
        "components/theme.js est périmé — relancer python web/export/web_export.py "
        "(ou theme.write_theme_js()) et commiter le résultat")


def test_pictos_js_est_a_jour_de_son_generateur():
    """components/pictos.js est GÉNÉRÉ par web/export/pictos.py (charte d'illustration)."""
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                    "web", "export"))
    import pictos
    with open(os.path.join(_COMPOSANTS, "pictos.js"), encoding="utf-8") as f:
        assert f.read() == pictos.contenu_js(), (
            "components/pictos.js est périmé — relancer python web/export/pictos.py")


def test_chaque_nom_importe_de_theme_js_y_est_exporte():
    with open(os.path.join(_COMPOSANTS, "theme.js"), encoding="utf-8") as f:
        source = f.read()
    exportes = set()
    for bloc in re.findall(r"export const \{([^}]*)\}", source):
        exportes |= {n.strip() for n in bloc.split(",") if n.strip()}
    exportes |= set(re.findall(r"export const (\w+)\s*=", source))
    fichiers = glob.glob(os.path.join(_COMPOSANTS, "*.js")) + glob.glob(os.path.join(_WEB, "*.md"))
    for chemin in fichiers:
        with open(chemin, encoding="utf-8") as f:
            texte = f.read()
        for bloc in re.findall(r'import\s*\{([^}]*)\}\s*from\s*"\./(?:components/)?theme\.js"', texte):
            for nom in (n.strip().split(" as ")[0] for n in bloc.split(",") if n.strip()):
                assert nom in exportes, (
                    f"{os.path.basename(chemin)} importe « {nom} » de theme.js, qui ne l'exporte "
                    "pas — la page tomberait dans le navigateur, le build ne dirait rien")


# --- Une entrée réactive ne se lit pas dans la cellule qui la définit -----------------
# Mode de panne rencontré le 2026-09-26 sur « Construction non résidentielle » : la
# période (`Generators.input(periodFilter(…))`) était définie dans la même cellule que la
# fonction qui filtrait les séries. Dans CETTE cellule, la variable est encore le
# générateur, pas sa valeur : `filterYears(rows, rangeL)` comparait des années à NaN et
# rendait une liste vide. Deux graphiques sur trois s'affichaient sans une courbe — axes
# en place, pas d'erreur, build vert. Les autres cellules, elles, reçoivent la valeur
# déballée, d'où un défaut qui ne touche que les voisins immédiats de la définition.

@pytest.mark.parametrize("nom", PAGES_DE_DONNEES + ["index"])
def test_une_entree_reactive_n_est_pas_lue_dans_sa_propre_cellule(nom):
    for bloc in re.findall(r"^```js\n(.*?)^```", _page(nom), re.S | re.M):
        entrees = re.findall(r"\bconst\s+(\w+)\s*=\s*(?:view|Generators\.input)\(", bloc)
        for var in entrees:
            reste = re.sub(rf"\bconst\s+{var}\s*=", "", bloc, count=1)
            reste = "\n".join(l for l in reste.splitlines() if not l.strip().startswith("//"))
            assert not re.search(rf"(?<![\w.]){var}\b", reste), (
                f"{nom}.md : « {var} » est lu dans la cellule qui le définit — il y vaut "
                "le générateur, pas la valeur. Le définir dans une cellule à part.")


# --- Un échappement JS dans le texte d'un gabarit html`…` s'affiche tel quel --------------
def _texte_des_gabarits_html(src):
    """Les morceaux de TEXTE des gabarits html`…` et svg`…` (hors interpolations ${…}).

    Ces balises lisent les chaînes BRUTES : « \\u00a0 » y reste six caractères à l'écran,
    alors que la même écriture est juste dans une chaîne ordinaire, y compris dans ${…}."""
    morceaux, pile, i, debut = [], [], 0, 0
    while i < len(src):
        c = src[i]
        if pile and pile[-1][0] == "gabarit":
            if c == "\\":
                i += 2
                continue
            if c == "`" or src.startswith("${", i):
                if pile[-1][1]:
                    morceaux.append(src[debut:i])
                if c == "`":
                    pile.pop()
                    debut = i + 1
                else:
                    pile.append(["code", 0])
                    i += 1
        elif c == "`":
            pile.append(["gabarit", bool(re.search(r"\b(?:html|svg)$", src[max(0, i - 6):i]))])
            debut = i + 1
        elif pile and c == "{":
            pile[-1][1] += 1
        elif pile and c == "}":
            if pile[-1][1] == 0:
                pile.pop()
                debut = i + 1
            else:
                pile[-1][1] -= 1
        i += 1
    return morceaux


def test_aucun_echappement_ne_s_affiche_dans_un_gabarit_html():
    """« 1,5\\u00a0% » s'est affiché en toutes lettres sur /neuf (audit du 2026-12-21)."""
    sources = {n: "\n".join(re.findall(r"```js[^\n]*\n(.*?)```", open(n, encoding="utf-8").read(), re.S))
               for n in glob.glob(os.path.join(_WEB, "**", "*.md"), recursive=True)}
    sources.update({n: open(n, encoding="utf-8").read()
                    for n in glob.glob(os.path.join(_WEB, "components", "*.js"))})
    fautes = [(os.path.basename(n), m.strip()[:60]) for n, s in sources.items()
              for m in _texte_des_gabarits_html(s) if re.search(r"\\u[0-9a-fA-F]{4}", m)]
    assert not fautes, f"écrire &nbsp; (ou l'interpoler) : {fautes}"


def test_contre_epreuve_l_echappement_est_vu_la_ou_il_faut():
    vu = lambda s: any("\\u00a0" in m for m in _texte_des_gabarits_html(s))
    assert vu("html`<td>${f(x)}\\u00a0%</td>`")
    assert vu("html`<p>${a ? html`b\\u00a0c` : \"\"}</p>`")
    assert not vu("html`<td>${x + \"\\u00a0%\"}</td>`")
    assert not vu("const s = `${x}\\u00a0%`;")
