"""Puerto de persistencia de puntuaciones por oferta."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from job_helper.domain.model import DomainModel
from job_helper.domain.offer_fit import OfferDimensionScores, OfferFit, OfferScoreStatus


class OfferScoreRecord(DomainModel):
    linkedin_id: str
    status: OfferScoreStatus
    score: int
    dimension_scores: OfferDimensionScores
    explanation: str
    strengths: tuple[str, ...]
    unmet_requirements: tuple[str, ...]


@runtime_checkable
class OfferScoreStore(Protocol):
    """Almacén de ids vistos o descartados con su última puntuación."""

    def get(self, linkedin_id: str) -> OfferScoreRecord | None: ...

    def put(self, fit: OfferFit) -> None: ...

    def put_all(self, fits: tuple[OfferFit, ...]) -> None: ...

    def seen_ids(self) -> frozenset[str]: ...
