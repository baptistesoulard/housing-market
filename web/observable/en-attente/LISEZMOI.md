# Pages en attente

Une page dont le contenu complet est conservé ici, hors de `src/`, donc **non construit** :
`donnees.md` (Confronter vos ventes).

À son adresse (`/donnees`), le site sert `src/donnees.md`, une page générique
« en cours de construction » : les liens partagés et le référencement ne cassent pas.

Pour rouvrir la page : `git mv en-attente/donnees.md src/donnees.md` (écrase la page générique),
la remettre dans `PAGES_DE_DONNEES` de `tests/test_web_structure.py`, et retirer `enConstruction`
de son entrée dans `NAV` (`site.config.js`). Les JSON (`src/data/`) et
les exports Python continuent de tourner.
