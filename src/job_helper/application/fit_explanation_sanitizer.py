"""Validación de textos del explicador antes de persistirlos."""

from __future__ import annotations

from job_helper.application.fit_explainer import FitExplanation
from job_helper.domain.sensitive_text import (
    contains_forbidden_sensitive_text,
    strip_control_characters,
    text_reproduces_source,
)

_MAX_EXPLANATION_LEN = 4_000
_MAX_LIST_ITEMS = 30
_MAX_ITEM_LEN = 500


def sanitize_fit_explanation(
    raw: FitExplanation,
    *,
    offer_description: str = "",
    prompt_offer_description: str = "",
) -> FitExplanation:
    """Descarta explicaciones inválidas, con contacto o copia de la descripción."""
    description_sources = _description_sources(
        offer_description,
        prompt_offer_description,
    )
    explanation = _clean_field(
        raw.explanation,
        max_len=_MAX_EXPLANATION_LEN,
        description_sources=description_sources,
    )
    if not explanation:
        return _empty_explanation()
    strengths = _clean_phrase_list(
        raw.strengths,
        description_sources=description_sources,
    )
    unmet = _clean_phrase_list(
        raw.unmet_requirements,
        description_sources=description_sources,
    )
    return FitExplanation(
        explanation=explanation,
        strengths=strengths,
        unmet_requirements=unmet,
    )


def _empty_explanation() -> FitExplanation:
    return FitExplanation(explanation="", strengths=(), unmet_requirements=())


def _description_sources(
    offer_description: str,
    prompt_offer_description: str,
) -> tuple[str, ...]:
    sources: list[str] = []
    for value in (offer_description, prompt_offer_description):
        stripped = value.strip()
        if stripped and stripped not in sources:
            sources.append(stripped)
    return tuple(sources)


def _clean_phrase_list(
    items: tuple[str, ...],
    *,
    description_sources: tuple[str, ...],
) -> tuple[str, ...]:
    cleaned: list[str] = []
    for item in items[:_MAX_LIST_ITEMS]:
        text = _clean_field(
            str(item),
            max_len=_MAX_ITEM_LEN,
            description_sources=description_sources,
        )
        if text:
            cleaned.append(text)
    return tuple(cleaned)


def _clean_field(
    value: str,
    *,
    max_len: int,
    description_sources: tuple[str, ...],
) -> str:
    without_controls = strip_control_characters(value)
    if not without_controls:
        return ""
    if contains_forbidden_sensitive_text(without_controls):
        return ""
    for source in description_sources:
        if text_reproduces_source(without_controls, source):
            return ""
    if len(without_controls) > max_len:
        return without_controls[:max_len].rstrip()
    return without_controls
