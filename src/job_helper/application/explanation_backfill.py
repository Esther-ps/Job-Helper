"""Completa explicaciones Groq pendientes sin volver a puntuar ni recoger ofertas."""

from __future__ import annotations

from job_helper.application.fit_explainer import FitExplainer
from job_helper.application.fit_explanation_grounding import (
    stored_explanation_needs_regeneration,
)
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
        offer = _offer_for_record(score_store, record)
        if offer is None:
            continue
        statuses = record.dimension_statuses
        needs_grounding_regen = False
        if (
            record.explanation_status is ExplanationStatus.EVALUATED
            and statuses is not None
        ):
            needs_grounding_regen = stored_explanation_needs_regeneration(
                explanation=record.explanation,
                strengths=record.strengths,
                unmet_requirements=record.unmet_requirements,
                offer=offer,
                profile_text=profile_text,
                domain_score=record.score,
                dimension_scores=record.dimension_scores,
                dimension_statuses=statuses,
            )
        fp_matches = record.scoring_fingerprint == fingerprint
        needs_new = record.explanation_status in pending_statuses and fp_matches
        if needs_grounding_regen:
            needs_new = True
        if not needs_new:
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
            dimension_scores=record.dimension_scores,
            dimension_statuses=statuses,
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
