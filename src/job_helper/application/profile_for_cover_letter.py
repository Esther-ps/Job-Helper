"""Recorte del perfil antes de enviarlo al generador de cartas."""

from __future__ import annotations

import re

from job_helper.domain.cover_letter_prompt_sanitizer import (
    sanitize_text_for_cover_letter_prompt,
)
from job_helper.domain.sensitive_text import strip_control_characters

_SECTION_RE = re.compile(r"^##\s+", re.MULTILINE)
_SKIP_SECTIONS = frozenset({"resumen"})


def profile_for_cover_letter_prompt(profile_text: str) -> str:
    """Perfil sin resumen identificativo y sin patrones de contacto."""
    cleaned = strip_control_characters(profile_text)
    if not cleaned:
        return ""
    sections = _split_sections(cleaned)
    kept: list[str] = []
    for heading, body in sections:
        key = heading.strip().lower()
        if key in _SKIP_SECTIONS:
            continue
        block = f"## {heading}\n{body}".strip() if heading else body.strip()
        if block:
            kept.append(sanitize_text_for_cover_letter_prompt(block))
    combined = "\n\n".join(part for part in kept if part.strip())
    return sanitize_text_for_cover_letter_prompt(combined)


def _split_sections(text: str) -> list[tuple[str, str]]:
    matches = list(_SECTION_RE.finditer(text))
    if not matches:
        return [("", text)]
    sections: list[tuple[str, str]] = []
    if matches[0].start() > 0:
        preamble = text[: matches[0].start()].strip()
        if preamble:
            sections.append(("", preamble))
    for index, match in enumerate(matches):
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        heading_line = text[match.start() : end].split("\n", 1)[0]
        heading = heading_line.lstrip("#").strip()
        body = text[start:end].strip()
        sections.append((heading, body))
    return sections
