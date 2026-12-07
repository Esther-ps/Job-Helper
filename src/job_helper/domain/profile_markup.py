"""Utilidades para ignorar ejemplos y código inline en texto de perfil."""

from __future__ import annotations

import re

_INLINE_CODE = re.compile(r"`+[^`]*`+")
_DISQUALIFYING_DOMAIN = re.compile(
    r"(indica|mezclas|ejemplo|formato|viñeta|primera\s+l[ií]nea|documentaci[oó]n|"
    r"candidat|puntua|instrucc|p\.?\s*ej\.?)",
    re.IGNORECASE,
)

_MAX_DOMAIN_LABEL_CHARS = 48


def strip_inline_code(text: str) -> str:
    """Elimina fragmentos entre backticks (ejemplos de sintaxis en la ayuda)."""
    return _INLINE_CODE.sub("", text)


def is_declarative_domain_label(label: str) -> bool:
    """Filtra etiquetas que parecen prosa instructiva, no un ámbito real."""
    cleaned = label.strip()
    if not cleaned or len(cleaned) > _MAX_DOMAIN_LABEL_CHARS:
        return False
    if "," in cleaned or ";" in cleaned:
        return False
    if _DISQUALIFYING_DOMAIN.search(cleaned):
        return False
    return True
