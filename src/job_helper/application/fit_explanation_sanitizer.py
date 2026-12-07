"""Validación de textos del explicador antes de persistirlos."""

from __future__ import annotations

from dataclasses import dataclass

from job_helper.application.fit_explainer import FitExplanation
from job_helper.application.fit_explanation_grounding import grounded_fit_explanation
from job_helper.domain.dimension_status import OfferDimensionStatuses
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.offer_fit import (
    ExplanationFieldStatuses,
    ExplanationStatus,
    OfferDimensionScores,
)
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
    field_statuses: ExplanationFieldStatuses


def sanitize_fit_explanation(
    raw: FitExplanation,
    *,
    offer_description: str = "",
    prompt_offer_description: str = "",
    offer: JobOffer | None = None,
    profile_text: str = "",
    domain_score: int | None = None,
    dimension_scores: OfferDimensionScores | None = None,
    dimension_statuses: OfferDimensionStatuses | None = None,
) -> SanitizedFitExplanation:
    """Descarta explicaciones inválidas, con contacto o copia de la descripción."""
    if (
        offer is not None
        and dimension_scores is not None
        and dimension_statuses is not None
        and domain_score is not None
    ):
        raw = grounded_fit_explanation(
            raw,
            offer=offer,
            profile_text=profile_text,
            domain_score=domain_score,
            dimension_scores=dimension_scores,
            dimension_statuses=dimension_statuses,
        )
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
    field_statuses = _field_statuses(
        raw=raw,
        explanation=explanation,
        strengths=strengths,
        unmet=unmet,
    )
    status = _resolve_explanation_status(
        raw_had_content=raw_had_content,
        field_statuses=field_statuses,
        explanation=explanation,
        strengths=strengths,
        unmet=unmet,
    )
    return SanitizedFitExplanation(
        explanation=explanation,
        strengths=strengths,
        unmet_requirements=unmet,
        status=status,
        field_statuses=field_statuses,
    )


def _field_statuses(
    *,
    raw: FitExplanation,
    explanation: str,
    strengths: tuple[str, ...],
    unmet: tuple[str, ...],
) -> ExplanationFieldStatuses:
    return ExplanationFieldStatuses(
        explanation=_single_field_status(raw.explanation, explanation),
        strengths=_list_field_status(raw.strengths, strengths),
        unmet_requirements=_list_field_status(raw.unmet_requirements, unmet),
    )


def _single_field_status(raw_value: str, cleaned: str) -> ExplanationStatus:
    if not raw_value.strip():
        return ExplanationStatus.EVALUATED
    if cleaned:
        return ExplanationStatus.EVALUATED
    return ExplanationStatus.REJECTED


def _list_field_status(
    raw_items: tuple[str, ...],
    cleaned_items: tuple[str, ...],
) -> ExplanationStatus:
    raw_kept = [item.strip() for item in raw_items if item.strip()]
    if not raw_kept:
        return ExplanationStatus.EVALUATED
    if cleaned_items:
        if len(cleaned_items) < len(raw_kept):
            return ExplanationStatus.PARTIALLY_REJECTED
        return ExplanationStatus.EVALUATED
    return ExplanationStatus.REJECTED


def _resolve_explanation_status(
    *,
    raw_had_content: bool,
    field_statuses: ExplanationFieldStatuses,
    explanation: str,
    strengths: tuple[str, ...],
    unmet: tuple[str, ...],
) -> ExplanationStatus:
    if not raw_had_content:
        return ExplanationStatus.EVALUATED
    safe_has_content = bool(explanation) or bool(strengths) or bool(unmet)
    if not safe_has_content:
        return ExplanationStatus.REJECTED
    values = (
        field_statuses.explanation,
        field_statuses.strengths,
        field_statuses.unmet_requirements,
    )
    if any(
        status in {ExplanationStatus.REJECTED, ExplanationStatus.PARTIALLY_REJECTED}
        for status in values
    ):
        return ExplanationStatus.PARTIALLY_REJECTED
    return ExplanationStatus.EVALUATED


def _raw_had_content(raw: FitExplanation) -> bool:
    if raw.explanation.strip():
        return True
    if any(item.strip() for item in raw.strengths):
        return True
    return any(item.strip() for item in raw.unmet_requirements)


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
