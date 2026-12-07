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

_DNI_NIE = re.compile(r"\b(?:\d{8}|[XYZxyz]\d{7})[A-Za-z]\b")
_POSTAL_CODE = re.compile(r"\b\d{5}\b")
_POSTAL_IN_ADDRESS = re.compile(
    r"\b(?:calle|avenida|avda?\.|c/|plaza|paseo|nº|n°|cp)\b[^.\n]{0,80}\b\d{5}\b",
    re.IGNORECASE,
)
_ADDRESS_LINE = re.compile(
    r"^\s*(?:calle|avenida|avda?\.|c/|plaza|paseo)\b",
    re.IGNORECASE | re.MULTILINE,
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
_STANDALONE_NAME_LINE = re.compile(
    r"^\s*[A-ZÁÉÍÓÚÑ][a-záéíóúñ'-]+\s+"
    r"[A-ZÁÉÍÓÚÑ][a-záéíóúñ'-]+(?:\s+[A-ZÁÉÍÓÚÑ][a-záéíóúñ'-]+)?\s*$",
    re.MULTILINE,
)
_REDACTED = "[redactado]"


def sanitize_text_for_cover_letter_prompt(text: str) -> str:
    """Elimina contacto, identificadores y pistas de identidad personal."""
    cleaned = strip_control_characters(text)
    if not cleaned:
        return ""
    redacted = redact_contact_text(cleaned)
    redacted = _DNI_NIE.sub(_REDACTED, redacted)
    redacted = _POSTAL_CODE.sub(_REDACTED, redacted)
    redacted = _POSTAL_IN_ADDRESS.sub(_REDACTED, redacted)
    redacted = _PERSONAL_URL.sub(_REDACTED, redacted)
    redacted = _INTRO_NAME.sub(_REDACTED, redacted)
    redacted = _ADDRESS_LINE.sub(_REDACTED, redacted)
    redacted = _STANDALONE_NAME_LINE.sub(_REDACTED, redacted)
    redacted = redact_contact_text(redacted)
    return re.sub(r"[ \t]{2,}", " ", redacted)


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
            sanitize_text_for_cover_letter_prompt(language)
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
