"""
Data contracts for the HousingMarket datasets (pandera).

Each dataset the app persists has an explicit, typed schema here. Validating a frame
against its schema *before* it is written to the warehouse turns a silent breakage
(a source column renamed upstream, a stray NaN, a non-national row) into a loud,
testable error. This is the robustness layer the storage engine itself does not give
you — it is deliberately independent of DuckDB/Parquet so it can guard a CSV, a
pandas frame or a Parquet write identically, and be reused by any other app that
consumes these series.

Public API:
    SCHEMAS          mapping {dataset_name: DataFrameSchema}
    validate(name, df, lazy=True) -> validated (coerced) DataFrame
    MACRO_VALUE_COLUMNS  the ordered macro indicator columns (excl. Date)
"""
from __future__ import annotations

# pandera split its pandas API into `pandera.pandas` (>=0.20). Fall back to the flat
# import so this keeps working on older pins.
try:  # pragma: no cover - import shim
    import pandera.pandas as pa
    from pandera.pandas import Column, Check, DataFrameSchema
except ImportError:  # pragma: no cover
    import pandera as pa
    from pandera import Column, Check, DataFrameSchema

# --- shared building blocks -------------------------------------------------
_DATE = Column("datetime64[ns]", nullable=False, coerce=True,
               title="First day of the observation month/quarter")
# National-only invariant: every persisted row is tagged France/France.
_FRANCE = Column(str, Check.isin(["France"]), nullable=False, coerce=True)

# Canonical category vocabularies (a value outside the set is a contract breach).
SITADEL_TYPES = [
    "Logement Collectif",
    "Maison Individuelle Groupée",
    "Maison Individuelle Pure",
    "Logement en Résidence",
]
# Every macro indicator column (all optional/nullable: a source that starts late or is
# absent leaves a real NaN gap rather than an invented value — see data_manager).
MACRO_VALUE_COLUMNS = [
    "Insee_Confiance_Menages",
    "Credit_Logement_Taux_Interet",
    "Euribor_3M",
    "OAT_10ans",
    "Intentions_Achat_Logement",
    "Taux_Chomage_BIT",
    "Prix_Ancien_Ensemble",
    "Prix_Ancien_Appartements",
    "Prix_Ancien_Maisons",
    "Prix_Neuf",
    # Revenu disponible brut par ménage, indice base 100 = 2015, trimestriel (INSEE) :
    # indexe la mensualité de l'indice d'accessibilité. Rapport prix/revenu de l'OCDE
    # (base 100 = 2015, trimestriel) : son repère officiel, tracé à côté.
    "Revenu_Menage_Indice",
    "OCDE_Prix_Revenu",
    "Production_Credits_Habitat",
    "Production_Credits_Pure",
    "Production_Credits_Renego",
    "Demande_Credit_Realisee",
    "Demande_Credit_Perspectives",
    # Renovation pillar (real INSEE building-industry survey — NaN until fetch runs):
    #   Reno_Activite_Batiment  = "activité passée — second œuvre" opinion balance, CVS
    #                             (idbank 001586954) — current second-œuvre demand.
    #   Reno_Activite_Prevue    = "activité prévue — second œuvre" opinion balance, CVS
    #                             (idbank 001586886) — a leading signal (planned activity).
    "Reno_Activite_Batiment",
    "Reno_Activite_Prevue",
    # Production de matériaux de construction (IPI NAF 23, CVS-CJO, base 2021).
    "IPI_Materiaux",
]

_COUNT = lambda title: Column(int, Check.ge(0), nullable=False, coerce=True, title=title)


# --- dataset schemas --------------------------------------------------------
# strict=False everywhere: an unexpected *extra* column is tolerated, but a *missing*
# declared column (the usual symptom of an upstream rename) fails loudly. coerce=True so
# validation also normalises dtypes (CSV strings -> datetime/int/float).

SITADEL = DataFrameSchema(
    {
        "Date": _DATE,
        "Region": _FRANCE,
        "Department": _FRANCE,
        "Type": Column(str, Check.isin(SITADEL_TYPES), nullable=False, coerce=True),
        "Permis": _COUNT("Building permits (LOG_AUT)"),
        "MisesEnChantier": _COUNT("Housing starts (LOG_COM)"),
        "SurfacePermis": _COUNT("Floor area authorised, m2 (SDP_AUT)"),
        "SurfaceChantiers": _COUNT("Floor area started, m2 (SDP_COM)"),
    },
    strict=False, coerce=True, name="sitadel",
    unique=["Date", "Type"],
)

VENTES_ANCIEN = DataFrameSchema(
    {
        "Date": _DATE,
        "Region": _FRANCE,
        "Department": _FRANCE,
        "Type": Column(str, Check.isin(["Ancien"]), nullable=False, coerce=True),
        "Transactions": _COUNT("Existing-home sales (reconstructed monthly flow)"),
    },
    strict=False, coerce=True, name="ventes_ancien",
    unique=["Date", "Type"],
)

MACRO = DataFrameSchema(
    {
        "Date": _DATE,
        **{c: Column(float, nullable=True, coerce=True) for c in MACRO_VALUE_COLUMNS},
    },
    strict=False, coerce=True, name="macro",
    unique=["Date"],
)

ECLN = DataFrameSchema(
    {
        "Date": _DATE,
        "Reservations": Column(float, nullable=True, coerce=True),
        "MisesEnVente": Column(float, nullable=True, coerce=True),
        "Annulations": Column(float, nullable=True, coerce=True),
        "Encours": Column(float, nullable=True, coerce=True),
        "DelaiEcoulement": Column(float, Check.ge(0), nullable=True, coerce=True),
        "PrixM2_Collectif": Column(float, Check.ge(0), nullable=True, coerce=True),
        "Resa_Sociaux": Column(float, nullable=True, coerce=True),
        "Resa_Institutionnels": Column(float, nullable=True, coerce=True),
    },
    strict=False, coerce=True, name="ecln",
    unique=["Date"],
)

# --- DVF : prix au m2 par departement ---------------------------------------
# SEUL dataset dont Department n'est PAS "France". Il est nouveau exprès : les colonnes
# Region/Department de sitadel/ventes_ancien sont contraintes a "France" et
# tests/test_queries_parity.py compare chaque requete SQL a une implementation pandas de
# reference sur ces datasets — en changer la cardinalite ferait sauter ce filet pour rien.
DVF = DataFrameSchema(
    {
        "Date": _DATE,
        # Code INSEE du departement : "01".."95", "2A"/"2B", "971".."974". Jamais un
        # entier — "01" perdrait son zero et la Corse n'est pas numerique.
        "Department": Column(str, Check.str_matches(r"^(\d{2}|2[AB]|\d{3})$"),
                             nullable=False, coerce=True),
        "Type": Column(str, Check.isin(["Ensemble", "Maison", "Appartement"]),
                       nullable=False, coerce=True),
        # Medianes, jamais des moyennes : les distributions de prix ont des queues epaisses.
        "PrixM2Median": Column(float, Check.in_range(100, 60000), nullable=False,
                               coerce=True, title="Prix median au m2 batie (EUR)"),
        "PrixMedian": Column(float, Check.greater_than(0), nullable=False, coerce=True,
                             title="Prix de vente median du logement (EUR)"),
        "NbVentes": Column(int, Check.greater_than(0), nullable=False, coerce=True,
                           title="Nombre de ventes retenues apres nettoyage"),
    },
    strict=False, coerce=True, name="dvf",
    unique=["Date", "Department", "Type"],
)

# --- Territoires : profil INSEE par departement (RP, etat civil, Filosofi) ---
# Second dataset par departement, meme regle que DVF pour le code. Une ligne par
# (Department, Millesime RP). Les comptes sont non nuls ; les colonnes limitees a un
# millesime (croisement age x statut : 2023 seulement) ou a un perimetre (Filosofi : 97
# departements) sont nullable. Les ratios sont des POURCENTAGES, calcules une seule fois
# dans DataManager.ensure_territoires — pas ici, pas dans les surfaces.
_DEP_CODE = Column(str, Check.str_matches(r"^(\d{2}|2[AB]|\d{3})$"), nullable=False,
                   coerce=True)
_PCT = lambda title, nullable=False: Column(float, Check.in_range(0, 100), nullable=nullable,
                                            coerce=True, title=title)
TERRITOIRES = DataFrameSchema(
    {
        "Department": _DEP_CODE,
        "Millesime": Column(int, Check.in_range(2012, 2060), nullable=False, coerce=True,
                            title="Millesime du recensement (annee de reference)"),
        "Population": _COUNT("Population municipale (RP)"),
        "Pop65Plus": _COUNT("Population de 65 ans et plus"),
        "ResidencesPrincipales": _COUNT("Residences principales"),
        "RPProprietaires": _COUNT("RP occupees par leur proprietaire"),
        "RPMaisons": _COUNT("RP en maison"),
        "Logements": _COUNT("Logements, toutes categories"),
        "LogementsVacants": _COUNT("Logements vacants"),
        "PopUnAnPlus": _COUNT("Population d'un an ou plus (migrations residentielles)"),
        "ArriveesHorsDep": _COUNT("Habitants residant hors du departement un an plus tot"),
        "Actifs1564": _COUNT("Actifs de 15 a 64 ans (sens RP)"),
        "Chomeurs1564": _COUNT("Chomeurs de 15 a 64 ans (sens RP)"),
        "RPProprietaires65Plus": Column(float, Check.ge(0), nullable=True, coerce=True,
                                        title="RP de proprietaires dont la personne de "
                                              "reference a 65 ans ou plus (2023)"),
        "RPTotalAge": Column(float, Check.ge(0), nullable=True, coerce=True),
        "NiveauVieMedian": Column(float, Check.greater_than(0), nullable=True, coerce=True,
                                  title="Niveau de vie median (EUR/an, Filosofi)"),
        "TauxPauvrete": _PCT("Taux de pauvrete a 60 % (Filosofi)", nullable=True),
        "PartProprietaires": _PCT("Part des RP occupees par leur proprietaire"),
        "PartMaisons": _PCT("Part des RP en maison"),
        "TauxVacance": _PCT("Logements vacants / logements"),
        "Part65Plus": _PCT("Part des 65 ans et plus dans la population"),
        "TauxArrivee": _PCT("Habitants arrives de hors du departement dans l'annee"),
        "TauxChomage": _PCT("Chomeurs / actifs 15-64 ans (sens RP)"),
        "PartRP65Plus": _PCT("Part des RP detenues par un menage de 65 ans ou plus",
                             nullable=True),
        # Solde apparent des entrees-sorties, en % par an de la population de depart :
        # negatif quand on part (Paris), au-dela de +1 sur le littoral atlantique.
        "SoldeMigratoire": Column(float, Check.in_range(-10, 10), nullable=True, coerce=True,
                                  title="Solde migratoire apparent annuel (%)"),
    },
    strict=False, coerce=True, name="territoires",
    unique=["Department", "Millesime"],
)

# --- Locaux non residentiels (SIT@DEL2) : surfaces autorisees et commencees ---------
# Deux NIVEAUX dans une meme colonne Type, et c'est le piege du dataset : les quatre
# DESTINATIONS partitionnent l'ensemble (leur somme reproduit exactement le total publie
# par le SDES, CVS-CJO compris), les SOUS-destinations sont DEJA COMPTEES dans leur
# destination (hotels dans le commerce ; industrie, entrepots et bureaux forment les
# « autres activites »). Sommer toutes les lignes compterait ces m2 deux fois : un total
# se lit TOUJOURS sur `Niveau = 'Destination'`. Pas de ligne « Ensemble » stockee — elle
# se deduit exactement.
LOCAUX_DESTINATIONS = [
    "Exploitation agricole ou forestière",
    "Commerce et services",
    "Équipements publics",
    "Industrie, entrepôts et bureaux",
]
LOCAUX_SOUS_DESTINATIONS = ["Hôtels", "Industrie", "Entrepôts", "Bureaux"]
LOCAUX = DataFrameSchema(
    {
        "Date": _DATE,
        "Type": Column(str, Check.isin(LOCAUX_DESTINATIONS + LOCAUX_SOUS_DESTINATIONS),
                       nullable=False, coerce=True),
        "Niveau": Column(str, Check.isin(["Destination", "Sous-destination"]),
                         nullable=False, coerce=True),
        "SurfacePermis": _COUNT("Surface de plancher autorisee, m2 (SDP_AUT)"),
        "SurfaceChantiers": _COUNT("Surface de plancher commencee, m2 (SDP_COM)"),
    },
    strict=False, coerce=True, name="locaux",
    unique=["Date", "Type"],
)

# --- Locaux non residentiels PAR DEPARTEMENT (SIT@DEL2, series BRUTES) --------------
# Format LARGE : une ligne par (mois, departement), une colonne par destination et par
# mesure. Les cles reprennent les niveaux du dataset national : Ensemble (le total publie),
# les quatre destinations (Agricole, Commerce, Public, Activites) et les quatre
# sous-destinations (Hotels, Industrie, Entrepots, Bureaux), deja comptees dans la leur.
# Les regions ne sont pas stockees : elles se recalculent exactement (voir
# fetch_new_sources.reduire_locaux_departements). Une valeur MENSUELLE peut etre negative
# (annulation enregistree ce mois-la) : aucune borne basse, les cumuls 12 mois l'absorbent.
LOCAUX_CLES = ["Ensemble", "Agricole", "Commerce", "Public", "Activites",
               "Hotels", "Industrie", "Entrepots", "Bureaux"]
_SURFACE = lambda title: Column(int, nullable=False, coerce=True, title=title)
LOCAUX_DEPARTEMENTS = DataFrameSchema(
    {
        "Date": _DATE,
        "Department": _DEP_CODE,
        **{f"{m}_{c}": _SURFACE(f"m2 {m.lower()} ({c}), brut, date de prise en compte")
           for c in LOCAUX_CLES for m in ("Permis", "Chantiers")},
    },
    strict=False, coerce=True, name="locaux_departements",
    unique=["Date", "Department"],
)

# --- Logements PAR DEPARTEMENT (SIT@DEL2, series BRUTES, date reelle estimee) --------
# La declinaison locale de la serie nationale `sitadel` (meme jeu du SDES). Format LARGE :
# une ligne par (mois, departement), une colonne par mesure et par type. Deux types
# seulement, qui partitionnent le total publie (verifie a la collecte) : l'ensemble est
# leur somme, jamais une colonne. Comptes en logements, surfaces en m2 de plancher ; une
# SURFACE mensuelle peut etre negative (annulation), un compte jamais. Les regions ne sont
# pas stockees (fetch_new_sources.reduire_logements_departements).
LOGEMENTS_TYPES = ["Individuel", "Collectif"]
LOGEMENTS_MESURES = ["Permis", "Chantiers", "SurfacePermis", "SurfaceChantiers"]
LOGEMENTS_DEPARTEMENTS = DataFrameSchema(
    {
        "Date": _DATE,
        "Department": _DEP_CODE,
        **{f"{m}_{t}": (_COUNT(f"logements {m.lower()} ({t}), brut")
                        if not m.startswith("Surface")
                        else _SURFACE(f"m2 {m[7:].lower()} ({t}), brut"))
           for m in LOGEMENTS_MESURES for t in LOGEMENTS_TYPES},
    },
    strict=False, coerce=True, name="logements_departements",
    unique=["Date", "Department"],
)

SCHEMAS: dict[str, DataFrameSchema] = {
    "sitadel": SITADEL,
    "ventes_ancien": VENTES_ANCIEN,
    "macro": MACRO,
    "ecln": ECLN,
    "dvf": DVF,
    "territoires": TERRITOIRES,
    "locaux": LOCAUX,
    "locaux_departements": LOCAUX_DEPARTEMENTS,
    "logements_departements": LOGEMENTS_DEPARTEMENTS,
}


def validate(name: str, df, lazy: bool = True):
    """Validate `df` against the named dataset schema and return the coerced frame.

    Raises KeyError for an unknown dataset name and pandera.errors.SchemaError(s) when
    the frame violates its contract (with lazy=True, all failures are collected and
    reported together). An empty frame is passed through untouched — a not-yet-populated
    optional dataset (ecln absent) is not a contract breach.
    """
    schema = SCHEMAS[name]
    if df is None or len(df) == 0:
        return df
    return schema.validate(df, lazy=lazy)
