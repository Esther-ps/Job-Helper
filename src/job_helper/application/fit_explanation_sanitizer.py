"""Validación de textos del explicador antes de persistirlos."""

from __future__ import annotations

from dataclasses import dataclass

from job_helper.application.fit_explainer import FitExplanation
from job_helper.domain.offer_fit import ExplanationStatus
from job_helper.domain.sensitive_text import (
    contains_forbidden_sensitive_text,
    strip_control_characters,
    text_reproduces_source,
)

_MAX_EXPLANATION_LEN = 4_000
_MAX_LIST_ITEMS = 30
_MAX_ITEM_LEN = 500


@dataclass(frozen=True, slots=True)
class SanitizedFitExplanation:
    explanation: str
    strengths: tuple[str, ...]
    unmet_requirements: tuple[str, ...]
    status: ExplanationStatus


def sanitize_fit_explanation(
    raw: FitExplanation,
    *,
    offer_description: str = "",
    prompt_offer_description: str = "",
) -> SanitizedFitExplanation:
    """Descarta explicaciones inválidas, con contacto o copia de la descripción."""
    description_sources = _description_sources(
        offer_description,
        prompt_offer_description,
    )
    raw_had_content = _raw_had_content(raw)
    explanation = _clean_field(
        raw.explanation,
        max_len=_MAX_EXPLANATION_LEN,
        description_sources=description_sources,
    )
    strengths = _clean_phrase_list(
        raw.strengths,
        description_sources=description_sources,
    )
    unmet = _clean_phrase_list(
        raw.unmet_requirements,
        description_sources=description_sources,
    )
    status = _resolve_explanation_status(
        raw=raw,
        raw_had_content=raw_had_content,
        explanation=explanation,
        strengths=strengths,
        unmet=unmet,
    )
    return SanitizedFitExplanation(
        explanation=explanation,
        strengths=strengths,
        unmet_requirements=unmet,
        status=status,
    )


def _resolve_explanation_status(
    *,
    raw: FitExplanation,
    raw_had_content: bool,
    explanation: str,
    strengths: tuple[str, ...],
    unmet: tuple[str, ...],
) -> ExplanationStatus:
    if not raw_had_content:
        return ExplanationStatus.EVALUATED
    safe_has_content = bool(explanation) or bool(strengths) or bool(unmet)
    if not safe_has_content:
        return ExplanationStatus.REJECTED
    if (
        _field_was_stripped(raw.explanation, explanation)
        or _list_was_stripped(raw.strengths, strengths)
        or _list_was_stripped(raw.unmet_requirements, unmet)
    ):
        return ExplanationStatus.PARTIALLY_REJECTED
    return ExplanationStatus.EVALUATED


def _raw_had_content(raw: FitExplanation) -> bool:
    if raw.explanation.strip():
        return True
    if any(item.strip() for item in raw.strengths):
        return True
    return any(item.strip() for item in raw.unmet_requirements)


def _field_was_stripped(raw_value: str, cleaned: str) -> bool:
    return bool(raw_value.strip()) and not cleaned


def _list_was_stripped(
    raw_items: tuple[str, ...],
    cleaned_items: tuple[str, ...],
) -> bool:
    raw_kept = [item.strip() for item in raw_items if item.strip()]
    if not raw_kept:
        return False
    return len(cleaned_items) < len(raw_kept)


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
