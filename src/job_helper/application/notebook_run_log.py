"""Lectura segura del último resultado registrado en runs.jsonl."""

from __future__ import annotations

import json
from pathlib import Path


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
