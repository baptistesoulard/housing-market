# Pages en attente

Deux pages dont le contenu complet est conservé ici, hors de `src/`, donc **non construit** :
`actualites.md` (Aides & dispositifs) et `donnees.md` (Confronter vos ventes).

À leur adresse (`/actualites`, `/donnees`), le site sert `src/<nom>.md`, une page générique
« en cours de construction » : les liens partagés et le référencement ne cassent pas.

Pour rouvrir une page : `git mv en-attente/<nom>.md src/<nom>.md` (écrase la page générique),
la remettre dans `PAGES_DE_DONNEES` de `tests/test_web_structure.py`, et retirer `enConstruction`
de son entrée dans `NAV` (`site.config.js`). Les JSON (`src/data/actualites.json`, etc.) et
les exports Python continuent de tourner.
