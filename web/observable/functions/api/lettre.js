/**
 * /api/lettre — inscription à la lettre mensuelle (double confirmation chez Brevo).
 *
 * GET  → {actif} : le bloc d'inscription du site reste masqué tant que la route n'est pas
 *        configurée. Aucun rebuild à faire le jour où les variables sont posées.
 * POST → {email, _hp, _t} : Brevo envoie l'e-mail de confirmation ; l'adresse n'entre dans
 *        la liste qu'après le clic. Rien n'est gardé ici.
 *
 * Un désinscrit qui revient : Brevo bloque alors son e-mail de confirmation. La route lève ce
 * blocage (la désinscription seulement, et pour nos expéditeurs seulement) et le retire de la
 * liste : il n'y rentre qu'avec le clic.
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

const BREVO = "https://api.brevo.com/v3";
/** Le domaine de nos expéditeurs : le compte Brevo sert aussi un autre site. */
const NOTRE_DOMAINE = "@barometre-logement.com";

/**
 * Lève le blocage laissé par une désinscription. Rien n'est touché si l'adresse est bloquée pour
 * une autre raison (rebond, plainte) ou par un autre expéditeur que les nôtres.
 */
async function rouvrir(email, env) {
  const entetes = {"api-key": env.BREVO_API_KEY, "content-type": "application/json"};
  const r = await fetch(`${BREVO}/smtp/blockedContacts?limit=100&sort=desc`, {headers: entetes});
  if (!r.ok) return;
  const siens = ((await r.json()).contacts ?? []).filter((c) => c.email?.toLowerCase() === email.toLowerCase());
  const leNotre = (c) => c.senderEmail?.endsWith(NOTRE_DOMAINE) && c.reason?.code?.startsWith("unsubscribed");
  if (!siens.length || !siens.every(leNotre)) return;
  await fetch(`${BREVO}/contacts/lists/${Number(env.BREVO_LIST_ID)}/contacts/remove`,
    {method: "POST", headers: entetes, body: JSON.stringify({emails: [email]})});
  await fetch(`${BREVO}/smtp/blockedContacts/${encodeURIComponent(email)}`, {method: "DELETE", headers: entetes});
}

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

  // Sans cette réponse, l'inscription continue : la levée est un rattrapage, pas une condition.
  await rouvrir(email, env).catch((e) => console.error("brevo, reouverture", e));

  const envoi = await fetch(`${BREVO}/contacts/doubleOptinConfirmation`, {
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
