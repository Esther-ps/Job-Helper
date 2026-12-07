"""Recuperación de selección diaria sin datos de contacto ni descripciones."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from job_helper.application.offer_score_store import OfferScoreStore
from job_helper.application.recovery_snapshot import (
    RecoveryOfferSnapshot,
    RecoverySelectionSnapshot,
)
from job_helper.domain.criteria import Criteria
from job_helper.domain.dimension_status import (
    DimensionValueStatus,
    OfferDimensionStatuses,
)
from job_helper.domain.job_offer import JobOffer, WorkModality
from job_helper.domain.offer_fit import (
    ExplanationFieldStatuses,
    OfferFit,
    OfferScoreStatus,
)
from job_helper.domain.work_modality_inference import enrich_offer_modality


def build_recovery_snapshot(
    *,
    offers: tuple[OfferFit, ...],
    fit_threshold: int,
) -> RecoverySelectionSnapshot | None:
    if not offers:
        return None
    return RecoverySelectionSnapshot(
        saved_at=datetime.now(timezone.utc),
        fit_threshold=fit_threshold,
        offers=tuple(_snapshot_offer(fit) for fit in offers),
    )


def mirror_recovery_json_from_store(
    score_store: OfferScoreStore,
    path: Path,
) -> None:
    """Refleja en disco el snapshot actual de SQLite (fuente principal)."""
    snapshot = score_store.load_recovery_snapshot()
    if snapshot is None:
        return
    write_recovery_snapshot_file(path, snapshot)


def write_recovery_snapshot_file(
    path: Path,
    snapshot: RecoverySelectionSnapshot,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(
        json.dumps(snapshot.model_dump(mode="json"), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    tmp.replace(path)


def load_recovery_snapshot(path: Path) -> RecoverySelectionSnapshot | None:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict):
        return None
    try:
        return RecoverySelectionSnapshot.model_validate(data)
    except ValueError:
        return None


@dataclass(frozen=True, slots=True)
class RecoveredDailySelection:
    offers: tuple[OfferFit, ...]
    empty_message: str


def recover_selection_from_store(
    score_store: OfferScoreStore,
    *,
    snapshot: RecoverySelectionSnapshot,
    criteria: Criteria,
) -> RecoveredDailySelection | None:
    fits: list[OfferFit] = []
    for item in snapshot.offers:
        record = score_store.get(item.linkedin_id)
        if record is None:
            continue
        if record.status is OfferScoreStatus.EXCLUDED:
            continue
        if record.score < criteria.limits.fit_threshold:
            continue
        fields = record.explanation_fields or ExplanationFieldStatuses.uniform(
            record.explanation_status
        )
        modality = enrich_offer_modality(
            modality=WorkModality(item.modality),
            title=item.title,
            description="",
        )
        offer = JobOffer(
            linkedin_id=item.linkedin_id,
            title=item.title,
            company=item.company,
            location=item.location,
            modality=modality,
            description="",
            salary_annual_eur=None,
            seniority="",
            contract_type="",
            sector="",
            url=item.url,
        )
        fits.append(
            OfferFit(
                offer=offer,
                score=record.score,
                dimension_scores=record.dimension_scores,
                dimension_statuses=record.dimension_statuses
                or OfferDimensionStatuses.uniform(DimensionValueStatus.LEGACY),
                scoring_reliability=record.scoring_reliability,
                scoring_fingerprint=record.scoring_fingerprint,
                explanation=record.explanation,
                strengths=record.strengths,
                unmet_requirements=record.unmet_requirements,
                status=record.status,
                explanation_status=record.explanation_status,
                explanation_fields=fields,
            )
        )
    if not fits:
        return None
    return RecoveredDailySelection(offers=tuple(fits), empty_message="")


def historical_offers_for_display(
    score_store: OfferScoreStore,
    *,
    snapshot: RecoverySelectionSnapshot,
    exclude_linkedin_ids: frozenset[str] = frozenset(),
) -> tuple[OfferFit, ...]:
    """Reconstruye ofertas del snapshot de recuperación solo para consulta."""
    fits: list[OfferFit] = []
    for item in snapshot.offers:
        if item.linkedin_id in exclude_linkedin_ids:
            continue
        record = score_store.get(item.linkedin_id)
        if record is None:
            continue
        if record.status is OfferScoreStatus.EXCLUDED:
            continue
        fields = record.explanation_fields or ExplanationFieldStatuses.uniform(
            record.explanation_status
        )
        modality = enrich_offer_modality(
            modality=WorkModality(item.modality),
            title=item.title,
            description="",
        )
        offer = JobOffer(
            linkedin_id=item.linkedin_id,
            title=item.title,
            company=item.company,
            location=item.location,
            modality=modality,
            description="",
            salary_annual_eur=None,
            seniority="",
            contract_type="",
            sector="",
            url=item.url,
        )
        fits.append(
            OfferFit(
                offer=offer,
                score=record.score,
                dimension_scores=record.dimension_scores,
                dimension_statuses=record.dimension_statuses
                or OfferDimensionStatuses.uniform(DimensionValueStatus.LEGACY),
                scoring_reliability=record.scoring_reliability,
                scoring_fingerprint=record.scoring_fingerprint,
                explanation=record.explanation,
                strengths=record.strengths,
                unmet_requirements=record.unmet_requirements,
                status=record.status,
                explanation_status=record.explanation_status,
                explanation_fields=fields,
            )
        )
    return tuple(fits)


def _snapshot_offer(fit: OfferFit) -> RecoveryOfferSnapshot:
    offer = fit.offer
    return RecoveryOfferSnapshot(
        linkedin_id=offer.linkedin_id,
        title=offer.title,
        company=offer.company,
        location=offer.location,
        modality=offer.modality.value,
        url=offer.url,
        score=fit.score,
        explanation_status=fit.explanation_status,
    )
