"""Equivalentes de nombres de idiomas en español e inglés."""

from __future__ import annotations

from job_helper.domain.text_matching import contains_whole_phrase, normalize_text

_LANGUAGE_GROUPS: tuple[tuple[str, ...], ...] = (
    ("aleman", "alemán", "german", "deutsch"),
    ("ingles", "inglés", "english"),
    ("espanol", "español", "spanish", "castellano"),
    ("frances", "francés", "french"),
    ("italiano", "italian"),
    ("portugues", "portugués", "portuguese"),
    ("catalan", "catalán", "catalan"),
    ("neerlandes", "holandés", "dutch"),
)


def language_search_terms(term: str) -> tuple[str, ...]:
    key = normalize_text(term.strip())
    for group in _LANGUAGE_GROUPS:
        normalized_group = tuple(normalize_text(alias) for alias in group)
        if key in normalized_group:
            return group
    return (term.strip(),)


def text_requires_language(text: str, required_term: str) -> bool:
    return any(
        contains_whole_phrase(text, alias)
        for alias in language_search_terms(required_term)
    )
