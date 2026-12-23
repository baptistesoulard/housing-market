// La recherche de département, partagée par l'accueil et la carte : une saisie libre plutôt
// qu'une liste déroulante (on tape « Rhône » ou « 69 », les suggestions du navigateur font le
// reste ; une liste s'ouvrait sur « 01 — Ain », et son bouton invitait tout le monde dans l'Ain).
import {html} from "npm:htl";
import * as Inputs from "npm:@observablehq/inputs";

const sansAccent = (s) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase()
  .replace(/[-'’]/g, " ").replace(/\s+/g, " ").trim();
const libelle = (d) => `${d.code} — ${d.nom}`;

export function trouverDep(deps, saisie) {
  const s = sansAccent(saisie || "");
  if (!s) return null;
  const exact = deps.find((d) => sansAccent(libelle(d)) === s
    || d.code.toLowerCase() === s || sansAccent(d.nom) === s);
  if (exact) return exact;
  const debut = deps.filter((d) => sansAccent(d.nom).startsWith(s));
  return s.length >= 3 && debut.length === 1 ? debut[0] : null;
}

/** Le champ et son bouton. Le bouton et la touche Entrée font la même chose ; une saisie
 *  incomprise ramène au champ. */
export function rechercheDepartement(deps) {
  const champ = Inputs.text({label: "Votre département", placeholder: "Rhône, 69, Gironde…",
    datalist: deps.map(libelle), autocomplete: "off", width: 420});
  const etat = html`<p class="hm-dep-etat" role="status"></p>`;
  const ouvrir = () => {
    const saisie = champ.querySelector("input"), d = trouverDep(deps, saisie.value);
    if (d) location.href = `/departement/${d.code}`;
    else {
      etat.textContent = saisie.value.trim() ? "Aucun département ne correspond. Essayez un numéro (74) ou un nom entier." : "";
      saisie.focus();
    }
  };
  champ.addEventListener("input", () => { etat.textContent = ""; });
  champ.addEventListener("keydown", (e) => {
    if (e.key !== "Enter") return;
    e.preventDefault();
    ouvrir();
  });
  return html`<div class="hm-dep-ligne">${champ}<button type="button" class="hm-dep-bouton"
    onclick=${ouvrir}>Voir la fiche</button>${etat}</div>`;
}
