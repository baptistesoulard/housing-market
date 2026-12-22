// Le bloc d'inscription à la lettre mensuelle (maquette du 2026-12-22). Masqué tant que
// /api/lettre ne se dit pas configurée : en préversion ou sans Brevo, rien ne s'affiche.
import {picto} from "./pictos.js";

const MARCHES = ["ancien", "neuf", "credit", "locaux", "renovation"];

export function blocLettre() {
  const bloc = document.createElement("section");
  bloc.className = "hm-lettre";
  bloc.hidden = true;
  bloc.innerHTML = `
    <div class="hm-lettre-pictos"></div>
    <p class="hm-lettre-titre">Le logement, une fois par mois</p>
    <p>Ce qui a bougé dans l'ancien, le neuf et le crédit, et où va la prévision. Une minute de lecture, gratuite.</p>
    <form novalidate>
      <input type="email" name="email" required maxlength="200" autocomplete="email"
             placeholder="Votre adresse e-mail" aria-label="Votre adresse e-mail">
      <input class="hm-pot" type="text" name="_hp" tabindex="-1" autocomplete="off" aria-hidden="true">
      <button type="submit" class="hm-btn hm-btn--primary">Recevoir la lettre</button>
    </form>
    <p class="hm-lettre-etat" role="status"></p>
    <p class="hm-lettre-note">Votre adresse ne sert qu'à envoyer cette lettre, via Brevo. Aucun suivi
      individuel des ouvertures ni des clics. Désinscription en un clic.
      <a href="/mentions-legales">Mentions légales</a></p>`;
  for (const cle of MARCHES) bloc.querySelector(".hm-lettre-pictos").append(picto(cle, {taille: 48}));

  const form = bloc.querySelector("form");
  const etat = bloc.querySelector(".hm-lettre-etat");
  const depuis = Date.now();

  if (new URLSearchParams(location.search).get("lettre") === "confirmee") {
    bloc.querySelector(".hm-lettre-titre").textContent = "C'est confirmé.";
    bloc.querySelector("p:not(.hm-lettre-titre)").textContent =
      "La prochaine lettre arrivera au début du mois.";
    form.remove();
    bloc.hidden = false;
    return bloc;
  }

  fetch("/api/lettre").then((r) => r.ok ? r.json() : null)
    .then((d) => { bloc.hidden = !d?.actif; })
    .catch(() => {});

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const champ = form.elements.email;
    if (!champ.value || !champ.checkValidity()) {
      etat.textContent = "Cette adresse e-mail semble incomplète.";
      champ.focus();
      return;
    }
    const bouton = form.querySelector("button");
    bouton.disabled = true;
    etat.textContent = "Envoi…";
    let ok = false;
    try {
      const r = await fetch("/api/lettre", {
        method: "POST",
        headers: {"content-type": "application/json"},
        body: JSON.stringify({email: champ.value, _hp: form.elements._hp.value, _t: Date.now() - depuis}),
      });
      ok = r.ok;
    } catch {}
    if (ok) {
      form.remove();
      etat.textContent = "Encore un clic : un e-mail vient de partir à votre adresse. Cliquez sur son lien pour confirmer.";
    } else {
      bouton.disabled = false;
      etat.textContent = "L'envoi n'a pas abouti. Réessayez dans un moment.";
    }
  });
  return bloc;
}
