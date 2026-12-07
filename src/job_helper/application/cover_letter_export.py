"""Exportación local de cartas a Markdown."""

from __future__ import annotations

from pathlib import Path

from job_helper.application.cover_letter_errors import CoverLetterServiceError
from job_helper.domain.sensitive_text import strip_control_characters


def default_cover_letter_path(data_dir: Path, linkedin_id: str) -> Path:
    safe_id = "".join(char for char in linkedin_id if char.isalnum() or char in "-_")
    if not safe_id:
        safe_id = "oferta"
    return data_dir / "cover-letters" / f"{safe_id}.md"


def export_cover_letter_markdown(
    path: Path,
    content: str,
    *,
    allow_overwrite: bool,
) -> None:
    text = strip_control_characters(content)
    if not text:
        raise CoverLetterServiceError("No hay texto de carta para exportar.")
    if path.exists() and not allow_overwrite:
        raise CoverLetterServiceError(
            f"Ya existe un fichero en «{path}». "
            "Confirma la sobrescritura antes de exportar."
        )
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text + "\n", encoding="utf-8")
    except OSError as exc:
        raise CoverLetterServiceError("No se pudo escribir la carta en disco.") from exc
