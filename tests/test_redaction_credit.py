"""Les titres d'écran de la page Crédit (`redaction_credit`), sur des faits fabriqués."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "web" / "export"))

import redaction_credit as R  # noqa: E402


def test_volume():
    assert R.titre_volume(156.2, 0.6) == "156 Md€ de crédits nouveaux sur un an\u00a0: un volume stable."
    assert R.titre_volume(140, -12.4).endswith("en baisse de 12 %.")


def test_intentions_sans_signe():
    assert R.titre_intentions(0.1).endswith("dans leur moyenne de long terme.")
    assert R.titre_intentions(-0.84) == \
        "Les intentions d'achat sont 0,8 écart-type sous leur moyenne de long terme."
    assert "2,3 écarts-types au-dessus" in R.titre_intentions(2.3)
