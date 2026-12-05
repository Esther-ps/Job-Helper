"""Registro JSONL de las ejecuciones terminadas."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from job_helper.application.run_log_writer import RunLogEntry


class JsonRunLog:
    """Añade exactamente un registro JSON por ejecución terminada."""

    def __init__(self, path: str | Path = "data/runs.jsonl") -> None:
        self._path = Path(path)

    def write(self, entry: RunLogEntry) -> None:
        """Añade el contrato del registro como una línea JSON."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "started_at": _iso_utc(entry.started_at),
            "finished_at": _iso_utc(entry.finished_at),
            "pages": [
                {"url": page.url, "visited_at": _iso_utc(page.visited_at)}
                for page in entry.pages
            ],
            "max_searches": entry.max_searches,
            "max_offers_opened": entry.max_offers_opened,
            "max_profiles_visited": entry.max_profiles_visited,
            "signal": entry.signal.value if entry.signal is not None else None,
            "result": entry.result,
        }
        if entry.run_id is not None:
            payload["run_id"] = entry.run_id
        flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        descriptor = os.open(self._path, flags, 0o600)
        with os.fdopen(descriptor, "a", encoding="utf-8") as stream:
            json.dump(payload, stream, ensure_ascii=False)
            stream.write("\n")


def _iso_utc(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()
