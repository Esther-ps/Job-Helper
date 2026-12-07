"""Rellena snapshots vacíos en SQLite usando el snapshot de recuperación."""

from __future__ import annotations

from job_helper.application.offer_score_store import OfferScoreStore
from job_helper.application.recovery_snapshot import RecoverySelectionSnapshot
from job_helper.application.stale_offer_rescore import _offer_for_record
from job_helper.domain.job_offer import JobOffer, WorkModality
from job_helper.domain.offer_fit import build_offer_fit
from job_helper.domain.work_modality_inference import enrich_offer_modality


def backfill_missing_offer_snapshots(
    score_store: OfferScoreStore,
    *,
    recovery: RecoverySelectionSnapshot | None,
    fit_threshold: int,
) -> int:
    """Persiste fichas mínimas para ids sin ``offer_snapshot`` (sin LinkedIn)."""
    if recovery is None:
        return 0
    if not hasattr(score_store, "list_scored_records"):
        return 0
    if not hasattr(score_store, "offer_snapshot_for"):
        return 0
    by_id = {item.linkedin_id: item for item in recovery.offers}
    updated = 0
    for record in score_store.list_scored_records():
        raw = score_store.offer_snapshot_for(record.linkedin_id)
        if raw:
            continue
        item = by_id.get(record.linkedin_id)
        if item is None:
            continue
        offer = _offer_from_recovery_item(item)
        existing = _offer_for_record(score_store, record)
        if existing is not None and existing.description.strip():
            offer = existing
        fit = build_offer_fit(
            offer=offer,
            score=record.score,
            dimension_scores=record.dimension_scores,
            dimension_statuses=record.dimension_statuses,
            scoring_reliability=record.scoring_reliability,
            scoring_fingerprint=record.scoring_fingerprint,
            explanation=record.explanation,
            strengths=record.strengths,
            unmet_requirements=record.unmet_requirements,
            fit_threshold=fit_threshold,
            explanation_status=record.explanation_status,
            explanation_fields=record.explanation_fields,
        )
        score_store.put(fit)
        updated += 1
    return updated


def _offer_from_recovery_item(item: object) -> JobOffer:
    from job_helper.application.recovery_snapshot import RecoveryOfferSnapshot

    assert isinstance(item, RecoveryOfferSnapshot)
    modality = enrich_offer_modality(
        modality=WorkModality(item.modality),
        title=item.title,
        description="",
    )
    return JobOffer(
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
