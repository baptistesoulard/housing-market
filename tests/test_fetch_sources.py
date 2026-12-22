"""Alignment tests for fetch_new_sources (no network access).

Guards the contract between the acquisition script and data_manager: every macro-core
series the script writes must land in the exact file and column data_manager reads.
A drift here would silently leave a chart NaN, so it is locked by tests.
"""
import io
import os
import sys
import time
import tempfile

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pandas as pd
import pytest

import data_manager as dmod
import fetch_new_sources as fns


class _Compteur:
    """Compte les téléchargements tentés. Une sentinelle qui LÈVE ne conviendrait pas :
    `build_dvf` attrape toute exception par fichier — un département peut légitimement
    manquer une année — donc l'exception serait avalée et ne prouverait rien."""

    def __init__(self):
        self.appels = 0

    def __call__(self, *_a, **_k):
        self.appels += 1
        raise OSError("reseau coupe pendant le test")


def test_macro_core_files_match_data_manager_paths():
    expected = {
        "Insee_Confiance_Menages": dmod.INSEE_CONFIANCE_CSV,
        "Credit_Logement_Taux_Interet": dmod.TAUX_CREDIT_CSV,
        "Euribor_3M": dmod.EURIBOR_3M_CSV,
        "OAT_10ans": dmod.OAT_10ANS_CSV,
        "Intentions_Achat_Logement": dmod.INTENTIONS_LOGEMENT_CSV,
        "Taux_Chomage_BIT": dmod.CHOMAGE_BIT_CSV,
    }
    produced = {col: fname for fname, col, _kind, _code in fns.MACRO_CORE_SERIES}
    assert set(produced) == set(expected)
    for col, path in expected.items():
        assert produced[col] == os.path.basename(path), (
            f"{col}: le script écrit '{produced[col]}' mais data_manager lit "
            f"'{os.path.basename(path)}'")


def test_macro_core_columns_are_consumed_by_data_manager():
    consumed = {col for _path, col in dmod._MACRO_REQUIRED + dmod._MACRO_OPTIONAL}
    for _fname, col, _kind, _code in fns.MACRO_CORE_SERIES:
        assert col in consumed, f"colonne '{col}' produite mais jamais lue par data_manager"


def test_macro_core_series_codes_are_wellformed():
    for _fname, _col, kind, code in fns.MACRO_CORE_SERIES:
        assert kind in ("bdm", "ecb")
        if kind == "bdm":
            assert code.isdigit() and len(code) == 9, f"idbank BDM invalide : {code!r}"
        else:
            dataset, key = code.split("/", 1)
            assert dataset in ("MIR", "FM", "IRS") and key, f"clé ECB invalide : {code!r}"


def test_write_if_changed_is_hash_guarded_and_atomic():
    """An identical payload must NOT rewrite the file (mtime preserved -> app cache kept);
    a different payload rewrites atomically, leaving no .tmp behind."""
    d = tempfile.mkdtemp()
    p = os.path.join(d, "x.csv")

    assert fns._write_if_changed(p, "a,b\n1,2\n") is True          # first write
    mtime = os.path.getmtime(p)
    time.sleep(0.02)
    assert fns._write_if_changed(p, "a,b\n1,2\n") is False         # identical -> skip
    assert os.path.getmtime(p) == mtime, "un contenu identique ne doit pas toucher le mtime"
    assert fns._write_if_changed(p, "a,b\n3,4\n") is True          # changed -> rewrite
    assert not os.path.exists(p + ".tmp"), "le fichier temporaire ne doit pas subsister"
    assert fns._MANIFEST["x.csv"]["status"] == "ok"                # outcome recorded


def test_write_if_changed_handles_bytes():
    d = tempfile.mkdtemp()
    p = os.path.join(d, "b.bin")
    assert fns._write_if_changed(p, b"\xd0\xcf\x11\xe0") is True
    assert fns._write_if_changed(p, b"\xd0\xcf\x11\xe0") is False
    with open(p, "rb") as f:
        assert f.read() == b"\xd0\xcf\x11\xe0"


def test_read_url_retries_then_succeeds(monkeypatch):
    """A couple of transient failures must be retried, not fatal (backoff neutralised)."""
    calls = {"n": 0}

    def flaky(_req, timeout=None, context=None):
        calls["n"] += 1
        if calls["n"] < 3:
            raise OSError("connection reset")

        class _Resp:
            def read(self):
                return b"OK"
        return _Resp()

    monkeypatch.setattr(fns.urllib.request, "urlopen", flaky)
    monkeypatch.setattr(fns.time, "sleep", lambda *_a, **_k: None)
    assert fns._read_url("https://example.test", tries=3) == b"OK"
    assert calls["n"] == 3


def test_revenu_par_habitant_interpole_la_population_au_milieu_du_trimestre():
    """RDB trimestriel (M€) ÷ population au 1er janvier interpolée au milieu du trimestre,
    reportée à plat après le dernier 1er janvier ; rien avant le premier."""
    pd = fns.pd
    rdb = pd.Series({pd.Timestamp("2014-10-01"): 1.0, pd.Timestamp("2015-01-01"): 1000.0,
                     pd.Timestamp("2016-04-01"): 1100.0})
    pop = pd.Series({pd.Timestamp("2015-01-01"): 60e6, pd.Timestamp("2016-01-01"): 61e6})
    out = fns._revenu_par_habitant(rdb, pop)
    assert list(out.index) == [pd.Timestamp("2015-01-01"), pd.Timestamp("2016-04-01")]
    p1 = 60e6 + 1e6 * 45 / 365                      # 15 février 2015
    assert out.loc["2015-01-01", "Population"] == round(p1)
    assert out.loc["2015-01-01", "Revenu_Par_Habitant"] == round(1000 * 4e6 / p1)
    assert out.loc["2016-04-01", "Population"] == 61_000_000      # à plat
    assert out.loc["2016-04-01", "Revenu_Par_Habitant"] == round(1100 * 4e6 / 61e6)


def _xlsx_minimal(lignes):
    """Un .xlsx de deux feuilles écrit à la main (chaînes partagées, cellules numériques,
    une cellule vide au milieu) : de quoi éprouver `_lire_xlsx` sans openpyxl."""
    import zipfile as zf, io as _io
    chaines, xml_lignes = [], []
    for i, ligne in enumerate(lignes, 1):
        cells = []
        for j, v in enumerate(ligne):
            ref = (chr(65 + j) if j < 26 else "A" + chr(65 + j - 26)) + str(i)
            if v is None:
                continue
            if isinstance(v, str):
                chaines.append(v)
                cells.append(f'<c r="{ref}" t="s"><v>{len(chaines) - 1}</v></c>')
            else:
                cells.append(f'<c r="{ref}"><v>{v}</v></c>')
        xml_lignes.append(f'<row r="{i}">{"".join(cells)}</row>')
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    buf = _io.BytesIO()
    with zf.ZipFile(buf, "w") as z:
        z.writestr("xl/sharedStrings.xml", f'<sst {ns}>' + "".join(
            f"<si><t>{c}</t></si>" for c in chaines) + "</sst>")
        z.writestr("xl/worksheets/sheet1.xml",
                   f'<worksheet {ns}><sheetData>{"".join(xml_lignes)}</sheetData></worksheet>')
        z.writestr("xl/worksheets/sheet2.xml",
                   f'<worksheet {ns}><sheetData><row r="1"><c r="A1" t="s"><v>0</v></c></row>'
                   '</sheetData></worksheet>')
    return buf.getvalue()


def test_lire_xlsx_respecte_les_colonnes_et_les_cellules_vides():
    raw = _xlsx_minimal([["Indicateur", "2014", "2015"], ["Nombre de ménages", None, 1.5]])
    lignes = fns._lire_xlsx(raw)
    assert lignes[0] == ["Indicateur", "2014", "2015"]
    assert lignes[1] == ["Nombre de ménages", "", "1.5"]


def test_menages_par_habitant_chaine_les_evolutions_et_se_base_en_2015():
    """Ménages +1 %/an, population +0,5 %/an : le ratio ménages/habitant croît de
    1,01/1,005 par an, vaut 100 en 2015 (1er juillet), et se lit par libellé."""
    s = fns._menages_par_habitant(_tableau_menages())
    pd = fns.pd
    assert s.loc[pd.Timestamp(2015, 7, 1)] == pytest.approx(100)
    assert s.loc[pd.Timestamp(2016, 7, 1)] == pytest.approx(100 * 1.01 / 1.005)
    assert s.loc[pd.Timestamp(2014, 7, 1)] == pytest.approx(100 * 1.005 / 1.01)


def _tableau_menages():
    """Tableau des évolutions sur 12 années (2007-2018, la dernière provisoire) : la
    lecture exige au moins dix ans ; une ligne étrangère s'intercale."""
    annees = [str(a) for a in range(2007, 2018)] + ["2018 (p)"]
    return [["Indicateur"] + annees,
            ["Population moyenne"] + ["0.5"] * 12,
            ["Autre ligne"] + ["9"] * 12,
            ["Nombre de ménages"] + ["1"] * 12]


def test_revenu_par_menage_divise_par_les_menages_et_se_base_en_2015():
    pd = fns.pd
    trimestres = pd.date_range("2015-01-01", "2016-10-01", freq="QS")
    rdb = pd.Series(1000.0, index=trimestres)
    pop = pd.Series({pd.Timestamp("2015-01-01"): 60e6, pd.Timestamp("2016-01-01"): 60e6,
                     pd.Timestamp("2017-01-01"): 60e6})
    mh = pd.Series({pd.Timestamp(2014, 7, 1): 100.0, pd.Timestamp(2016, 1, 1): 100.0,
                    pd.Timestamp(2016, 7, 1): 110.0})
    df = fns._revenu_par_menage(rdb, pop, mh)
    assert df.loc["2015-01-01":"2015-10-01", "Revenu_Menage_Indice"].mean() == pytest.approx(100, abs=0.01)
    # Au-delà du dernier point (1er juillet 2016), ménages à plat à 110 : revenu ÷ 1,1.
    assert df.loc["2016-10-01", "Revenu_Menage_Indice"] == pytest.approx(100 / 1.1, abs=0.01)


def test_builders_registry_covers_every_source():
    """The parallel runner iterates BUILDERS — it must list all ten acquisition builders.

    `build_dvf` joined on 2026-09-03. It had been left out because DVF is republished
    twice a year and a weekly ~500 MB download would be absurd — with the side effect
    that it never ran automatically at all. It is now guarded by a publication-date probe
    (see `_dvf_publication`), which is what makes it cheap enough to belong here."""
    names = {b.__name__ for b in fns.BUILDERS}
    assert names == {
        "build_sitadel", "build_locaux", "build_locaux_territoires",
        "build_logements_territoires", "build_dvf", "build_igedd", "build_macro_core",
        "build_prices",
        "build_neuf_price", "build_revenu", "build_ocde_prix_revenu",
        "build_credit_volume", "build_credit_demand_bls",
        "build_ecln", "build_ecln_nc", "build_renovation", "build_territoires",
        "build_ipi_materiaux",
    }


# --- La garde de publication de DVF ----------------------------------------------------
# C'est elle qui décide si le job hebdomadaire télécharge un demi-giga ou rend la main en
# deux secondes. Les deux sens sont testés : sauter quand rien n'a bougé, ET redescendre
# le corpus dès qu'on n'est pas SÛR du contraire.

def _dvf_sans_reseau(monkeypatch, publiee, *, stamp, tmpdir):
    """Neutralise le réseau : années/départements figés, `Last-Modified` contrôlé."""
    monkeypatch.setattr(fns, "_dvf_annees", lambda: ["2024", "2025"])
    monkeypatch.setattr(fns, "_dvf_departements", lambda: ["01", "02"])
    monkeypatch.setattr(fns, "_last_modified", lambda _url, **_kw: publiee)
    monkeypatch.setattr(fns, "_dgfip_complements", lambda _a: [])
    monkeypatch.setattr(fns, "OUT_DIR", tmpdir)
    monkeypatch.setattr(fns, "DVF_STAMP", os.path.join(tmpdir, "dvf-recent.lastmod.txt"))
    open(os.path.join(tmpdir, "dvf-recent.csv"), "w").close()   # l'agrégat existe déjà
    if stamp is not None:
        with open(os.path.join(tmpdir, "dvf-recent.lastmod.txt"), "w") as f:
            f.write(stamp + "\n")


def test_dvf_saute_le_telechargement_quand_la_source_n_a_pas_bouge(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        _dvf_sans_reseau(monkeypatch, "Mon, 18 May 2026 13:14:11 GMT",
                         stamp="2026-05-18T13:14:11Z", tmpdir=tmp)
        reseau = _Compteur()
        monkeypatch.setattr(fns, "_read_url", reseau)
        fns.build_dvf()
        assert reseau.appels == 0, "la garde a laisse passer un telechargement inutile"


def test_dvf_retelecharge_quand_la_source_a_ete_republiee(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        _dvf_sans_reseau(monkeypatch, "Tue, 03 Nov 2026 08:00:00 GMT",
                         stamp="2026-05-18T13:14:11Z", tmpdir=tmp)
        reseau = _Compteur()
        monkeypatch.setattr(fns, "_read_url", reseau)
        with pytest.raises(ValueError):          # le reseau est coupe : aucune vente
            fns.build_dvf()
        assert reseau.appels > 0, "une republication doit relancer le telechargement"


def test_dvf_retelecharge_quand_la_date_de_publication_est_inconnue(monkeypatch):
    """`Last-Modified` absent = « je ne sais pas », donc on descend. Ne jamais inverser :
    sauter par defaut ferait rater une publication en silence, deux fois par an."""
    with tempfile.TemporaryDirectory() as tmp:
        _dvf_sans_reseau(monkeypatch, None, stamp="2026-05-18T13:14:11Z", tmpdir=tmp)
        reseau = _Compteur()
        monkeypatch.setattr(fns, "_read_url", reseau)
        with pytest.raises(ValueError):
            fns.build_dvf()
        assert reseau.appels > 0, "sans date de publication, on doit retelecharger"


def test_les_dates_http_sont_comparees_en_chronologie_pas_en_texte(monkeypatch):
    """« Mon, 18 May 2026 » est APRÈS « Tue, 02 Jun 2025 » dans l'ordre lexicographique,
    et avant dans l'ordre du temps. Trier ces en-têtes comme du texte ferait manquer une
    republication — le défaut ne se verrait que le jour où elle arrive."""
    entetes = iter(["Tue, 02 Jun 2025 10:00:00 GMT", "Mon, 18 May 2026 13:14:11 GMT"])
    monkeypatch.setattr(fns, "_last_modified", lambda _url, **_kw: next(entetes))
    assert fns._dvf_publication(["2024", "2025"], ["01"]) == "2026-05-18T13:14:11Z"


# --- Le complément DGFiP : les semestres que geo-dvf n'a pas encore repris -------------
# Constaté le 2026-12-06 : la DGFiP avait publié 2026-S1 le 12 octobre, geo-dvf s'arrêtait
# à fin 2025. Sans complément, les 97 pages départementales avaient un an de retard.

def test_le_complement_ne_retient_que_les_annees_posterieures_a_geo_dvf():
    ressources = [
        {"url": "https://static.data.gouv.fr/r/x/valeursfoncieres-2026-s1.txt.zip",
         "last_modified": "2026-10-12T17:16:48"},
        {"url": "https://static.data.gouv.fr/r/x/valeursfoncieres-2025.txt.zip"},
        {"url": "https://static.data.gouv.fr/r/x/notice-descriptive.pdf"},
    ]
    c = fns._dgfip_complements("2025", ressources)
    assert [r["annee"] for r in c] == [2026]
    assert c[0]["maj"] == "2026-10-12T17:16:48"
    assert fns._dgfip_complements("2026", ressources) == [], \
        "quand geo-dvf rattrape, le complément disparaît"


def _brut_dgfip(n, date="15/02/2026", dep="12"):
    """Un fichier brut DGFiP fabriqué : n ventes d'une maison, zippé comme sur data.gouv."""
    import zipfile
    lignes = ["|".join(["Identifiant de document", *fns.DGFIP_COLS])]
    for i in range(n):
        lignes.append("|".join(["", f"{i:06d}", date, "Vente", f"{200000 + i * 100},00",
                                dep, f"{i:03d}", "Maison", "100"]))
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w") as z:
        z.writestr("ValeursFoncieres-2026-S1.txt", "\n".join(lignes))
    return tampon.getvalue()


def test_le_brut_dgfip_zippe_se_lit_et_se_nettoie():
    propre = fns._dgfip_lire(_brut_dgfip(20), deps=["12"])
    assert len(propre) == 20 and set(propre["departement"]) == {"12"}
    assert fns._dgfip_lire(_brut_dgfip(40, dep="57"), deps=["12"]).empty, \
        "un département hors du périmètre ne doit pas entrer"


def test_un_trimestre_creux_du_complement_est_ecarte():
    """Un millésime peut ne porter qu'une poignée de ventes de sa période la plus récente :
    publier ce trimestre ferait un prix médian fantôme sur toutes les pages."""
    def ventes(n, jour):
        return pd.DataFrame({"date": pd.to_datetime([jour] * n)})
    reference = pd.concat([ventes(1000, "2025-02-01"), ventes(1000, "2025-05-01")])
    complement = pd.concat([ventes(950, "2026-02-01"), ventes(80, "2026-05-01")])
    garde = fns._trimestres_complets(complement, reference)
    assert set(garde["date"].dt.to_period("Q").astype(str)) == {"2026Q1"}


def test_une_publication_dgfip_relance_la_collecte(monkeypatch):
    """geo-dvf inchangé, mais un semestre DGFiP nouveau : la garde doit laisser passer."""
    with tempfile.TemporaryDirectory() as tmp:
        _dvf_sans_reseau(monkeypatch, "Mon, 18 May 2026 13:14:11 GMT",
                         stamp="2026-05-18T13:14:11Z", tmpdir=tmp)
        monkeypatch.setattr(fns, "_dgfip_complements", lambda _a: [
            {"annee": 2026, "url": "https://x.test/valeursfoncieres-2026-s1.txt.zip",
             "maj": "2026-10-12T17:16:48"}])
        reseau = _Compteur()
        monkeypatch.setattr(fns, "_read_url", reseau)
        with pytest.raises(ValueError):
            fns.build_dvf()
        assert reseau.appels > 0, "une publication DGFiP doit relancer le téléchargement"


# --- La garde de publication des territoires (INSEE, Melodi) -------------------------
# Même logique que DVF, avec une source qui ne date pas ses fichiers (pas de Last-Modified
# sur insee.fr) : la date vient du champ `modified` du catalogue Melodi des jeux témoins.

def _territoires_sans_reseau(monkeypatch, modifie, *, stamp, tmpdir):
    monkeypatch.setattr(fns, "_melodi_modified", lambda _ds: modifie)
    monkeypatch.setattr(fns, "OUT_DIR", tmpdir)
    monkeypatch.setattr(fns, "TERRITOIRES_STAMP", os.path.join(tmpdir, "territoires.lastmod.txt"))
    open(os.path.join(tmpdir, "territoires-insee.csv"), "w").close()
    if stamp is not None:
        with open(os.path.join(tmpdir, "territoires.lastmod.txt"), "w") as f:
            f.write(stamp + "\n")


def test_territoires_saute_la_collecte_quand_les_jeux_n_ont_pas_bouge(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        _territoires_sans_reseau(monkeypatch, "2026-08-06T13:34:40Z",
                                 stamp="2026-08-06T13:34:40Z", tmpdir=tmp)
        reseau = _Compteur()
        monkeypatch.setattr(fns, "_read_url", reseau)
        fns.build_territoires()
        assert reseau.appels == 0, "la garde a laisse passer une collecte inutile"


def test_territoires_recollecte_quand_un_jeu_a_ete_mis_a_jour(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        _territoires_sans_reseau(monkeypatch, "2027-06-30T09:00:00Z",
                                 stamp="2026-08-06T13:34:40Z", tmpdir=tmp)
        reseau = _Compteur()
        monkeypatch.setattr(fns, "_read_url", reseau)
        with pytest.raises(Exception):           # le reseau est coupe : rien a ecrire
            fns.build_territoires()
        assert reseau.appels > 0, "une mise a jour doit relancer la collecte"


def test_territoires_recollecte_quand_la_date_est_inconnue(monkeypatch):
    """Catalogue muet = « je ne sais pas » = on collecte. Ne jamais inverser ce defaut."""
    with tempfile.TemporaryDirectory() as tmp:
        _territoires_sans_reseau(monkeypatch, None, stamp="2026-08-06T13:34:40Z", tmpdir=tmp)
        reseau = _Compteur()
        monkeypatch.setattr(fns, "_read_url", reseau)
        with pytest.raises(Exception):
            fns.build_territoires()
        assert reseau.appels > 0


def test_la_date_de_publication_des_territoires_est_la_plus_recente_des_jeux(monkeypatch):
    """Trois jeux temoins ; c'est le plus recemment mis a jour qui date la publication, et
    un seul jeu muet suffit a rendre None (donc a collecter)."""
    dates = {"DS_RP_TD_LOGEMENT_AGE_PRINC": "2026-06-25T12:05:07Z",
             "DS_RP_SERIE_HISTORIQUE": "2026-06-25T12:00:07Z",
             "DS_FILOSOFI_CC": "2026-08-06T13:34:40Z"}
    monkeypatch.setattr(fns, "_melodi_modified", lambda ds: dates[ds])
    assert fns._territoires_publication() == "2026-08-06T13:34:40Z"
    dates["DS_FILOSOFI_CC"] = None
    assert fns._territoires_publication() is None
