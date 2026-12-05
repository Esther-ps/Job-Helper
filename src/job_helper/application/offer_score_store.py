"""Puerto de persistencia de puntuaciones por oferta."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from job_helper.domain.model import DomainModel
from job_helper.domain.offer_fit import (
    ExplanationStatus,
    OfferDimensionScores,
    OfferFit,
    OfferScoreStatus,
)


class OfferScoreRecord(DomainModel):
    linkedin_id: str
    status: OfferScoreStatus
    score: int
    dimension_scores: OfferDimensionScores
    explanation: str
    strengths: tuple[str, ...]
    unmet_requirements: tuple[str, ...]
    explanation_status: ExplanationStatus = ExplanationStatus.EVALUATED
    criteria_fingerprint: str = ""


@runtime_checkable
class OfferScoreStore(Protocol):
    """Almacén de ids vistos o descartados con su última puntuación."""

    def get(self, linkedin_id: str) -> OfferScoreRecord | None: ...

    def put(self, fit: OfferFit) -> None: ...

    def put_all(self, fits: tuple[OfferFit, ...]) -> None: ...

    def record_exclusion(
        self,
        linkedin_id: str,
        *,
        criteria_fingerprint: str,
    ) -> None: ...

    def collection_skip_ids(self, *, criteria_fingerprint: str) -> frozenset[str]: ...

    def seen_ids(self) -> frozenset[str]: ...
