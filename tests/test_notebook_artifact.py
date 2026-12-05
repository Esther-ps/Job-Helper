"""El notebook versionado no debe contener salidas ni datos de ejecución."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = ROOT / "notebooks" / "daily_shortlist.ipynb"


def test_daily_shortlist_notebook_has_no_persisted_outputs() -> None:
    payload = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    for index, cell in enumerate(payload.get("cells", [])):
        if cell.get("cell_type") != "code":
            continue
        assert cell.get("execution_count") is None, f"cell {index} has execution_count"
        outputs = cell.get("outputs", [])
        assert outputs == [], f"cell {index} has stored outputs"
