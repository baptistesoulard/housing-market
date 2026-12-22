// Les phrases de « Confronter vos ventes » (maquette du 2026-12-22). Module PUR : il reçoit
// les mesures de `confronter` et ne lit aucune donnée (tests/test_redaction_confronter.py).
// Un candidat : {cle: "chantiers" | "ancien" | "permis", nom, sous, sujet, fit, tient}.

const nf0 = new Intl.NumberFormat("fr-FR", {maximumFractionDigits: 0});

/** « 36 % » ; un R² négatif se dit « < 0 % », un R² non mesurable « — ». */
export const part = (r2) => r2 == null ? "—" : r2 < 0 ? "< 0 %" : `${nf0.format(r2 * 100)} %`;

const plancher = (f) => Math.min(f.r2_oos ?? -Infinity, f.r2_oos_sc ?? -Infinity);

/** Le candidat à montrer : un lien qui tient d'abord, puis le moins fragile des deux mesures. */
export function meilleur(candidats) {
  return candidats.filter((c) => c.fit).sort((x, y) =>
    (y.tient - x.tient) || (plancher(y.fit) - plancher(x.fit)) || 0)[0] ?? null;
}

/** Le verdict : titre et paragraphes du premier écran. */
export function verdict(candidats, {exemple = false} = {}) {
  const cible = exemple ? "les matériaux" : "vos ventes";
  const best = meilleur(candidats);
  if (!best) return {titre: "Historique trop court pour conclure", textes: [
    "Il faut au moins trois ans et demi de mois à la suite, en commun avec les séries de marché."]};
  const f = best.fit;
  if (best.tient) {
    return {titre: `${best.sujet} ont ${f.lag} mois d'avance sur ${cible}`, textes: [
      `Sur la période qu'il n'avait pas vue, ce lien explique ${part(f.r2_oos)} des évolutions, ` +
        `${part(f.r2_oos_sc)} sans la crise sanitaire, et fait mieux que les ventes passées.`,
      "C'est une tendance à surveiller, pas un chiffre de commandes." +
        (f.bout_de_grille ? " Le décalage retenu est le plus long essayé : le vrai pourrait l'être davantage." : ""),
    ]};
  }
  const chantiers = candidats.find((c) => c.cle === "chantiers")?.fit;
  const memeCycle = exemple && chantiers && chantiers.r2_train > (chantiers.hasard ?? 0);
  return {titre: `Aucun indicateur n'annonce ${cible} de façon fiable`, textes: [
    memeCycle
      ? "Les matériaux suivent le même cycle que les chantiers de logements, comme le montre la courbe, " +
        "mais sans avance sur laquelle planifier."
      : "Aucun ne passe l'épreuve sur les mois qu'il n'a pas vus : ne bâtissez pas de plan sur un décalage.",
    ...(exemple ? ["La page le dit quand c'est le cas, au lieu d'afficher un délai."] : []),
  ]};
}

/** Pourquoi un candidat ne tient pas, en quelques mots (null s'il tient). */
export function raison(c) {
  const f = c.fit;
  if (!f) return "historique trop court";
  if (c.tient) return null;
  if (f.lag < 1) return "bouge en même temps, sans avance";
  if (f.r2_train <= (f.hasard ?? 0)) return "pas mieux que le hasard";
  if (f.r2_oos == null || f.r2_oos_sc == null || f.naif == null || f.naif_sc == null) {
    return "trop peu de mois pour juger";
  }
  const [avec, sans] = [[f.r2_oos, f.naif], [f.r2_oos_sc, f.naif_sc]];
  const ou = (rate) => rate(avec) && rate(sans) ? "" : rate(avec) ? " avec la crise sanitaire" : " hors crise sanitaire";
  const peu = ([r2]) => r2 < 0.3;
  if (peu(avec) || peu(sans)) return `explique trop peu${ou(peu)}`;
  const battu = ([r2, naif]) => r2 <= naif;
  return `moins bien que les ventes passées${ou(battu)}`;
}
