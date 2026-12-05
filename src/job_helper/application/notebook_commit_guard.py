"""Comprobaciones para evitar notebooks versionados con salidas sensibles."""

from __future__ import annotations

import json
from pathlib import Path


def notebook_output_violations(notebook_path: Path) -> tuple[str, ...]:
    """Devuelve mensajes si el notebook guarda salidas o contadores de ejecución."""
    try:
        payload = json.loads(notebook_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return (f"{notebook_path}: no se pudo leer ({exc}).",)
    violations: list[str] = []
    for index, cell in enumerate(payload.get("cells", [])):
        if cell.get("cell_type") != "code":
            continue
        if cell.get("execution_count") is not None:
            violations.append(f"{notebook_path}: celda {index} tiene execution_count.")
        outputs = cell.get("outputs", [])
        if outputs:
            violations.append(
                f"{notebook_path}: celda {index} tiene outputs guardados."
            )
    return tuple(violations)


def find_notebook_violations_under(root: Path) -> tuple[str, ...]:
    messages: list[str] = []
    for path in sorted(root.glob("notebooks/**/*.ipynb")):
        messages.extend(notebook_output_violations(path))
    return tuple(messages)
