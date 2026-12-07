"""Re-puntúa ofertas persistidas cuya huella o snapshot quedó obsoleto."""

from __future__ import annotations

from job_helper.application.fit_explainer import FitExplainer
from job_helper.application.offer_score_store import OfferScoreRecord, OfferScoreStore
from job_helper.application.offer_scoring import explain_scored_offer
from job_helper.domain.criteria import Criteria
from job_helper.domain.criteria_fingerprint import scoring_criteria_fingerprint
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.offer_fit import OfferFit, OfferScoreStatus, build_offer_fit
from job_helper.domain.offer_scoring import score_offer
from job_helper.domain.work_modality_inference import enrich_offer_modality


def rescore_stale_offers(
    *,
    score_store: OfferScoreStore,
    criteria: Criteria,
    profile_text: str,
    fit_explainer: FitExplainer | None,
) -> tuple[OfferFit, ...]:
    """Actualiza puntuaciones guardadas sin recoger de nuevo en LinkedIn."""
    fingerprint = scoring_criteria_fingerprint(
        criteria,
        profile_text=profile_text,
    )
    if not hasattr(score_store, "list_scored_records"):
        return ()
    records = score_store.list_scored_records()  # type: ignore[attr-defined]
    pending: list[OfferFit] = []
    fit_threshold = criteria.limits.fit_threshold
    for record in records:
        if record.status not in {OfferScoreStatus.SEEN, OfferScoreStatus.DISCARDED}:
            continue
        if record.scoring_fingerprint == fingerprint:
            continue
        offer = _offer_for_record(score_store, record)
        if offer is None:
            continue
        breakdown = score_offer(
            offer,
            criteria=criteria,
            profile_text=profile_text,
        )
        (
            explanation,
            strengths,
            unmet,
            explanation_status,
            explanation_fields,
        ) = explain_scored_offer(
            offer,
            criteria=criteria,
            profile_text=profile_text,
            domain_score=breakdown.total,
            dimension_scores=breakdown.dimensions,
            dimension_statuses=breakdown.dimension_statuses,
            fit_explainer=fit_explainer,
        )
        pending.append(
            build_offer_fit(
                offer=offer,
                score=breakdown.total,
                dimension_scores=breakdown.dimensions,
                dimension_statuses=breakdown.dimension_statuses,
                scoring_reliability=breakdown.scoring_reliability,
                scoring_fingerprint=fingerprint,
                explanation=explanation,
                strengths=strengths,
                unmet_requirements=unmet,
                fit_threshold=fit_threshold,
                explanation_status=explanation_status,
                explanation_fields=explanation_fields,
            )
        )
    return tuple(pending)


def _offer_for_record(
    score_store: OfferScoreStore,
    record: OfferScoreRecord,
) -> JobOffer | None:
    if hasattr(score_store, "offer_snapshot_for"):
        raw = score_store.offer_snapshot_for(record.linkedin_id)  # type: ignore
        if raw:
            from job_helper.domain.offer_snapshot import job_offer_from_snapshot

            offer = job_offer_from_snapshot(raw, linkedin_id=record.linkedin_id)
            if offer is not None:
                return offer
    return _offer_from_recovery_stub(score_store, record.linkedin_id)


def _offer_from_recovery_stub(
    score_store: OfferScoreStore,
    linkedin_id: str,
) -> JobOffer | None:
    snapshot = score_store.load_recovery_snapshot()
    if snapshot is None:
        return None
    for item in snapshot.offers:
        if item.linkedin_id != linkedin_id:
            continue
        from job_helper.domain.job_offer import JobOffer, WorkModality

        modality = WorkModality(item.modality)
        modality = enrich_offer_modality(
            modality=modality,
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
    return None
