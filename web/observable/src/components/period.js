// Filtre de période GLOBAL — la frise à deux poignées.
//
// Miroir du curseur « Période (années) » de la barre latérale Streamlit : un seul
// contrôle pour toutes les pages, au lieu des deux listes déroulantes qui vivaient
// auparavant dans chaque page.
//
// Deux particularités par rapport à Streamlit, qui tiennent au support :
//
// 1. Le site est un ensemble de pages HTML distinctes : naviguer d'un onglet à l'autre
//    RECHARGE la page. La position de la frise est donc persistée dans localStorage et
//    relue au montage — c'est ce qui donne l'illusion d'un contrôle unique qui suit
//    l'utilisateur d'un onglet à l'autre, comme la barre latérale Streamlit qui, elle,
//    survit aux changements d'onglet sans rien faire.
// 2. Une seule frise par page, montée dans son emplacement (voir periodFilter).
//
// Comme les listes déroulantes qu'il remplace, ce filtre ne rogne que l'AFFICHAGE :
// cumuls glissants et moyennes mobiles restent calculés en amont, côté Python, sur
// l'historique complet — exactement comme `app.py` qui filtre APRÈS avoir calculé.
import {html} from "npm:htl";

const STORE_KEY = "hm.period.v1";
const THUMB = 14; // diamètre de la poignée, en px (doit suivre le CSS de la config)

// --- Persistance inter-pages -------------------------------------------------------
function readStored(min, max, defaut = [min, max]) {
  try {
    const raw = JSON.parse(localStorage.getItem(STORE_KEY));
    if (Array.isArray(raw) && raw.length === 2) {
      const clamp = (v) => Math.max(min, Math.min(max, Math.round(+v)));
      const [a, b] = [clamp(raw[0]), clamp(raw[1])];
      if (Number.isFinite(a) && Number.isFinite(b)) return [Math.min(a, b), Math.max(a, b)];
    }
  } catch (e) {
    // localStorage indisponible (navigation privée, cookies bloqués) ou valeur illisible :
    // on retombe simplement sur la plage par défaut, comme au premier chargement.
  }
  return defaut;
}

function writeStored(value) {
  try {
    localStorage.setItem(STORE_KEY, JSON.stringify(value));
  } catch (e) {
    // Écriture impossible : le filtre reste utilisable, il ne survit juste pas au
    // changement de page. Pas de quoi casser la page.
  }
}

// --- Le contrôle lui-même ----------------------------------------------------------
// Deux `<input type="range">` superposés (poignée basse / poignée haute) au-dessus d'un
// rail commun. Seules les poignées reçoivent les clics (`pointer-events` dans le CSS),
// si bien que les deux curseurs cohabitent sans se voler les événements.
export function periodInput({min, max, value = [min, max], label = "Période (années)",
                             note = null, presets = null} = {}) {
  const lo = html`<input type="range" min=${min} max=${max} step="1" value=${value[0]}
                         aria-label="Première année">`;
  const hi = html`<input type="range" min=${min} max=${max} step="1" value=${value[1]}
                         aria-label="Dernière année">`;
  const loTxt = html`<span class="hm-period-val"></span>`;
  const hiTxt = html`<span class="hm-period-val"></span>`;
  const fill = html`<div class="hm-period-fill"></div>`;
  // Raccourcis (« 5 ans », « 10 ans », « Depuis 2003 ») : chacun pose [max − n + 1, max],
  // n = null pour toute la période. Le bouton actif suit la position des poignées.
  const boutons = (presets ?? []).map(([texte, n]) => {
    const b = html`<button type="button" aria-pressed="false">${texte}</button>`;
    b.dataset.debut = n == null ? min : Math.max(min, max - n + 1);
    b.addEventListener("click", () => {
      lo.value = b.dataset.debut;
      hi.value = max;
      refresh();
      node.dispatchEvent(new Event("input", {bubbles: true}));
    });
    return b;
  });
  // Avec raccourcis, la frise est une BARRE (maquette du 2026-12-14) : « Période », les
  // raccourcis, puis première année, rail, dernière année sur une seule ligne.
  const node = boutons.length
    ? html`<div class="hm-period hm-period--barre">
    <span class="hm-period-label">Période</span>
    <div class="hm-period-presets">${boutons}</div>
    <div class="hm-period-ligne">${loTxt}<div class="hm-period-track"><div class="hm-period-rail"></div>${fill}${lo}${hi}</div>${hiTxt}</div>
  </div>`
    : html`<div class="hm-period">
    <div class="hm-period-label">${label}</div>
    <div class="hm-period-values">${loTxt}${hiTxt}</div>
    <div class="hm-period-track"><div class="hm-period-rail"></div>${fill}${lo}${hi}</div>
    <div class="hm-period-bounds"><span>${min}</span><span>${max}</span></div>
    ${note ? html`<div class="hm-period-note">${note}</div>` : ""}
  </div>`;

  const pct = (v) => (max === min ? 0 : ((v - min) / (max - min)) * 100);
  // Le centre d'une poignée ne parcourt pas toute la largeur du rail : il va de
  // THUMB/2 à (largeur − THUMB/2). Sans cette correction, l'étiquette décrocherait de
  // la poignée aux deux extrémités.
  const atThumb = (p) => `calc(${p}% + ${(0.5 - p / 100) * THUMB}px)`;

  function refresh(source) {
    let a = +lo.value, b = +hi.value;
    if (a > b) {                       // les poignées ne se croisent pas : elles poussent
      if (source === hi) lo.value = a = b;
      else hi.value = b = a;
    }
    const [pa, pb] = [pct(a), pct(b)];
    fill.style.left = `${pa}%`;
    fill.style.width = `${pb - pa}%`;
    loTxt.textContent = a;
    hiTxt.textContent = b;
    loTxt.style.left = atThumb(pa);
    hiTxt.style.left = atThumb(pb);
    // Poignées superposées (typiquement les deux au maximum) : celle du bas deviendrait
    // inatteignable. On remonte `lo` dès qu'elle est dans la moitié haute du domaine.
    lo.style.zIndex = pa > 50 ? 4 : 2;
    for (const bt of boutons) bt.setAttribute("aria-pressed", String(+bt.dataset.debut === a && b === max));
  }

  for (const el of [lo, hi]) {
    el.addEventListener("input", (event) => {
      event.stopPropagation();          // un seul événement sort du contrôle : le nôtre
      refresh(el);
      node.dispatchEvent(new Event("input", {bubbles: true}));
    });
  }

  Object.defineProperty(node, "value", {
    get: () => [+lo.value, +hi.value],
    set: (v) => {
      lo.value = Math.min(v[0], v[1]);
      hi.value = Math.max(v[0], v[1]);
      refresh();
    },
  });

  refresh();
  return node;
}

// --- Montage dans la page --------------------------------------------------------------
// La frise se pose dans l'emplacement `<div id="hm-period-slot"></div>` que chaque page
// écrit avant son premier graphique. Elle vivait dans la barre latérale, qu'elle repoussait
// et qui est fermée sur téléphone : le réglage y était loin des courbes (audit du
// 2026-12-13). Renvoie l'élément : à passer à `Generators.input(...)` côté page, SANS
// `view(...)` qui l'afficherait une seconde fois.
// `defaut` : la plage d'un premier passage (rien de mémorisé) ; la plage complète sinon.
// `memoire: false` : la page ouvre TOUJOURS sur `defaut`, sans lire ni écrire la période partagée
// (Ancien et Neuf s'ouvrent sur dix ans, demande de Baptiste, 2026-12-23).
export function periodFilter({min, max, note = null, presets = null, defaut = null, memoire = true} = {}) {
  const depart = defaut ?? [min, max];
  const node = periodInput({min, max, value: memoire ? readStored(min, max, depart) : depart, note, presets});
  if (memoire) node.addEventListener("input", () => writeStored(node.value));
  const slot = document.querySelector("#hm-period-slot");
  if (slot) slot.replaceChildren(node);   // idempotent si le bloc est réexécuté
  return node;
}
