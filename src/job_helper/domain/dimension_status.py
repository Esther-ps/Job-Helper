"""Estado de evaluación de cada dimensión de la rúbrica."""

from __future__ import annotations

from enum import StrEnum

from job_helper.domain.model import DomainModel


class DimensionValueStatus(StrEnum):
    """Si la puntuación de una dimensión refleja datos reales."""

    EVALUATED = "evaluated"
    UNKNOWN = "unknown"
    LEGACY = "legacy"


class OfferDimensionStatuses(DomainModel):
    """Estado por dimensión (paralelo a ``OfferDimensionScores``)."""

    stack_fit: DimensionValueStatus
    seniority: DimensionValueStatus
    modality_and_location: DimensionValueStatus
    salary: DimensionValueStatus
    company_trust: DimensionValueStatus
    company_size: DimensionValueStatus

    @classmethod
    def all_evaluated(cls) -> OfferDimensionStatuses:
        return cls.uniform(DimensionValueStatus.EVALUATED)

    @classmethod
    def uniform(cls, status: DimensionValueStatus) -> OfferDimensionStatuses:
        return cls(
            stack_fit=status,
            seniority=status,
            modality_and_location=status,
            salary=status,
            company_trust=status,
            company_size=status,
        )


class ScoringReliability(StrEnum):
    """Fiabilidad global de la puntuación según huecos de información."""

    HIGH = "high"
    LIMITED = "limited"
    LEGACY = "legacy"


def assess_scoring_reliability(
    statuses: OfferDimensionStatuses,
) -> ScoringReliability:
    if any(
        status is DimensionValueStatus.LEGACY
        for status in statuses.model_dump().values()
    ):
        return ScoringReliability.LEGACY
    unknown_count = sum(
        1
        for status in statuses.model_dump().values()
        if status is DimensionValueStatus.UNKNOWN
    )
    if unknown_count >= 3:
        return ScoringReliability.LIMITED
    return ScoringReliability.HIGH
