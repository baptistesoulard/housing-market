"""Le site est-il PARTAGEABLE et INDEXABLE — les balises qu'aucun rendu ne montre.

Rien de ce que ce module vérifie n'est visible à l'écran : une balise `og:` absente, une
URL canonique qui pointe ailleurs ou un sitemap qui liste une page morte ne cassent aucune
page. Ils cassent l'aperçu d'un lien partagé sur LinkedIn et le référencement — deux choses
qu'on ne découvre qu'une fois le lien publié, c'est-à-dire trop tard.

Les descriptions et la navigation vivent dans `web/observable/site.config.js`, que le
`<head>` (`observablehq.config.js`) et le post-traitement de build (`scripts/postbuild.mjs`)
consomment. Ces trois fichiers étant en JavaScript, le test les fait tourner par Node —
comme `tests/test_web_js_parity.py`. Il se skippe si Node est absent ; aucun `npm install`
n'est nécessaire, ces modules n'important rien de `node_modules`.
"""
import json
import os
import pathlib
import re
import shutil
import subprocess
import tempfile

import pytest

NODE = shutil.which("node")
WEB = pathlib.Path(__file__).resolve().parent.parent / "web" / "observable"
SITE_CONFIG = WEB / "site.config.js"
OHQ_CONFIG = WEB / "observablehq.config.js"

pytestmark = pytest.mark.skipif(NODE is None, reason="Node.js absent")

# Une adresse de test, DIFFÉRENTE du repli codé dans site.config.js : c'est ce qui prouve
# que les URL absolues sont bien construites à partir du réglage, et non écrites en dur.
SITE_URL = "https://exemple.test"


# `encoding="utf-8"` n'est pas décoratif : sans lui, `text=True` décode la sortie de
# Node avec la page de codes ANSI du système (cp1252 sous Windows). Le thread lecteur de
# subprocess lève alors sur le premier caractère hors table — un tiret cadratin suffit —,
# `stdout` revient à None et le test échoue sur un TypeError de json.loads sans rapport
# apparent, alors que Node a rendu 0. Node écrit toujours en UTF-8.
def _node(script, **env):
    """Exécute un module ES et renvoie ce qu'il a écrit sur stdout, décodé en JSON."""
    with tempfile.TemporaryDirectory() as d:
        probe = pathlib.Path(d) / "probe.mjs"
        probe.write_text(script, encoding="utf-8")
        out = subprocess.run([NODE, str(probe)], capture_output=True, text=True, encoding="utf-8", timeout=120,
                             env={**os.environ, "HM_SITE_URL": SITE_URL, **env})
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@pytest.fixture(scope="module")
def heads():
    """Le <head> rendu par la config, page par page, plus l'identité du site."""
    return _node(f"""
import {{SITE, NAV, INDEXABLE, AUTHOR, pageMeta}} from {json.dumps(SITE_CONFIG.as_uri())};
import config from {json.dumps(OHQ_CONFIG.as_uri())};
// Le framework appelle head() par page en lui passant son chemin INTERNE : « /index »
// pour l'accueil, « /404 » pour la page d'erreur.
const paths = [...NAV.map((p) => (p.path === "/" ? "/index" : p.path)), "/404"];
process.stdout.write(JSON.stringify({{
  site: SITE, nav: NAV, indexable: INDEXABLE, author: AUTHOR,
  title: config.title, pages: config.pages.flatMap((s) => ("pages" in s ? s.pages : [s])),
  sections: config.pages, footer: config.footer,
  meta: Object.fromEntries(paths.map((p) => [p, pageMeta(p)])),
  head: Object.fromEntries(paths.map((p) => [p, config.head({{path: p, title: null, data: {{}}}})])),
}}));
""")


def test_chaque_page_declaree_existe(heads):
    """Une entrée de NAV sans fichier donnerait un lien de barre latérale vers un 404."""
    for page in heads["nav"]:
        name = "index" if page["path"] == "/" else page["path"].lstrip("/")
        assert (WEB / "src" / f"{name}.md").exists(), f"{page['path']} n'a pas de source"


def test_descriptions_uniques_et_courtes(heads):
    """Deux pages qui partagent leur description se cannibalisent dans les résultats ;
    au-delà d'environ 160 caractères, Google et LinkedIn tronquent."""
    descriptions = [p["description"] for p in heads["nav"]]
    assert len(set(descriptions)) == len(descriptions), "description dupliquée entre deux pages"
    for page in heads["nav"]:
        assert 60 <= len(page["description"]) <= 165, (
            f"{page['path']} : description de {len(page['description'])} caractères")


def test_les_pages_indexables_portent_leurs_balises(heads):
    """Description, adresse canonique et carte de partage — sur CHAQUE page servie."""
    for page in heads["nav"]:
        internal = "/index" if page["path"] == "/" else page["path"]
        head = heads["head"][internal]
        attendu = SITE_URL + page["path"]
        assert f'<link rel="canonical" href="{attendu}">' in head, page["path"]
        for balise in ("og:title", "og:description", "og:url", "og:image", "twitter:card"):
            assert balise in head, f"{page['path']} : {balise} manquante"
        assert 'name="robots"' not in head, f"{page['path']} ne doit pas être désindexée"


def test_les_url_de_partage_sont_absolues(heads):
    """Open Graph n'accepte pas les chemins relatifs : les robots des réseaux sociaux
    récupèrent la page depuis LEURS serveurs, où « /og-image.png » ne veut rien dire."""
    for internal, head in heads["head"].items():
        for ligne in head.splitlines():
            if 'property="og:url"' in ligne or 'property="og:image"' in ligne or 'name="twitter:image"' in ligne:
                assert f'content="{SITE_URL}/' in ligne, f"{internal} : URL relative — {ligne}"


def test_la_page_404_est_desindexee(heads):
    """Elle répond pour n'importe quelle adresse fausse : l'indexer publierait autant de
    pages vides que d'URL erronées, et une canonique n'y aurait aucun sens."""
    head = heads["head"]["/404"]
    assert '<meta name="robots" content="noindex, follow">' in head
    assert "rel=\"canonical\"" not in head
    assert heads["meta"]["/404"]["indexable"] is False


def test_le_titre_situe_le_site(heads):
    """Le nom seul ne dit ni de quel marché ni de quel pays il s'agit, alors que c'est
    souvent la seule ligne lue avant le clic. Le plafond de 60 caractères est celui
    au-delà duquel Google tronque le titre dans ses résultats."""
    assert heads["title"] == heads["site"]["fullName"]
    assert heads["site"]["name"] in heads["title"] and len(heads["title"]) <= 60


def test_l_accueil_n_est_pas_un_onglet(heads):
    """Il est atteint par le bloc de marque de la barre latérale ; l'ajouter aux onglets
    ferait deux entrées de navigation pour une seule page."""
    assert "/" not in [p["path"] for p in heads["pages"]]
    assert "/" in heads["indexable"], "l'accueil doit rester dans le sitemap"


def test_la_barre_laterale_est_groupee_par_echelle(heads):
    """Onze onglets en liste plate obligeaient à tout lire pour deviner que le site a deux
    échelles (France, département), un modèle et des outils. Chaque onglet appartient à
    une section, dans l'ordre de SECTIONS, et aucune n'est repliable : une section fermée
    cacherait des pages."""
    sections = heads["sections"]
    assert all("pages" in s for s in sections), "un onglet hors de toute section"
    assert [s["name"] for s in sections] == [
        "France entière", "Par département", "Prévision", "Vos outils", "Le site"]
    assert all(not s.get("open") and not s.get("collapsible") for s in sections)
    # Les raccourcis vers une section de page (« # ») ne sont pas des pages.
    onglets = [p["path"] for s in sections for p in s["pages"] if "#" not in p["path"]]
    attendus = [p["path"] for p in heads["nav"] if p.get("nav") is not False]
    assert sorted(onglets) == sorted(attendus)


def test_le_pied_de_page_porte_tous_les_onglets(heads):
    """Sur téléphone, la barre latérale est fermée : le pied de page, en HTML statique,
    est le menu qui ne dépend de rien — et le maillage interne de chaque page."""
    pied = heads["footer"]
    for page in heads["pages"]:
        if "#" in page["path"]:   # raccourci vers une section, propre à la barre latérale
            continue
        assert f'href="{page["path"]}"' in pied, f"{page['path']} absent du pied de page"
    assert 'href="/a-propos#d-ou-viennent-les-donnees"' in pied
    assert 'href="/donnees">Sources' not in pied, "« Sources » menait à l'import des ventes"


def test_la_navigation_ne_porte_plus_d_emoji(heads):
    """Charte du 2026-12-07 : plus d'emoji dans l'interface. Ni règle d'icône en ::before
    dans le <head>, ni champ « icon » dans NAV, ni pictogramme dans un libellé."""
    head = heads["head"]["/synthese"]
    assert not re.search(r'a\[href[$^*]?="[^"]+"\]::before\s*\{\s*content:\s*"[^"]', head), (
        "une règle d'icône devant les onglets est revenue dans le <head>")
    for page in heads["nav"]:
        assert "icon" not in page, f"{page['path']} porte encore un champ icon"
        assert not _EMOJI.search(page["name"]), f"emoji dans le libellé de {page['path']}"


_EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B50\u2139]")


def _ld(head):
    """Les blocs JSON-LD d'un <head>, décodés."""
    out = []
    for morceau in head.split('<script type="application/ld+json">')[1:]:
        out.append(json.loads(morceau.split("</script>")[0]))
    return out


def test_l_auteur_est_une_entite_reliee_et_non_un_nom_recopie(heads):
    """Le nœud Person doit exister sur « À propos », et l'accueil doit le RÉFÉRENCER.

    Avant, l'accueil portait `author: {"@type": "Person", name: "Baptiste Soulard"}` — un
    nom nu, que rien ne reliait à un profil. Le nom est porté par plusieurs personnes :
    sans identifiant partagé entre les deux pages, un moteur ne voit pas un auteur mais
    deux mentions homonymes de plus.
    """
    auteur = heads["author"]
    attendu = SITE_URL + auteur["page"] + "#" + auteur["anchor"]

    (site,) = [n for n in _ld(heads["head"]["/index"]) if n["@type"] == "WebSite"]
    assert site["author"] == {"@id": attendu}, "l'accueil doit référencer l'auteur, pas le recopier"

    (profil,) = [n for n in _ld(heads["head"][auteur["page"]]) if n["@type"] == "ProfilePage"]
    personne = profil["mainEntity"]
    assert personne["@id"] == attendu, "l'identifiant défini ici doit être celui que l'accueil vise"
    assert personne["name"] == heads["site"]["author"]
    assert personne["sameAs"] == auteur["sameAs"]


def test_les_profils_de_l_auteur_sont_des_url_canoniques(heads):
    """Un lien de profil copié depuis une application mobile arrive avec ses paramètres de
    suivi (`?utm_source=share_via&…`). Ils identifient le PARTAGE, pas le profil : déclarés
    en `sameAs`, ils désignent une adresse qui ne se recoupe avec aucune autre."""
    for url in heads["author"]["sameAs"]:
        assert url.startswith("https://"), url
        assert "?" not in url and "utm_" not in url, f"paramètre de suivi dans {url}"
    assert len(set(heads["author"]["sameAs"])) == len(heads["author"]["sameAs"])


def test_la_page_auteur_lie_les_memes_profils_qu_elle_declare(heads):
    """Le balisage déclare la correspondance entre profils, les liens visibles la
    corroborent — les deux doivent dire la même chose. Un profil ajouté d'un seul côté
    laisse l'appariement à moitié fait, sans que rien ne le signale.

    `rel="me"` est le pendant HTML de `sameAs` : le JSON-LD s'adresse aux moteurs, cet
    attribut est dans le document lui-même et d'autres consommateurs s'en servent. Les
    deux listes doivent coïncider.
    """
    page = (WEB / "src" / (heads["author"]["page"].lstrip("/") + ".md")).read_text(encoding="utf-8")
    for url in heads["author"]["sameAs"]:
        assert url in page, f"{url} est déclaré en sameAs mais n'est lié nulle part dans la page"
        assert re.search(rf'rel="me"\s+href="{re.escape(url)}"', page), (
            f"{url} est lié sans rel=\"me\" : la page ne le déclare pas comme un profil de l'auteur")

    # ...et l'inverse : un rel="me" vers une adresse absente du sameAs laisse l'autre
    # moitié de l'appariement muette.
    for url in re.findall(r'rel="me"\s+href="([^"]+)"', page):
        assert url in heads["author"]["sameAs"], f"{url} est déclaré rel=\"me\" mais absent de sameAs"


def test_aucune_adresse_electronique_dans_l_identite_publique(heads):
    """Le dépôt est public : une adresse écrite dans un fichier versionné est moissonnée
    aussi sûrement que dans un `mailto:`. Le contact passe par le formulaire, dont la
    destination est une variable d'environnement (voir web/README.md)."""
    # Les deux motifs cherchent une ADRESSE, pas le mot « mailto » : les commentaires de
    # ces fichiers expliquent justement pourquoi il n'y en a pas, et se citer soi-même ne
    # doit pas déclencher l'alerte.
    for fichier in (SITE_CONFIG, WEB / "src" / (heads["author"]["page"].lstrip("/") + ".md")):
        texte = fichier.read_text(encoding="utf-8")
        assert not re.search(r"mailto:\S*@", texte), f"{fichier.name} expose une adresse en clair"
        assert not re.search(r"[\w.+-]+@[\w-]+\.[\w.]{2,}", texte), f"{fichier.name} contient une adresse"


def test_postbuild_complete_le_html_et_ecrit_le_sitemap(heads, tmp_path):
    """Trois choses qu'`observable build` ne pose pas : la langue du document, un lien
    d'évitement et un sitemap. Le script est lancé sur un dist/ jetable."""
    page = tmp_path / "index.html"
    page.write_text('<!DOCTYPE html>\n<html>\n<head>\n<meta charset="utf-8">\n</head>\n'
                    '<body><main id="observablehq-main">x</main></body>\n</html>\n', encoding="utf-8")
    out = subprocess.run([NODE, str(WEB / "scripts" / "postbuild.mjs"), str(tmp_path)],
                         capture_output=True, text=True, encoding="utf-8", timeout=120,
                         env={**os.environ, "HM_SITE_URL": SITE_URL})
    assert out.returncode == 0, out.stderr

    html = page.read_text(encoding="utf-8")
    assert '<html lang="fr">' in html, "WCAG 3.1.1 : la langue du document doit être déclarée"
    assert 'class="hm-skip"' in html, "lien d'évitement absent"
    assert 'rel="icon"' in html
    assert (tmp_path / "favicon-96.png").exists() and (tmp_path / "favicon.ico").exists()

    sitemap = (tmp_path / "sitemap.xml").read_text(encoding="utf-8")
    attendus = {SITE_URL + p for p in heads["indexable"]}
    assert set(__import__("re").findall(r"<loc>([^<]+)</loc>", sitemap)) == attendus
    assert "/404" not in sitemap, "la page d'erreur n'a rien à faire dans un sitemap"
    assert f"Sitemap: {SITE_URL}/sitemap.xml" in (tmp_path / "robots.txt").read_text(encoding="utf-8")


def test_postbuild_est_idempotent(tmp_path):
    """Il est relancé à chaque build, parfois sur un dist/ déjà traité (rebuild partiel) :
    il ne doit pas empiler deux liens d'évitement ni deux attributs de langue."""
    page = tmp_path / "index.html"
    page.write_text('<!DOCTYPE html>\n<html>\n<head>\n<meta charset="utf-8">\n</head>\n'
                    '<body><main id="observablehq-main">x</main></body>\n</html>\n', encoding="utf-8")
    for _ in range(2):
        subprocess.run([NODE, str(WEB / "scripts" / "postbuild.mjs"), str(tmp_path)],
                       capture_output=True, text=True, encoding="utf-8", timeout=120, check=True)
    html = page.read_text(encoding="utf-8")
    # Le menu horizontal est la seule navigation sur ordinateur : une fois, sur chaque page.
    assert html.count('<header class="hm-menu">') == 1 and html.count('<body class="hm-large">') == 1
    # Deux favicons : le PNG (pour Google) et le SVG.
    assert html.count("hm-skip") == 1 and html.count('lang="fr"') == 1 and html.count('rel="icon"') == 2


# --- Le chapeau chiffré des pages départementales ---------------------------------------
# Ces 101 pages chargent TOUT par fetch() : sans ce paragraphe, leur HTML ne porte aucun
# chiffre, et un moteur de rendu qui abandonne un import() n'indexe qu'un titre et un
# message d'erreur — constaté sur le site le 2026-09-19. Le paragraphe est écrit par
# postbuild.mjs depuis le JSON du département, donc aussi frais que les cartes.

_DEP_HTML = ('<!DOCTYPE html>\n<html>\n<head>\n<meta charset="utf-8">\n<title>x</title>\n</head>\n'
             '<body><main id="observablehq-main">\n'
             '<h1 id="t" tabindex="-1"><a class="observablehq-header-anchor" href="#t">'
             "Prix de l'immobilier par département</a></h1>\n"
             '<section class="hm-dep-entete"></section>\n<p class="hm-lead-court">Fixe.</p>\n'
             '<section class="hm-dep-cases"></section>\n<h2>Aller plus loin</h2>\n'
             '<p class="hm-chapeau-dep"></p>\n<details class="hm-voisins"></details>\n'
             '</main></body>\n</html>\n')


def _dist_departemental(tmp_path, *codes):
    (tmp_path / "departement").mkdir()
    for code in codes:
        (tmp_path / "departement" / f"{code}.html").write_text(_DEP_HTML, encoding="utf-8")
    return subprocess.run([NODE, str(WEB / "scripts" / "postbuild.mjs"), str(tmp_path)],
                          capture_output=True, text=True, encoding="utf-8", timeout=120)


def _chapeau(tmp_path, code):
    html = (tmp_path / "departement" / f"{code}.html").read_text(encoding="utf-8")
    m = re.findall(r'<p class="hm-chapeau-dep">(.*?)</p>', html, re.S)
    return html, m


def test_postbuild_ecrit_les_chiffres_du_departement_dans_son_html(tmp_path):
    """Le prix médian du JSON doit se retrouver EN CLAIR dans le HTML, sous l'accroche,
    avec le trimestre et le nom du département en tête (apposé, sans préposition)."""
    dep = json.loads((WEB / "src" / "data" / "departements" / "48.json").read_text(encoding="utf-8"))
    assert dep["couvert"], "le test suppose que la Lozère est couverte par DVF"
    out = _dist_departemental(tmp_path, "48")
    assert out.returncode == 0, out.stderr
    html, chapeaux = _chapeau(tmp_path, "48")
    assert len(chapeaux) == 1, "un chapeau chiffré, exactement un"
    texte = chapeaux[0].replace(" ", " ").replace(" ", " ")
    prix = f"{round(dep['dernier']['Ensemble']['prix_m2']):,}".replace(",", " ")
    assert texte.startswith(f"{dep['nom']} ({dep['code']}) :")
    assert f"{prix} €/m²" in texte, texte
    assert "sur un an" in texte and "sur cinq ans" in texte
    assert "ventes enregistrées" in texte
    # Le profil INSEE (recensement) suit, avec son millésime et le repère qui porte le
    # plus de sens : la part du parc détenue par des ménages de 65 ans ou plus.
    age = next(it for it in dep["profil"]["items"] if it["key"] == "part_rp_65")
    assert f"Au recensement de {dep['profil']['millesime']}" in texte
    assert f"{str(age['v']).replace('.', ',')} % des résidences principales" in texte, texte
    assert "solde migratoire" in texte
    # Le titre et les cases d'abord (l'activité), le paragraphe chiffré dans son repli.
    assert html.index('class="hm-une"') < html.index('class="hm-case"') < html.index("hm-chapeau-dep")
    assert f'<p class="hm-une">{dep["nom"]}' in html and html.count('class="hm-case"') == 4
    # Google garde le prix : c'est ce que cherchent les visiteurs de ces pages.
    assert "prix" in re.search(r"<title>(.*?)</title>", html).group(1).lower()


def test_postbuild_explique_l_absence_de_donnees_au_lieu_de_se_taire(tmp_path):
    """Les quatre départements hors DVF (57, 67, 68, 976) ont une page, et elle doit dire
    pourquoi elle n'a pas de chiffres — en HTML statique, pas seulement par JS."""
    out = _dist_departemental(tmp_path, "57")
    assert out.returncode == 0, out.stderr
    _, chapeaux = _chapeau(tmp_path, "57")
    assert len(chapeaux) == 1
    assert chapeaux[0].startswith("Moselle (57) :") and "Livre foncier" in chapeaux[0]
    assert "€/m²" not in chapeaux[0], "aucun prix à annoncer sur un département non couvert"
    # Hors DVF ne veut pas dire hors recensement : la page porte le profil INSEE, et c'est
    # le premier chiffre que ces quatre pages aient jamais eu en statique.
    assert "Au recensement de" in chapeaux[0] and "résidences principales" in chapeaux[0]


def test_le_chapeau_chiffre_est_remplace_et_jamais_empile(tmp_path):
    """Un rebuild partiel relance postbuild sur un dist/ déjà traité : deux passes doivent
    laisser UN paragraphe, avec les chiffres de la seconde (pas de version figée)."""
    _dist_departemental(tmp_path, "48")
    subprocess.run([NODE, str(WEB / "scripts" / "postbuild.mjs"), str(tmp_path)],
                   capture_output=True, text=True, encoding="utf-8", timeout=120, check=True)
    html, chapeaux = _chapeau(tmp_path, "48")
    assert len(chapeaux) == 1 and html.count("hm-chapeau-dep") == 1
    assert html.count('class="hm-une"') == 1 and html.count('class="hm-case"') == 4
    assert html.count('class="hm-voisins"') == 1


def test_chaque_page_porte_la_garde_de_rechargement(heads):
    """Le runtime écrit l'échec d'un import() dans le DOM (.observablehq--error) au lieu
    de le laisser remonter : la garde du <head> observe ces nœuds et recharge UNE fois.
    Elle doit être sur toutes les pages, y compris la 404, et rester à usage unique —
    un module vraiment absent ne doit pas faire boucler l'onglet."""
    for path, head in heads["head"].items():
        assert "Failed to fetch dynamically imported module" in head, f"{path} : garde absente"
        assert "observablehq--error" in head and "MutationObserver" in head, path
        assert "sessionStorage" in head, f"{path} : la garde doit être à usage unique"
        assert "`" not in head.split("<script>", 1)[1].split("</script>", 1)[0], \
            "un accent grave dans le script refermerait le littéral gabarit"


def test_les_favicons_matricielles_sont_transparentes():
    """Google pixellise la favicon SVG sur un fond blanc opaque : le logo s'affichait dans
    un carré blanc. Le PNG committé doit garder ses coins transparents (type couleur 6 =
    RGBA dans l'entête IHDR) et une taille multiple de 48 px."""
    for nom, cote, debut in (("favicon-96.png", 96, 0), ("favicon.ico", 48, 22)):
        octets = (WEB / "assets" / nom).read_bytes()[debut:]
        assert octets[:8] == b"\x89PNG\r\n\x1a\n", f"{nom} — régénérer avec `npm run og-image`"
        assert int.from_bytes(octets[16:20], "big") == cote == int.from_bytes(octets[20:24], "big")
        assert octets[25] == 6, f"{nom} n'a pas de canal alpha"


def test_la_vignette_de_partage_existe(heads):
    """Sans elle, les balises og:image annoncent une image absente et un lien partagé
    s'affiche en URL nue. Elle est committée, pas produite au build (voir og-image.mjs)."""
    image = WEB / "assets" / heads["site"]["ogImage"]["path"].lstrip("/")
    assert image.exists(), f"{image} manquante — régénérer avec `npm run og-image`"
    # Signature PNG + dimensions lues dans l'entête IHDR : LinkedIn refuse d'agrandir une
    # vignette trop petite et rogne les rapports d'aspect exotiques.
    entete = image.read_bytes()[:24]
    assert entete[:8] == b"\x89PNG\r\n\x1a\n", "ce n'est pas un PNG"
    largeur = int.from_bytes(entete[16:20], "big")
    hauteur = int.from_bytes(entete[20:24], "big")
    assert (largeur, hauteur) == (heads["site"]["ogImage"]["width"],
                                  heads["site"]["ogImage"]["height"])


def test_les_adresses_retirees_sont_redirigees(tmp_path):
    """« Aides & dispositifs » est partie (2026-12-22) : son adresse, partagée et référencée,
    mène à la Synthèse, pas à la 404."""
    (tmp_path / "index.html").write_text('<html><head><meta charset="utf-8"></head><body></body></html>',
                                         encoding="utf-8")
    subprocess.run([NODE, str(WEB / "scripts" / "postbuild.mjs"), str(tmp_path)],
                   capture_output=True, check=True, timeout=120)
    regles = (tmp_path / "_redirects").read_text(encoding="utf-8").splitlines()
    assert "/actualites /synthese 301" in regles
