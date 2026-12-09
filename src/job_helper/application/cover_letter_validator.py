"""Comprueba que la carta cumple las reglas de producto antes de mostrarla."""

from __future__ import annotations

import re

from job_helper.domain.sensitive_text import (
    contains_forbidden_sensitive_text,
    strip_control_characters,
)

_FORBIDDEN_TERMS = re.compile(
    r"\b(job[\s-]?helper|groq)\b|puntuaci[oó]n\s+(?:total|de\s+encaje)|\b\d{1,3}\s*/\s*100\b",
    re.IGNORECASE,
)
_TEMPLATE_MARKERS = re.compile(r"\{\{|\}\}|<<|>>")
_PLACEHOLDER = re.compile(
    r"\b(sin\s+dato|n/?a\b|todo\s+el\s+contenido\s+anterior)",
    re.IGNORECASE,
)


def validate_cover_letter_markdown(
    text: str,
    *,
    output_language: str = "español",
) -> tuple[bool, str]:
    """Devuelve (válida, motivo breve para el usuario si no lo es)."""
    cleaned = strip_control_characters(text)
    if not cleaned:
        return False, "La carta está vacía."
    if contains_forbidden_sensitive_text(cleaned):
        return (
            False,
            "La carta incluye contacto o identificadores no permitidos.",
        )
    if _TEMPLATE_MARKERS.search(cleaned):
        return False, "La carta contiene marcadores de plantilla sin resolver."
    if _FORBIDDEN_TERMS.search(cleaned):
        return (
            False,
            "La carta incluye referencias internas o puntuaciones.",
        )
    if _PLACEHOLDER.search(cleaned):
        return False, "La carta contiene marcadores de datos faltantes visibles."
    if not _has_letter_structure(cleaned, output_language=output_language):
        return (
            False,
            "La carta no tiene la estructura esperada (asunto, saludo y cierre).",
        )
    return True, ""


def _has_letter_structure(text: str, *, output_language: str) -> bool:
    lowered = text.lower()
    del output_language
    has_header = "asunto" in lowered or "subject" in lowered
    has_greeting = (
        "estimad" in lowered or "dear" in lowered or "to whom it may concern" in lowered
    )
    has_close = any(
        phrase in lowered
        for phrase in (
            "atentamente",
            "sincerely",
            "kind regards",
            "best regards",
            "regards",
        )
    )
    return has_header and has_greeting and has_close
