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


def _normalized_group(term: str) -> frozenset[str]:
    return frozenset(normalize_text(alias) for alias in language_search_terms(term))


def language_is_accepted(term: str, accepted_languages: tuple[str, ...]) -> bool:
    if not accepted_languages:
        return True
    group = _normalized_group(term)
    for accepted in accepted_languages:
        if group & _normalized_group(accepted):
            return True
    return False


def text_requires_language(text: str, required_term: str) -> bool:
    return any(
        contains_whole_phrase(text, alias)
        for alias in language_search_terms(required_term)
    )


def find_unaccepted_language(
    text: str, accepted_languages: tuple[str, ...]
) -> str | None:
    if not accepted_languages:
        return None
    for group in _LANGUAGE_GROUPS:
        if not any(contains_whole_phrase(text, alias) for alias in group):
            continue
        if not any(language_is_accepted(alias, accepted_languages) for alias in group):
            return group[0]
    return None
