"""Minimización del texto enviado a Groq para cartas de presentación."""

from __future__ import annotations

import json
import re
from typing import Any

from job_helper.domain.criteria import Criteria
from job_helper.domain.sensitive_text import (
    contains_forbidden_sensitive_text,
    redact_contact_text,
    strip_control_characters,
)

_DNI_NIE = re.compile(
    r"\b(?:\d{8}|[XYZxyz]\d{7})[A-Za-z]\b|"
    r"\b\d{2}\s?\d{3}\s?\d{3}\s?[A-Za-z]\b",
)
_POSTAL_IN_ADDRESS = re.compile(
    r"\b(?:calle|avenida|avda?\.|c/|plaza|paseo|nº|n°|cp)\b[^.\n]{0,120}",
    re.IGNORECASE,
)
_ADDRESS_LINE = re.compile(
    r"^\s*(?:calle|avenida|avda?\.|c/|plaza|paseo|domicilio|dirección)\b",
    re.IGNORECASE,
)
_PERSONAL_URL = re.compile(
    r"(?:https?://\S+)|"
    r"(?:\b(?:www\.)?"
    r"(?:linkedin\.com/in|github\.com|instagram\.com|facebook\.com|"
    r"twitter\.com|x\.com)/\S+)",
    re.IGNORECASE,
)
_INTRO_NAME = re.compile(
    r"(?i)\b(?:me llamo|mi nombre es|soy)\s+"
    r"([A-ZÁÉÍÓÚÑ][\wáéíóúñ'-]+(?:\s+[A-ZÁÉÍÓÚÑ][\wáéíóúñ'-]+){0,3})",
)
_LABELED_ID = re.compile(
    r"(?i)\b(?:dni|nie|nif|pasaporte)\s*[:#]?\s*[\w\d-]+",
)
_REDACTED = "[redactado]"


def sanitize_text_for_cover_letter_prompt(text: str) -> str:
    """Elimina contacto e identificadores sin borrar tecnologías ni puestos."""
    cleaned = strip_control_characters(text)
    if not cleaned:
        return ""
    lines = cleaned.splitlines()
    sanitized = [_sanitize_profile_line(line) for line in lines]
    redacted = "\n".join(sanitized)
    redacted = _POSTAL_IN_ADDRESS.sub(_REDACTED, redacted)
    redacted = _PERSONAL_URL.sub(_REDACTED, redacted)
    redacted = _INTRO_NAME.sub(_REDACTED, redacted)
    redacted = _LABELED_ID.sub(_REDACTED, redacted)
    redacted = redact_contact_text(redacted)
    return redacted


def cover_letter_output_has_forbidden_pii(text: str) -> bool:
    """Comprueba PII en la carta generada antes de mostrarla."""
    cleaned = strip_control_characters(text)
    if not cleaned:
        return False
    if contains_forbidden_sensitive_text(cleaned):
        return True
    if _DNI_NIE.search(cleaned):
        return True
    if _PERSONAL_URL.search(cleaned):
        return True
    if _LABELED_ID.search(cleaned):
        return True
    return bool(_ADDRESS_LINE.search(cleaned))


def _sanitize_profile_line(line: str) -> str:
    stripped = line.strip()
    if not stripped:
        return line
    if _ADDRESS_LINE.match(stripped):
        return _REDACTED
    redacted = redact_contact_text(stripped)
    redacted = _DNI_NIE.sub(_REDACTED, redacted)
    redacted = _LABELED_ID.sub(_REDACTED, redacted)
    if redacted == stripped:
        return line
    return line.replace(stripped, redacted, 1)


def sanitize_preferences_for_cover_letter_prompt(criteria: Criteria) -> dict[str, Any]:
    """Preferencias de búsqueda sin salarios ni datos de contacto."""
    roles: list[str] = []
    for search in criteria.searches:
        roles.extend(search.roles)
    return {
        "primary_modality": criteria.preferences.primary_modality.value,
        "preferred_locations": [
            sanitize_text_for_cover_letter_prompt(location)
            for location in criteria.preferences.locations
            if location.strip()
        ],
        "search_roles": [
            sanitize_text_for_cover_letter_prompt(role)
            for role in roles
            if role.strip()
        ],
        "accepted_work_languages": [
            language.strip()
            for language in criteria.accepted_languages
            if language.strip()
        ],
    }


def assert_prompt_payload_has_no_forbidden_pii(payload: dict[str, Any]) -> None:
    """Comprobación defensiva antes de enviar a Groq."""
    serialized = json.dumps(payload, ensure_ascii=False)
    if contains_forbidden_sensitive_text(serialized):
        msg = "El payload del prompt contiene datos de contacto."
        raise ValueError(msg)
    if _DNI_NIE.search(serialized):
        msg = "El payload del prompt contiene un documento de identidad."
        raise ValueError(msg)
    if _PERSONAL_URL.search(serialized):
        msg = "El payload del prompt contiene un enlace personal."
        raise ValueError(msg)
