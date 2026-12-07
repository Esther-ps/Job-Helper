"""Puerto de persistencia de puntuaciones por oferta."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from job_helper.application.collection_skip import CollectionSkipPlan
from job_helper.application.recovery_snapshot import (
    RECOVERY_KEEP,
    RecoveryKeep,
    RecoverySelectionSnapshot,
)
from job_helper.domain.dimension_status import (
    OfferDimensionStatuses,
    ScoringReliability,
)
from job_helper.domain.model import DomainModel
from job_helper.domain.offer_fit import (
    ExplanationFieldStatuses,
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
    explanation_status: ExplanationStatus = ExplanationStatus.NOT_EVALUATED
    explanation_fields: ExplanationFieldStatuses | None = None
    criteria_fingerprint: str = ""
    dimension_statuses: OfferDimensionStatuses | None = None
    scoring_reliability: ScoringReliability = ScoringReliability.LEGACY
    scoring_fingerprint: str = ""


@runtime_checkable
class OfferScoreStore(Protocol):
    """Almacén de ids vistos o descartados con su última puntuación."""

    def get(self, linkedin_id: str) -> OfferScoreRecord | None: ...

    def put(self, fit: OfferFit) -> None: ...

    def put_all(
        self,
        fits: tuple[OfferFit, ...],
        *,
        recovery: RecoverySelectionSnapshot | RecoveryKeep = RECOVERY_KEEP,
    ) -> None: ...

    def load_recovery_snapshot(self) -> RecoverySelectionSnapshot | None: ...

    def record_exclusion(
        self,
        linkedin_id: str,
        *,
        criteria_fingerprint: str,
    ) -> None: ...

    def collection_skip_plan(
        self, *, criteria_fingerprint: str
    ) -> CollectionSkipPlan: ...

    def seen_ids(self) -> frozenset[str]: ...

    def scored_ids_for_fingerprint(
        self, scoring_fingerprint: str
    ) -> frozenset[str]: ...
