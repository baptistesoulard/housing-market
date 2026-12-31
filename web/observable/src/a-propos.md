---
title: À propos
toc: false
---

<!--
  Page ÉCRITE, comme l'accueil : aucun JSON lu dans le navigateur, aucun calcul à
  l'affichage. C'est la page qu'un visiteur ouvre pour décider s'il peut citer un
  graphique d'ici — elle doit donc répondre sans dépendre de rien, et rester lisible même
  si l'export Python n'a pas tourné.

  UNE exception, et elle va dans l'autre sens : les lignes du tableau des sources sont
  ÉCRITES ICI par web/export/sources_table.py, entre les marqueurs « hm:sources ». Le
  fichier reste donc du HTML statique — c'est ce que lisent les robots d'aperçu de
  partage, qui n'exécutent aucun JavaScript — tout en portant des dates à jour. Ne pas
  modifier ces lignes à la main : le prochain export les remplacerait. Pour changer un
  libellé, une adresse ou une périodicité, éditer SOURCES dans sources_table.py.
-->

```js
// Le pictogramme de la page (charte d'illustration, journal 05) : décoratif.
import {picto} from "./components/hm.js";
display(picto("apropos", {taille: 64, classe: "hm-picto hm-picto-tete hm-picto-page"}));
```

# À propos

<div class="hm-page-une" hidden></div>

<p class="hm-une">Des sources publiques, des prévisions jugées après coup.</p>

<div class="hm-lead">

Le Baromètre du Logement est un observatoire indépendant du marché immobilier français. Il
rassemble les chiffres publics de la construction, des ventes, des prix et du crédit, et publie
une prévision des ventes. Chaque prévision est archivée le jour même, puis
[confrontée au réel](/previsions-passees).

</div>

<!--
  SECTION AUTEUR — la seule du site qui parle d'une personne, et c'est délibéré : le sujet
  du site est le marché du logement, pas celui qui l'observe. Il n'y a donc pas de page
  dédiée, et il ne doit pas y en avoir.

  Cette section porte malgré tout l'entité `Person` du JSON-LD (voir AUTHOR dans
  site.config.js, et le nœud ProfilePage dans observablehq.config.js). Trois contraintes
  en découlent, aucune n'étant cosmétique :

  1. L'ancre `#auteur` est l'IDENTIFIANT de cette entité — c'est le `@id` que le JSON-LD
     de l'accueil référence. Elle est posée en dur plutôt que laissée à la fabrique
     d'ancres du framework : celle-ci dérive l'ancre du LIBELLÉ, si bien que reformuler le
     titre changerait silencieusement l'identifiant, et l'accueil pointerait alors vers une
     entité qui n'existe plus. Le titre garde par ailleurs son ancre auto-générée ; les
     deux coexistent.

     Le `<span>` est DANS le titre, et non sur la ligne d'avant : seul, il formerait un
     paragraphe à lui tout seul, dont la marge se verrait au-dessus du titre. Vide, il
     ne change ni le libellé du sommaire ni l'ancre auto-générée.
  2. Le nom figure dans le TITRE de section, pas seulement dans la prose. « Baptiste
     Soulard » est porté par plusieurs personnes ; un nom cité au fil d'une phrase, en bas
     d'une page dont le sujet est la méthodologie, ne suffit pas à dire que la page parle
     de lui.
  3. Les trois liens sortants sont les mêmes que le `sameAs` du JSON-LD, et ce n'est pas
     une redondance : le balisage déclare la correspondance, les liens la corroborent.
     Ajouter un profil ici sans l'ajouter à AUTHOR — ou l'inverse — casse l'appariement.
-->

## <span id="auteur"></span>Qui écrit : Baptiste Soulard

Un travail personnel, sans rédaction ni commanditaire. J'y applique au logement les méthodes de
la prévision de la demande.

<!--
  `rel="me"` est le pendant HTML du `sameAs` du JSON-LD : la convention par laquelle une
  page déclare « ces profils sont moi ». Le balisage structuré l'annonce dans un langage
  que seuls les moteurs lisent ; `rel="me"` le dit dans le HTML lui-même, et il est repris
  par d'autres consommateurs (Mastodon le vérifie pour valider un lien de profil). Les
  deux doivent lister les mêmes adresses que AUTHOR.sameAs — un test le vérifie.

  Le premier lien n'en porte PAS : il mène au dépôt de ce site, qui est un projet, pas
  une identité. Le confondre avec un profil rattacherait l'entité à un dépôt.
-->
<div class="hm-actions">
  <a href="https://github.com/baptistesoulard/housing-market">Le code du site</a>
  <a rel="me" href="https://github.com/baptistesoulard">GitHub</a>
  <a rel="me" href="https://soulard-baptiste-bs.medium.com/">Medium</a>
  <a rel="me" href="https://www.linkedin.com/in/baptistesoulard1994">LinkedIn</a>
</div>

<div class="hm-replis">

<details>
<summary>D'où viennent les données</summary>

<span id="d-ou-viennent-les-donnees"></span>

Toutes les séries sont publiques et officielles. Elles sont récupérées par un script
versionné qui interroge les API d'origine, ne réécrit un fichier que si son contenu a
réellement changé, et garde la trace de chaque récupération.

Chaque intitulé renvoie à la page du producteur : c'est là que se lisent la définition
exacte de la série, sa méthodologie et ses révisions. La dernière colonne donne le dernier
point **publié par la source**, tel qu'il était au dernier rafraîchissement du site — pas
la date du jour. Les rythmes de publication et les délais diffèrent d'un producteur à
l'autre, donc ces dates ne s'alignent pas, et c'est normal.

<div class="hm-sources-wrap">
<table class="hm-sources">
  <thead>
    <tr><th>Ce qui est mesuré</th><th>Producteur</th><th>Voie d'accès</th><th>Dernier point</th></tr>
  </thead>
  <tbody>
    <!-- hm:sources:début — lignes régénérées par web/export/sources_table.py -->
    <tr><td><a href="https://www.data.gouv.fr/datasets/logements-autorises-et-commences-nombre-et-surfaces-series-mensuelles-donnees-estimees-1">Logements autorisés et commencés (SIT@DEL)</a></td><td>SDES</td><td>API DiDo (data.gouv.fr)</td><td class="hm-when">novembre 2026</td></tr>
    <tr><td><a href="https://www.data.gouv.fr/datasets/locaux-non-residentiels-autorises-et-commences-series-mensuelles">Locaux non résidentiels autorisés et commencés, France, régions et départements (SIT@DEL)</a></td><td>SDES</td><td>API DiDo (data.gouv.fr)</td><td class="hm-when">novembre 2026</td></tr>
    <tr><td><a href="https://www.data.gouv.fr/datasets/donnees-nationales-sur-la-commercialisation-des-logements-neufs">Commercialisation des logements neufs (ECLN)</a></td><td>SDES</td><td>API DiDo (data.gouv.fr)</td><td class="hm-when">T3 2026</td></tr>
    <tr><td><a href="https://www.igedd.developpement-durable.gouv.fr/prix-immobilier-evolution-a-long-terme-a1048.html">Ventes de logements anciens</a></td><td>IGEDD</td><td>Classeur publié</td><td class="hm-when">octobre 2026</td></tr>
    <tr><td><a href="https://www.insee.fr/fr/statistiques/serie/010567059">Prix des logements anciens</a></td><td>Notaires-INSEE</td><td>API SDMX (BDM)</td><td class="hm-when">T3 2026</td></tr>
    <tr><td><a href="https://www.insee.fr/fr/statistiques/serie/010751595">Prix des logements neufs</a></td><td>INSEE</td><td>API SDMX (BDM)</td><td class="hm-when">T3 2026</td></tr>
    <tr><td><a href="https://www.insee.fr/fr/statistiques/serie/011794746">Revenu disponible par ménage (indexe l'accessibilité)</a></td><td>INSEE — comptes trimestriels et annuels</td><td>API SDMX (BDM) et tableau annuel</td><td class="hm-when">T3 2026</td></tr>
    <tr><td><a href="https://data-explorer.oecd.org/">Rapport des prix des logements aux revenus (repère de l'accessibilité)</a></td><td>OCDE</td><td>API SDMX</td><td class="hm-when">T3 2026</td></tr>
    <tr><td><a href="https://www.insee.fr/fr/statistiques/serie/001587668">Confiance des ménages</a></td><td>INSEE</td><td>API SDMX (BDM)</td><td class="hm-when">novembre 2026</td></tr>
    <tr><td><a href="https://www.insee.fr/fr/statistiques/serie/001616794">Intentions d'achat de logement</a></td><td>INSEE</td><td>API SDMX (BDM)</td><td class="hm-when">novembre 2026</td></tr>
    <tr><td><a href="https://www.insee.fr/fr/statistiques/serie/001688527">Taux de chômage au sens du BIT</a></td><td>INSEE</td><td>API SDMX (BDM)</td><td class="hm-when">T3 2026</td></tr>
    <tr><td><a href="https://www.insee.fr/fr/statistiques/serie/001586954">Activité du second œuvre (rénovation)</a></td><td>INSEE — enquête de conjoncture</td><td>API SDMX (BDM)</td><td class="hm-when">décembre 2026</td></tr>
    <tr><td><a href="https://www.insee.fr/fr/statistiques/serie/010767862">Production de matériaux de construction</a></td><td>INSEE</td><td>API SDMX (BDM)</td><td class="hm-when">octobre 2026</td></tr>
    <tr><td><a href="https://data.ecb.europa.eu/data/datasets/MIR">Taux et volume des crédits nouveaux à l'habitat</a></td><td>Banque de France / BCE</td><td>API SDMX (MIR)</td><td class="hm-when">octobre 2026</td></tr>
    <tr><td><a href="https://data.ecb.europa.eu/data/datasets/BLS">Demande de crédits habitat (enquête BLS)</a></td><td>BCE / Banque de France</td><td>API SDMX (BLS)</td><td class="hm-when">T4 2026</td></tr>
    <tr><td><a href="https://data.ecb.europa.eu/data/datasets/FM">Euribor 3 mois</a></td><td>BCE</td><td>API SDMX (FM)</td><td class="hm-when">novembre 2026</td></tr>
    <tr><td><a href="https://data.ecb.europa.eu/data/datasets/IRS">OAT 10 ans</a></td><td>BCE</td><td>API SDMX (IRS)</td><td class="hm-when">novembre 2026</td></tr>
    <tr><td><a href="https://www.data.gouv.fr/datasets/demandes-de-valeurs-foncieres-geolocalisees">Prix et ventes de logements par département (DVF)</a></td><td>DGFiP — format Etalab</td><td>Fichiers publiés (data.gouv.fr)</td><td class="hm-when">T2 2026</td></tr>
    <tr><td><a href="https://www.insee.fr/fr/metadonnees/source/serie/s1321">Recensement de la population — parc, propriétaires, âge, migrations</a></td><td>INSEE</td><td>API Melodi</td><td class="hm-when">millésime 2023</td></tr>
    <tr><td><a href="https://www.insee.fr/fr/metadonnees/source/serie/s1172">Niveau de vie médian (Filosofi)</a></td><td>INSEE</td><td>API Melodi</td><td class="hm-when">millésime 2023</td></tr>
    <!-- hm:sources:fin -->
  </tbody>
</table>
</div>

Les séries françaises sont réutilisées au titre de la
[Licence ouverte / Etalab](https://www.etalab.gouv.fr/licence-ouverte-open-licence/),
celles de la Banque centrale européenne sous ses propres conditions — le détail est sur la
page [mentions légales](/mentions-legales). Les producteurs cités ne sont ni auteurs ni
relecteurs de ce site : les erreurs d'assemblage, d'interprétation ou de calcul n'engagent
que lui.

</details>
<details>
<summary>La méthode, en bref</summary>

La prévision des ventes anciennes part du coût auquel l'État emprunte pour en déduire le taux
des crédits immobiliers, puis relie les ventes à ce taux, aux intentions d'achat et au chômage.
Chaque prévision est archivée le jour de sa publication, à côté d'une prévision naïve qui
recopie le dernier chiffre connu. Le détail est sur la page
[Méthode de la prévision](/methode-prevision).

</details>
<details>
<summary>Les limites</summary>

- **Les pages de marché sont nationales.** Le détail local est sur les
  [101 pages départementales](/departement/75) et la [carte](/carte), qui **décrit sans
  classer** : la carte des gagnants et des perdants a été mesurée puis
  [écartée](/methode-prevision#ce-qu-on-a-essaye-et-qui-ne-marche-pas). La prévision, elle,
  reste nationale.
- **Les sources ne s'arrêtent pas à la même date** : chacune a son rythme et son délai.
- **Une prévision se trompe.** Elle n'est ni un conseil en investissement ni une
  recommandation d'achat ou de vente.
- **Vos données restent chez vous** : le fichier chargé dans « Confronter vos ventes » ne
  quitte pas votre navigateur.

</details>
<details>
<summary>Les sigles</summary>

<div class="hm-caption">

**SIT@DEL** — le fichier du SDES qui recense les permis de construire et les mises en
chantier. Source des courbes de la page « Logement neuf ».

**ECLN** — l'Enquête sur la Commercialisation des Logements Neufs, trimestrielle : ce que
les promoteurs réservent, mettent en vente et vendent, avec leur prix.

**IGEDD** — l'Inspection Générale de l'Environnement et du Développement Durable, qui
publie le suivi mensuel des ventes de logements anciens en France.

**DVF** — les Demandes de Valeurs Foncières, fichier de la DGFiP qui recense les ventes
immobilières réellement enregistrées chez le notaire. Source des prix des 101 pages par
département.

**RP** — le Recensement de la population, l'enquête de l'INSEE qui décrit les habitants
et les logements. Depuis 2004 il est annuel et tournant : chaque « millésime » agrège
cinq années de collecte autour de son année de référence, ce n'est pas la photo d'une
année. Source du profil (âge des propriétaires, maisons, vacance, migrations) des pages
par département.

**Filosofi** — le Fichier localisé social et fiscal de l'INSEE, qui croise les
déclarations de revenus et les prestations sociales pour mesurer le niveau de vie des
ménages à l'échelle locale. Source du niveau de vie médian des pages par département.

**Solde migratoire apparent** — la variation de population d'un territoire entre deux
recensements, une fois retiré son solde naturel (naissances moins décès). « Apparent »
parce qu'il est déduit, pas compté : personne ne recense les déménagements un à un. Il
mesure ce qui reste — arrivées moins départs — et un solde négatif ne dit pas qu'on ne
veut pas y vivre : Paris est négatif faute de logements, pas faute d'envie.

**OAT** — l'Obligation Assimilable du Trésor à 10 ans : le taux auquel l'État français
emprunte, référence du coût du crédit à long terme, y compris immobilier.

**Euribor** — le taux auquel les banques de la zone euro se prêtent entre elles à court
terme (ici, à 3 mois). Publié sur la page « Crédit et conjoncture » ; le modèle de ce site
ne s'en sert pas : testé à côté de l'OAT, il dégradait la prévision.

**BLS** — la Bank Lending Survey, une enquête trimestrielle de la BCE auprès des banques
sur leurs conditions d'octroi de crédit et la demande qu'elles observent.

**BIT** — le Bureau International du Travail, dont la définition standardisée du chômage
permet de comparer le taux français à celui des autres pays.

**CVS(-CJO)** — Corrigé des Variations Saisonnières (et des Jours Ouvrés) : un traitement
statistique qui retire l'effet du calendrier (mois plus ou moins longs, vacances) pour
que deux mois se comparent équitablement.

**R²** — le coefficient de détermination : la part de la variation d'une série qu'un
modèle explique, entre 0 (rien) et 1 (tout).

**MAPE** — l'erreur moyenne en pourcentage entre une prévision et ce qui s'est
réellement passé. C'est le chiffre publié sur la page « Le modèle face au réel ».

**Backtest** — un test du modèle sur des données qu'il n'a pas vues à l'entraînement :
il mesure sa valeur prédictive, pas seulement sa capacité à s'ajuster au passé.

**Prévision naïve** — la prévision la plus simple possible : recopier le dernier chiffre
connu. Le modèle n'a d'intérêt que là où il fait mieux qu'elle, et c'est à elle qu'il est
comparé.

**Base 100** — une convention d'indice où une période de référence (ici la moyenne de
l'année 2015) vaut 100 : un niveau de 110 se lit « +10 % depuis 2015 ».

</div>

</details>
<details>
<summary>Comment le site est fabriqué</summary>

Le calcul est en Python et SQL (DuckDB), et chaque requête est comparée à une implémentation de
référence : si elles divergent, les tests échouent. Le site est fait de fichiers statiques,
consultables sans serveur. **Un automate rafraîchit les sources chaque lundi** et reconstruit le
site dans la foulée. Le [code est public](https://github.com/baptistesoulard/housing-market).

</details>

</div>

<p id="me-contacter">Une erreur, une question ? <a href="/contact"><strong>Écrivez-moi</strong></a></p>

```js
// « Sources & fraîcheur » (pied de page) vise le tableau, qui est replié : on l'ouvre.
import {ouvrirRepliVise} from "./components/hm.js";
ouvrirRepliVise(invalidation);
```
