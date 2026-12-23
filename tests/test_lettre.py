"""La lettre mensuelle : ce qu'elle contient, et ce que le script et la route refusent de faire."""
from __future__ import annotations

import datetime as dt
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RACINE), str(RACINE / "web" / "export")]
import envoyer_lettre  # noqa: E402
import lettre as L  # noqa: E402

FONCTION = RACINE / "web" / "observable" / "functions" / "api" / "lettre.js"


def test_la_lettre_se_compose_depuis_les_donnees_publiees():
    f = L.faits()
    page = L.lettre_html(f)
    assert "{{ unsubscribe }}" in page
    for interdit in ("None", "nan", "undefined", "<svg"):
        assert not re.search(rf"(?<![A-Za-z]){interdit}(?![A-Za-z])", page), interdit
    assert len(page.encode()) < 100_000, "Gmail coupe au-delà de 102 Ko"
    for nom in re.findall(r"/lettre/(\w+)\.png", page + L.confirmation_html()):
        assert (RACINE / "web" / "observable" / "assets" / "lettre" / f"{nom}.png").exists(), nom


def test_la_confirmation_porte_le_lien_de_brevo():
    assert 'href="{{ doubleoptin }}"' in L.confirmation_html()


def test_la_prevision_d_il_y_a_un_mois_ignore_les_retrosimulations(tmp_path):
    archive = tmp_path / "a.csv"
    archive.write_text("run_date,kind,target_month,predicted\n"
                       "2026-11-02,archive,2027-12-01,868000\n"
                       "2026-11-16,retro,2027-12-01,111\n"
                       "2026-12-15,archive,2027-12-01,870000\n", encoding="utf-8")
    assert L.prevision_precedente("2027-12-01", dt.date(2026, 12, 1), str(archive)) == 868000
    assert L.prevision_precedente("2028-12-01", dt.date(2026, 12, 1), str(archive)) is None


def test_sans_cle_le_script_ne_fait_rien(monkeypatch, capsys):
    monkeypatch.delenv("BREVO_API_KEY", raising=False)
    monkeypatch.setattr(envoyer_lettre, "appel", lambda *a: pytest.fail("appel réseau"))
    envoyer_lettre.main(["--brouillon"])
    assert "rien à faire" in capsys.readouterr().out


def test_le_script_prepare_un_brouillon_et_n_envoie_pas(monkeypatch):
    appels = []

    def faux(chemin, corps=None, methode=None):
        appels.append((chemin, corps))
        if chemin.startswith("/smtp/blockedContacts"):
            return {"contacts": [{"email": "parti@example.com", "senderEmail": "a@b.fr", "reason": {"code": "unsubscribedViaEmail"}},
                                 {"email": "ailleurs@example.com", "senderEmail": "autre@example.com", "reason": {"code": "unsubscribedViaEmail"}}]}
        return {"id": 7} if corps else {"campaigns": []}

    monkeypatch.setattr(envoyer_lettre, "appel", faux)
    monkeypatch.setattr(envoyer_lettre, "du_neuf", lambda jour: True)
    for cle, v in [("BREVO_LIST_ID", "3"), ("LETTRE_EXPEDITEUR", "a@b.fr"), ("LETTRE_TEST", "moi@example.com")]:
        monkeypatch.setenv(cle, v)
    envoyer_lettre.brouillon(dt.date(2027, 1, 4))
    chemins = [c for c, _ in appels]
    assert [c for c in chemins if c.startswith("/emailCampaigns")][1:] == ["/emailCampaigns", "/emailCampaigns/7/sendTest"]
    assert not any("scheduledAt" in (corps or {}) for _, corps in appels)
    assert not any("sendNow" in c for c in chemins)
    assert ("/contacts/lists/3/contacts/remove", {"emails": ["parti@example.com"]}) in appels


@pytest.mark.parametrize("statut, ecrits", [("draft", ["/emailCampaigns/7", "/emailCampaigns/7/sendTest"]),
                                            ("sent", [])])
def test_une_relance_reecrit_le_brouillon_jamais_une_lettre_partie(monkeypatch, statut, ecrits):
    jour, appels = dt.date(2027, 1, 4), []
    nom = envoyer_lettre.nom_campagne(jour)

    def faux(chemin, corps=None, methode=None):
        appels.append(chemin)
        if chemin.startswith("/emailCampaigns?"):
            return {"campaigns": [{"id": 7, "name": nom, "status": statut}]}
        return {"contacts": []} if chemin.startswith("/smtp/blockedContacts") else {}

    monkeypatch.setattr(envoyer_lettre, "appel", faux)
    monkeypatch.setattr(envoyer_lettre, "bienvenue", lambda: None)
    monkeypatch.setattr(envoyer_lettre, "du_neuf", lambda j: True)
    for cle, v in [("BREVO_LIST_ID", "3"), ("LETTRE_EXPEDITEUR", "a@b.fr"), ("LETTRE_TEST", "moi@example.com")]:
        monkeypatch.setenv(cle, v)
    envoyer_lettre.brouillon(jour)
    assert [c for c in appels if c.startswith("/emailCampaigns") and "?" not in c] == ecrits


@pytest.mark.skipif(shutil.which("node") is None, reason="Node absent")
def test_la_route_d_inscription(tmp_path):
    (tmp_path / "lettre.mjs").write_text(FONCTION.read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "t.mjs").write_text("""
import assert from "node:assert";
import {onRequest} from "./lettre.mjs";
const env = {BREVO_API_KEY: "k", BREVO_LIST_ID: "3", BREVO_TEMPLATE_ID: "5"};
const appels = [];
let bloques = [];
const gestes = [];
globalThis.fetch = async (u, o) => {
  if (String(u).includes("doubleOptin")) { appels.push(JSON.parse(o.body)); return new Response("{}", {status: 201}); }
  gestes.push(`${o.method ?? "GET"} ${new URL(u).pathname}`);
  return new Response(JSON.stringify({contacts: bloques}), {status: 200});
};
const get = async (e) => (await onRequest({request: new Request("https://x.test/api/lettre"), env: e})).json();
const post = (corps, e = env) => onRequest({env: e, request: new Request("https://x.test/api/lettre",
  {method: "POST", body: JSON.stringify(corps)})});
assert.deepEqual(await get({}), {actif: false});
assert.deepEqual(await get(env), {actif: true});
assert.equal((await post({email: "a@b.fr", _t: 5000}, {})).status, 503);
assert.equal((await post({email: "faux", _t: 5000})).status, 400);
await post({email: "a@b.fr", _t: 5000, _hp: "robot"});
await post({email: "a@b.fr", _t: 10});
assert.equal(appels.length, 0);
assert.equal((await post({email: "a@b.fr", _t: 5000})).status, 200);
// Désinscrit chez nous : le blocage est levé et l'adresse sort de la liste avant le nouvel envoi.
const bloque = (senderEmail, code) => ({email: "a@b.fr", senderEmail, reason: {code}});
const leves = () => gestes.filter((g) => g.startsWith("DELETE")).length;
bloques = [bloque("lettre" + "@" + "barometre-logement.com", "unsubscribedViaEmail")];
await post({email: "a@b.fr", _t: 5000});
assert.equal(leves(), 1);
assert.ok(gestes.includes("POST /v3/contacts/lists/3/contacts/remove"));
// Un rebond, ou le blocage d'un autre expéditeur, ne se lève pas.
for (const autre of [bloque("lettre" + "@" + "barometre-logement.com", "hardBounce"), bloque("autre@example.com", "unsubscribedViaEmail")]) {
  bloques = [autre];
  await post({email: "a@b.fr", _t: 5000});
}
assert.equal(leves(), 1);
assert.deepEqual(appels[0].includeListIds, [3]);
assert.equal(appels[0].redirectionUrl, "https://x.test/fiche?lettre=confirmee");
assert.equal(appels[0].contactPixelTrackingConsent, false);
""", encoding="utf-8")
    r = subprocess.run(["node", str(tmp_path / "t.mjs")], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr


@pytest.mark.parametrize("deja", [False, True])
def test_le_modele_de_bienvenue_se_cree_une_fois_puis_se_met_a_jour(monkeypatch, deja):
    appels = []

    def faux(chemin, corps=None, methode=None):
        appels.append((chemin, corps, methode))
        if corps is None:
            return {"templates": [{"id": 9, "name": envoyer_lettre.MODELE_BIENVENUE}] if deja else []}
        return {"id": 9}

    monkeypatch.setenv("LETTRE_EXPEDITEUR", "expediteur")
    monkeypatch.setattr(envoyer_lettre, "appel", faux)
    envoyer_lettre.bienvenue()
    chemin, corps, methode = appels[-1]
    assert (chemin, methode) == (("/smtp/templates/9", "PUT") if deja else ("/smtp/templates", None))
    assert L._insecables(L.MOT_BIENVENUE) in corps["htmlContent"] and "{{ unsubscribe }}" in corps["htmlContent"]


def test_aucune_ligne_ne_commence_par_un_signe_de_ponctuation():
    page = L._page("t", "p", '<p style="a: b">Elle a bougé : 8 % et 0,6 pt, 21,1 M m² « ici » !</p>')
    assert '<p style="a: b">Elle a bougé\u00a0: 8\u00a0% et 0,6\u00a0pt, 21,1\u00a0M\u00a0m² «\u00a0ici\u00a0»\u00a0!</p>' in page


def test_la_lettre_donne_l_autre_chemin_de_credit_comme_le_site():
    f = L.faits()
    b = dict(f["bout"], v_oat=861234.0, pct=-8.0, pct_oat=-10.0)
    f = dict(f, bout=b)
    for texte in (L.lettre_html(f), L.post_linkedin(f), L.image_linkedin_html(f)):
        assert "860\u00a0000" in texte and "si le crédit suit les taux de marché" in texte.lower()
    f = dict(f, bout=dict(b, pct_oat=-8.2))
    assert "suit les taux" not in L.post_linkedin(f)
