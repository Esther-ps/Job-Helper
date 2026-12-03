"""Equivalencias de idiomas en exclusiones."""

from job_helper.domain.language_equivalences import (
    language_search_terms,
    text_requires_language,
)


def test_language_search_terms_expands_spanish_to_aliases() -> None:
    aliases = language_search_terms("alemán")
    assert "german" in aliases
    assert "alemán" in aliases


def test_text_requires_language_accepts_english_variant() -> None:
    assert text_requires_language("German native speaker", "alemán")
