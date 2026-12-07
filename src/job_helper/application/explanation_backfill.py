"""Completa explicaciones Groq pendientes sin volver a puntuar ni recoger ofertas."""

from __future__ import annotations

from job_helper.application.fit_explainer import FitExplainer
from job_helper.application.offer_score_store import OfferScoreStore
from job_helper.application.offer_scoring import explain_scored_offer
from job_helper.application.stale_offer_rescore import _offer_for_record
from job_helper.domain.criteria import Criteria
from job_helper.domain.criteria_fingerprint import scoring_criteria_fingerprint
from job_helper.domain.offer_fit import (
    ExplanationStatus,
    OfferFit,
    build_offer_fit,
)


def backfill_pending_explanations(
    *,
    score_store: OfferScoreStore,
    criteria: Criteria,
    profile_text: str,
    fit_explainer: FitExplainer | None,
) -> tuple[OfferFit, ...]:
    """Genera explicaciones Groq sin recalcular puntuaciones ya persistidas."""
    if fit_explainer is None:
        return ()
    if not hasattr(score_store, "list_scored_records"):
        return ()
    fingerprint = scoring_criteria_fingerprint(
        criteria,
        profile_text=profile_text,
    )
    pending_statuses = {
        ExplanationStatus.NOT_EVALUATED,
        ExplanationStatus.GENERATION_FAILED,
    }
    updated: list[OfferFit] = []
    fit_threshold = criteria.limits.fit_threshold
    for record in score_store.list_scored_records():  # type: ignore[attr-defined]
        if record.scoring_fingerprint != fingerprint:
            continue
        if record.explanation_status not in pending_statuses:
            continue
        offer = _offer_for_record(score_store, record)
        if offer is None:
            continue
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
            domain_score=record.score,
            fit_explainer=fit_explainer,
        )
        if explanation_status in pending_statuses:
            continue
        updated.append(
            build_offer_fit(
                offer=offer,
                score=record.score,
                dimension_scores=record.dimension_scores,
                dimension_statuses=record.dimension_statuses,
                scoring_reliability=record.scoring_reliability,
                scoring_fingerprint=record.scoring_fingerprint,
                explanation=explanation,
                strengths=strengths,
                unmet_requirements=unmet,
                fit_threshold=fit_threshold,
                explanation_status=explanation_status,
                explanation_fields=explanation_fields,
            )
        )
    return tuple(updated)
