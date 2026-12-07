"""Anclaje de explicaciones Groq a datos documentados de la oferta."""

from __future__ import annotations

from job_helper.application.fit_explainer import FitExplanation
from job_helper.domain.dimension_status import (
    DimensionValueStatus,
    OfferDimensionStatuses,
)
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.offer_fit import OfferDimensionScores
from job_helper.domain.profile_stack import parse_stack_domains_for_scoring
from job_helper.domain.text_matching import contains_whole_phrase, normalize_text

_SENIORITY_MARKERS = (
    "junior",
    "senior",
    "principal",
    "lead",
    "graduate",
    "mid-level",
    "entry level",
)

_POSITIVE_STACK_PATTERNS = (
    "buen encaje",
    "buena coincidencia",
    "compatible con",
    "encaja con",
    "coincide con",
    "alinead",
    "encaje técnico alto",
    "encaje tecnico alto",
)


def grounded_fit_explanation(
    raw: FitExplanation,
    *,
    offer: JobOffer,
    profile_text: str,
    domain_score: int,
    dimension_scores: OfferDimensionScores,
    dimension_statuses: OfferDimensionStatuses,
) -> FitExplanation:
    """Filtra atribuciones al perfil o incoherentes con las dimensiones puntuadas."""
    offer_blob = _offer_documentation_blob(offer)
    profile_phrases = _profile_stack_phrases(profile_text)
    explanation = _ground_text(
        raw.explanation,
        offer_blob=offer_blob,
        profile_phrases=profile_phrases,
        dimension_scores=dimension_scores,
        dimension_statuses=dimension_statuses,
        is_strength_field=False,
    )
    strengths = tuple(
        text
        for item in raw.strengths
        if (
            text := _ground_text(
                item,
                offer_blob=offer_blob,
                profile_phrases=profile_phrases,
                dimension_scores=dimension_scores,
                dimension_statuses=dimension_statuses,
                is_strength_field=True,
            )
        )
    )
    unmet = tuple(
        text
        for item in raw.unmet_requirements
        if (
            text := _ground_text(
                item,
                offer_blob=offer_blob,
                profile_phrases=profile_phrases,
                dimension_scores=dimension_scores,
                dimension_statuses=dimension_statuses,
                is_strength_field=False,
            )
        )
    )
    if explanation or strengths or unmet:
        return FitExplanation(
            explanation=explanation,
            strengths=strengths,
            unmet_requirements=unmet,
        )
    return FitExplanation(
        explanation=_deterministic_fallback(
            offer=offer,
            domain_score=domain_score,
            dimension_scores=dimension_scores,
            dimension_statuses=dimension_statuses,
        ),
        strengths=(),
        unmet_requirements=(),
    )


def stored_explanation_needs_regeneration(
    *,
    explanation: str,
    strengths: tuple[str, ...],
    unmet_requirements: tuple[str, ...],
    offer: JobOffer,
    profile_text: str,
    domain_score: int,
    dimension_scores: OfferDimensionScores,
    dimension_statuses: OfferDimensionStatuses,
) -> bool:
    """True si el texto persistido no pasaría el anclaje actual."""
    raw = FitExplanation(
        explanation=explanation,
        strengths=strengths,
        unmet_requirements=unmet_requirements,
    )
    grounded = grounded_fit_explanation(
        raw,
        offer=offer,
        profile_text=profile_text,
        domain_score=domain_score,
        dimension_scores=dimension_scores,
        dimension_statuses=dimension_statuses,
    )
    if not explanation.strip() and not strengths and not unmet_requirements:
        return False
    return (
        grounded.explanation,
        grounded.strengths,
        grounded.unmet_requirements,
    ) != (
        raw.explanation,
        raw.strengths,
        raw.unmet_requirements,
    )


def _ground_text(
    text: str,
    *,
    offer_blob: str,
    profile_phrases: tuple[str, ...],
    dimension_scores: OfferDimensionScores,
    dimension_statuses: OfferDimensionStatuses,
    is_strength_field: bool,
) -> str:
    cleaned = text.strip()
    if not cleaned:
        return ""
    if _frames_candidate_preferences_as_offer(
        cleaned, is_strength_field=is_strength_field
    ):
        return ""
    if _attributes_profile_stack_to_offer(
        cleaned,
        offer_blob=offer_blob,
        profile_phrases=profile_phrases,
    ):
        return ""
    if _incoherent_seniority_claim(
        cleaned,
        offer_blob=offer_blob,
        dimension_statuses=dimension_statuses,
    ):
        return ""
    if _incoherent_stack_claim(
        cleaned,
        offer_blob=offer_blob,
        dimension_scores=dimension_scores,
        dimension_statuses=dimension_statuses,
        is_strength_field=is_strength_field,
    ):
        return ""
    return cleaned


def _offer_documentation_blob(offer: JobOffer) -> str:
    parts = [
        offer.title,
        offer.description,
        offer.seniority,
        offer.sector,
        offer.contract_type,
        offer.company,
        offer.location,
    ]
    return normalize_text("\n".join(part for part in parts if part.strip()))


def _profile_stack_phrases(profile_text: str) -> tuple[str, ...]:
    phrases: list[str] = []
    for domain in parse_stack_domains_for_scoring(profile_text):
        if domain.name.strip():
            phrases.append(domain.name.strip())
        phrases.extend(domain.mastered)
        phrases.extend(domain.learning)
    seen: set[str] = set()
    ordered: list[str] = []
    for phrase in phrases:
        key = phrase.strip().casefold()
        if not key or key in seen:
            continue
        seen.add(key)
        ordered.append(phrase.strip())
    return tuple(ordered)


def _frames_candidate_preferences_as_offer(
    text: str, *, is_strength_field: bool
) -> bool:
    lowered = normalize_text(text)
    markers = (
        "tu preferencia",
        "tus habilidades",
        "tu perfil",
        "tu objetivo",
        "la candidat",
        "el candidat",
        "coincide con tu",
        "alineado con tu",
        "alineada con tu",
    )
    if any(marker in lowered for marker in markers):
        return True
    if is_strength_field and ("candidat" in lowered or lowered.startswith("tu ")):
        return True
    return False


def _attributes_profile_stack_to_offer(
    text: str,
    *,
    offer_blob: str,
    profile_phrases: tuple[str, ...],
) -> bool:
    for phrase in profile_phrases:
        if len(phrase) < 2:
            continue
        if not contains_whole_phrase(text, phrase):
            continue
        if contains_whole_phrase(offer_blob, phrase):
            continue
        return True
    return False


def _incoherent_seniority_claim(
    text: str,
    *,
    offer_blob: str,
    dimension_statuses: OfferDimensionStatuses,
) -> bool:
    if dimension_statuses.seniority is not DimensionValueStatus.UNKNOWN:
        return False
    lowered = normalize_text(text)
    for marker in _SENIORITY_MARKERS:
        if marker not in lowered:
            continue
        if marker in offer_blob or contains_whole_phrase(offer_blob, marker):
            continue
        return True
    return False


def _incoherent_stack_claim(
    text: str,
    *,
    offer_blob: str,
    dimension_scores: OfferDimensionScores,
    dimension_statuses: OfferDimensionStatuses,
    is_strength_field: bool,
) -> bool:
    if dimension_statuses.stack_fit is not DimensionValueStatus.EVALUATED:
        return False
    if dimension_scores.stack_fit > 0:
        return False
    lowered = normalize_text(text)
    if is_strength_field:
        return True
    for pattern in _POSITIVE_STACK_PATTERNS:
        if pattern in lowered and not offer_blob.strip():
            return True
    return False


def _deterministic_fallback(
    *,
    offer: JobOffer,
    domain_score: int,
    dimension_scores: OfferDimensionScores,
    dimension_statuses: OfferDimensionStatuses,
) -> str:
    offer_blob = _offer_documentation_blob(offer)
    sparse = not offer.description.strip() and len(offer_blob) < 40
    stack_zero = (
        dimension_statuses.stack_fit is DimensionValueStatus.EVALUATED
        and dimension_scores.stack_fit == 0
    )
    if sparse or stack_zero:
        return (
            "Con la información documentada de la oferta no puede determinarse un "
            f"encaje detallado; la puntuación automática ({domain_score}) ya refleja "
            "los huecos de la ficha."
        )
    return (
        "La explicación generada no podía anclarse a datos documentados de la "
        f"oferta; la puntuación automática ({domain_score}) sigue siendo la referencia."
    )
