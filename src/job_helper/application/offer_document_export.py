"""Rutas y escritura de documentos de candidatura por oferta."""

from __future__ import annotations

from pathlib import Path

from job_helper.application.cover_letter_errors import (
    CoverLetterServiceError,
    OfferExportOverwriteDeniedError,
    overwrite_denied_message,
)
from job_helper.domain.sensitive_text import strip_control_characters


def safe_offer_id(linkedin_id: str) -> str:
    safe_id = "".join(char for char in linkedin_id if char.isalnum() or char in "-_")
    if not safe_id:
        return "oferta"
    return safe_id


def default_offer_dir(data_dir: Path, linkedin_id: str) -> Path:
    return data_dir / "offers" / safe_offer_id(linkedin_id)


def default_cover_letter_path(data_dir: Path, linkedin_id: str) -> Path:
    return default_offer_dir(data_dir, linkedin_id) / "cover-letter.md"


def default_cv_markdown_path(data_dir: Path, linkedin_id: str) -> Path:
    return default_offer_dir(data_dir, linkedin_id) / "cv.md"


def default_cv_pdf_path(data_dir: Path, linkedin_id: str) -> Path:
    return default_offer_dir(data_dir, linkedin_id) / "cv.pdf"


def legacy_flat_cover_letter_path(data_dir: Path, linkedin_id: str) -> Path:
    """Ruta antigua `data/cover-letters/{id}.md` (solo lectura/migración)."""
    return data_dir / "cover-letters" / f"{safe_offer_id(linkedin_id)}.md"


def remove_offer_file_if_present(path: Path) -> None:
    try:
        if path.is_file():
            path.unlink()
    except OSError:
        return


def migrate_flat_cover_letter_if_present(
    data_dir: Path,
    linkedin_id: str,
) -> Path | None:
    """Copia una carta legacy al directorio por oferta si aún no existe destino."""
    legacy = legacy_flat_cover_letter_path(data_dir, linkedin_id)
    if not legacy.is_file():
        return None
    target = default_cover_letter_path(data_dir, linkedin_id)
    if target.is_file():
        return target
    legacy_text = _read_legacy_cover_letter_text(legacy)
    if legacy_text is None:
        return None
    try:
        export_offer_markdown(target, legacy_text, allow_overwrite=False)
    except OfferExportOverwriteDeniedError:
        return None
    return target


def _read_legacy_cover_letter_text(legacy: Path) -> str | None:
    try:
        return legacy.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        try:
            return legacy.read_text(encoding="latin-1")
        except OSError:
            return None
    except OSError:
        return None


def export_offer_markdown(
    path: Path,
    content: str,
    *,
    allow_overwrite: bool,
) -> None:
    text = strip_control_characters(content)
    if not text:
        raise CoverLetterServiceError("No hay texto para exportar.")
    if path.exists() and not allow_overwrite:
        raise OfferExportOverwriteDeniedError(overwrite_denied_message(path))
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    except OSError as exc:
        raise CoverLetterServiceError(
            "No se pudo escribir el fichero en disco."
        ) from exc


def export_offer_pdf(
    path: Path,
    content: bytes,
    *,
    allow_overwrite: bool,
) -> None:
    if not content:
        raise CoverLetterServiceError("No hay datos para exportar el PDF.")
    if path.exists() and not allow_overwrite:
        raise OfferExportOverwriteDeniedError(overwrite_denied_message(path))
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    except OSError as exc:
        raise CoverLetterServiceError("No se pudo escribir el PDF en disco.") from exc
