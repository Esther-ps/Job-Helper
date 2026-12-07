"""Comprobaciones mínimas de datos de oferta antes de puntuar."""

from __future__ import annotations

from job_helper.domain.job_offer import JobOffer


def missing_scoring_fields(offer: JobOffer) -> tuple[str, ...]:
    """Campos vacíos que limitan la puntuación (título y/o descripción)."""
    missing: list[str] = []
    if not offer.title.strip():
        missing.append("title")
    if not offer.description.strip():
        missing.append("description")
    return tuple(missing)


def is_scorable(offer: JobOffer) -> bool:
    """Exige descripción para puntuar con la rúbrica actual."""
    return bool(offer.description.strip())
