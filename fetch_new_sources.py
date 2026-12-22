"""
Off-runtime acquisition of ALL the real source files in data_manual_input/. Run
`python fetch_new_sources.py` to refresh everything in one go; the site export itself
never hits the network (it only reads the CSVs this script maintains). Each builder is
failure-isolated: one API being down skips that file and the rest still refresh.

Sources (all open / official — full per-file details in data_manual_input/Data source.txt):
  * SIT@DEL2 (SDES) — logements autorisés / commencés, mensuel national CVS-CJO, via
    l'API DiDo (même backend que le jeu data.gouv ; CSV identique au téléchargement manuel).
  * IGEDD — ventes de logements anciens, classeur .xls national (URL directe cgedd.fr) ;
    la série dérivée data/ventes_ancien.csv est invalidée pour reconstruction au prochain
    démarrage de l'app.
  * Macro « socle » (6 séries) : confiance des ménages (BDM 001587668), taux du crédit
    habitat (ECB MIR M.FR.B.A2C.AM.R.A.2250.EUR.N), Euribor 3 mois (ECB FM), OAT 10 ans
    (ECB IRS), intentions d'achat de logement (BDM 001616794), chômage BIT (BDM 001688527).
  * Prix des logements anciens — indices Notaires-INSEE, France métropolitaine, base
    100 en moyenne annuelle 2015, série CVS, trimestriels (INSEE SDMX BDM) :
        Ensemble      idbank 010567059
        Appartements  idbank 010567057
        Maisons       idbank 010567061
  * Prix des logements NEUFS — indice INSEE (France, base 100 en 2015, CVS, trimestriel,
    idbank 010751595), même base que l'ancien pour comparer neuf/ancien.
  * Production de crédits à l'habitat (crédits nouveaux, Md€, mensuel) — ECB MIR, série
    M.FR.B.A2C.A.B.A.2250.EUR.N (data-api.ecb.europa.eu).
  * Demande de crédits à l'habitat (enquête BLS) — ECB SDMX, trimestriel.
  * Commercialisation des logements neufs (ECLN) — séries nationales trimestrielles
    CVS-CJO (SDES / data.gouv) : réservations (particuliers), mises en vente, annulations,
    encours, délai d'écoulement, prix au m² (ressource « ventes aux particuliers ») +
    réservations bailleurs sociaux / investisseurs institutionnels (ressource « ventes aux
    institutionnels / ventes en bloc »).
  * Rénovation / second œuvre — activité passée & prévue (INSEE conjoncture bâtiment).

Every source is fetchable here; nothing in data_manual_input/ is compiled by hand.
"""
import os
import re
import io
import zipfile
import csv
import ssl
import json
import time
import hashlib
import threading
import urllib.request
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import gzip
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

import dvf_clean

CTX = ssl.create_default_context()
_ROOT = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(_ROOT, "data_manual_input")
DATA_DIR = os.path.join(_ROOT, "data")
MANIFEST_PATH = os.path.join(DATA_DIR, "_manifest.json")

# --- Provenance manifest, filled as builders write. Thread-safe so builders can run in
# parallel (see refresh_all): every write records what changed, its last observation and a
# content hash, so freshness is inspectable without re-reading every CSV. ---
_MANIFEST = {}          # basename -> {status, changed, rows, last_obs, sha256, fetched_at}
_FAILURES = []          # [{"source": str, "error": str}]
_LOCK = threading.Lock()


def _now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _read_url(url, accept="application/xml", *, tries=3, backoff=2.0, timeout=120):
    """HTTP GET with retry + exponential backoff. The INSEE/BCE/DiDo APIs return the odd
    transient 5xx / reset; a couple of retries turn those into a success instead of a
    skipped source. Raises the last error only if every attempt fails.

    `timeout` is the per-attempt socket timeout: keep it generous (120 s) for the usually-
    reliable SDMX/DiDo APIs, but lower it for a host that *intermittently hangs* (cgedd.fr —
    see build_igedd) so a dead attempt fails fast and a retry gets a fresh connection while
    the host is responsive, instead of burning the whole attempt on a stalled socket."""
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": accept})
    last = None
    for attempt in range(tries):
        try:
            return urllib.request.urlopen(req, timeout=timeout, context=CTX).read()
        except Exception as e:                       # retry ANY transient network error
            last = e
            if attempt < tries - 1:
                time.sleep(backoff ** attempt)       # 1s, 2s, 4s, ...
    raise last


def _get(url, **kw):
    return _read_url(url, "application/xml", **kw)


def _last_modified(url, *, timeout=30):
    """Le `Last-Modified` d'une URL, en HEAD — sans telecharger le corps.

    Sert la garde de `build_dvf` : cinq requetes de quelques octets remplacent 485
    telechargements de fichiers quand la source n'a pas bouge. Rend None si l'en-tete
    manque ou si la requete echoue : l'appelant traite l'absence de reponse comme
    « je ne sais pas », donc comme une raison de retelecharger, jamais de sauter."""
    req = urllib.request.Request(url, method="HEAD",
                                 headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
            return r.headers.get("Last-Modified")
    except Exception:
        return None


def _write_if_changed(path, content, *, rows=None, last=None, label=None):
    """Atomic, hash-guarded write. `content` is str or bytes. The file is only rewritten
    when its bytes actually differ, so an unchanged source never bumps the mtime the app's
    load cache keys on (no needless Parquet rebuild, no noisy git diff). The write goes
    through a temp file + os.replace so a mid-write crash can't leave a truncated CSV.
    Records the outcome in the manifest and returns True iff the file was (re)written."""
    data = content.encode("utf-8") if isinstance(content, str) else content
    old = None
    if os.path.exists(path):
        with open(path, "rb") as f:
            old = f.read()
    changed = old != data
    if changed:
        tmp = f"{path}.tmp"
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, path)                        # atomic swap
    base = os.path.basename(path)
    with _LOCK:
        _MANIFEST[base] = {
            "status": "ok", "changed": changed, "rows": rows, "last_obs": last,
            "sha256": hashlib.sha256(data).hexdigest()[:16], "fetched_at": _now_iso(),
        }
    # ASCII-only console output: the Windows default code page (cp1252) can't encode e.g.
    # '->' arrows, and a print crash here would wrongly mark a successful write as failed.
    extra = f" ({rows} pts, last={last})" if rows is not None else ""
    print(f"{label or base} -> {base} [{'MAJ' if changed else 'inchange'}]{extra}")
    return changed


def _record_failure(source, err):
    """Log a per-source failure into the manifest (the previous CSV stays in place)."""
    with _LOCK:
        _FAILURES.append({"source": source, "error": f"{err.__class__.__name__}: {err}"})
    print(f"  {source} -> SKIPPED ({err.__class__.__name__}: {err})")


def _period_to_date(p):
    """INSEE TIME_PERIOD -> first day of the period. Handles monthly ('2026-06'), quarterly
    ('2025-Q4' -> 2025-10-01) and annual ('2021' -> 2021-01-01)."""
    m = re.match(r"^(\d{4})-(\d{2})$", p)            # monthly
    if m:
        return pd.Timestamp(int(m.group(1)), int(m.group(2)), 1)
    m = re.match(r"^(\d{4})-Q([1-4])$", p)           # quarterly
    if m:
        return pd.Timestamp(int(m.group(1)), (int(m.group(2)) - 1) * 3 + 1, 1)
    m = re.match(r"^(\d{4})$", p)                     # annual
    if m:
        return pd.Timestamp(int(m.group(1)), 1, 1)
    return pd.NaT


def _fetch_bdm(idbank):
    xml = _read_url("https://www.bdm.insee.fr/series/sdmx/data/SERIES_BDM/" + idbank).decode("utf-8", "replace")
    obs = re.findall(r'TIME_PERIOD="([^"]+)"\s+OBS_VALUE="([^"]+)"', xml)
    s = pd.Series({_period_to_date(p): float(v) for p, v in obs})
    return s.sort_index()


def _fetch_ecb(dataset, key):
    """Monthly ECB SDMX series (open API, no key) -> Series indexed by first-of-month.
    TIME_PERIOD is 'YYYY-MM'; values are returned as-is (caller handles unit scaling).
    Uses a CSV Accept header (the ECB honours Accept and would otherwise return XML)."""
    url = f"https://data-api.ecb.europa.eu/service/data/{dataset}/{key}?format=csvdata"
    raw = _read_url(url, "text/csv").decode("utf-8-sig", "replace")
    out = {}
    for r in csv.DictReader(io.StringIO(raw)):
        p = r["TIME_PERIOD"]
        out[pd.Timestamp(int(p[:4]), int(p[5:7]), 1)] = float(r["OBS_VALUE"])
    return pd.Series(out).sort_index()


def build_sitadel():
    """SIT@DEL2 monthly national series (logements autorisés / commencés) via the DiDo
    API — same backend as the data.gouv dataset documented in Data source.txt; /csv
    serves the latest millésime. The payload is identical to the manual download
    (';'-separated, ANNEE/MOIS/TYPE_LGT/NAT_SERIES/LOG_AUT/LOG_COM/...), so the header
    is sanity-checked before overwriting the file data_manager parses."""
    url = ("https://data.statistiques.developpement-durable.gouv.fr/dido/api/v1/"
           "datafiles/175486a6-76a3-4c6c-a34b-aeb96758910b/csv")
    raw = _get(url).decode("utf-8", "replace")
    header = raw.splitlines()[0] if raw else ""
    for col in ("ANNEE", "MOIS", "TYPE_LGT", "NAT_SERIES", "LOG_AUT", "LOG_COM"):
        if col not in header:
            raise ValueError(f"en-tête DiDo inattendu (colonne '{col}' absente) : {header!r}")
    path = os.path.join(OUT_DIR, "Donnees-mensuelles-nationales-Logements.csv")
    _write_if_changed(path, raw, rows=raw.count(chr(10)), label="sitadel")


#: Les neuf libelles DESTINATION du fichier « Locaux » du SDES : l'ensemble, les quatre
#: destinations du code de l'urbanisme et quatre sous-destinations. data_manager les
#: traduit (LOCAUX_LIBELLES) ; un libelle qui disparait ou change doit donc arreter la
#: collecte ICI, avant que le fichier precedent ne soit ecrase par une nomenclature que
#: plus rien ne sait lire.
LOCAUX_DESTINATIONS_SDES = (
    "Ensemble des locaux non-residentiels", "Exploitation agricole", "Commerce",
    "Commerce - hotels", "Services publics", "Autres activites",
    "Autres activites - industrie", "Autres activites - entrepot",
    "Autres activites - bureau",
)


def build_locaux():
    """SIT@DEL2, locaux NON residentiels : surfaces autorisees et commencees, mensuel
    national, brut et CVS-CJO, depuis 2013. Meme API DiDo que build_sitadel, jumeau exact
    du fichier logements a une difference pres, qui compte : ces series sont en DATE DE
    PRISE EN COMPTE (date d'enregistrement administratif), pas en date reelle estimee
    comme les logements. Voir DataManager.build_locaux_from_manual_input."""
    url = ("https://data.statistiques.developpement-durable.gouv.fr/dido/api/v1/"
           "datafiles/375988c5-9886-4cdc-9c09-1594d4ec27c4/csv")
    raw = _get(url).decode("utf-8", "replace")
    header = raw.splitlines()[0] if raw else ""
    for col in ("ANNEE", "MOIS", "NAT_SERIES", "DESTINATION", "SDP_AUT", "SDP_COM"):
        if col not in header:
            raise ValueError(f"en-tête DiDo inattendu (colonne '{col}' absente) : {header!r}")
    absents = [d for d in LOCAUX_DESTINATIONS_SDES if f'"{d}"' not in raw]
    if absents:
        raise ValueError(f"nomenclature des locaux modifiée (libellés absents : {absents})")
    path = os.path.join(OUT_DIR, "Donnees-mensuelles-nationales-Locaux.csv")
    _write_if_changed(path, raw, rows=raw.count(chr(10)), label="locaux")


#: Libelle SDES -> cle de colonne du fichier departemental reduit (Permis_<cle>,
#: Chantiers_<cle>). Memes neuf libelles que LOCAUX_DESTINATIONS_SDES, dans le meme ordre.
LOCAUX_CLES_SDES = {
    "Ensemble des locaux non-residentiels": "Ensemble",
    "Exploitation agricole": "Agricole", "Commerce": "Commerce",
    "Services publics": "Public", "Autres activites": "Activites",
    "Commerce - hotels": "Hotels", "Autres activites - industrie": "Industrie",
    "Autres activites - entrepot": "Entrepots", "Autres activites - bureau": "Bureaux",
}
_DIDO = "https://data.statistiques.developpement-durable.gouv.fr/dido/api/v1/datafiles/"
LOCAUX_DEP_RID = "a301bf87-730c-400a-87e0-ce71b7b1d1af"
LOCAUX_REG_RID = "b4da5bf2-4b1f-4a39-9d79-805777c29c5d"


def _dido_csv(rid, colonnes):
    """Un fichier DiDo en DataFrame, en-tete verifie avant toute lecture."""
    raw = _get(_DIDO + rid + "/csv").decode("utf-8", "replace")
    header = raw.splitlines()[0] if raw else ""
    for col in colonnes:
        if col not in header:
            raise ValueError(f"en-tête DiDo inattendu (colonne '{col}' absente) : {header!r}")
    return pd.read_csv(io.StringIO(raw), sep=";", dtype=str)


def reduire_locaux_departements(dep, reg):
    """Fichier departemental brut + fichier regional -> tableau departemental REDUIT.

    Le fichier du SDES pese 9 Mo (une ligne par mois x departement x destination, libelles
    compris) ; le site n'a besoin que des surfaces, BRUTES — le departemental n'existe
    qu'en brut, et le site ne lit ces series qu'en cumul 12 mois, ou le brut ne s'ecarte
    du CVS-CJO national que de 1,5 % au plus. D'ou une ligne par (mois, departement) et
    une colonne par destination et par mesure : ~2 Mo, et un mois nouveau s'ajoute en fin
    de fichier (tri Date puis Department), ce qui garde le diff git minuscule.

    Le fichier REGIONAL sert de controle, et il est exact : chaque region vaut la somme
    de ses departements, pour chaque mois et chaque destination, au m2 pres (verifie sur
    les 26 406 cellules du millesime 2026-08). Un ecart signale un departement manquant,
    une region redecoupee ou une table departements.py perimee : on arrete, le fichier
    precedent reste en place. Les regions ne sont donc PAS stockees — elles se
    recalculent en SQL, exactement.

    Une valeur mensuelle peut etre NEGATIVE (-433 m2 autorises dans un departement en mai
    2026) : c'est une annulation enregistree ce mois-la, en date de prise en compte. Elle
    est gardee telle quelle ; les cumuls 12 mois l'absorbent.
    """
    import departements

    absents = set(LOCAUX_CLES_SDES) - set(dep["DESTINATION"])
    if absents:
        raise ValueError(f"locaux départementaux : libellés absents {sorted(absents)}")
    inconnus = set(dep["DEPARTEMENT_CODE"]) - set(departements.DEPARTEMENTS)
    if inconnus:
        raise ValueError(f"locaux départementaux : départements inconnus {sorted(inconnus)}")

    dep = dep[dep["DESTINATION"].isin(LOCAUX_CLES_SDES)].copy()
    dep["Date"] = pd.to_datetime(dep["ANNEE"] + "-" + dep["MOIS"].str.zfill(2) + "-01")
    for c in ("SDP_AUT", "SDP_COM"):
        dep[c] = pd.to_numeric(dep[c]).astype("int64")

    # Controle regional : somme des departements == region, cellule par cellule.
    reg = reg[reg["NAT_SERIES"] == "Brute"].copy()
    reg["Date"] = pd.to_datetime(reg["ANNEE"] + "-" + reg["MOIS"].str.zfill(2) + "-01")
    for c in ("SDP_AUT", "SDP_COM"):
        reg[c] = pd.to_numeric(reg[c]).astype("int64")
    dep["Region"] = dep["DEPARTEMENT_CODE"].map(departements.region)
    somme = dep.groupby(["Date", "Region", "DESTINATION"])[["SDP_AUT", "SDP_COM"]].sum()
    publie = reg.groupby(["Date", "REGION", "DESTINATION"])[["SDP_AUT", "SDP_COM"]].sum()
    publie.index.names = somme.index.names
    j = somme.join(publie, rsuffix="_reg", how="outer")
    # Une cellule regionale ABSENTE vaut zero quand les departements y valent zero : le
    # millesime de novembre 2026 remonte a 2002, et le fichier regional n'a pas de ligne
    # Mayotte avant 2011 (departementalisation) ou le departemental porte des zeros. Une
    # region absente face a des departements NON nuls reste un ecart.
    absente_nulle = j[["SDP_AUT_reg", "SDP_COM_reg"]].isna().all(axis=1) \
        & (j["SDP_AUT"] == 0) & (j["SDP_COM"] == 0)
    j = j[~absente_nulle]
    ecart = j.isna().any(axis=1) | (j["SDP_AUT"] != j["SDP_AUT_reg"]) \
        | (j["SDP_COM"] != j["SDP_COM_reg"])
    if ecart.any():
        exemple = j[ecart].head(3).to_dict("index")
        raise ValueError(f"locaux : {int(ecart.sum())} cellule(s) où la somme des "
                         f"départements ne redonne pas la région publiée — {exemple}")

    dep["cle"] = dep["DESTINATION"].map(LOCAUX_CLES_SDES)
    large = dep.pivot_table(index=["Date", "DEPARTEMENT_CODE"], columns="cle",
                            values=["SDP_AUT", "SDP_COM"], aggfunc="sum")
    # Grille COMPLETE mois x departement : les cumuls glissants SQL comptent des lignes,
    # un mois manquant decalerait silencieusement la fenetre. Un trou vaut zero.
    grille = pd.MultiIndex.from_product(
        [sorted(dep["Date"].unique()), sorted(dep["DEPARTEMENT_CODE"].unique())],
        names=["Date", "DEPARTEMENT_CODE"])
    large = large.reindex(grille).fillna(0).astype("int64")
    out = pd.DataFrame({"Date": large.index.get_level_values(0).strftime("%Y-%m-%d"),
                        "Department": large.index.get_level_values(1)})
    for cle in LOCAUX_CLES_SDES.values():
        out[f"Permis_{cle}"] = large[("SDP_AUT", cle)].to_numpy()
        out[f"Chantiers_{cle}"] = large[("SDP_COM", cle)].to_numpy()
    return out


def build_locaux_territoires():
    """SIT@DEL2, locaux non residentiels par departement (brut), controles par les regions.

    Deux telechargements (~11 Mo), un fichier ecrit (~2 Mo) : voir
    reduire_locaux_departements. Les fichiers bruts ne sont jamais conserves."""
    cols = ("ANNEE", "MOIS", "DESTINATION", "SDP_AUT", "SDP_COM")
    dep = _dido_csv(LOCAUX_DEP_RID, cols + ("DEPARTEMENT_CODE",))
    reg = _dido_csv(LOCAUX_REG_RID, cols + ("REGION", "NAT_SERIES"))
    out = reduire_locaux_departements(dep, reg)
    path = os.path.join(OUT_DIR, "locaux-departements.csv")
    _write_if_changed(path, out.to_csv(index=False), rows=len(out),
                      last=out["Date"].iloc[-1], label="locaux (départements)")


#: SIT@DEL2, LOGEMENTS par departement et par region : le meme jeu DiDo que la serie
#: nationale de build_sitadel (« Logements autorises et commences, series mensuelles »,
#: date reelle estimee), dont il est la declinaison locale. BRUT seulement a cette maille.
LOGEMENTS_DEP_RID = "d264957b-c6d2-4efa-bf5e-6a8da836550a"
LOGEMENTS_REG_RID = "f8883137-f6f2-4450-97f3-0f8cdb4d1f4d"
#: Type SDES -> cle de colonne du fichier reduit. « Tous Logements » n'est pas stocke :
#: il vaut exactement la somme des deux (verifie a la collecte, chaque cellule).
LOGEMENTS_TYPES_SDES = {"Individuel": "Individuel", "Collectif et Residence": "Collectif"}
#: Mesure SDES -> prefixe de colonne : logements autorises / commences, et leurs surfaces.
LOGEMENTS_MESURES_SDES = {"LOG_AUT": "Permis", "LOG_COM": "Chantiers",
                          "SDP_AUT": "SurfacePermis", "SDP_COM": "SurfaceChantiers"}


def reduire_logements_departements(dep, reg):
    """Fichier departemental brut des LOGEMENTS + fichier regional -> tableau REDUIT.

    Jumeau de reduire_locaux_departements, et pour les memes raisons : une ligne par
    (mois, departement), une colonne par mesure et par type (individuel, collectif), une
    grille complete (un trou vaut zero, les cumuls glissants SQL comptent des lignes), et
    un double controle qui arrete la collecte plutot que de publier un fichier faux :

    * « Tous Logements » == Individuel + Collectif et Residence, cellule par cellule — c'est
      ce qui autorise a ne stocker que les deux types ;
    * chaque region publiee (serie « Brute ») == la somme de ses departements, pour chaque
      mois, chaque type et chaque mesure, au logement et au m2 pres (verifie sur les 16 320
      combinaisons mois x region x type du millesime 2026-09).

    Mayotte (976) n'est pas dans le fichier du SDES : sa page le dit. Une SURFACE mensuelle
    peut etre negative (annulation enregistree ce mois-la) : gardee telle quelle.
    """
    import departements

    absents = set(LOGEMENTS_TYPES_SDES) | {"Tous Logements"}
    absents -= set(dep["TYPE_LGT"])
    if absents:
        raise ValueError(f"logements départementaux : types absents {sorted(absents)}")
    inconnus = set(dep["DEPARTEMENT_CODE"]) - set(departements.DEPARTEMENTS)
    if inconnus:
        raise ValueError(f"logements départementaux : départements inconnus {sorted(inconnus)}")

    mesures = list(LOGEMENTS_MESURES_SDES)
    dep = dep.copy()
    dep["Date"] = pd.to_datetime(dep["ANNEE"] + "-" + dep["MOIS"].str.zfill(2) + "-01")
    for c in mesures:
        dep[c] = pd.to_numeric(dep[c]).astype("int64")

    # Controle 1 : le total publie est la somme des deux types.
    cle = ["Date", "DEPARTEMENT_CODE"]
    tous = dep[dep["TYPE_LGT"] == "Tous Logements"].set_index(cle)[mesures]
    parts = dep[dep["TYPE_LGT"].isin(LOGEMENTS_TYPES_SDES)].groupby(cle)[mesures].sum()
    j = tous.join(parts, rsuffix="_types", how="outer")
    ecart = j.isna().any(axis=1)
    for c in mesures:
        ecart |= j[c] != j[f"{c}_types"]
    if ecart.any():
        raise ValueError(f"logements : {int(ecart.sum())} cellule(s) où individuel + collectif "
                         f"ne redonne pas « Tous Logements » — {j[ecart].head(3).to_dict('index')}")

    # Controle 2 : somme des departements == region publiee, cellule par cellule.
    reg = reg[reg["NAT_SERIES"] == "Brute"].copy()
    reg["Date"] = pd.to_datetime(reg["ANNEE"] + "-" + reg["MOIS"].str.zfill(2) + "-01")
    for c in mesures:
        reg[c] = pd.to_numeric(reg[c]).astype("int64")
    dep["Region"] = dep["DEPARTEMENT_CODE"].map(departements.region)
    somme = dep.groupby(["Date", "Region", "TYPE_LGT"])[mesures].sum()
    publie = reg.groupby(["Date", "REGION", "TYPE_LGT"])[mesures].sum()
    publie.index.names = somme.index.names
    j = somme.join(publie, rsuffix="_reg", how="outer")
    ecart = j.isna().any(axis=1)
    for c in mesures:
        ecart |= j[c] != j[f"{c}_reg"]
    if ecart.any():
        raise ValueError(f"logements : {int(ecart.sum())} cellule(s) où la somme des "
                         f"départements ne redonne pas la région publiée — "
                         f"{j[ecart].head(3).to_dict('index')}")

    dep = dep[dep["TYPE_LGT"].isin(LOGEMENTS_TYPES_SDES)].copy()
    dep["cle"] = dep["TYPE_LGT"].map(LOGEMENTS_TYPES_SDES)
    large = dep.pivot_table(index=cle, columns="cle", values=mesures, aggfunc="sum")
    grille = pd.MultiIndex.from_product(
        [sorted(dep["Date"].unique()), sorted(dep["DEPARTEMENT_CODE"].unique())], names=cle)
    large = large.reindex(grille).fillna(0).astype("int64")
    out = pd.DataFrame({"Date": large.index.get_level_values(0).strftime("%Y-%m-%d"),
                        "Department": large.index.get_level_values(1)})
    for m, prefixe in LOGEMENTS_MESURES_SDES.items():
        for t in LOGEMENTS_TYPES_SDES.values():
            out[f"{prefixe}_{t}"] = large[(m, t)].to_numpy()
    return out


def build_logements_territoires():
    """SIT@DEL2, logements autorises et commences par departement (brut), controles par
    les regions. Deux telechargements (~9 Mo), un fichier ecrit (~1,5 Mo)."""
    cols = ("ANNEE", "MOIS", "TYPE_LGT") + tuple(LOGEMENTS_MESURES_SDES)
    dep = _dido_csv(LOGEMENTS_DEP_RID, cols + ("DEPARTEMENT_CODE",))
    reg = _dido_csv(LOGEMENTS_REG_RID, cols + ("REGION", "NAT_SERIES"))
    out = reduire_logements_departements(dep, reg)
    path = os.path.join(OUT_DIR, "logements-departements.csv")
    _write_if_changed(path, out.to_csv(index=False, lineterminator="\n"), rows=len(out),
                      last=out["Date"].iloc[-1], label="logements (départements)")


def build_igedd():
    """IGEDD existing-home sales workbook — stable direct URL on cgedd.fr (the IGEDD
    page 'prix-immobilier-evolution-a-long-terme-a1048' links to it). Saved as-is; the
    derived data/ventes_ancien.csv is then deleted so data_manager.ensure_ventes_ancien
    rebuilds the monthly flows from the fresh workbook on the next app start (or via the
    in-app « Reconstruire » button).

    cgedd.fr (the legacy CGEDD domain, no gouv.fr mirror for this file) *intermittently
    hangs* from datacenter IPs — the recurring cause of red CI runs (fine on 08-03, stalled
    on 08-10 / 08-12). Since it works some minutes and not others, we fail each stalled
    attempt fast (45 s) and retry more times: better odds of catching a responsive moment,
    and a total hang wastes ~3 min instead of ~6. A persistent failure is still isolated to
    a ::warning:: by refresh_all — the previous workbook stays in place (it changes yearly)."""
    url = "https://www.cgedd.fr/nombre-vente-maison-appartement-ancien.xls"
    raw = _get(url, tries=5, timeout=45)
    if not raw.startswith(b"\xd0\xcf\x11\xe0"):     # OLE2 magic: it must be a real .xls
        raise ValueError("le fichier téléchargé n'est pas un classeur .xls (page d'erreur ?)")
    path = os.path.join(OUT_DIR, "nombre-vente-maison-appartement-ancien.xls")
    _write_if_changed(path, raw, rows=len(raw) // 1024, label="igedd")
    # No manual invalidation needed: the workbook is only (re)written when it actually
    # changed, so its mtime now leads data/ventes_ancien.csv — and DataManager.ensure_
    # ventes_ancien is mtime-aware, rebuilding the derived monthly series on the next app
    # start (or in CI, see refresh_ventes_ancien). Avoids committing a spurious deletion.


# The six "socle" macro series (the forecast model's predictors), each a single
# [Date, <column>] CSV. (fichier, colonne data_manager, source, code série) — kept as
# data so tests can check the filenames/columns stay aligned with data_manager.
MACRO_CORE_SERIES = [
    ("insee-confiance-menages.csv", "Insee_Confiance_Menages", "bdm", "001587668"),
    ("taux-credit-habitat.csv", "Credit_Logement_Taux_Interet", "ecb", "MIR/M.FR.B.A2C.AM.R.A.2250.EUR.N"),
    ("euribor-3-mois.csv", "Euribor_3M", "ecb", "FM/M.U2.EUR.RT.MM.EURIBOR3MD_.HSTA"),
    ("oat-10-ans.csv", "OAT_10ans", "ecb", "IRS/M.FR.L.L40.CI.0000.EUR.N.Z"),
    ("intentions-achat-logement.csv", "Intentions_Achat_Logement", "bdm", "001616794"),
    ("taux-chomage-bit.csv", "Taux_Chomage_BIT", "bdm", "001688527"),
]


def build_macro_core():
    """The six first-wave macro CSVs (confiance, taux crédit, Euribor, OAT, intentions,
    chômage BIT) — historically downloaded by hand from the very same SDMX endpoints the
    other builders use. Each series is fetched independently so one outage only skips
    that file. Quarterly series (chômage) keep one row per quarter, first month of the
    quarter, exactly like the manual files."""
    for filename, column, kind, code in MACRO_CORE_SERIES:
        try:
            s = _fetch_bdm(code) if kind == "bdm" else _fetch_ecb(*code.split("/", 1))
            _write_single_series(s, column, filename, column)
        except Exception as e:
            _record_failure(column, e)


def build_prices():
    cols = {
        "Prix_Ancien_Ensemble": "010567059",
        "Prix_Ancien_Appartements": "010567057",
        "Prix_Ancien_Maisons": "010567061",
    }
    df = pd.DataFrame({c: _fetch_bdm(idb) for c, idb in cols.items()})
    df.index.name = "Date"
    df = df.reset_index().sort_values("Date")
    df["Date"] = df["Date"].dt.strftime("%Y-%m-%d")
    if df.empty:
        raise ValueError("indices prix ancien vides")
    path = os.path.join(OUT_DIR, "prix-immobilier-notaires-insee.csv")
    _write_if_changed(path, df.to_csv(index=False), rows=len(df),
                      last=df["Date"].iloc[-1], label="prix")


def build_neuf_price():
    """INSEE 'Indice des prix des logements neufs' (France, base 100 = moyenne annuelle
    2015, série CVS), trimestriel, idbank 010751595 — même base que les indices anciens,
    pour comparer neuf et ancien."""
    s = _fetch_bdm("010751595").rename("Prix_Neuf")
    df = s.reset_index().rename(columns={"index": "Date"})
    df["Date"] = pd.to_datetime(df["Date"]).dt.strftime("%Y-%m-%d")
    if df.empty:
        raise ValueError("indice prix neuf vide")
    path = os.path.join(OUT_DIR, "prix-logements-neufs-insee.csv")
    _write_if_changed(path, df.to_csv(index=False), rows=len(df),
                      last=df["Date"].iloc[-1], label="neuf")


def _interpole(points, dates):
    """Valeurs d'une série à pas irrégulier (`points`, index de dates) aux `dates` :
    interpolation linéaire entre deux points, report à plat après le dernier, rien (NaN)
    avant le premier — jamais d'invention en amont de la source."""
    pts = points.dropna().sort_index()
    out = {}
    for d in dates:
        avant = pts[pts.index <= d]
        if avant.empty:
            out[d] = float("nan")
            continue
        d0, v0 = avant.index[-1], avant.iloc[-1]
        apres = pts[pts.index > d]
        if apres.empty:
            out[d] = float(v0)
        else:
            d1, v1 = apres.index[0], apres.iloc[0]
            out[d] = float(v0 + (v1 - v0) * (d - d0).days / (d1 - d0).days)
    return pd.Series(out, dtype="float64")


def _revenu_par_habitant(rdb, population):
    """Revenu disponible brut des ménages PAR HABITANT, en euros par an, un point par
    trimestre (1er mois du trimestre, comme les autres séries trimestrielles).

    `rdb` : RDB trimestriel en millions d'euros (CVS-CJO) ; `population` : population au
    1er janvier, annuelle. La population d'un trimestre est interpolée au MILIEU du
    trimestre (un flux trimestriel se rapporte à la population moyenne de la période),
    entre deux 1er janvier ; au-delà du dernier 1er janvier publié, reportée à plat
    (révisé chaque janvier). Pas de population, pas de point : jamais d'invention.
    Rend [Population (celle du milieu du trimestre, arrondie), Revenu_Par_Habitant]."""
    rdb = rdb.dropna().sort_index()
    milieux = [d + pd.DateOffset(days=45) for d in rdb.index]
    pop = pd.Series(_interpole(population, milieux).to_numpy(), index=rdb.index)
    ok = pop.notna()
    return pd.DataFrame({
        "Population": pop[ok].round().astype("Int64"),
        "Revenu_Par_Habitant": (rdb[ok] * 4e6 / pop[ok]).round().astype("Int64"),
    })


def _lire_xlsx(raw):
    """Lignes de toutes les feuilles d'un .xlsx (liste de listes de chaînes), avec la
    seule bibliothèque standard : un classeur INSEE de quelques Ko ne justifie pas une
    dépendance de plus dans le job du lundi. Cellules vides comprises jusqu'à la dernière
    remplie de la ligne ; les références de colonne (A, B, …, AA) sont respectées."""
    import xml.etree.ElementTree as ET
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    z = zipfile.ZipFile(io.BytesIO(raw))
    chaines = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", ns):
            chaines.append("".join(t.text or "" for t in si.iter(f"{{{ns['m']}}}t")))

    def _col(ref):
        n = 0
        for ch in re.match(r"[A-Z]+", ref).group(0):
            n = n * 26 + ord(ch) - 64
        return n - 1

    lignes = []
    for nom in sorted(n for n in z.namelist() if re.match(r"xl/worksheets/sheet\d+\.xml$", n)):
        for row in ET.fromstring(z.read(nom)).iter(f"{{{ns['m']}}}row"):
            cells = {}
            for c in row.findall("m:c", ns):
                v = c.find("m:v", ns)
                if v is None:
                    is_ = c.find("m:is", ns)
                    txt = "".join(t.text or "" for t in is_.iter(f"{{{ns['m']}}}t")) if is_ is not None else ""
                else:
                    txt = chaines[int(v.text)] if c.get("t") == "s" else v.text
                cells[_col(c.get("r"))] = txt
            if cells:
                lignes.append([cells.get(i, "") for i in range(max(cells) + 1)])
    return lignes


def _menages_par_habitant(lignes):
    """Nombre de ménages par habitant, indice annuel (base 100 = 2015), daté du 1er
    juillet (moyenne de l'année), chaîné depuis les évolutions annuelles du NOMBRE DE
    MÉNAGES et de la POPULATION MOYENNE des comptes nationaux annuels (INSEE, tableau
    « Revenu disponible brut et pouvoir d'achat », feuille des évolutions en %). Lu par
    libellé, pas par position : une ligne ajoutée au tableau ne décale rien."""
    entete = next(l for l in lignes if l and l[0].strip() == "Indicateur")
    annees = [int(re.match(r"\s*(\d{4})", a).group(1)) if re.match(r"\s*\d{4}", a or "") else None
              for a in entete[1:]]

    def _ligne(prefixe):
        l = next(l for l in lignes if l and l[0].strip().startswith(prefixe))
        return {a: float(v) for a, v in zip(annees, l[1:]) if a and v not in ("", None)}

    men, pop = _ligne("Nombre de ménages"), _ligne("Population moyenne")
    communes = sorted(set(men) & set(pop))
    if len(communes) < 10:
        raise ValueError("évolutions des ménages ou de la population introuvables")
    r, ratio = 1.0, {}
    for a in communes:
        if ratio:                    # la première année sert d'origine (évolution ignorée)
            r *= (1 + men[a] / 100) / (1 + pop[a] / 100)
        ratio[pd.Timestamp(a, 7, 1)] = r
    s = pd.Series(ratio)
    base = s[s.index.year == 2015]
    if base.empty:
        raise ValueError("pas d'année 2015 dans les évolutions des ménages")
    return s / base.iloc[0] * 100


#: Tableau annuel de l'INSEE « Revenu disponible brut et pouvoir d'achat » (chiffres-clés,
#: comptes nationaux annuels) : seule source publiée de l'évolution du NOMBRE DE MÉNAGES.
INSEE_RDB_ANNUEL_XLSX = ("https://www.insee.fr/fr/statistiques/fichier/2830244/"
                         "econ-gen-revenu-dispo-pouv-achat-2.xlsx")


def _revenu_par_menage(rdb, population, menages_hab):
    """Table complète du revenu : RDB, population, revenu par habitant (€/an), ménages
    par habitant (indice interpolé au milieu du trimestre, à plat après la dernière
    année publiée) et REVENU PAR MÉNAGE en indice, base 100 = moyenne 2015 — celui qui
    indexe l'accessibilité (queries.REVENU_COL)."""
    df = _revenu_par_habitant(rdb, population)
    milieux = [d + pd.DateOffset(days=45) for d in df.index]
    mh = pd.Series(_interpole(menages_hab, milieux).to_numpy(), index=df.index)
    df = df[mh.notna()].copy()
    mh = mh[mh.notna()]
    par_menage = df["Revenu_Par_Habitant"].astype("float64") / mh
    base = par_menage[par_menage.index.year == 2015]
    if len(base) != 4:
        raise ValueError("revenu par ménage : 2015 incomplet, pas de base 100")
    df.insert(0, "RDB_Menages_MEUR", rdb.reindex(df.index).round().astype("Int64"))
    df["Menages_Par_Habitant"] = mh.round(4)
    df["Revenu_Menage_Indice"] = (par_menage / base.mean() * 100).round(3)
    return df


def build_revenu():
    """Revenu disponible brut des ménages par MÉNAGE, en indice (INSEE) : RDB trimestriel
    (comptes trimestriels base 2020, idbank 011794746, CVS-CJO, M€) ÷ population au 1er
    janvier (001641586) ÷ ménages par habitant (comptes annuels, évolutions du nombre de
    ménages et de la population moyenne). Il indexe la mensualité de l'indice
    d'accessibilité : une mensualité qui suit le revenu d'un ménage, et non la même somme
    qu'en 2015. Le fichier garde chaque étage du calcul, pour qu'on puisse le refaire."""
    rdb = _fetch_bdm("011794746")
    population = _fetch_bdm("001641586")
    menages_hab = _menages_par_habitant(_lire_xlsx(_read_url(
        INSEE_RDB_ANNUEL_XLSX, "application/octet-stream")))
    df = _revenu_par_menage(rdb, population, menages_hab)
    df.index.name = "Date"
    df = df.reset_index()
    df["Date"] = pd.to_datetime(df["Date"]).dt.strftime("%Y-%m-%d")
    if df.empty:
        raise ValueError("revenu par ménage vide")
    path = os.path.join(OUT_DIR, "revenu-disponible-menages-insee.csv")
    _write_if_changed(path, df.to_csv(index=False), rows=len(df),
                      last=df["Date"].iloc[-1], label="revenu")


def build_ocde_prix_revenu():
    """Rapport des prix des logements aux revenus, France, trimestriel, indice base 100 =
    2015 (OCDE, indicateurs analytiques des prix des logements, mesure HPI_YDH : prix
    nominal ÷ revenu disponible nominal par habitant). Publié À CÔTÉ de l'indice
    d'accessibilité du site comme repère officiel : l'INSEE ne publie pas d'indice
    d'accessibilité. Stocké tel que publié ; l'export en prend l'inverse (revenu ÷ prix)
    pour qu'il se lise dans le même sens que l'indice du site."""
    url = ("https://sdmx.oecd.org/public/rest/data/OECD.ECO.MPD,DSD_AN_HOUSE_PRICES@"
           "DF_HOUSE_PRICES,1.0/FRA.Q.HPI_YDH.?format=csvfile")
    raw = _read_url(url, "text/csv").decode("utf-8-sig", "replace")
    out = {}
    for r in csv.DictReader(io.StringIO(raw)):
        if r.get("MEASURE", "HPI_YDH") != "HPI_YDH" or not r.get("OBS_VALUE"):
            continue
        out[_period_to_date(r["TIME_PERIOD"])] = round(float(r["OBS_VALUE"]), 4)
    s = pd.Series(out).sort_index()
    if s.empty:
        raise ValueError("rapport prix/revenu OCDE vide")
    _write_single_series(s, "OCDE_Prix_Revenu", "ocde-prix-revenu.csv", "ocde")


def build_credit_volume():
    """Production de crédits à l'habitat aux ménages (en Md€), mensuel, DÉCOMPOSÉE comme
    BPCE p.24 — ECB MIR (MFI Interest Rate statistics), achat de logement, France :
      * pure new loans (hors renégociations), série ...2250.EUR.**P** ;
      * renégociations seules,                série ...2250.EUR.**R**.
    Le total « new business » (...EUR.N) = P + R ; on le recalcule pour garder le rythme
    de production comparable au chiffre publié BPCE (~175 Md€). Les renégociations sont
    isolées car décorrélées des transactions/constructions (aucune activité second œuvre).
    """
    tot = _fetch_ecb("MIR", "M.FR.B.A2C.A.B.A.2250.EUR.N") / 1000.0   # M€ -> Md€ (2003+)
    pur = _fetch_ecb("MIR", "M.FR.B.A2C.A.B.A.2250.EUR.P") / 1000.0   # pure new loans (2019+)
    ren = _fetch_ecb("MIR", "M.FR.B.A2C.A.B.A.2250.EUR.R") / 1000.0   # renégociations (2019+)
    # Total = N (long history, 2003+, authoritative — matches BPCE's ~175 Md€ headline);
    # Pure + Renego decompose it from 2019 only (N ≈ P + R over the overlap).
    df = pd.DataFrame({"Production_Credits_Habitat": tot,
                       "Production_Credits_Pure": pur,
                       "Production_Credits_Renego": ren})
    df.index.name = "Date"
    df = df.reset_index().sort_values("Date")
    df["Date"] = pd.to_datetime(df["Date"]).dt.strftime("%Y-%m-%d")
    if df.empty:
        raise ValueError("production de crédits vide")
    path = os.path.join(OUT_DIR, "production-credits-habitat.csv")
    _write_if_changed(path, df.to_csv(index=False), rows=len(df),
                      last=df["Date"].iloc[-1], label="credit")


def build_credit_demand_bls():
    """Enquête sur la distribution du crédit bancaire (Bank Lending Survey, BLS) — demande
    de crédits à l'habitat des ménages en France, en pourcentage net (net percentage of
    banks reporting an increase). Deux horizons (comme BPCE p.23, « perspectives à 3 mois ») :
      * réalisé sur les 3 derniers mois (TIME_HORIZON=B3) ;
      * attendu sur les 3 prochains mois (TIME_HORIZON=F3) — le « perspectives ».
    ECB SDMX dataset BLS, ménages (H) / achat de logement (H), item Z (demande globale),
    pourcentage net (FNET). Trimestriel, 2003-Q1→. """
    keys = {
        "Demande_Credit_Realisee": "Q.FR.ALL.Z.H.H.B3.ZZ.D.FNET",
        "Demande_Credit_Perspectives": "Q.FR.ALL.Z.H.H.F3.ZZ.D.FNET",
    }

    def _fetch_bls_q(key):
        url = f"https://data-api.ecb.europa.eu/service/data/BLS/{key}?format=csvdata"
        raw = _read_url(url, "text/csv").decode("utf-8-sig", "replace")
        out = {}
        for r in csv.DictReader(io.StringIO(raw)):
            y, q = r["TIME_PERIOD"].split("-Q")
            out[pd.Timestamp(int(y), (int(q) - 1) * 3 + 1, 1)] = float(r["OBS_VALUE"])
        return pd.Series(out).sort_index()

    df = pd.DataFrame({c: _fetch_bls_q(k) for c, k in keys.items()})
    df.index.name = "Date"
    df = df.reset_index().sort_values("Date")
    df["Date"] = df["Date"].dt.strftime("%Y-%m-%d")
    if df.empty:
        raise ValueError("demande de crédits (BLS) vide")
    path = os.path.join(OUT_DIR, "credit-demand-bls.csv")
    _write_if_changed(path, df.to_csv(index=False), rows=len(df),
                      last=df["Date"].iloc[-1], label="bls")


def build_ecln():
    # (2) ventes aux particuliers CVS-CJO ; (8) ventes aux institutionnels (ventes en
    # bloc) CVS-CJO — cette dernière ventile les réservations SOCIAL (bailleurs sociaux)
    # / NONSOCIAL (investisseurs institutionnels). Réservations « Particuliers » = fichier
    # (2) ; les trois catégories alimentent le graphique par acquéreur (cf. BPCE p.13).
    url_part = ("https://data.statistiques.developpement-durable.gouv.fr/dido/api/v1/"
                "datafiles/7e002311-3413-4046-9248-b6e761803fd0/csv")
    url_inst = ("https://data.statistiques.developpement-durable.gouv.fr/dido/api/v1/"
                "datafiles/174038f5-67ce-464f-b359-4c3c4034e77c/csv")
    rows = list(csv.DictReader(io.StringIO(_get(url_part).decode("utf-8", "replace")), delimiter=";"))
    rows_inst = list(csv.DictReader(io.StringIO(_get(url_inst).decode("utf-8", "replace")), delimiter=";"))

    def q_to_date(t):
        y, q = t.split("-T")
        return pd.Timestamp(int(y), (int(q) - 1) * 3 + 1, 1)

    def num(x):
        x = (x or "").strip().replace(",", ".")
        return float(x) if x else None

    recs = {}
    for r in rows:
        if r["NATURE_PROJET"] != "Toutes constructions":
            continue
        d = q_to_date(r["TRIMESTRE"])
        rec = recs.setdefault(d, {"Date": d})
        if r["TYPE_LGT"] == "Tous logements":
            rec["Reservations"] = num(r["RESA"])          # réservations des PARTICULIERS
            rec["MisesEnVente"] = num(r["MEV"])
            rec["Annulations"] = num(r["ANNUL"])
            rec["Encours"] = num(r["STOCK"])
            rec["DelaiEcoulement"] = num(r["DELAI_ECOUL"])
        if r["TYPE_LGT"] == "Collectif":
            rec["PrixM2_Collectif"] = num(r["PRIX_M2"])

    # ventes en bloc : réservations bailleurs sociaux / investisseurs institutionnels
    for r in rows_inst:
        d = q_to_date(r["TRIMESTRE"])
        rec = recs.setdefault(d, {"Date": d})
        rec["Resa_Sociaux"] = num(r.get("RESA_SOCIAL"))
        rec["Resa_Institutionnels"] = num(r.get("RESA_NONSOCIAL"))

    cols = ["Date", "Reservations", "MisesEnVente", "Annulations", "Encours",
            "DelaiEcoulement", "PrixM2_Collectif", "Resa_Sociaux", "Resa_Institutionnels"]
    df = pd.DataFrame(sorted(recs.values(), key=lambda x: x["Date"]))
    df = df.reindex(columns=cols)
    if df.empty:
        raise ValueError("commercialisation neuf (ECLN) vide")
    df["Date"] = df["Date"].dt.strftime("%Y-%m-%d")
    path = os.path.join(OUT_DIR, "ecln-commercialisation-neuf.csv")
    _write_if_changed(path, df.to_csv(index=False), rows=len(df),
                      last=df["Date"].iloc[-1], label="ecln")


def build_ecln_nc():
    """ECLN, ventes aux particuliers, données trimestrielles BRUTES, « Nouvelle construction »,
    depuis 1995-T1 (127 trimestres). La série CVS-CJO de `build_ecln` ne commence qu'en 2017 :
    trop courte pour un modèle (journal 06, 2026-12-16). Lue SEULEMENT par `forecast_neuf.py`
    (pas de dataset du tuple, pas de vue SQL). Brute : le cumul de quatre trimestres annule la
    saisonnalité. Les trimestres récents se révisent."""
    url = ("https://data.statistiques.developpement-durable.gouv.fr/dido/api/v1/"
           "datafiles/6a038126-312a-4974-b5a6-c5a1394b4267/csv")
    rows = list(csv.DictReader(io.StringIO(_get(url).decode("utf-8", "replace")), delimiter=";"))
    out = {}
    for r in rows:
        if r["NATURE_PROJET"] != "Nouvelle construction" or r["TYPE_LGT"] != "Tous logements":
            continue
        y, q = r["TRIMESTRE"].split("-T")
        d = pd.Timestamp(int(y), (int(q) - 1) * 3 + 1, 1).strftime("%Y-%m-%d")
        out[d] = {"Date": d, "Reservations": r["RESA"].strip(), "MisesEnVente": r["MEV"].strip(),
                  "Encours": r["STOCK"].strip(), "DelaiEcoulement": r["DELAI_ECOUL"].strip()}
    if len(out) < 100:
        raise ValueError("ECLN nouvelle construction brut : série trop courte")
    df = pd.DataFrame([out[d] for d in sorted(out)])
    path = os.path.join(OUT_DIR, "ecln-nouvelle-construction-brut.csv")
    _write_if_changed(path, df.to_csv(index=False), rows=len(df),
                      last=df["Date"].iloc[-1], label="ecln_nc")


def _write_single_series(series, column, filename, label):
    """Persist a single real series to a [Date, <column>] CSV in data_manual_input."""
    df = series.rename(column).reset_index()
    df.columns = ["Date", column]
    df["Date"] = pd.to_datetime(df["Date"]).dt.strftime("%Y-%m-%d")
    if df.empty:
        raise ValueError(f"série vide ({column})")
    path = os.path.join(OUT_DIR, filename)
    _write_if_changed(path, df.to_csv(index=False), rows=len(df),
                      last=df["Date"].iloc[-1], label=label)


def build_renovation():
    """Renovation-pillar sources — the SECOND-ŒUVRE / renovation demand that new construction
    and existing-home transactions don't capture (much of that demand comes from the
    installed stock, not from moves). Two real, national, monthly INSEE series from
    the building-industry business survey (Enquête mensuelle de conjoncture dans l'industrie
    du bâtiment), CVS, both verified on bdm.insee.fr:

      * Reno_Activite_Batiment : "Tendance de l'activité passée — Second œuvre" (opinion
        balance, idbank 001586954) — the current state of second-œuvre demand.
      * Reno_Activite_Prevue   : "Tendance de l'activité prévue — Second œuvre" (opinion
        balance, idbank 001586886) — a LEADING signal (planned activity).

    Each source is fetched independently so a single failure only skips that series (the app
    then leaves the macro column NaN and degrades gracefully).
    """
    # (1) Second-œuvre PAST activity (CVS, monthly 1975+). idbank verified on bdm.insee.fr.
    try:
        s_act = _fetch_bdm("001586954").rename("Reno_Activite_Batiment")
        _write_single_series(s_act, "Reno_Activite_Batiment",
                             "reno-activite-batiment.csv", "reno-activite")
    except Exception as e:
        _record_failure("reno-activite", e)

    # (2) Second-œuvre PLANNED activity (CVS, monthly 1975+) — leading indicator.
    try:
        s_prev = _fetch_bdm("001586886").rename("Reno_Activite_Prevue")
        _write_single_series(s_prev, "Reno_Activite_Prevue",
                             "reno-activite-prevue.csv", "reno-prevue")
    except Exception as e:
        _record_failure("reno-prevue", e)

    # Possible future enrichment (volume): MaPrimeRénov' / éco-PTZ (ANAH, data.gouv/DiDo).
    # A clean national monthly time series is not straightforward via API — deferred.


def build_ipi_materiaux():
    """Production de matériaux de construction : indice de production industrielle de
    l'INSEE, division NAF 23 (ciment, béton, plâtre, terre cuite, verre), CVS-CJO, base
    2021, idbank 010767862. Mensuel ; confronté aux m² commencés sur la page Neuf."""
    _write_single_series(_fetch_bdm("010767862"), "IPI_Materiaux",
                         "ipi-materiaux.csv", "ipi-materiaux")


# Every real source file, one builder each. Failure-isolated: an API being down skips
# that source (the app keeps serving the previous CSV) and the rest refresh.
# --- DVF : prix au m2 par departement (fenetre glissante officielle) -----------------
GEO_DVF = "https://files.data.gouv.fr/geo-dvf/latest/csv"


def _dvf_departements():
    """Les 97 departements couverts par DVF, dans l'ordre des codes INSEE.

    Les quatre absents (Alsace-Moselle, sous regime du Livre foncier, et Mayotte) sont
    exclus ici plutot que decouverts par des 404 en boucle : leur non-couverture est un
    fait etabli, pas un incident reseau. Voir dvf_clean.DEPARTEMENTS_SANS_DVF.
    """
    codes = [f"{i:02d}" for i in range(1, 20)] + ["2A", "2B"]         + [f"{i:02d}" for i in range(21, 96)] + ["971", "972", "973", "974", "976"]
    return [c for c in codes if c not in dvf_clean.DEPARTEMENTS_SANS_DVF]


def _dvf_annees():
    """Les annees reellement publiees par le millesime courant, lues sur la source.

    Ne pas coder la fenetre en dur : elle glisse a chaque publication semestrielle, et
    une annee ecrite en dur deviendrait un 404 silencieux six mois plus tard.
    """
    html = _read_url(f"{GEO_DVF}/", "text/html").decode("utf-8", "replace")
    return sorted(set(re.findall(r'href="[^"]*/([0-9]{4})/"', html)))


#: Empreinte de publication de la source DVF, COMMITEE a cote du CSV qu'elle date.
#: Pourquoi un fichier plutot que le mtime de dvf-recent.csv : un `git clone` (ou le
#: checkout d'un runner CI) horodate les fichiers a l'instant du checkout, donc le CSV
#: paraitrait TOUJOURS plus recent que la source et la garde sauterait toujours. Une
#: valeur versionnee, elle, voyage avec le CSV et dit la verite partout.
DVF_STAMP = os.path.join(OUT_DIR, "dvf-recent.lastmod.txt")


def _dvf_publication(annees, deps):
    """La date de publication de la source : le `Last-Modified` le plus recent parmi UN
    fichier par annee publiee.

    DVF republie un millesime entier d'un coup, donc un fichier par annee suffit a
    detecter une republication -- 5 HEAD au lieu de 485 GET. Rend None des qu'une annee
    ne repond pas : mieux vaut retelecharger pour rien que sauter une publication.

    Les en-tetes HTTP sont PARSES avant d'etre compares, jamais tries comme du texte :
    l'ordre lexicographique de « Mon, 18 May 2026 » et « Tue, 02 Jun 2026 » commence par
    le nom du jour, donc il n'a rien a voir avec la chronologie. Le retour est une chaine
    ISO-8601 en UTC -- comparable caractere par caractere, celle-la, et lisible dans le
    fichier versionne."""
    temoin = deps[0]
    dates = []
    for annee in annees:
        lm = _last_modified(f"{GEO_DVF}/{annee}/departements/{temoin}.csv.gz")
        if lm is None:
            return None
        try:
            dates.append(parsedate_to_datetime(lm))
        except (TypeError, ValueError):              # en-tete illisible : on ne sait pas
            return None
    if not dates:
        return None
    return max(dates).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


#: Le jeu BRUT de la DGFiP sur data.gouv.fr. geo-dvf (ci-dessus) en est un derive, publie
#: avec retard : constate le 2026-12-06, la DGFiP avait publie le premier semestre 2026 le
#: 2026-10-12 alors que geo-dvf s'arretait encore a fin 2025 (millesime du 2026-05-18). Les
#: pages departementales avaient ainsi un an de retard sans que rien ne le signale.
DGFIP_DVF_API = "https://www.data.gouv.fr/api/1/datasets/demandes-de-valeurs-foncieres/"

# Colonnes du brut lues par le complement : sur un fichier national, tout charger serait
# du gaspillage. Memes noms que dvf_backfill.COLS_BRUT.
DGFIP_COLS = ["No disposition", "Date mutation", "Nature mutation", "Valeur fonciere",
              "Code departement", "Code commune", "Type local", "Surface reelle bati"]


def _dgfip_complements(apres_annee, ressources=None):
    """Les fichiers bruts DGFiP qui couvrent une annee POSTERIEURE a la derniere de geo-dvf.

    Lus dans l'API data.gouv (titres « Valeurs foncieres 2026 - Premier semestre », fichiers
    `valeursfoncieres-2026-s1.txt.zip`). On repere l'annee dans le NOM DU FICHIER, pas
    dans le titre libre. Rend une liste triee de dicts {annee, url, maj}. `ressources`
    permet de tester sans reseau."""
    if ressources is None:
        meta = json.loads(_read_url(DGFIP_DVF_API, "application/json"))
        ressources = meta.get("resources", [])
    out = []
    for r in ressources:
        m = re.search(r"valeursfoncieres-(\d{4})(?:-s[12])?\.txt(?:\.zip)?$",
                      str(r.get("url", "")).lower())
        if m and int(m.group(1)) > int(apres_annee):
            out.append({"annee": int(m.group(1)), "url": r["url"],
                        "maj": r.get("last_modified") or ""})
    return sorted(out, key=lambda r: (r["annee"], r["url"]))


def _dgfip_lire(contenu, deps):
    """Un fichier brut DGFiP (zip contenant UN .txt separe par « | », ou le .txt nu) ->
    ventes nettoyees, restreintes aux departements couverts.

    Le nettoyage porte sur le fichier ENTIER, pas par tranches : les bornes de prix se
    calculent par departement et par annee, comme pour geo-dvf, et une mutation n'est
    jamais coupee en deux. Un semestre national tient en memoire (~1,5 M lignes, 8
    colonnes). Les libelles filtres (« Vente », « Maison », « Appartement ») sont en
    ASCII : un encodage douteux ailleurs dans la ligne ne change rien au resultat."""
    if contenu[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(contenu)) as z:
            noms = [n for n in z.namelist() if n.lower().endswith(".txt")]
            if len(noms) != 1:
                raise ValueError(f"DVF brut : archive inattendue ({z.namelist()})")
            contenu = z.read(noms[0])
    df = pd.read_csv(io.BytesIO(contenu), sep="|", dtype=str, usecols=DGFIP_COLS,
                     encoding="utf-8", encoding_errors="replace", low_memory=False)
    canon = dvf_clean.from_raw_dgfip(df)
    canon = canon[canon["departement"].isin(deps)]
    return dvf_clean.clean(canon)


#: Un trimestre du complement n'est publie que s'il porte au moins cette part des ventes
#: du MEME trimestre un an plus tot (France entiere, ventes retenues). Un millesime ne
#: contient pas toujours toute sa periode la plus recente : dvf_backfill a constate des
#: trimestres a quelques dizaines de ventes au lieu de milliers. Un trimestre aussi creux
#: serait un prix median fantome sur 97 pages.
DGFIP_PART_MIN = 0.6


def _trimestres_complets(complement, reference):
    """Ne garde du complement que les trimestres dont l'effectif national atteint
    DGFIP_PART_MIN de celui du meme trimestre un an plus tot (cherche dans `reference`,
    puis dans le complement lui-meme). Sans point de comparaison, le trimestre passe."""
    if complement.empty:
        return complement
    tous = pd.concat([reference, complement], ignore_index=True)
    trim = lambda d: d["date"].dt.to_period("Q")
    effectifs = tous.groupby(trim(tous)).size()
    garder = []
    for q, n in complement.groupby(trim(complement)).size().items():
        avant = effectifs.get(q - 4)
        if avant is None or n >= DGFIP_PART_MIN * avant:
            garder.append(q)
        else:
            print(f"dvf brut : {q} ecarte ({n} ventes contre {avant} un an plus tot)")
    return complement[trim(complement).isin(garder)]


def build_dvf(force=False):
    """Agrege DVF en medianes trimestrielles par departement, sur la fenetre officielle.

    485 fichiers (97 departements x 5 annees, ~500 Mo) telecharges puis JETES : seul
    l'agregat, quelques centaines de Ko, est ecrit. Ne jamais commiter les fichiers bruts.

    Le nettoyage vit dans `dvf_clean` (filtre documente, teste sur cas fabriques) ; ce
    builder ne fait que de la collecte. L'historique anterieur a la fenetre glissante est
    produit separement par `dvf_backfill.py` et commite — voir son en-tete.
    """
    annees = _dvf_annees()
    deps = _dvf_departements()
    sortie = os.path.join(OUT_DIR, "dvf-recent.csv")

    # GARDE. DVF publie DEUX FOIS PAR AN : descendre un demi-giga chaque lundi pour
    # retrouver le meme agregat serait absurde, et c'est la raison pour laquelle ce
    # builder etait reste hors de BUILDERS -- donc jamais execute automatiquement, donc
    # les pages departementales vieillissaient en silence. On interroge la date de
    # publication (5 HEAD) et on ne descend le corpus que si elle a bouge.
    publiee = _dvf_publication(annees, deps)
    # Le complement DGFiP entre dans l'empreinte : une publication du brut doit relancer la
    # collecte meme quand geo-dvf n'a pas bouge. Un echec de l'API data.gouv ne bloque pas
    # geo-dvf : on collecte sans complement, et l'empreinte (sans « dgfip ») le dira.
    try:
        complements = _dgfip_complements(max(annees)) if annees else []
    except Exception as e:
        print(f"dvf : API DGFiP indisponible ({e}), collecte sans complement")
        complements, publiee = [], None
    if publiee and complements:
        publiee += " " + " ".join(f"dgfip:{c['url'].rsplit('/', 1)[-1]}@{c['maj']}"
                                  for c in complements)
    connue = None
    if os.path.exists(DVF_STAMP):
        with open(DVF_STAMP, encoding="utf-8") as f:
            connue = f.read().strip() or None
    if not force and publiee and connue == publiee and os.path.exists(sortie):
        with _LOCK:
            _MANIFEST["dvf-recent.csv"] = {
                "status": "ok", "changed": False, "rows": None, "last_obs": None,
                "sha256": None, "fetched_at": _now_iso(),
            }
        print(f"dvf -> dvf-recent.csv [inchange] (source publiee le {publiee})")
        return

    morceaux = []

    def un_fichier(args):
        annee, dep = args
        url = f"{GEO_DVF}/{annee}/departements/{dep}.csv.gz"
        try:
            brut = gzip.decompress(_read_url(url, "text/csv"))
        except Exception as e:                       # un departement absent une annee
            print(f"dvf {annee}/{dep} indisponible ({e})")
            return None
        df = pd.read_csv(io.BytesIO(brut), dtype=str, low_memory=False,
                         usecols=["id_mutation", "date_mutation", "nature_mutation",
                                  "valeur_fonciere", "code_departement", "type_local",
                                  "surface_reelle_bati"])
        return dvf_clean.clean(dvf_clean.from_geo_dvf(df))

    taches = [(a, d) for a in annees for d in deps]
    with ThreadPoolExecutor(max_workers=8) as ex:
        for propre in ex.map(un_fichier, taches):
            if propre is not None and not propre.empty:
                morceaux.append(propre)

    if not morceaux:
        raise ValueError("DVF : aucune vente retenue")
    ventes = pd.concat(morceaux, ignore_index=True)

    # Le complement : les annees que la DGFiP a deja publiees et que geo-dvf n'a pas encore
    # reprises. Il ne remplace jamais une annee de geo-dvf (filtre `> max(annees)`) et
    # disparait de lui-meme quand geo-dvf le rattrape. Cle de mutation reconstruite :
    # +0,15 % d'ecart de mediane au plus (en-tete de dvf_clean).
    for c in complements:
        try:
            brut = _dgfip_lire(_read_url(c["url"], "application/zip"), deps)
        except Exception as e:
            print(f"dvf brut {c['url']} illisible ({e})")
            publiee = None                    # empreinte incomplete : on reessaiera
            continue
        brut = _trimestres_complets(brut, ventes)
        print(f"dvf brut {c['annee']} : {len(brut)} ventes retenues")
        ventes = pd.concat([ventes, brut], ignore_index=True)

    agg = dvf_clean.aggregate(ventes)
    agg["Date"] = agg["Date"].dt.strftime("%Y-%m-%d")
    _write_if_changed(sortie, agg.to_csv(index=False), rows=len(agg),
                      last=agg["Date"].iloc[-1], label="dvf")
    # L'empreinte n'est ecrite qu'APRES un agregat complet : si le telechargement casse a
    # mi-course, la garde ne doit pas croire le corpus a jour et sauter le prochain essai.
    if publiee:
        _write_if_changed(DVF_STAMP, publiee + "\n", label="dvf (date de publication)")


# ============================ Territoires (INSEE, par departement) ======================
# Le profil structurel des 101 departements : age du parc et de la population, statut
# d'occupation, vacance, migrations residentielles, niveau de vie, chomage. Il alimente le
# bloc « Qui habite ici, et qui arrive ? » des pages departementales -- en DESCRIPTION
# seulement : la porte qui aurait autorise une carte « France heritee / France desiree »
# a ete mesuree puis MANQUEE (docs/mesure-territoires-2026-09-20.md, REFUTATIONS).
#
# Une seule source, en licence ouverte et sans cle : l'API Melodi de l'INSEE (JSON), pour
# le recensement (RP 2012, 2017, 2023), la serie historique des populations legales
# (1968 -> 2023), l'etat civil annuel et Filosofi. `GEO=DEP` rend les departements en un
# appel pagine par jeu. Le « comparateur de territoires » (Parquet) avait ete envisage pour
# les deux derniers : c'est une compilation de ces memes jeux, et insee.fr ne date pas son
# fichier (pas de Last-Modified) -- une source de moins, une garde qui date tout.
#
# Le fichier ecrit est en FORMAT LONG (Department, Millesime, Indicateur, Valeur) et ne
# porte que des COMPTES : les ratios sont calcules en un seul endroit, dans
# DataManager.ensure_territoires(), qui ecrit data/territoires.csv. Les valeurs RP sont des
# estimations ponderees (donc des flottants) : arrondies a l'entier ici, jamais avant.

MELODI_DATA = "https://api.insee.fr/melodi/data/"
MELODI_CATALOG = "https://api.insee.fr/melodi/catalog/"
TERRITOIRES_STAMP = os.path.join(OUT_DIR, "territoires.lastmod.txt")

#: Les indicateurs recuperes : (nom, jeu Melodi, filtres, fonction ligne -> garde ?).
#: Les filtres fixent toutes les dimensions sauf GEO et TIME_PERIOD ; la fonction finale
#: departage ce que les filtres de l'API ne savent pas exprimer (une valeur parmi celles
#: d'une dimension deja filtree a `_T` ailleurs).
_RP_LOG = {"OCS": "DW_MAIN", "NOR": "_T", "BUILD_END": "_T", "NRG_SRC": "_T", "CARS": "_T",
           "CARPARK": "_T", "L_STAY": "_T", "RP_MEASURE": "DWELLINGS"}
_RP_LOGT = {"TSH": "_T", "TDW": "_T", "NOR": "_T", "BUILD_END": "_T", "NRG_SRC": "_T",
            "CARS": "_T", "CARPARK": "_T", "L_STAY": "_T", "RP_MEASURE": "DWELLINGS"}
_RP_EMP = {"SEX": "_T", "EDUC": "_T", "AGE": "Y15T64", "RP_MEASURE": "POP"}
TERRITOIRES_INDICATEURS = [
    ("ResidencesPrincipales", "DS_RP_LOGEMENT_PRINC", _RP_LOG,
     lambda d: d["TSH"] == "_T" and d["TDW"] == "_T"),
    ("RPProprietaires", "DS_RP_LOGEMENT_PRINC", _RP_LOG,
     lambda d: d["TSH"] == "100" and d["TDW"] == "_T"),
    ("RPMaisons", "DS_RP_LOGEMENT_PRINC", _RP_LOG,
     lambda d: d["TSH"] == "_T" and d["TDW"] == "1"),
    ("Logements", "DS_RP_LOGEMENT_PRINC", _RP_LOGT, lambda d: d["OCS"] == "_T"),
    ("LogementsVacants", "DS_RP_LOGEMENT_PRINC", _RP_LOGT, lambda d: d["OCS"] == "DW_VAC"),
    ("Population", "DS_RP_POPULATION_PRINC", {"SEX": "_T", "RP_MEASURE": "POP"},
     lambda d: d["AGE"] == "_T"),
    ("Pop65Plus", "DS_RP_POPULATION_PRINC", {"SEX": "_T", "RP_MEASURE": "POP"},
     lambda d: d["AGE"] == "Y_GE65"),
    # Lieu de residence un an plus tot (nomenclature IRAN, deduite par sommation le
    # 2026-09-20) : 11 meme logement, 12 autre logement meme commune, 21 autre commune du
    # departement, 22 autre departement de la region, 23 autre region, 24 DOM/COM,
    # 25T32 etranger. Le detail par origine n'existe que tous ages confondus (Y_GE1).
    ("PopUnAnPlus", "DS_RP_MIGRES_PRINC", {"AGE": "Y_GE1", "RP_MEASURE": "POP"},
     lambda d: d["PREV_RES_AREA"] == "_T"),
    ("ArriveesHorsDep", "DS_RP_MIGRES_PRINC", {"AGE": "Y_GE1", "RP_MEASURE": "POP"},
     lambda d: d["PREV_RES_AREA"] in ("22", "23", "24", "25T32")),
    # Age de la personne de reference x statut d'occupation : 2023 seulement.
    ("RPTotalAge", "DS_RP_TD_LOGEMENT_AGE_PRINC",
     {"OCS": "DW_MAIN", "NOR": "_T", "TDW": "_T", "RP_MEASURE": "DWELLINGS"},
     lambda d: d["TSH"] == "_T" and d["AGE"] == "_T"),
    ("RPProprietaires65Plus", "DS_RP_TD_LOGEMENT_AGE_PRINC",
     {"OCS": "DW_MAIN", "NOR": "_T", "TDW": "_T", "RP_MEASURE": "DWELLINGS"},
     lambda d: d["TSH"] == "100" and d["AGE"] in ("Y65T79", "Y_GE80")),
    # EMPSTA_ENQ : 1 en emploi, 2 chomeur, 1T2 actifs (au sens du recensement).
    ("Actifs1564", "DS_RP_EMPLOI_LR_PRINC", _RP_EMP, lambda d: d["EMPSTA_ENQ"] == "1T2"),
    ("Chomeurs1564", "DS_RP_EMPLOI_LR_PRINC", _RP_EMP, lambda d: d["EMPSTA_ENQ"] == "2"),
    # Etat civil annuel, pour le solde migratoire apparent (calcule dans ensure_territoires).
    ("Naissances", "DS_ETAT_CIVIL_NAIS_COMMUNES", {"EC_MEASURE": "LVB"}, lambda d: True),
    ("Deces", "DS_ETAT_CIVIL_DECES_COMMUNES", {"EC_MEASURE": "DTH"}, lambda d: True),
    # Populations legales des recensements (1968 -> 2023) : la base du solde migratoire.
    ("PopulationLegale", "DS_RP_SERIE_HISTORIQUE", {"RP_MEASURE": "POP", "OCS": "_T"},
     lambda d: True),
    # Filosofi : niveau de vie median (EUR/an) et taux de pauvrete (%) -- 2023.
    ("NiveauVieMedian", "DS_FILOSOFI_CC", {"FILOSOFI_MEASURE": "MED_SL"}, lambda d: True),
    ("TauxPauvrete", "DS_FILOSOFI_CC", {"FILOSOFI_MEASURE": "PR_MD60"}, lambda d: True),
]
#: Les jeux dont la date de mise a jour (catalogue Melodi) date la publication : le
#: croisement age x statut (RP, seul indicateur limite a 2023), la serie historique (RP)
#: et Filosofi. Une mise a jour de l'un d'eux relance la collecte.
TERRITOIRES_JEUX_TEMOINS = ("DS_RP_TD_LOGEMENT_AGE_PRINC", "DS_RP_SERIE_HISTORIQUE",
                            "DS_FILOSOFI_CC")


def _melodi_modified(dataset):
    """Date de derniere mise a jour d'un jeu Melodi (champ `modified` du catalogue), en
    ISO-8601 UTC ; None si le catalogue ne repond pas ou ne la porte pas."""
    try:
        cat = json.loads(_read_url(MELODI_CATALOG + dataset, "application/json"))
        m = cat.get("modified")
        return datetime.fromisoformat(m[:19]).strftime("%Y-%m-%dT%H:%M:%SZ") if m else None
    except Exception:
        return None


def _territoires_publication():
    """La date de mise a jour la plus recente des jeux temoins (catalogue Melodi), en
    ISO-8601 UTC -- comparable caractere par caractere. Rend None des qu'un jeu ne repond
    pas : on retelecharge alors, on ne saute jamais dans le doute."""
    dates = [_melodi_modified(ds) for ds in TERRITOIRES_JEUX_TEMOINS]
    if any(d is None for d in dates):
        return None
    return max(dates)


def _melodi_dep(dataset, filtres):
    """Toutes les observations d'un jeu au niveau departement, pagination suivie.
    Rend [(dimensions, valeur)] ; une observation sans valeur (OBS_STATUS « M », par
    exemple Mayotte avant 2011) rend None -- elle n'est pas une erreur."""
    params = "&".join(f"{k}={v}" for k, v in {"GEO": "DEP", **filtres}.items())
    out, page = [], 1
    while True:
        url = f"{MELODI_DATA}{dataset}?{params}&maxResult=10000&page={page}"
        j = json.loads(_read_url(url, "application/json"))
        obs = j.get("observations", [])
        for o in obs:
            out.append((o["dimensions"], o["measures"]["OBS_VALUE_NIVEAU"].get("value")))
        if len(obs) < 10000:
            break
        page += 1
    return out


def build_territoires(force=False):
    """Profil structurel des departements (INSEE), en format long, garde par la date de
    mise a jour des jeux Melodi : le RP et Filosofi bougent une fois l'an, pas chaque
    lundi. Ecrit data_manual_input/territoires-insee.csv (comptes entiers)."""
    sortie = os.path.join(OUT_DIR, "territoires-insee.csv")
    publiee = _territoires_publication()
    connue = None
    if os.path.exists(TERRITOIRES_STAMP):
        with open(TERRITOIRES_STAMP, encoding="utf-8") as f:
            connue = f.read().strip() or None
    if not force and publiee and connue == publiee and os.path.exists(sortie):
        with _LOCK:
            _MANIFEST["territoires-insee.csv"] = {
                "status": "ok", "changed": False, "rows": None, "last_obs": None,
                "sha256": None, "fetched_at": _now_iso(),
            }
        print(f"territoires -> territoires-insee.csv [inchange] (sources publiees le {publiee})")
        return

    lignes = []
    cache = {}
    for nom, jeu, filtres, garde in TERRITOIRES_INDICATEURS:
        cle = (jeu, tuple(sorted(filtres.items())))
        if cle not in cache:
            cache[cle] = _melodi_dep(jeu, filtres)
        for dims, val in cache[cle]:
            if val is None or not garde(dims):
                continue
            # GEO arrive prefixe (« 2026-DEP-23 ») : le code est apres le dernier tiret.
            dep = dims["GEO"].rsplit("-", 1)[-1]
            lignes.append((dep, dims["TIME_PERIOD"], nom, val))

    if not lignes:
        raise ValueError("territoires : aucune observation")
    df = pd.DataFrame(lignes, columns=["Department", "Millesime", "Indicateur", "Valeur"])
    # Une meme cellule peut arriver en plusieurs observations (ArriveesHorsDep somme quatre
    # origines) : on somme, puis on arrondit -- jamais l'inverse.
    df = (df.groupby(["Department", "Millesime", "Indicateur"], as_index=False)["Valeur"].sum())
    df["Valeur"] = df["Valeur"].round().astype("int64")
    df = df.sort_values(["Department", "Millesime", "Indicateur"])
    _write_if_changed(sortie, df.to_csv(index=False, lineterminator="\n"), rows=len(df),
                      last=df["Millesime"].max(), label="territoires")
    if publiee:
        _write_if_changed(TERRITOIRES_STAMP, publiee + "\n",
                          label="territoires (date de publication)")


BUILDERS = [
    build_sitadel,          # SIT@DEL2 (SDES, API DiDo)
    build_locaux,           # SIT@DEL2, locaux non residentiels (meme API)
    build_locaux_territoires,  # les memes, par departement, controles par les regions
    build_logements_territoires,  # logements par departement, controles par les regions
    build_dvf,              # DVF (DGFiP) - CONDITIONNEL : ne descend le corpus que si la
                            #   source a ete republiee (voir la garde dans le builder)
    build_igedd,            # ventes anciennes IGEDD (.xls cgedd.fr)
    build_macro_core,       # confiance, taux crédit, Euribor, OAT, intentions, chômage
    build_prices,           # indices Notaires-INSEE (ancien)
    build_neuf_price,       # indice prix logements neufs
    build_revenu,           # revenu disponible par ménage (indexe l'accessibilité)
    build_ocde_prix_revenu,  # rapport prix/revenu de l'OCDE (repère de l'accessibilité)
    build_credit_volume,    # production de crédits à l'habitat (MIR)
    build_credit_demand_bls,  # demande de crédits (BLS)
    build_ecln,             # commercialisation des logements neufs
    build_ecln_nc,          # idem, brut, nouvelle construction, depuis 1995 (modèle des ventes neuves)
    build_renovation,       # activité second œuvre passée / prévue
    build_ipi_materiaux,    # production de matériaux (IPI NAF 23)
    build_territoires,      # profil INSEE des departements - CONDITIONNEL : garde par la
                            #   date de mise a jour des jeux Melodi (annuelle)
]


def _write_manifest():
    """Persist the provenance manifest (data/_manifest.json) — per file: changed?, last
    observation, short content hash, fetch timestamp; plus any per-source failures. Lets
    the app show data freshness without re-reading every CSV, and flags a stale source."""
    os.makedirs(DATA_DIR, exist_ok=True)
    manifest = {"generated_at": _now_iso(),
                "files": dict(sorted(_MANIFEST.items())),
                "failures": _FAILURES}
    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print(f"manifeste -> {MANIFEST_PATH}")


def refresh_ventes_ancien():
    """Rebuild data/ventes_ancien.csv from the freshly fetched IGEDD workbook. The app does
    this lazily on start (ensure_ventes_ancien is mtime-aware), but CI has no app run, so it
    calls this to keep the committed derived series consistent with the committed .xls.
    Imported lazily so a plain `fetch_new_sources` run needs no pandas-heavy data_manager."""
    try:
        from data_manager import DataManager
        df = DataManager.build_ventes_ancien_from_igedd()
        os.makedirs(DATA_DIR, exist_ok=True)
        df.to_csv(os.path.join(DATA_DIR, "ventes_ancien.csv"), index=False, encoding="utf-8")
        print(f"ventes_ancien -> reconstruit ({len(df)} mois)")
    except Exception as e:
        _record_failure("ventes_ancien (rebuild)", e)


def _emit_ci_annotations(total_failure):
    """Under GitHub Actions, turn per-source failures into workflow annotations so each skip
    shows up in the run's 'Annotations' column (and the notification email) WITHOUT the whole
    job going red on a single flaky or IP-blocked API. A total wipe-out is escalated to an
    error. No-op off CI (detected via the GITHUB_ACTIONS env var GitHub always sets)."""
    if not os.environ.get("GITHUB_ACTIONS"):
        return
    level = "error" if total_failure else "warning"
    for f in _FAILURES:                              # ::warning::/::error:: -> annotations
        print(f"::{level} title=Source non rafraichie::{f['source']} - {f['error']}")
    if total_failure:
        print("::error title=Refresh data sources::Toutes les sources ont echoue "
              "(panne reseau ou regression) - aucun fichier ecrit.")


def refresh_all(parallel=True, max_workers=4, rebuild_derived=True):
    """Run every builder (failure-isolated), rebuild the derived IGEDD series, and write the
    manifest. Builders are independent network I/O, so parallel execution turns the wall
    time from the sum into the max; pass parallel=False to debug one source at a time.

    Returns True unless it was a TOTAL failure (no file written at all). A partial failure —
    the common case: one API timing out or blocking the CI runner's IP — returns True so the
    caller exits 0 and CI still commits the sources that DID refresh."""
    def _run(b):
        try:
            b()
        except Exception as e:
            _record_failure(b.__name__, e)

    if parallel:
        with ThreadPoolExecutor(max_workers=max_workers) as ex:
            list(ex.map(_run, BUILDERS))
    else:
        for b in BUILDERS:
            _run(b)

    if rebuild_derived:
        refresh_ventes_ancien()
    _write_manifest()

    changed = sorted(f for f, m in _MANIFEST.items() if m.get("changed"))
    total_failure = not _MANIFEST and bool(_FAILURES)   # nothing written AND something failed
    _emit_ci_annotations(total_failure)
    if _FAILURES:
        print(f"\nTerminé avec échec(s) : {', '.join(x['source'] for x in _FAILURES)} "
              f"— les CSV précédents restent en place.")
    print(f"Sources modifiées : {len(changed)}/{len(_MANIFEST)}"
          + (f" ({', '.join(changed)})" if changed else " — rien de neuf."))
    return not total_failure


if __name__ == "__main__":
    import sys
    ok = refresh_all(parallel="--sequential" not in sys.argv)
    # Exit non-zero ONLY on a total failure (every source down). A single flaky/blocked API
    # must not fail the run — its skip is already surfaced as a manifest failure + CI warning.
    sys.exit(0 if ok else 1)
