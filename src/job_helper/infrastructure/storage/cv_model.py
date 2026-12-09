"""Carga del currículum modelo desde el disco local."""

from __future__ import annotations

from pathlib import Path

from job_helper.shared.errors import domain_error


def load_cv_model(path: Path | str) -> str:
    """Lee el texto del CV modelo desde un fichero Markdown local."""
    target = Path(path)
    if not target.is_file():
        raise domain_error("cv.load", "missing")

    try:
        raw = target.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise domain_error("cv.load", "unreadable", cause=exc) from exc

    if not raw.strip():
        raise domain_error("cv.load", "invalid")

    return raw
