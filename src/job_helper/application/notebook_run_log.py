"""Lectura segura del registro de ejecuciones (runs.jsonl)."""

from __future__ import annotations

import json
from pathlib import Path


def count_run_log_entries(path: Path) -> int:
    """Cuenta líneas JSON no vacías en el fichero de registro."""
    if not path.is_file():
        return 0
    text = path.read_text(encoding="utf-8")
    return sum(1 for line in text.splitlines() if line.strip())


def read_last_run_result(path: Path) -> str | None:
    """Devuelve el campo ``result`` de la última línea JSONL, si existe."""
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8")
    lines = [line for line in text.splitlines() if line.strip()]
    if not lines:
        return None
    try:
        payload = json.loads(lines[-1])
    except json.JSONDecodeError:
        return None
    result = payload.get("result")
    return result if isinstance(result, str) else None


def read_run_result_after(path: Path, previous_count: int) -> str | None:
    """Lee el ``result`` solo si hay exactamente una línea nueva (esta ejecución)."""
    current = count_run_log_entries(path)
    if current != previous_count + 1:
        return None
    return read_last_run_result(path)
