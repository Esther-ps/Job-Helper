"""Lectura segura del registro de ejecuciones (runs.jsonl)."""

from __future__ import annotations

import json
import uuid
from pathlib import Path


def new_notebook_execution_id() -> str:
    """Identificador único para una ejecución iniciada desde Jupyter."""
    return uuid.uuid4().hex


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


def read_run_result_for_id(path: Path, run_id: str) -> str | None:
    """Lee el ``result`` de la línea cuyo ``run_id`` coincide con esta ejecución."""
    if not path.is_file():
        return None
    matched: str | None = None
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        try:
            payload = json.loads(stripped)
        except json.JSONDecodeError:
            continue
        if payload.get("run_id") != run_id:
            continue
        result = payload.get("result")
        if isinstance(result, str):
            matched = result
    return matched
