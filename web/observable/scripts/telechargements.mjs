// Les téléchargements à adresses STABLES (/donnees/…), appelés par postbuild.mjs.
//
// Le catalogue est écrit par l'export Python (web/export/telechargements.py →
// src/data/telechargements.json) : quels fichiers, pour quelle page, avec quelles colonnes.
// Ce module, au build :
//   1. copie chaque fichier du catalogue à /donnees/<nom> — les fichiers de src/ que le
//      framework sert reçoivent un nom haché, inutilisable pour qui veut brancher un
//      tableur ou un programme sur une adresse ;
//   2. écrit /donnees/index.json, le catalogue avec les adresses absolues ;
//   3. fabrique /donnees/toutes-les-series.zip (tous les CSV) et
//      /donnees/barometre-logement.xlsx (un onglet par CSV national).
// ZIP et XLSX sont faits ici, à la main (un XLSX est un ZIP de XML), parce que Cloudflare
// ne construit que du Node sans dépendance de plus, et pour ne rien commiter de binaire.
import {copyFile, mkdir, readFile, writeFile} from "node:fs/promises";
import {existsSync} from "node:fs";
import {deflateRawSync} from "node:zlib";
import {join} from "node:path";

/** Les CSV trop gros pour un onglet lisible restent dans le ZIP seulement. */
export const HORS_CLASSEUR = new Set(["logements_departements.csv", "locaux_departements.csv"]);

const CRC_TABLE = (() => {
  const t = new Uint32Array(256);
  for (let n = 0; n < 256; n++) {
    let c = n;
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    t[n] = c >>> 0;
  }
  return t;
})();

export function crc32(buf) {
  let c = 0xffffffff;
  for (let i = 0; i < buf.length; i++) c = CRC_TABLE[(c ^ buf[i]) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}

/** Un ZIP (deflate) de [{nom, contenu: Buffer|string}], date fixe : même entrée, même octets. */
export function zip(entrees) {
  const locaux = [], centraux = [];
  let decalage = 0;
  for (const {nom, contenu} of entrees) {
    const brut = Buffer.isBuffer(contenu) ? contenu : Buffer.from(contenu, "utf8");
    const comprime = deflateRawSync(brut);
    const nomB = Buffer.from(nom, "utf8");
    const crc = crc32(brut);
    const tete = Buffer.alloc(30);
    tete.writeUInt32LE(0x04034b50, 0); tete.writeUInt16LE(20, 4); tete.writeUInt16LE(0x0800, 6);
    tete.writeUInt16LE(8, 8); tete.writeUInt16LE(0, 10); tete.writeUInt16LE(0x5a21, 12);
    tete.writeUInt32LE(crc, 14); tete.writeUInt32LE(comprime.length, 18);
    tete.writeUInt32LE(brut.length, 22); tete.writeUInt16LE(nomB.length, 26);
    locaux.push(tete, nomB, comprime);
    const c = Buffer.alloc(46);
    c.writeUInt32LE(0x02014b50, 0); c.writeUInt16LE(20, 4); c.writeUInt16LE(20, 6);
    c.writeUInt16LE(0x0800, 8); c.writeUInt16LE(8, 10); c.writeUInt16LE(0, 12);
    c.writeUInt16LE(0x5a21, 14); c.writeUInt32LE(crc, 16); c.writeUInt32LE(comprime.length, 20);
    c.writeUInt32LE(brut.length, 24); c.writeUInt16LE(nomB.length, 28);
    c.writeUInt32LE(decalage, 42);
    centraux.push(c, nomB);
    decalage += 30 + nomB.length + comprime.length;
  }
  const central = Buffer.concat(centraux);
  const fin = Buffer.alloc(22);
  fin.writeUInt32LE(0x06054b50, 0); fin.writeUInt16LE(entrees.length, 8);
  fin.writeUInt16LE(entrees.length, 10); fin.writeUInt32LE(central.length, 12);
  fin.writeUInt32LE(decalage, 16);
  return Buffer.concat([...locaux, central, fin]);
}

/** CSV (RFC 4180) → tableau de lignes. */
export function lireCsv(texte) {
  const lignes = [];
  let ligne = [], champ = "", guillemets = false;
  for (let i = 0; i < texte.length; i++) {
    const ch = texte[i];
    if (guillemets) {
      if (ch === '"' && texte[i + 1] === '"') { champ += '"'; i++; }
      else if (ch === '"') guillemets = false;
      else champ += ch;
    } else if (ch === '"') guillemets = true;
    else if (ch === ",") { ligne.push(champ); champ = ""; }
    else if (ch === "\n" || ch === "\r") {
      if (ch === "\r" && texte[i + 1] === "\n") i++;
      ligne.push(champ); lignes.push(ligne); ligne = []; champ = "";
    } else champ += ch;
  }
  if (champ || ligne.length) { ligne.push(champ); lignes.push(ligne); }
  return lignes;
}

const esc = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const NOMBRE = /^-?\d+(\.\d+)?([eE][-+]?\d+)?$/;
const colonne = (i) => { let s = ""; for (i++; i; i = Math.floor((i - 1) / 26)) s = String.fromCharCode(65 + ((i - 1) % 26)) + s; return s; };

function feuille(lignes) {
  const rows = lignes.map((l, r) => `<row r="${r + 1}">${l.map((v, c) => {
    const ref = `${colonne(c)}${r + 1}`;
    if (v === "") return "";
    // « 01 », « 08 » : des codes de département, pas des nombres.
    return r > 0 && NOMBRE.test(v) && !/^-?0\d/.test(v) ? `<c r="${ref}"><v>${v}</v></c>`
      : `<c r="${ref}" t="inlineStr"><is><t>${esc(v)}</t></is></c>`;
  }).join("")}</row>`).join("");
  return `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><sheetData>${rows}</sheetData></worksheet>`;
}

/** Un classeur XLSX de [{nom, lignes}] (nom d'onglet ≤ 31 signes). */
export function xlsx(onglets) {
  const ct = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>${onglets.map((_, i) => `<Override PartName="/xl/worksheets/sheet${i + 1}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>`).join("")}</Types>`;
  const rels = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>`;
  const wb = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>${onglets.map((o, i) => `<sheet name="${esc(o.nom.slice(0, 31))}" sheetId="${i + 1}" r:id="rId${i + 1}"/>`).join("")}</sheets></workbook>`;
  const wbRels = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">${onglets.map((_, i) => `<Relationship Id="rId${i + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet${i + 1}.xml"/>`).join("")}</Relationships>`;
  return zip([
    {nom: "[Content_Types].xml", contenu: ct},
    {nom: "_rels/.rels", contenu: rels},
    {nom: "xl/workbook.xml", contenu: wb},
    {nom: "xl/_rels/workbook.xml.rels", contenu: wbRels},
    ...onglets.map((o, i) => ({nom: `xl/worksheets/sheet${i + 1}.xml`, contenu: feuille(o.lignes)})),
  ]);
}

/** Les quatre étapes de l'en-tête. Rend le nombre de fichiers copiés, ou null sans catalogue. */
export async function ecrireTelechargements({root, repo, dist, siteUrl}) {
  const cat = join(root, "src", "data", "telechargements.json");
  if (!existsSync(cat)) return null;
  const catalogue = JSON.parse(await readFile(cat, "utf8"));
  const sortie = join(dist, "donnees");
  await mkdir(sortie, {recursive: true});
  const csv = [];
  let n = 0;
  for (const page of catalogue.pages) {
    for (const f of page.fichiers) {
      await copyFile(join(repo, f.source), join(sortie, f.nom));
      n++;
      if (f.format === "csv") csv.push({nom: f.nom, contenu: await readFile(join(repo, f.source))});
    }
  }
  const index = {
    ...catalogue,
    zip: `${siteUrl}/donnees/toutes-les-series.zip`,
    classeur: `${siteUrl}/donnees/barometre-logement.xlsx`,
    pages: catalogue.pages.map((p) => ({...p, fichiers: p.fichiers.map(({source, ...f}) =>
      ({...f, url: `${siteUrl}/donnees/${f.nom}`}))})),
  };
  await writeFile(join(sortie, "index.json"), JSON.stringify(index, null, 2));
  await writeFile(join(sortie, "toutes-les-series.zip"), zip(csv));
  await writeFile(join(sortie, "barometre-logement.xlsx"), xlsx(csv
    .filter((c) => !HORS_CLASSEUR.has(c.nom))
    .map((c) => ({nom: c.nom.replace(/\.csv$/, ""), lignes: lireCsv(c.contenu.toString("utf8"))}))));
  return n;
}
