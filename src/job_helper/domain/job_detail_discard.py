"""Motivos de descarte al abrir una ficha de empleo (sin datos personales)."""

from __future__ import annotations

from enum import StrEnum


class JobDetailDiscardReason(StrEnum):
    """Clasificación de por qué una ficha no aporta descripción puntuable."""

    EXTRACTION_FAILED = "extraction_failed"
    NO_DESCRIPTION = "no_description"
    CONTENT_UNAVAILABLE = "content_unavailable"
    ACCESS_RESTRICTED = "access_restricted"
    NOT_FOUND = "not_found"
    NAVIGATION_MISMATCH = "navigation_mismatch"


_DISCARD_LABELS: dict[JobDetailDiscardReason, str] = {
    JobDetailDiscardReason.EXTRACTION_FAILED: (
        "Error de extracción (la página cargó pero no se leyó la descripción)"
    ),
    JobDetailDiscardReason.NO_DESCRIPTION: (
        "La ficha no publica descripción de puesto"
    ),
    JobDetailDiscardReason.CONTENT_UNAVAILABLE: (
        "Contenido no disponible (oferta cerrada o retirada)"
    ),
    JobDetailDiscardReason.ACCESS_RESTRICTED: (
        "Acceso restringido (la ficha requiere sesión o permisos del portal)"
    ),
    JobDetailDiscardReason.NOT_FOUND: ("Ficha no encontrada en el HTML devuelto"),
    JobDetailDiscardReason.NAVIGATION_MISMATCH: (
        "La URL abierta no corresponde a la oferta solicitada"
    ),
}


def discard_reason_label(reason: JobDetailDiscardReason | str) -> str:
    """Texto legible para notebook y mensajes de ejecución."""
    if isinstance(reason, str):
        try:
            reason = JobDetailDiscardReason(reason)
        except ValueError:
            return reason
    return _DISCARD_LABELS.get(reason, reason.value)
