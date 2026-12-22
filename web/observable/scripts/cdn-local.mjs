// Construire le site quand cdn.jsdelivr.net est injoignable (session Claude Code distante) :
// ce module intercepte les téléchargements d'Observable Framework et sert les mêmes paquets
// depuis le registre npm, empaquetés par esbuild. POUR LA PRÉVERSION SEULEMENT : Cloudflare
// construit avec le vrai CDN, et ce fichier n'est importé par rien.
//
// Usage, depuis web/observable (après `npm ci`) :
//   NODE_USE_ENV_PROXY=1 NODE_OPTIONS="--import $PWD/scripts/cdn-local.mjs" npm run build
// Puis servir dist/ avec des adresses sans extension (`npx serve dist`) et
//   node scripts/apercu.mjs http://localhost:3000 /tmp/captures /synthese /previsions …
import {execFileSync} from "node:child_process";
import {existsSync, mkdirSync, readFileSync, symlinkSync} from "node:fs";
import {createRequire} from "node:module";
import {tmpdir} from "node:os";
import {join} from "node:path";

const CACHE = join(tmpdir(), "cdn-local");
const JS = {"content-type": "application/javascript"};
const {build} = createRequire(new URL("../node_modules/@observablehq/framework/package.json", import.meta.url))("esbuild");
const reseau = globalThis.fetch;
const paquets = new Map();

/** Le dossier d'un paquet du registre, téléchargé une fois. */
function paquet(nom, version) {
  const cle = `${nom}@${version}`;
  if (!paquets.has(cle)) paquets.set(cle, (async () => {
    const dossier = join(CACHE, cle.replace("/", "__"));
    if (!existsSync(join(dossier, "package"))) {
      mkdirSync(dossier, {recursive: true});
      const archive = execFileSync("npm", ["pack", cle, "--pack-destination", dossier, "--silent"],
        {encoding: "utf-8"}).trim().split("\n").at(-1);
      execFileSync("tar", ["xzf", join(dossier, archive), "-C", dossier]);
    }
    return join(dossier, "package");
  })());
  return paquets.get(cle);
}

/** L'équivalent du « +esm » de jsdelivr : un module, ses dépendances laissées au CDN. */
async function enModule(dossier, nom, sous) {
  const pj = JSON.parse(readFileSync(join(dossier, "package.json"), "utf-8"));
  const lien = join(dossier, "..", "node_modules", nom), entree = sous ? `${nom}/${sous}` : nom;
  mkdirSync(join(lien, ".."), {recursive: true});
  if (!existsSync(lien)) symlinkSync(dossier, lien);
  const esm = pj.module || pj.type === "module", cible = JSON.stringify(entree);
  // d3 n'est qu'une liste de `export * from` : esbuild ne les garde qu'au point d'entrée.
  const source = nom === "d3" ? {entryPoints: [join(dossier, pj.module)]}
    : {stdin: {resolveDir: join(dossier, ".."), contents: `export * from ${cible};` +
        (esm ? "" : `import * as m from ${cible}; export default (m.default ?? m);`)}};
  const r = await build({...source, bundle: true, format: "esm", write: false, minify: true, platform: "browser",
    mainFields: ["module", "jsnext:main", "main"], conditions: ["import", "module", "browser"], logLevel: "error",
    plugins: [{name: "dependances", setup: (b) => b.onResolve({filter: /^[^./]/}, (a) =>
      a.path === entree || a.path.startsWith(`${nom}/`) ? undefined : {path: `/npm/${a.path}/+esm`, external: true})}]});
  return r.outputFiles[0].text;
}

globalThis.fetch = async (url, options) => {
  const m = /^https:\/\/cdn\.jsdelivr\.net\/npm\/((?:@[^/]+\/)?[^@/]+)@([^/]+)\/(.*)$/.exec(String(url?.url ?? url));
  if (!m) return reseau(url, options);
  const [, nom, version, chemin] = m, dossier = await paquet(nom, version);
  if (chemin.endsWith("+esm")) return new Response(await enModule(dossier, nom, chemin.replace(/\/?\+esm$/, "")), {headers: JS});
  const fichier = join(dossier, chemin);
  return existsSync(fichier) ? new Response(readFileSync(fichier),
    {headers: /\.m?js$/.test(chemin) ? JS : {"content-type": "application/octet-stream"}}) : new Response("absent", {status: 404});
};
