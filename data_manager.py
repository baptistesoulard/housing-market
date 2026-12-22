import os
import pandas as pd
import numpy as np

import dvf_clean

# Reusable data layer (typed contracts + Parquet/DuckDB warehouse). The Parquet files are
# the RUNTIME READ PATH: frames are loaded typed and columnar instead of being re-parsed
# from CSV on every cold start. The import stays guarded and every read has a CSV fallback,
# so this module alone still works on pandas — but note that web_export.py and api/
# import queries.py at module level, so THEY require the SQL layer outright.
# The guarded import only covers fetch_new_sources.py.
try:
    import housing_data as hd
except Exception:  # pragma: no cover - optional layer
    hd = None

# Set random seed for reproducibility
np.random.seed(42)

# --- IGEDD "ventes de logements anciens" (national monthly, 12-month cumulated) ---
# Source: IGEDD (https://www.igedd.developpement-durable.gouv.fr/prix-immobilier-...).
# The .xls holds a single national series ("Ensemble de la France"), expressed as a
# 12-month rolling cumulative count in thousands. We keep the monthly part (2001+),
# convert to absolute counts (×1000) and reconstruct implied monthly flows so the
# app's usual monthly → rolling-12m pipeline reproduces the published figure exactly.
IGEDD_ANCIEN_XLS = os.path.join("data_manual_input",
                                "nombre-vente-maison-appartement-ancien.xls")
IGEDD_ANCIEN_SHEET = "Données - data"
IGEDD_ANCIEN_DATE_COL = 1   # column holding the end-of-12-month date
IGEDD_ANCIEN_VALUE_COL = 3  # column holding the count (in thousands)
# Les deux moitiés de l'historique DVF (voir DataManager.ensure_dvf) : la fenêtre
# glissante officielle rafraîchie par fetch_new_sources, et la reconstitution unique des
# années que la source ne republie plus.
DVF_RECENT_CSV = os.path.join("data_manual_input", "dvf-recent.csv")
DVF_HISTORIQUE_CSV = os.path.join("data_manual_input", "dvf-historique-2014-2020.csv")
# Profil INSEE des départements (voir DataManager.ensure_territoires) : comptes en format
# long écrits par fetch_new_sources.build_territoires, ratios calculés ici, une fois.
TERRITOIRES_CSV = os.path.join("data_manual_input", "territoires-insee.csv")
#: Millésimes RP publiés, et le recensement PRÉCÉDENT de chacun : la période sur laquelle
#: se mesure le solde migratoire apparent du millésime.
TERRITOIRES_MILLESIMES = {2012: 2007, 2017: 2012, 2023: 2017}

# --- SIT@DEL construction data ---
SITADEL_MANUAL_CSV = os.path.join("data_manual_input",
                                  "Donnees-mensuelles-nationales-Logements.csv")
# --- SIT@DEL, locaux NON résidentiels (voir DataManager.ensure_locaux) ---
LOCAUX_MANUAL_CSV = os.path.join("data_manual_input",
                                 "Donnees-mensuelles-nationales-Locaux.csv")
#: Libellé SDES -> (libellé du site, niveau). L'ensemble publié n'y figure pas : il se
#: déduit EXACTEMENT de la somme des quatre destinations (vérifié au parse). Le vocabulaire
#: du site est celui du contrat (housing_data.schema.LOCAUX_*), qui refuse tout autre nom.
LOCAUX_LIBELLES = {
    "Exploitation agricole": ("Exploitation agricole ou forestière", "Destination"),
    "Commerce": ("Commerce et services", "Destination"),
    "Services publics": ("Équipements publics", "Destination"),
    "Autres activites": ("Industrie, entrepôts et bureaux", "Destination"),
    "Commerce - hotels": ("Hôtels", "Sous-destination"),
    "Autres activites - industrie": ("Industrie", "Sous-destination"),
    "Autres activites - entrepot": ("Entrepôts", "Sous-destination"),
    "Autres activites - bureau": ("Bureaux", "Sous-destination"),
}
LOCAUX_ENSEMBLE_SDES = "Ensemble des locaux non-residentiels"
# Les mêmes surfaces PAR DÉPARTEMENT, déjà réduites au format large par
# fetch_new_sources.build_locaux_territoires (et contrôlées par les régions publiées).
LOCAUX_DEP_CSV = os.path.join("data_manual_input", "locaux-departements.csv")
# --- SIT@DEL, LOGEMENTS par département (bruts) : réduits et contrôlés par les régions à la
# collecte (fetch_new_sources.build_logements_territoires), comme les locaux.
LOGEMENTS_DEP_CSV = os.path.join("data_manual_input", "logements-departements.csv")

# --- Macro indicators (real, national) ---
# Household confidence: INSEE monthly synthetic confidence indicator (CVS, base 100 =
#   long-term average), BDM idbank 001587668.
# Housing-loan rate: ECB/Banque de France "cost of borrowing for households for house
#   purchase" (MIR series M.FR.B.A2C.AM.R.A.2250.EUR.N, %, new business). This is the
#   open, downloadable equivalent of the Observatoire Crédit Logement average rate.
# Both are single-series national CSVs [Date, <value>] living in data_manual_input.
INSEE_CONFIANCE_CSV = os.path.join("data_manual_input",
                                   "insee-confiance-menages.csv")
TAUX_CREDIT_CSV = os.path.join("data_manual_input",
                               "taux-credit-habitat.csv")
# Financing-market rates, both from the ECB open SDMX API (monthly):
#   Euribor 3M : FM series M.U2.EUR.RT.MM.EURIBOR3MD_.HSTA
#   OAT 10 ans : IRS series M.FR.L.L40.CI.0000.EUR.N.Z (French long-term benchmark
#                government bond yield, i.e. the 10-year OAT).
EURIBOR_3M_CSV = os.path.join("data_manual_input", "euribor-3-mois.csv")
OAT_10ANS_CSV = os.path.join("data_manual_input", "oat-10-ans.csv")
# Two extra INSEE context series (national), both from the BDM SDMX API:
#   Housing purchase intentions : household survey (Camme), "intentions d'achats de
#     logements (dans un délai de 1 an)", response balance, seasonally adjusted (CVS),
#     idbank 001616794 (monthly). Displayed standardized ("centrées-réduites").
#   ILO unemployment rate : "taux de chômage au sens du BIT", whole population, France
#     excl. Mayotte, seasonally adjusted, idbank 001688527 (QUARTERLY). Reindexed to the
#     monthly index leaves NaN on non-quarter months (quarters land on Jan/Apr/Jul/Oct).
INTENTIONS_LOGEMENT_CSV = os.path.join("data_manual_input",
                                       "intentions-achat-logement.csv")
CHOMAGE_BIT_CSV = os.path.join("data_manual_input", "taux-chomage-bit.csv")

# --- Prix des logements anciens (real, national) ---
# House-price indices: Notaires-INSEE "indice des prix des logements anciens", France
#   métropolitaine, base 100 = moyenne annuelle 2015, série CVS, QUARTERLY. Three columns
#   in one CSV (Ensemble / Appartements / Maisons), idbanks 010567059 / 010567057 /
#   010567061 (INSEE SDMX BDM), reindexed onto the monthly master index (NaN on off-period
#   months, exactly like the quarterly ILO unemployment series above). See
#   fetch_new_sources.py for the off-runtime acquisition.
PRIX_ANCIEN_CSV = os.path.join("data_manual_input",
                               "prix-immobilier-notaires-insee.csv")
# New-dwelling price index (INSEE IPLN, France, base 100 = 2015, CVS, QUARTERLY, idbank
# 010751595) — same base as the ancien indices, for a neuf/ancien comparison.
PRIX_NEUF_CSV = os.path.join("data_manual_input",
                             "prix-logements-neufs-insee.csv")
# Household disposable income PER HOUSEHOLD (index, base 100 = 2015, QUARTERLY) — INSEE
# quarterly accounts (RDB des ménages, idbank 011794746, CVS-CJO) over the 1 January
# population (001641586) and the households-per-person ratio of the annual accounts,
# both interpolated to mid-quarter; computed by fetch_new_sources.build_revenu. It
# indexes the monthly payment of the accessibility index (queries.capacity_accessibility).
REVENU_CSV = os.path.join("data_manual_input", "revenu-disponible-menages-insee.csv")
# OECD house price-to-income ratio, France (index, 2015 = 100, QUARTERLY) — the official
# benchmark drawn next to the site's accessibility index (fetch_new_sources.build_ocde_prix_revenu).
OCDE_PRIX_REVENU_CSV = os.path.join("data_manual_input", "ocde-prix-revenu.csv")
# Housing-loan production (€bn, MONTHLY) — ECB MIR, house purchase, France. Three columns:
#   Production_Credits_Habitat = new business total (...EUR.N, 2003+);
#   Production_Credits_Pure     = pure new loans, i.e. HORS renégociations (...EUR.P, 2019+);
#   Production_Credits_Renego   = renegotiations only (...EUR.R, 2019+).
# Renegotiations are split out because they trigger no transaction/construction (no second-
# œuvre demand) and are volatile (BPCE decomposes them likewise, p.24).
CREDIT_VOLUME_CSV = os.path.join("data_manual_input",
                                 "production-credits-habitat.csv")
# Housing-loan DEMAND (Bank Lending Survey, ECB) — net % of banks reporting rising demand
# for household house-purchase loans, France, QUARTERLY. Realised (past 3 months) and
# expected (next 3 months, BPCE's "perspectives à 3 mois"). A soft leading indicator.
CREDIT_DEMAND_BLS_CSV = os.path.join("data_manual_input", "credit-demand-bls.csv")
# --- Renovation pillar (REAL, national, monthly) — the second-œuvre / renovation demand
# that new construction and existing-home transactions alone don't capture. Two INSEE
# building-industry business-survey opinion balances (Enquête mensuelle de conjoncture dans
# l'industrie du bâtiment, CVS), acquired off-runtime (fetch_new_sources.build_renovation)
# into single-series [Date, <value>] CSVs; a missing file just leaves the column NaN.
#   Reno_Activite_Batiment : "activité passée — second œuvre" (idbank 001586954) — current
#     state of second-œuvre demand.
#   Reno_Activite_Prevue   : "activité prévue — second œuvre" (idbank 001586886) — a leading
#     signal (planned activity).
RENO_ACTIVITE_CSV = os.path.join("data_manual_input", "reno-activite-batiment.csv")
RENO_PREVUE_CSV = os.path.join("data_manual_input", "reno-activite-prevue.csv")
# Indice de production industrielle des matériaux de construction (INSEE, NAF 23,
# idbank 010767862, CVS-CJO, base 2021), mensuel.
IPI_MATERIAUX_CSV = os.path.join("data_manual_input", "ipi-materiaux.csv")
# --- Commercialisation des logements neufs (ECLN, SDES) — national quarterly CVS-CJO
# "ventes aux particuliers": réservations, mises en vente, annulations, encours, délai
# d'écoulement (en trimestres) et prix au m² du collectif. Its own dataset (data/ecln.csv).
ECLN_CSV = os.path.join("data_manual_input", "ecln-commercialisation-neuf.csv")
# Colonnes de valeurs du dataset ECLN. Énoncées une seule fois : la coercition numérique
# (build_ecln_from_manual_input) et la frame vide de repli doivent rester alignées.
ECLN_VALUE_COLUMNS = ["Reservations", "MisesEnVente", "Annulations", "Encours",
                      "DelaiEcoulement", "PrixM2_Collectif",
                      "Resa_Sociaux", "Resa_Institutionnels"]
ECLN_COLUMNS = ["Date"] + ECLN_VALUE_COLUMNS
# Real macro series: (manual-input file, target column). Only the first two are
# required (raise FileNotFoundError, triggering the synthetic fallback); the two
# financing rates are optional add-ons — a missing file just leaves NaN so the
# chart checkbox has nothing to draw rather than breaking data generation.
_MACRO_REQUIRED = [
    (INSEE_CONFIANCE_CSV, "Insee_Confiance_Menages"),
    (TAUX_CREDIT_CSV, "Credit_Logement_Taux_Interet"),
]
_MACRO_OPTIONAL = [
    (EURIBOR_3M_CSV, "Euribor_3M"),
    (OAT_10ANS_CSV, "OAT_10ans"),
    (INTENTIONS_LOGEMENT_CSV, "Intentions_Achat_Logement"),
    (CHOMAGE_BIT_CSV, "Taux_Chomage_BIT"),
    # House-price indices (quarterly) — reindexed onto the monthly index leaves NaN on
    # off-period months (same handling as the quarterly unemployment series).
    (PRIX_ANCIEN_CSV, "Prix_Ancien_Ensemble"),
    (PRIX_ANCIEN_CSV, "Prix_Ancien_Appartements"),
    (PRIX_ANCIEN_CSV, "Prix_Ancien_Maisons"),
    (PRIX_NEUF_CSV, "Prix_Neuf"),
    # Disposable income per household (quarterly index), indexes the accessibility
    # index's payment ; OECD price-to-income ratio, its official benchmark.
    (REVENU_CSV, "Revenu_Menage_Indice"),
    (OCDE_PRIX_REVENU_CSV, "OCDE_Prix_Revenu"),
    # Housing-loan production (€bn), monthly. Total ("new business", 2003+) plus the
    # BPCE-style decomposition pure-new-loans / renegotiations (2019+ only, NaN before).
    (CREDIT_VOLUME_CSV, "Production_Credits_Habitat"),
    (CREDIT_VOLUME_CSV, "Production_Credits_Pure"),
    (CREDIT_VOLUME_CSV, "Production_Credits_Renego"),
    # Housing-loan demand (BLS, net %) — quarterly, realised + expected ("perspectives").
    (CREDIT_DEMAND_BLS_CSV, "Demande_Credit_Realisee"),
    (CREDIT_DEMAND_BLS_CSV, "Demande_Credit_Perspectives"),
    # Renovation pillar (NaN until fetch_new_sources.py produces the CSVs).
    (RENO_ACTIVITE_CSV, "Reno_Activite_Batiment"),
    (RENO_PREVUE_CSV, "Reno_Activite_Prevue"),
    (IPI_MATERIAUX_CSV, "IPI_Materiaux"),
]


def _sitadel_macro_sources():
    """Every manual-input file generate_sitadel_and_macro() reads: the SIT@DEL CSV plus
    each macro series (deduplicated — one CSV can carry several columns)."""
    paths = {SITADEL_MANUAL_CSV}
    paths.update(path for path, _ in _MACRO_REQUIRED + _MACRO_OPTIONAL)
    return sorted(paths)


def sitadel_macro_is_stale(sitadel_csv, macro_csv):
    """True when data/sitadel.csv or data/macro.csv is missing, or older than any of the
    manual-input sources it was derived from.

    These two caches are the only ones that used to be built once and never invalidated,
    while ventes_ancien / ecln are mtime-aware. The weekly refresh
    (fetch_new_sources.py + the GitHub Actions workflow) rewrites data_manual_input/
    first; this check is what makes the runner rebuild both derived files from the fresh
    sources — and, since 2026-09-19, commit them along (`git add data`). Until then the
    job committed neither, so without this check the app kept serving the stale
    committed CSVs and silently dropped the newest month of every macro series.
    """
    for cache in (sitadel_csv, macro_csv):
        if not os.path.exists(cache):
            return True
    oldest_cache = min(os.path.getmtime(sitadel_csv), os.path.getmtime(macro_csv))
    return any(os.path.getmtime(src) > oldest_cache
               for src in _sitadel_macro_sources() if os.path.exists(src))


def build_macro_from_files(date_range):
    """
    Build the national macro dataframe [Date, Insee_Confiance_Menages,
    Credit_Logement_Taux_Interet, Euribor_3M, OAT_10ans] from the real manual-input
    CSVs, aligned on the app's monthly `date_range`. Months not covered by a source
    series are left as NaN (e.g. the housing-loan rate only starts in 2003), so charts
    show a real gap rather than an invented value. Raises FileNotFoundError when a
    REQUIRED source file (confidence, housing-loan rate) is missing (callers fall back
    to synthetic data); optional financing rates simply stay NaN when absent.
    """
    idx = pd.DatetimeIndex(date_range)

    def _load(path, col):
        df = pd.read_csv(path)
        df["Date"] = pd.to_datetime(df["Date"])
        s = df.set_index("Date")[col]
        # Align to the master monthly index (NaN where the source has no data).
        return s.reindex(idx)

    out = {"Date": idx}
    for path, col in _MACRO_REQUIRED:
        out[col] = _load(path, col).to_numpy()   # missing file -> FileNotFoundError
    for path, col in _MACRO_OPTIONAL:
        # An OPTIONAL series stays NaN when it cannot be read — whether the file is
        # absent (FileNotFoundError) or present but no longer exposes the column
        # (KeyError). The latter is real: these CSVs are refreshed weekly from the
        # INSEE / BCE / DiDo APIs, so an upstream rename or dropped column must
        # degrade to a gap in one chart, never crash the whole data build at startup.
        try:
            out[col] = _load(path, col).to_numpy()
        except (FileNotFoundError, KeyError):
            out[col] = np.nan
    return pd.DataFrame(out)

def _synthetic_insee(year, month):
    """SYNTHETIC household-confidence fallback (only when the real INSEE CSV is missing).
    Long-term average ~100; year-specific regimes (pre-2018 approximated)."""
    if year <= 2007:
        return 104.0 + np.sin(month / 2.0)               # pre-crisis optimism
    elif year in (2008, 2009):
        return 86.0 - (6.0 if month in (9, 10, 11) else 0.0)  # financial crisis
    elif year in (2010, 2011):
        return 96.0 + np.cos(month / 3.0) * 2
    elif 2012 <= year <= 2015:
        return 90.0 + np.sin(month / 3.0) * 2             # eurozone doldrums
    elif year in (2016, 2017):
        return 100.0 + np.sin(month / 2.0)
    elif year == 2018:
        return 101.0 + np.sin(month / 2.0)
    elif year == 2019:
        return 103.0 + np.cos(month / 2.0)
    elif year == 2020:
        return 92.0 - (10.0 if month in (4, 5, 11) else 2.0)  # COVID drop
    elif year == 2021:
        return 98.0 + np.sin(month / 3.0) * 3
    elif year == 2022:
        return 88.0 - (month / 2.0)
    elif year in (2023, 2024):
        return 82.0 + np.random.normal(0, 1.5)
    elif year == 2025:
        return 86.0 + (month / 3.0)
    else:  # 2026+
        return 90.0 + np.random.normal(0, 1.0)


def _synthetic_rate(year, month):
    """SYNTHETIC mortgage-rate fallback (%) — only when the real BdF/BCE CSV is missing."""
    if year <= 2017:
        # Long decline from ~5.0% (2001) to ~1.5% (2017), with a 2008 bump.
        base = 5.0 - (year - 2001) * (5.0 - 1.5) / 16.0
        if year == 2008:
            base += 0.6
        return base + np.random.normal(0, 0.03)
    elif year == 2018:
        return 1.45 + (month * 0.01)
    elif year == 2019:
        return 1.30 - (month * 0.015)
    elif year == 2020:
        return 1.15 + np.random.normal(0, 0.02)
    elif year == 2021:
        return 1.10 + (month * 0.005)
    elif year == 2022:
        return 1.12 + (month * 0.12)                      # quick hike
    elif year == 2023:
        return 2.60 + (month * 0.14)
    elif year == 2024:
        return 4.20 - (month * 0.04)
    elif year == 2025:
        return 3.70 - (month * 0.03)
    else:  # 2026+
        return 3.34 + np.random.normal(0, 0.03)


def generate_sitadel_and_macro():
    """Build the REAL national SIT@DEL construction series (from the manual-input CSV) and
    the REAL macro dataframe (build_macro_from_files, with a synthetic fallback). No
    existing-home sales here: those come from the real IGEDD series (ensure_ventes_ancien).

    Coverage is DYNAMIC — no hardcoded end. SIT@DEL comes straight from its CSV (its own
    real extent). The macro monthly index spans 2001 to SIT@DEL's last month plus a short
    buffer (faster financial series such as confidence/Euribor can lead construction data
    by a month or two), then trailing months with no real value in any column are trimmed
    so the frame ends exactly on the latest real observation — never a phantom NaN month.
    National-only: one row per Date × Type, tagged Region/Department = "France".
    """
    # --- SIT@DEL construction (REAL) ---
    raw_sitadel = pd.read_csv(SITADEL_MANUAL_CSV, sep=";")
    raw_sitadel["Date"] = pd.to_datetime(raw_sitadel["ANNEE"].astype(str) + "-" + raw_sitadel["MOIS"].astype(str).str.zfill(2) + "-01")
    cvs_cjo_sitadel = raw_sitadel[raw_sitadel["NAT_SERIES"] == "CVS-CJO"].copy()
    type_map = {
        "Collectif": "Logement Collectif",
        "Individuel groupe": "Maison Individuelle Groupée",
        "Individuel pur": "Maison Individuelle Pure",
        "Residence": "Logement en Résidence"
    }
    cvs_cjo_sitadel = cvs_cjo_sitadel[cvs_cjo_sitadel["TYPE_LGT"].isin(type_map.keys())].copy()
    cvs_cjo_sitadel["Type"] = cvs_cjo_sitadel["TYPE_LGT"].map(type_map)
    cvs_cjo_sitadel["Region"] = "France"
    cvs_cjo_sitadel["Department"] = "France"
    # ⚠️ Les séries CVS-CJO de SURFACE ne sont pas additives, celles de COMPTE le sont.
    # Mesuré sur les 318 mois communs : la somme des 4 types reproduit EXACTEMENT le
    # « Tous Logements » publié pour LOG_AUT/LOG_COM (0,00 %), mais s'en écarte de
    # -0,16 % (SDP_AUT) et -0,81 % (SDP_COM) en cumul 12 mois, et jusqu'à 11 % sur un
    # mois isolé — le SDES désaisonnalise l'agrégat de surface indépendamment de ses
    # composantes. On garde la SOMME DES 4 TYPES, comme pour les comptes : c'est ce qui
    # rend le total cohérent avec les ventilations individuel/collectif que le site
    # publie à côté. Conséquence à connaître avant de crier au bug : nos m² sont ~0,8 %
    # sous le chiffre que le SDES affiche pour la France entière.
    #
    # SDP_AUT/SDP_COM = surface de plancher en m². Elles ne se déduisent PAS du nombre de
    # logements : à type figé l'écart entre les deux mesures ne dépasse pas ~4 points, mais
    # agrégé il atteint 8 points, parce que la composition bascule des grands logements
    # (individuel pur, ~121 m²) vers les petits (résidences, ~47 m²). Ce sont les m² qui
    # dimensionnent le tonnage de matériaux, pas le compte de logements.
    cvs_cjo_sitadel = cvs_cjo_sitadel.rename(columns={"LOG_AUT": "Permis", "LOG_COM": "MisesEnChantier",
                                                      "SDP_AUT": "SurfacePermis", "SDP_COM": "SurfaceChantiers"})
    df_sitadel = cvs_cjo_sitadel[["Date", "Region", "Department", "Type", "Permis", "MisesEnChantier",
                                  "SurfacePermis", "SurfaceChantiers"]].sort_values(["Date", "Type"]).reset_index(drop=True)
    sit_max = df_sitadel["Date"].max()

    # --- Macro (REAL, synthetic fallback) — dynamic range, trailing-NaN trimmed ---
    try:
        probe_range = pd.date_range("2001-01-01", sit_max + pd.DateOffset(months=6), freq="MS")
        df_macro = build_macro_from_files(probe_range)
        val_cols = [c for c in df_macro.columns if c != "Date"]
        has_value = df_macro[val_cols].notna().any(axis=1)
        if has_value.any():
            df_macro = df_macro.loc[:has_value[has_value].index.max()].reset_index(drop=True)
    except FileNotFoundError:
        # Fallback bounded to SIT@DEL's real extent (no lead months / no invented tail).
        date_range = pd.date_range("2001-01-01", sit_max, freq="MS")
        df_macro = pd.DataFrame({
            "Date": date_range,
            "Insee_Confiance_Menages": [_synthetic_insee(d.year, d.month) for d in date_range],
            "Credit_Logement_Taux_Interet": [max(0.3, _synthetic_rate(d.year, d.month)) for d in date_range],
            "Euribor_3M": np.nan,
            "OAT_10ans": np.nan,
        })
    return df_sitadel, df_macro


class DataManager:
    """
    Manages loading, updating, and saving of housing and macroeconomic indicators.
    Provides standard schemas and holds data in session states or files.
    """
    def __init__(self, data_dir="data"):
        self.data_dir = data_dir
        os.makedirs(self.data_dir, exist_ok=True)
        
        self.paths = {
            "sitadel": os.path.join(self.data_dir, "sitadel.csv"),
            "ventes_ancien": os.path.join(self.data_dir, "ventes_ancien.csv"),
            "macro": os.path.join(self.data_dir, "macro.csv"),
            "ecln": os.path.join(self.data_dir, "ecln.csv"),
            # Prix DVF par département : assemblé à partir des deux moitiés d'historique
            # (voir ensure_dvf). Seul dataset dont Department n'est pas "France".
            "dvf": os.path.join(self.data_dir, "dvf.csv"),
            # Profil INSEE des départements (voir ensure_territoires). Comme dvf, un
            # dataset par département : lu par SQL seulement, jamais dans read_frames().
            "territoires": os.path.join(self.data_dir, "territoires.csv"),
            # Surfaces de locaux non résidentiels (voir ensure_locaux). National, mais
            # même régime que les deux précédents : SQL seulement, hors du tuple.
            "locaux": os.path.join(self.data_dir, "locaux.csv"),
            # Les mêmes, par département (brutes) : les régions s'en déduisent en SQL.
            "locaux_departements": os.path.join(self.data_dir, "locaux_departements.csv"),
            # Les logements autorisés et commencés par département (bruts) : la
            # déclinaison locale de `sitadel`, même régime que les locaux.
            "logements_departements": os.path.join(self.data_dir, "logements_departements.csv"),
        }
        
    def load_or_generate_all(self, force_regenerate=False):
        """
        Loads the datasets. SIT@DEL is real (manual-input CSV), macro is real
        (build_macro_from_files), the "ventes dans l'ancien" series (df_ventes_ancien) is the
        real IGEDD national series (ensure_ventes_ancien) and ECLN is the real SDES series.
        None is synthetic since the second-œuvre `sales` and `company_sales` datasets were
        removed (2026-09-23): nothing consumed them once the Streamlit app was gone.
        """
        # 1. Real IGEDD "ventes dans l'ancien".
        self.ensure_ventes_ancien(force_rebuild=force_regenerate)
        df_ventes_ancien = self._read_dataset("ventes_ancien")

        # 2. Real SIT@DEL + macro, generated & cached together. Rebuilt when forced,
        #    missing, OR stale relative to any manual-input source — same mtime-aware
        #    contract as ventes_ancien / ecln, so a data refresh
        #    actually propagates instead of leaving the committed CSVs a month behind.
        if force_regenerate or sitadel_macro_is_stale(self.paths["sitadel"],
                                                      self.paths["macro"]):
            df_sitadel, df_macro = generate_sitadel_and_macro()
            df_sitadel.to_csv(self.paths["sitadel"], index=False, encoding="utf-8")
            df_macro.to_csv(self.paths["macro"], index=False, encoding="utf-8")
        else:
            df_sitadel = self._read_dataset("sitadel")
            df_macro = self._read_dataset("macro")

        # Real ECLN commercialisation-of-new-dwellings series (quarterly). Rebuilt from
        # the SDES manual-input CSV; empty frame when the source file is absent.
        self.ensure_ecln(force_rebuild=force_regenerate)
        df_ecln = self._read_optional("ecln", ECLN_COLUMNS)

        # Les deux datasets PAR DÉPARTEMENT (prix DVF, profil INSEE). Même contrat
        # mtime-aware que les autres dérivés ; ils ne rejoignent PAS le tuple rendu plus
        # bas (read_frames() rend quatre frames, et web_export.py les déballe par position)
        # — ils ne se lisent que par SQL. `ensure_dvf` n'avait aucun appelant jusqu'au
        # 2026-09-20 : une republication DGFiP n'aurait jamais atteint data/dvf.csv.
        self.ensure_dvf(force_rebuild=force_regenerate)
        self.ensure_territoires(force_rebuild=force_regenerate)
        # Les locaux non résidentiels : même régime, hors du tuple, SQL seulement.
        self.ensure_locaux(force_rebuild=force_regenerate)
        self.ensure_locaux_departements(force_rebuild=force_regenerate)
        self.ensure_logements_departements(force_rebuild=force_regenerate)
        frames = {
            "sitadel": df_sitadel, "ventes_ancien": df_ventes_ancien, "macro": df_macro,
            "ecln": df_ecln,
        }
        for key in ("dvf", "territoires", "locaux", "locaux_departements",
                    "logements_departements"):
            if os.path.exists(self.paths[key]):
                # dtype=str sur Department : « 01 » perdrait son zéro, « 2A » n'est pas
                # numérique — le contrat pandera le refuserait dans les deux cas.
                frames[key] = pd.read_csv(self.paths[key], dtype={"Department": str})

        # Persist the loaded frames to the typed Parquet/DuckDB warehouse (validated,
        # non-fatal). This is what subsequent reads load from — the CSVs stay next to them
        # as the versioned, diffable interchange copy and as the fallback.
        self._persist_to_warehouse(frames)

        return df_sitadel, df_ventes_ancien, df_macro, df_ecln

    def read_frames(self):
        """Read the already-persisted datasets into frames WITHOUT re-generating or
        re-writing the warehouse. Cheap, side-effect-free path for long-lived consumers
        (the API process, forecast_archive), so a read does not re-validate and re-write
        the Parquet files.

        Reads Parquet when it is present and fresh, the CSV otherwise (see
        `housing_data.warehouse.resolve`). Assumes load_or_generate_all() has already run
        once; optional datasets absent on disk return correctly-typed empty frames.
        """
        df_sitadel = self._read_dataset("sitadel")
        df_ventes_ancien = self._read_dataset("ventes_ancien")
        df_macro = self._read_dataset("macro")
        df_ecln = self._read_optional("ecln", ECLN_COLUMNS)
        return df_sitadel, df_ventes_ancien, df_macro, df_ecln

    def _read_dataset(self, key):
        """Read one REQUIRED dataset by warehouse name.

        Single entry point for every runtime read: the typed Parquet when it exists and is
        no older than its CSV, the CSV otherwise. Falls back to a plain CSV read when the
        optional data layer is unavailable, which keeps the whole app runnable on pandas
        alone (the weekly refresh job runs exactly like that).
        """
        if hd is not None:
            try:
                return hd.read_dataset(key, data_dir=self.data_dir)
            except FileNotFoundError:
                raise
            except Exception:  # unreadable Parquet (corrupt/partial write) — use the CSV
                pass
        return pd.read_csv(self.paths[key], parse_dates=["Date"])

    def _read_optional(self, key, columns):
        """Read an OPTIONAL dataset, or return a correctly-typed empty frame when it has
        never been built (no ECLN source file). Shared by
        load_or_generate_all and read_frames so the fallback shape is stated once."""
        if hd is not None and hd.resolve(key, data_dir=self.data_dir)[1] is not None:
            try:
                return self._read_dataset(key)
            except FileNotFoundError:
                return pd.DataFrame(columns=columns)
        if os.path.exists(self.paths[key]):
            return pd.read_csv(self.paths[key], parse_dates=["Date"])
        return pd.DataFrame(columns=columns)

    def data_signature(self):
        """Hashable freshness key over every persisted dataset, for any long-lived cache.

        Prefers the warehouse signature (it keys on the file actually read — Parquet or
        CSV — plus its size, so it also moves when a rewrite flips which of the two wins).
        Degrades to plain CSV mtimes when the data layer is unavailable.
        """
        if hd is not None:
            return hd.signature(self.data_dir)
        return tuple(os.path.getmtime(p) if os.path.exists(p) else 0.0
                     for p in self.paths.values())

    def dataset_sources(self):
        """{dataset: "parquet" | "csv" | None} — which file each read currently resolves
        to. Diagnostics only (api/engine.health() reports it), so a silent fallback to CSV is
        visible instead of being mistaken for a working Parquet path."""
        if hd is None:
            out = {k: ("csv" if os.path.exists(p) else None) for k, p in self.paths.items()}
        else:
            out = {k: hd.resolve(k, data_dir=self.data_dir)[1] for k in self.paths}
        return out

    def _persist_to_warehouse(self, frames):
        """Validate the datasets against their contracts and persist them as Parquet next
        to the CSVs (the reusable, typed warehouse consumed by DuckDB/other apps, and the
        runtime read path since phase 2).

        Best-effort and non-fatal: if the optional data layer is unavailable the app just
        keeps running on CSV. A contract breach (bad column, stray NaN, non-national row)
        does NOT crash the app, but the failing dataset is reported via `warehouse_status`
        so it surfaces instead of corrupting the warehouse silently. A dataset that fails
        here simply has no fresh Parquet, so reads fall back to its CSV — never to a stale
        mirror, since `resolve()` compares the two files' mtimes.
        """
        self.warehouse_status = {}
        if hd is None:
            return
        for name, df in frames.items():
            try:
                hd.write_dataset(name, df, data_dir=self.data_dir)
                self.warehouse_status[name] = (True, "ok")
            except Exception as e:  # validation or write failure — surface, don't crash
                first = str(e).splitlines()[0] if str(e) else e.__class__.__name__
                self.warehouse_status[name] = (False, first)

    @staticmethod
    def build_ecln_from_manual_input(path=ECLN_CSV):
        """
        Reads the national ECLN commercialisation series (SDES, quarterly CVS-CJO) from
        its manual-input CSV and returns a tidy, date-sorted dataframe [Date,
        Reservations, MisesEnVente, Annulations, Encours, DelaiEcoulement,
        PrixM2_Collectif]. The file is already in the app's target shape (see
        fetch_new_sources.py); this just parses dates and enforces numeric columns.
        """
        df = pd.read_csv(path)
        df["Date"] = pd.to_datetime(df["Date"])
        for c in ECLN_VALUE_COLUMNS:
            if c in df.columns:
                df[c] = pd.to_numeric(df[c], errors="coerce")
        return df.sort_values("Date").reset_index(drop=True)

    def ensure_ecln(self, force_rebuild=False):
        """
        Guarantees data/ecln.csv holds the real ECLN commercialisation series, (re)built
        from the SDES manual-input CSV when the cache is missing / older than the source
        / force_rebuild is set. Never writes synthetic data. Returns (success, message);
        a missing source file is not an error (the ECLN charts are simply unavailable).
        """
        if os.path.exists(self.paths["ecln"]) and not force_rebuild:
            if not os.path.exists(ECLN_CSV) or \
                    os.path.getmtime(ECLN_CSV) <= os.path.getmtime(self.paths["ecln"]):
                return True, "Commercialisation neuf (ECLN) déjà présente."
        if not os.path.exists(ECLN_CSV):
            return True, (f"Fichier ECLN introuvable (« {ECLN_CSV} ») : "
                          "commercialisation neuf indisponible.")
        df = self.build_ecln_from_manual_input()
        df.to_csv(self.paths["ecln"], index=False, encoding="utf-8")
        dmin, dmax = df["Date"].min().strftime("%Y-%m"), df["Date"].max().strftime("%Y-%m")
        return True, (f"Commercialisation neuf (ECLN) importée : {len(df)} trimestres "
                      f"({dmin} → {dmax}).")

    @staticmethod
    def build_ventes_ancien_from_igedd(xls_path=IGEDD_ANCIEN_XLS):
        """
        Reads the IGEDD national "ventes de logements anciens" .xls and returns a
        national, app-shaped dataframe [Date, Region, Department, Type, Transactions]
        at monthly frequency.

        The published series is a 12-month rolling cumulative count (in thousands).
        We keep the monthly section (from 2001), convert to absolute counts, and
        reconstruct the implied monthly flow f so that a trailing-12-month sum of f
        reproduces the published cumulative C exactly:
            f[m] = C[m] - C[m-1] + f[m-12],  seeded flat over the first 12 months.
        """
        raw = pd.read_excel(xls_path, sheet_name=IGEDD_ANCIEN_SHEET, header=None)
        s = raw.iloc[:, [IGEDD_ANCIEN_DATE_COL, IGEDD_ANCIEN_VALUE_COL]].copy()
        s.columns = ["date", "val"]
        s["date"] = pd.to_datetime(s["date"], errors="coerce")
        s["val"] = pd.to_numeric(s["val"].astype(str).str.replace(",", ".", regex=False),
                                 errors="coerce")
        s = s.dropna(subset=["date", "val"]).sort_values("date")
        # Keep the monthly part only (annual points before 2001 break rolling-12m).
        s = s[s["date"] >= "2001-01-01"]
        if len(s) < 13:
            raise ValueError("Série IGEDD trop courte / colonnes inattendues.")

        dates = s["date"].dt.to_period("M").dt.to_timestamp()   # first of month
        C = s["val"].to_numpy(dtype=float) * 1000.0             # thousands → counts
        n = len(C)
        f = np.empty(n)
        f[:12] = C[11] / 12.0                                   # flat seed (first year)
        for m in range(12, n):
            f[m] = C[m] - C[m - 1] + f[m - 12]

        return pd.DataFrame({
            "Date": dates.values,
            "Region": "France",
            "Department": "France",
            "Type": "Ancien",
            "Transactions": np.rint(f).astype(int),
        })

    def ensure_dvf(self, force_rebuild=False):
        """Assemble data/dvf.csv à partir des DEUX moitiés de l'historique DVF.

        DVF n'est pas publié d'un bloc : la source officielle ne porte qu'une fenêtre
        glissante de cinq ans (2021-2025 aujourd'hui), rafraîchie deux fois l'an par
        `fetch_new_sources.build_dvf` → `dvf-recent.csv`. Les années antérieures ne sont
        plus republiées : elles ont été reconstituées une fois depuis un miroir de
        millésimes archivés (`dvf_backfill.py`) et versionnées telles quelles.

        Les deux moitiés se recollent sans marche visible : la clé de mutation, absente du
        format brut, y est reconstruite, et l'écart mesuré sur la médiane publiée est de
        +0,15 % au maximum. En cas de recouvrement (une année présente des deux côtés), la
        version RÉCENTE gagne — elle vient de la source officielle et a eu plus de temps
        pour être complétée.

        Renvoie (succès, message). L'absence de la moitié historique n'est pas une erreur :
        le site fonctionne avec la seule fenêtre glissante, sur cinq ans au lieu de douze.
        """
        cible = self.paths["dvf"]
        sources = [p for p in (DVF_RECENT_CSV, DVF_HISTORIQUE_CSV) if os.path.exists(p)]
        if not sources:
            return False, ("Aucune source DVF : lancez « python fetch_new_sources.py » "
                           "(fenêtre glissante) et/ou « python dvf_backfill.py ».")

        # Même garde de fraîcheur mtime-aware que les autres datasets dérivés : une source
        # plus récente que le dérivé est un signal « reconstruis-moi », sans invalidation
        # manuelle.
        if os.path.exists(cible) and not force_rebuild:
            plus_recent = max(os.path.getmtime(p) for p in sources)
            if plus_recent <= os.path.getmtime(cible):
                return True, "Prix DVF par département déjà à jour."

        morceaux = []
        for chemin in (DVF_HISTORIQUE_CSV, DVF_RECENT_CSV):
            if not os.path.exists(chemin):
                continue
            df = pd.read_csv(chemin, dtype={"Department": str})
            df["Date"] = pd.to_datetime(df["Date"])
            morceaux.append(df)
        if not morceaux:
            return False, "Sources DVF illisibles."

        # `keep="last"` : la moitié récente est concaténée en second, donc elle l'emporte
        # sur un trimestre présent des deux côtés.
        dvf = pd.concat(morceaux, ignore_index=True)
        dvf = dvf.drop_duplicates(subset=["Date", "Department", "Type"], keep="last")
        # Un trimestre à moitié saisi donne le prix des communes déjà publiées : écarté ici,
        # une fois pour les deux moitiés, donc pour toutes les pages.
        dvf, ecartes = dvf_clean.sans_trimestres_incomplets(dvf)
        dvf = dvf.sort_values(["Department", "Type", "Date"])
        dvf["Date"] = dvf["Date"].dt.strftime("%Y-%m-%d")
        dvf.to_csv(cible, index=False, encoding="utf-8")

        annees = sorted({d[:4] for d in dvf["Date"]})
        return True, (f"Prix DVF assemblés : {len(dvf)} lignes, "
                      f"{dvf['Department'].nunique()} départements, "
                      f"{annees[0]}-{annees[-1]} ; {len(ecartes)} trimestres "
                      "départementaux incomplets écartés.")

    def ensure_territoires(self, force_rebuild=False):
        """Assemble data/territoires.csv — le profil INSEE de chaque département, une ligne
        par (Department, Millesime RP), comptes ET ratios.

        La source (`TERRITOIRES_CSV`, format long, comptes seulement) est écrite par
        `fetch_new_sources.build_territoires`. Les ratios sont calculés ICI et nulle part
        ailleurs : deux surfaces qui recalculeraient chacune « part de maisons » finiraient
        par ne plus tomber sur la même valeur. En pandas, parce que c'est un builder
        d'ingestion — pas une agrégation sur le chemin d'exécution, qui reste SQL.

        Le solde migratoire apparent d'un millésime M se mesure sur la période
        intercensitaire qui le précède (TERRITOIRES_MILLESIMES) :
            (pop_M − pop_M0 − Σ(naissances − décès)) / pop_M0 / (M − M0), en % par an.
        L'état civil de Melodi commence en 2008 : pour 2007→2012 l'année manquante est
        remplacée par la moyenne des années disponibles de la période (une approximation
        d'un cinquième d'un solde naturel, dite ici et dans la doc du site).

        Mayotte n'est pas couverte par les jeux RP (« France hors Mayotte ») : sans
        résidences principales, un département n'a pas de ligne — la page le dit.
        Renvoie (succès, message) ; l'absence de la source n'est pas une erreur.
        """
        cible = self.paths["territoires"]
        if not os.path.exists(TERRITOIRES_CSV):
            return True, (f"Fichier territoires introuvable (« {TERRITOIRES_CSV} ») : "
                          "profil des départements indisponible.")
        if os.path.exists(cible) and not force_rebuild:
            if os.path.getmtime(TERRITOIRES_CSV) <= os.path.getmtime(cible):
                return True, "Profil INSEE des départements déjà à jour."

        long = pd.read_csv(TERRITOIRES_CSV, dtype={"Department": str})
        large = long.pivot_table(index=["Department", "Millesime"], columns="Indicateur",
                                 values="Valeur", aggfunc="first")

        # Populations légales et état civil : séries annuelles à part, pour le solde.
        popl = large["PopulationLegale"].unstack("Millesime")
        nat = (large["Naissances"] - large["Deces"]).unstack("Millesime")

        lignes = []
        for m, m0 in TERRITOIRES_MILLESIMES.items():
            if m not in large.index.get_level_values("Millesime"):
                continue
            x = large.xs(m, level="Millesime").copy()
            x = x.dropna(subset=["ResidencesPrincipales", "Population"])
            annees = list(range(m0, m))
            dispo = [a for a in annees if a in nat.columns]
            if m in popl.columns and m0 in popl.columns and dispo:
                s_nat = nat[dispo].sum(axis=1) * (len(annees) / len(dispo))
                solde = 100 * (popl[m] - popl[m0] - s_nat) / popl[m0] / (m - m0)
                x["SoldeMigratoire"] = solde.reindex(x.index)
            else:
                x["SoldeMigratoire"] = np.nan
            x["Millesime"] = m
            lignes.append(x.reset_index())
        if not lignes:
            return False, "Source territoires sans millésime exploitable."
        t = pd.concat(lignes, ignore_index=True)

        comptes = ["Population", "Pop65Plus", "ResidencesPrincipales", "RPProprietaires",
                   "RPMaisons", "Logements", "LogementsVacants", "PopUnAnPlus",
                   "ArriveesHorsDep", "Actifs1564", "Chomeurs1564"]
        optionnels = ["RPProprietaires65Plus", "RPTotalAge", "NiveauVieMedian", "TauxPauvrete"]
        for c in comptes + optionnels:
            if c not in t.columns:
                t[c] = np.nan
        t = t.dropna(subset=comptes)

        # Les ratios, en % — le seul endroit où ils sont définis.
        t["PartProprietaires"] = 100 * t["RPProprietaires"] / t["ResidencesPrincipales"]
        t["PartMaisons"] = 100 * t["RPMaisons"] / t["ResidencesPrincipales"]
        t["TauxVacance"] = 100 * t["LogementsVacants"] / t["Logements"]
        t["Part65Plus"] = 100 * t["Pop65Plus"] / t["Population"]
        t["TauxArrivee"] = 100 * t["ArriveesHorsDep"] / t["PopUnAnPlus"]
        t["TauxChomage"] = 100 * t["Chomeurs1564"] / t["Actifs1564"]
        t["PartRP65Plus"] = 100 * t["RPProprietaires65Plus"] / t["RPTotalAge"]

        colonnes = (["Department", "Millesime"] + comptes + optionnels
                    + ["PartProprietaires", "PartMaisons", "TauxVacance", "Part65Plus",
                       "TauxArrivee", "TauxChomage", "PartRP65Plus", "SoldeMigratoire"])
        t = t[colonnes].sort_values(["Department", "Millesime"])
        for c in comptes:
            t[c] = t[c].astype("int64")
        t.to_csv(cible, index=False, encoding="utf-8", float_format="%.6g")
        return True, (f"Profil INSEE des départements assemblé : {len(t)} lignes, "
                      f"{t['Department'].nunique()} départements, millésimes "
                      f"{t['Millesime'].min()}-{t['Millesime'].max()}.")

    @staticmethod
    def build_locaux_from_manual_input(path=LOCAUX_MANUAL_CSV):
        """Surfaces de locaux non résidentiels (SIT@DEL2), CVS-CJO, au format du site :
        [Date, Type, Niveau, SurfacePermis, SurfaceChantiers], une ligne par mois et par
        destination ou sous-destination.

        Trois différences avec le fichier logements, et chacune se paie à la lecture :

        * **date de prise en compte**, pas date réelle estimée. Le SDES date un
          événement du jour où l'administration l'enregistre ; or une déclaration
          d'ouverture de chantier remonte « généralement dans les dix-huit mois » (note
          méthodologique Sitadel). Les m² commencés d'un mois sont donc des chantiers
          ouverts au fil de l'année écoulée : un signal en RETARD et lissé. Les m²
          autorisés, qui remontent vite, sont le signal frais. Et la série n'est pas
          révisée : ce qui est publié reste ;
        * **bruit** : les m² commencés varient de 19 % d'un mois à l'autre, contre 8,5 %
          pour les m² de logements. Le séquentiel à 3 mois y vaut ±12,5 points : la
          lecture est le cumul 12 mois (voir page_locaux) ;
        * **additivité** : contrairement aux surfaces de LOGEMENTS (dont la somme des
          types s'écarte de 0,8 % du total publié), la somme des quatre destinations
          reproduit EXACTEMENT l'ensemble publié, CVS-CJO compris. C'est vérifié ici :
          un écart signalerait une destination ajoutée ou renommée par le SDES, et un
          total faux sur tout le site.

        Les sous-destinations, elles, ne s'additionnent pas exactement à leur destination
        en CVS-CJO (industrie + entrepôts + bureaux s'écartent jusqu'à 5 % des « autres
        activités » sur un mois isolé, 0,7 % en cumul 12 mois) : chacune est désaisonnalisée
        pour elle-même. Elles servent au ZOOM, jamais à reconstituer un total.
        """
        raw = pd.read_csv(path, sep=";")
        raw = raw[raw["NAT_SERIES"] == "CVS-CJO"].copy()
        raw["Date"] = pd.to_datetime(raw["ANNEE"].astype(str) + "-"
                                     + raw["MOIS"].astype(str).str.zfill(2) + "-01")

        ens = raw[raw["DESTINATION"] == LOCAUX_ENSEMBLE_SDES].set_index("Date")
        dest = raw[raw["DESTINATION"].isin(
            [k for k, (_, niv) in LOCAUX_LIBELLES.items() if niv == "Destination"])]
        somme = dest.groupby("Date")[["SDP_AUT", "SDP_COM"]].sum()
        for col in ("SDP_AUT", "SDP_COM"):
            ecart = (somme[col] / ens[col].reindex(somme.index) - 1).abs().max()
            if not ecart < 0.001:
                raise ValueError(f"locaux : la somme des destinations s'écarte de "
                                 f"{ecart:.2%} de l'ensemble publié ({col}) — nomenclature "
                                 "SDES modifiée ?")

        df = raw[raw["DESTINATION"].isin(LOCAUX_LIBELLES)].copy()
        df["Type"] = df["DESTINATION"].map(lambda d: LOCAUX_LIBELLES[d][0])
        df["Niveau"] = df["DESTINATION"].map(lambda d: LOCAUX_LIBELLES[d][1])
        df = df.rename(columns={"SDP_AUT": "SurfacePermis", "SDP_COM": "SurfaceChantiers"})
        return df[["Date", "Type", "Niveau", "SurfacePermis", "SurfaceChantiers"]] \
            .sort_values(["Date", "Niveau", "Type"]).reset_index(drop=True)

    def ensure_locaux(self, force_rebuild=False):
        """Garantit data/locaux.csv à partir du fichier SDES, avec la même garde de
        fraîcheur mtime-aware que les autres dérivés. Renvoie (succès, message) ;
        l'absence de la source n'est pas une erreur (la page dit alors l'indisponibilité),
        une nomenclature qui a bougé en est une — et l'ancien dérivé reste en place."""
        cible = self.paths["locaux"]
        if not os.path.exists(LOCAUX_MANUAL_CSV):
            return True, (f"Fichier locaux introuvable (« {LOCAUX_MANUAL_CSV} ») : "
                          "surfaces non résidentielles indisponibles.")
        if os.path.exists(cible) and not force_rebuild:
            if os.path.getmtime(LOCAUX_MANUAL_CSV) <= os.path.getmtime(cible):
                return True, "Locaux non résidentiels déjà à jour."
        try:
            df = self.build_locaux_from_manual_input(LOCAUX_MANUAL_CSV)
        except (ValueError, KeyError) as e:
            return False, f"Locaux non résidentiels non reconstruits : {e}"
        df["Date"] = df["Date"].dt.strftime("%Y-%m-%d")
        df.to_csv(cible, index=False, encoding="utf-8")
        return True, (f"Locaux non résidentiels importés : {df['Date'].nunique()} mois "
                      f"({df['Date'].min()[:7]} → {df['Date'].max()[:7]}).")

    def _ensure_grille_departements(self, cle, source, libelle, force_rebuild=False):
        """Garantit data/<cle>.csv, copie VALIDÉE d'un fichier départemental réduit par
        fetch_new_sources (même rapport que dvf-recent.csv → dvf.csv). La réduction et le
        contrôle par les régions ont eu lieu à la collecte ; ici, on vérifie ce dont les
        cumuls SQL dépendent : une grille mois × département COMPLÈTE (une fenêtre
        glissante compte des lignes — un mois manquant la décalerait en silence)."""
        cible = self.paths[cle]
        if not os.path.exists(source):
            return True, (f"Fichier « {source} » introuvable : {libelle} par "
                          "département indisponibles.")
        if os.path.exists(cible) and not force_rebuild:
            if os.path.getmtime(source) <= os.path.getmtime(cible):
                return True, f"{libelle.capitalize()} par département déjà à jour."
        df = pd.read_csv(source, dtype={"Department": str})
        attendu = df["Date"].nunique() * df["Department"].nunique()
        if len(df) != attendu or df.duplicated(["Date", "Department"]).any():
            return False, (f"{libelle.capitalize()} par département non reconstruits : grille "
                           f"incomplète ({len(df)} lignes pour {attendu} attendues).")
        df.sort_values(["Date", "Department"]).to_csv(cible, index=False, encoding="utf-8")
        return True, (f"{libelle.capitalize()} par département importés : "
                      f"{df['Department'].nunique()} départements, "
                      f"{df['Date'].min()[:7]} → {df['Date'].max()[:7]}.")

    def ensure_locaux_departements(self, force_rebuild=False):
        """data/locaux_departements.csv (voir _ensure_grille_departements)."""
        return self._ensure_grille_departements("locaux_departements", LOCAUX_DEP_CSV,
                                                "locaux", force_rebuild)

    def ensure_logements_departements(self, force_rebuild=False):
        """data/logements_departements.csv (voir _ensure_grille_departements)."""
        return self._ensure_grille_departements("logements_departements", LOGEMENTS_DEP_CSV,
                                                "logements", force_rebuild)

    def ensure_ventes_ancien(self, force_rebuild=False):
        """
        Guarantees data/ventes_ancien.csv holds the real IGEDD "ventes dans l'ancien" series
        (national, monthly flows reconstructed from the 12-month cumulative). Builds
        it from the IGEDD .xls when data/ventes_ancien.csv is missing or force_rebuild is set.
        Returns (success, message). Never writes synthetic data.
        """
        # Rebuild when the derived CSV is missing, forced, OR stale relative to the source
        # workbook (the fetch script rewrites the .xls only when it actually changed, so a
        # newer .xls mtime is a reliable "refresh me" signal — no manual invalidation).
        csv_path = self.paths["ventes_ancien"]
        if os.path.exists(csv_path) and not force_rebuild:
            xls_newer = (os.path.exists(IGEDD_ANCIEN_XLS)
                         and os.path.getmtime(IGEDD_ANCIEN_XLS) > os.path.getmtime(csv_path))
            if not xls_newer:
                return True, "Ventes ancien (IGEDD) déjà présentes."
        try:
            df = self.build_ventes_ancien_from_igedd()
        except FileNotFoundError:
            return False, (f"Fichier IGEDD introuvable : « {IGEDD_ANCIEN_XLS} ».")
        except ImportError:
            return False, ("Lecture .xls impossible : installez « xlrd>=2.0.1 » "
                           "(pip install xlrd).")
        except Exception as e:
            return False, f"Erreur lecture IGEDD : {e}"

        df.to_csv(self.paths["ventes_ancien"], index=False, encoding="utf-8")
        dmin, dmax = df["Date"].min().strftime("%Y-%m"), df["Date"].max().strftime("%Y-%m")
        return True, (f"Ventes ancien (IGEDD) importées : {len(df)} mois "
                      f"({dmin} → {dmax}).")
