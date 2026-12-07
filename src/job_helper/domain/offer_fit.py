"""Resultado de encaje de una oferta y reglas de umbral y orden."""

from __future__ import annotations

from enum import StrEnum

from pydantic import Field

from job_helper.domain.dimension_status import (
    OfferDimensionStatuses,
    ScoringReliability,
)
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.model import DomainModel
from job_helper.shared.errors import fail

DAILY_SELECTION_MAX = 5


class OfferScoreStatus(StrEnum):
    SEEN = "seen"
    DISCARDED = "discarded"
    EXCLUDED = "excluded"
    DETAIL_UNREADABLE = "detail_unreadable"


class ExplanationStatus(StrEnum):
    NOT_EVALUATED = "not_evaluated"
    GENERATION_FAILED = "generation_failed"
    REJECTED = "rejected"
    PARTIALLY_REJECTED = "partially_rejected"
    EVALUATED = "evaluated"


class ExplanationFieldStatuses(DomainModel):
    """Estado de presentación por apartado de la explicación Groq."""

    explanation: ExplanationStatus = ExplanationStatus.EVALUATED
    strengths: ExplanationStatus = ExplanationStatus.EVALUATED
    unmet_requirements: ExplanationStatus = ExplanationStatus.EVALUATED

    @classmethod
    def uniform(cls, status: ExplanationStatus) -> ExplanationFieldStatuses:
        return cls(
            explanation=status,
            strengths=status,
            unmet_requirements=status,
        )


class OfferDimensionScores(DomainModel):
    """Puntuación 0–100 de cada dimensión de la rúbrica."""

    stack_fit: int
    seniority: int
    modality_and_location: int
    salary: int
    company_trust: int
    company_size: int


class OfferFit(DomainModel):
    offer: JobOffer
    score: int
    dimension_scores: OfferDimensionScores
    dimension_statuses: OfferDimensionStatuses = Field(
        default_factory=OfferDimensionStatuses.all_evaluated
    )
    scoring_reliability: ScoringReliability = ScoringReliability.HIGH
    scoring_fingerprint: str = ""
    explanation: str
    strengths: tuple[str, ...]
    unmet_requirements: tuple[str, ...]
    status: OfferScoreStatus
    explanation_status: ExplanationStatus = ExplanationStatus.NOT_EVALUATED
    explanation_fields: ExplanationFieldStatuses = Field(
        default_factory=lambda: ExplanationFieldStatuses.uniform(
            ExplanationStatus.NOT_EVALUATED
        )
    )


def validate_fit_score(score: int) -> None:
    """Comprueba que la puntuación está en el rango permitido (0–100)."""
    if score < 0 or score > 100:
        fail("offer_fit", "invalid")


def validate_dimension_scores(dimensions: OfferDimensionScores) -> None:
    for value in dimensions.model_dump().values():
        if not isinstance(value, int) or value < 0 or value > 100:
            fail("offer_fit", "invalid")


def resolve_offer_score_status(score: int, *, fit_threshold: int) -> OfferScoreStatus:
    if score < fit_threshold:
        return OfferScoreStatus.DISCARDED
    return OfferScoreStatus.SEEN


def build_offer_fit(
    *,
    offer: JobOffer,
    score: int,
    dimension_scores: OfferDimensionScores,
    dimension_statuses: OfferDimensionStatuses | None = None,
    scoring_reliability: ScoringReliability = ScoringReliability.HIGH,
    scoring_fingerprint: str = "",
    explanation: str,
    strengths: tuple[str, ...],
    unmet_requirements: tuple[str, ...],
    fit_threshold: int,
    explanation_status: ExplanationStatus = ExplanationStatus.NOT_EVALUATED,
    explanation_fields: ExplanationFieldStatuses | None = None,
) -> OfferFit:
    """Construye un ``OfferFit`` validando la puntuación y asignando el estado."""
    validate_fit_score(score)
    validate_dimension_scores(dimension_scores)
    return OfferFit(
        offer=offer,
        score=score,
        dimension_scores=dimension_scores,
        dimension_statuses=dimension_statuses or OfferDimensionStatuses.all_evaluated(),
        scoring_reliability=scoring_reliability,
        scoring_fingerprint=scoring_fingerprint,
        explanation=explanation,
        strengths=strengths,
        unmet_requirements=unmet_requirements,
        status=resolve_offer_score_status(score, fit_threshold=fit_threshold),
        explanation_status=explanation_status,
        explanation_fields=explanation_fields
        or ExplanationFieldStatuses.uniform(explanation_status),
    )


def finalize_model_fit(
    raw: OfferFit,
    *,
    fit_threshold: int,
) -> OfferFit:
    """Valida la salida del modelo y fija el estado según el umbral."""
    validate_fit_score(raw.score)
    return raw.model_copy(
        update={
            "status": resolve_offer_score_status(
                raw.score,
                fit_threshold=fit_threshold,
            ),
        }
    )


def filter_by_fit_threshold(
    fits: tuple[OfferFit, ...],
    threshold: int,
) -> tuple[OfferFit, ...]:
    """Conserva solo ofertas con puntuación mayor o igual que ``threshold``."""
    return tuple(fit for fit in fits if fit.score >= threshold)


def sort_by_score_desc(fits: tuple[OfferFit, ...]) -> tuple[OfferFit, ...]:
    """Ordena por puntuación descendente; empate estable por ``linkedin_id``."""
    return tuple(
        sorted(
            fits,
            key=lambda fit: (-fit.score, fit.offer.linkedin_id),
        )
    )


def limit_daily_selection(
    fits: tuple[OfferFit, ...],
    *,
    max_count: int = DAILY_SELECTION_MAX,
) -> tuple[OfferFit, ...]:
    """Recorta la selección diaria sin rellenar por debajo del umbral."""
    if max_count <= 0:
        return ()
    return fits[:max_count]
