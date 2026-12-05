"""Detección y redacción de contacto y fragmentos sensibles en texto."""

from __future__ import annotations

import re
from typing import Any

from job_helper.domain.text_matching import normalize_text

_SECRET_PATTERN = re.compile(
    r"(gsk_[A-Za-z0-9]{10,}|sk-[A-Za-z0-9]{10,}|"
    r"GROQ_API_KEY\s*=\s*\S+|api[_-]?key\s*[:=]\s*\S+)",
    flags=re.IGNORECASE,
)
_EMAIL_PATTERN = re.compile(r"[\w.+-]+@[\w.-]+\.\w{2,}", flags=re.IGNORECASE)
_PHONE_PATTERN = re.compile(r"\+?\d[\d\s().\-]{8,}\d")
_SPANISH_MOBILE_PATTERN = re.compile(r"(?<!\d)([6-9]\d{8})(?!\d)")
_SOCIAL_PATTERN = re.compile(
    r"\b(linkedin\.com/in/|wa\.me/|t\.me/)\S+",
    flags=re.IGNORECASE,
)
_REDACTED = "[redactado]"
_MIN_DESCRIPTION_SNIPPET = 48


def strip_control_characters(value: str) -> str:
    return "".join(
        char for char in value if char == "\n" or char == "\t" or char.isprintable()
    ).strip()


def contains_forbidden_sensitive_text(value: str) -> bool:
    normalized = strip_control_characters(value)
    if not normalized:
        return False
    if _SECRET_PATTERN.search(normalized):
        return True
    if _EMAIL_PATTERN.search(normalized):
        return True
    if _SPANISH_MOBILE_PATTERN.search(re.sub(r"\s+", "", normalized)):
        return True
    if _PHONE_PATTERN.search(normalized):
        return True
    return bool(_SOCIAL_PATTERN.search(normalized))


def redact_contact_text(value: str) -> str:
    """Elimina patrones de contacto sin alterar el resto del mensaje."""
    redacted = strip_control_characters(value)
    if not redacted:
        return ""
    redacted = _SECRET_PATTERN.sub(_REDACTED, redacted)
    redacted = _EMAIL_PATTERN.sub(_REDACTED, redacted)
    redacted = _SOCIAL_PATTERN.sub(_REDACTED, redacted)
    redacted = _SPANISH_MOBILE_PATTERN.sub(_REDACTED, redacted)
    redacted = _PHONE_PATTERN.sub(_REDACTED, redacted)
    return re.sub(r"\s{2,}", " ", redacted).strip()


def normalize_comparable_text(value: str) -> str:
    """Colapsa espacios y saltos de línea para comparar textos equivalentes."""
    cleaned = strip_control_characters(value)
    collapsed = re.sub(r"\s+", " ", cleaned).strip()
    return normalize_text(collapsed)


def text_reproduces_source(text: str, source: str) -> bool:
    """Verdadero si ``text`` repite un bloque largo de ``source``."""
    cleaned_text = normalize_comparable_text(text)
    cleaned_source = normalize_comparable_text(source)
    if not cleaned_text or not cleaned_source:
        return False
    if len(cleaned_source) < _MIN_DESCRIPTION_SNIPPET:
        return cleaned_source in cleaned_text
    return cleaned_source in cleaned_text


def redact_offer_mapping(offer: dict[str, Any]) -> dict[str, Any]:
    redacted = dict(offer)
    for key in ("title", "company", "location", "description", "seniority", "sector"):
        raw = redacted.get(key)
        if isinstance(raw, str):
            redacted[key] = redact_contact_text(raw)
    return redacted
