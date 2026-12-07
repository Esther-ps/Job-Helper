"""Sincroniza la shortlist de recuperación con el almacén SQLite."""

from __future__ import annotations

from job_helper.application.daily_selection_recovery import build_recovery_snapshot
from job_helper.application.offer_score_store import OfferScoreStore
from job_helper.application.recovery_snapshot import (
    RECOVERY_KEEP,
    RecoveryKeep,
    RecoverySelectionSnapshot,
)
from job_helper.domain.criteria import Criteria
from job_helper.domain.criteria_fingerprint import scoring_criteria_fingerprint
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.offer_fit import (
    ExplanationFieldStatuses,
    OfferFit,
    OfferScoreStatus,
)


def persist_recovery_snapshot(
    score_store: OfferScoreStore,
    *,
    criteria: Criteria,
    profile_text: str,
    selection: tuple[OfferFit, ...],
) -> RecoverySelectionSnapshot | RecoveryKeep:
    """Escribe en SQLite la shortlist vigente (selección actual o almacén)."""
    if selection:
        snapshot = build_recovery_snapshot(
            offers=selection,
            fit_threshold=criteria.limits.fit_threshold,
        )
        if snapshot is not None:
            score_store.put_all((), recovery=snapshot)
        return snapshot or RECOVERY_KEEP
    snapshot = _snapshot_from_store(
        score_store,
        criteria=criteria,
        profile_text=profile_text,
    )
    if snapshot is None:
        if hasattr(score_store, "clear_recovery_snapshot"):
            score_store.clear_recovery_snapshot()  # type: ignore[attr-defined]
        return RECOVERY_KEEP
    score_store.put_all((), recovery=snapshot)
    return snapshot


def _snapshot_from_store(
    score_store: OfferScoreStore,
    *,
    criteria: Criteria,
    profile_text: str,
) -> RecoverySelectionSnapshot | None:
    if not hasattr(score_store, "list_scored_records"):
        return None
    fingerprint = scoring_criteria_fingerprint(
        criteria,
        profile_text=profile_text,
    )
    threshold = criteria.limits.fit_threshold
    fits: list[OfferFit] = []
    for record in score_store.list_scored_records():  # type: ignore[attr-defined]
        if record.scoring_fingerprint != fingerprint:
            continue
        if record.score < threshold:
            continue
        if record.status not in {OfferScoreStatus.SEEN, OfferScoreStatus.DISCARDED}:
            continue
        offer = _offer_for_recovery(score_store, record.linkedin_id)
        if offer is None:
            continue
        fields = record.explanation_fields or ExplanationFieldStatuses.uniform(
            record.explanation_status
        )
        fits.append(
            OfferFit(
                offer=offer,
                score=record.score,
                dimension_scores=record.dimension_scores,
                dimension_statuses=record.dimension_statuses,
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
    return build_recovery_snapshot(
        offers=tuple(fits),
        fit_threshold=threshold,
    )


def _offer_for_recovery(
    score_store: OfferScoreStore,
    linkedin_id: str,
) -> JobOffer | None:
    from job_helper.application.stale_offer_rescore import _offer_for_record

    record = score_store.get(linkedin_id)
    if record is None:
        return None
    return _offer_for_record(score_store, record)
