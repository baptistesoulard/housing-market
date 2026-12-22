/**
 * /api/lettre — inscription à la lettre mensuelle (double confirmation chez Brevo).
 *
 * GET  → {actif} : le bloc d'inscription du site reste masqué tant que la route n'est pas
 *        configurée. Aucun rebuild à faire le jour où les variables sont posées.
 * POST → {email, _hp, _t} : Brevo envoie l'e-mail de confirmation ; l'adresse n'entre dans
 *        la liste qu'après le clic. Rien n'est gardé ici.
 *
 * Variables attendues (Cloudflare Pages → Settings → Environment variables) :
 *   BREVO_API_KEY      (secret)  clé API Brevo
 *   BREVO_LIST_ID                numéro de la liste d'abonnés
 *   BREVO_TEMPLATE_ID            numéro du modèle de confirmation (tag « optin »)
 */

const DELAI_MINIMAL_MS = 2000;

const json = (data, status = 200) =>
  new Response(JSON.stringify(data), {
    status,
    headers: {"content-type": "application/json; charset=utf-8", "cache-control": "no-store"},
  });

const actif = (env) => Boolean(env.BREVO_API_KEY && Number(env.BREVO_LIST_ID) && Number(env.BREVO_TEMPLATE_ID));

/** Validation d'adresse volontairement large : la confirmation est le vrai juge. */
const emailPlausible = (v) => /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(v);

export async function onRequest({request, env}) {
  if (request.method === "GET") return json({actif: actif(env)});
  if (request.method !== "POST") return json({ok: false, error: "methode"}, 405);
  if (!actif(env)) return json({ok: false, error: "config"}, 503);

  let corps;
  try {
    corps = await request.json();
  } catch {
    return json({ok: false, error: "format"}, 400);
  }

  // Pot de miel et délai, comme le formulaire de contact : un robot croit avoir réussi.
  if (String(corps?._hp ?? "").trim() || !(Number(corps?._t) >= DELAI_MINIMAL_MS)) return json({ok: true});

  const email = typeof corps.email === "string" ? corps.email.trim().slice(0, 200) : "";
  if (!emailPlausible(email)) return json({ok: false, error: "champs"}, 400);

  const envoi = await fetch("https://api.brevo.com/v3/contacts/doubleOptinConfirmation", {
    method: "POST",
    headers: {"api-key": env.BREVO_API_KEY, "content-type": "application/json"},
    body: JSON.stringify({
      email,
      includeListIds: [Number(env.BREVO_LIST_ID)],
      templateId: Number(env.BREVO_TEMPLATE_ID),
      redirectionUrl: `${new URL(request.url).origin}/fiche?lettre=confirmee`,
      // Aucun suivi individuel des ouvertures ni des clics (mentions légales).
      contactPixelTrackingConsent: false,
    }),
  });

  if (!envoi.ok) {
    console.error("brevo", envoi.status, await envoi.text());
    return json({ok: false, error: "envoi"}, 502);
  }
  return json({ok: true});
}
