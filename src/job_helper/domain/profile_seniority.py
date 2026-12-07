"""Niveles de experiencia explícitos por ámbito en el perfil (sección Experiencia)."""

from __future__ import annotations

import re

from job_helper.domain.text_matching import (
    contains_whole_phrase,
    normalize_text,
    unique_tokens,
)

_SECTION = re.compile(r"^##\s+(.+?)\s*$", re.MULTILINE)
_EXPERIENCE_HEADING = re.compile(
    r"^\*\*(.+?)\s*\(([^)]+)\):\*\*",
    re.MULTILINE,
)

_SENIOR_TERMS = frozenset(
    {"senior", "sr", "lead", "staff", "principal", "architect", "director"}
)
_JUNIOR_TERMS = frozenset(
    {
        "junior",
        "jr",
        "graduate",
        "grad",
        "intern",
        "entry",
        "trainee",
        "becario",
        "becaria",
        "practicas",
        "prácticas",
    }
)
_MID_TERMS = frozenset({"mid", "middle", "intermedio", "semi", "medio"})


def parse_domain_seniority_levels(profile_text: str) -> dict[str, str]:
    """Niveles explícitos por ámbito en la sección Experiencia del perfil."""
    levels: dict[str, str] = {}
    body = _major_section_body(profile_text, "Experiencia")
    if not body:
        return levels
    for match in _EXPERIENCE_HEADING.finditer(body):
        domain = match.group(1).strip()
        level = match.group(2).strip()
        if domain and level:
            levels[_domain_key(domain)] = level
    return levels


def seniority_levels_compatible(offer_level: str, profile_level: str) -> bool:
    """True si el nivel de la oferta encaja con el declarado para ese ámbito."""
    offer_tier = _canonical_tier(offer_level)
    profile_tier = _canonical_tier(profile_level)
    if offer_tier is None or profile_tier is None:
        return False
    return offer_tier == profile_tier


def domain_labels_match(left: str, right: str) -> bool:
    """Comprueba si dos etiquetas de ámbito hablan del mismo sector."""
    if not left.strip() or not right.strip():
        return False
    if normalize_text(left) == normalize_text(right):
        return True
    if contains_whole_phrase(left, right) or contains_whole_phrase(right, left):
        return True
    shared = set(unique_tokens(left)) & set(unique_tokens(right))
    return bool(shared)


def profile_level_for_domain(
    levels: dict[str, str],
    domain_label: str,
) -> str | None:
    """Resuelve el nivel declarado para la etiqueta de ámbito del stack."""
    direct = levels.get(_domain_key(domain_label))
    if direct is not None:
        return direct
    for key, level in levels.items():
        if domain_labels_match(key, domain_label):
            return level
    return None


def _canonical_tier(level: str) -> str | None:
    tokens = unique_tokens(level)
    for token in tokens:
        if token in _SENIOR_TERMS:
            return "senior"
        if token in _JUNIOR_TERMS:
            return "junior"
        if token in _MID_TERMS:
            return "mid"
    normalized = normalize_text(level.strip())
    if not normalized:
        return None
    if any(term in normalized for term in _SENIOR_TERMS):
        return "senior"
    if any(term in normalized for term in _JUNIOR_TERMS):
        return "junior"
    if any(term in normalized for term in _MID_TERMS):
        return "mid"
    return normalized


def _domain_key(label: str) -> str:
    return normalize_text(label.strip())


def _major_section_body(text: str, title: str) -> str | None:
    normalized_title = normalize_text(title)
    matches = list(_SECTION.finditer(text))
    for index, match in enumerate(matches):
        heading = normalize_text(match.group(1))
        if heading != normalized_title:
            continue
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        return text[start:end].strip()
    return None
