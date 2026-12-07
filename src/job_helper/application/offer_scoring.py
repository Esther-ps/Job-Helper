"""Caso de uso: puntuar ofertas recogidas y devolver las que superan el umbral."""

from __future__ import annotations

from dataclasses import dataclass

from job_helper.application.fit_explainer import FitExplainer, FitExplanation
from job_helper.application.fit_explanation_grounding import grounded_fit_explanation
from job_helper.application.fit_explanation_sanitizer import sanitize_fit_explanation
from job_helper.application.offer_memory import OfferMemory
from job_helper.application.offer_score_store import OfferScoreStore
from job_helper.domain.criteria import Criteria
from job_helper.domain.criteria_fingerprint import scoring_criteria_fingerprint
from job_helper.domain.dimension_status import OfferDimensionStatuses
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.offer_fit import (
    ExplanationFieldStatuses,
    ExplanationStatus,
    OfferDimensionScores,
    OfferFit,
    build_offer_fit,
    filter_by_fit_threshold,
    sort_by_score_desc,
)
from job_helper.domain.offer_scoring import score_offer
from job_helper.domain.sensitive_text import redact_contact_text
from job_helper.shared.errors import DomainError


class FitModelError(Exception):
    """Fallo técnico del modelo de puntuación (legacy)."""

    def __init__(
        self,
        *,
        message: str,
        cause: BaseException | None = None,
    ) -> None:
        self.message = message
        super().__init__(message)
        if cause is not None:
            self.__cause__ = cause


class OfferScoreStoreError(Exception):
    """Fallo técnico al persistir una puntuación."""

    def __init__(
        self,
        *,
        message: str,
        cause: BaseException | None = None,
    ) -> None:
        self.message = message
        super().__init__(message)
        if cause is not None:
            self.__cause__ = cause


@dataclass(frozen=True, slots=True)
class ScoreOffersResult:
    """Lote puntuado en la ejecución y ofertas que superan el umbral."""

    above_threshold: tuple[OfferFit, ...]
    batch: tuple[OfferFit, ...]


def remember_scored_offers(
    offer_memory: OfferMemory,
    batch: tuple[OfferFit, ...],
) -> None:
    """Registra en Mem0 solo tras confirmar persistencia en SQLite."""
    for fit in batch:
        try:
            offer_memory.remember(fit)
        except DomainError:
            raise
        except Exception:
            pass


def score_offers(
    *,
    offers: tuple[JobOffer, ...],
    criteria: Criteria,
    profile_text: str,
    score_store: OfferScoreStore,
    offer_memory: OfferMemory,
    fit_explainer: FitExplainer | None = None,
    persist: bool = True,
) -> ScoreOffersResult:
    """Puntúa con reglas de dominio, persiste opcionalmente y filtra por umbral."""
    scoring_fingerprint = scoring_criteria_fingerprint(
        criteria,
        profile_text=profile_text,
    )
    try:
        known = score_store.scored_ids_for_fingerprint(scoring_fingerprint)
    except DomainError:
        raise
    except Exception as cause:
        raise OfferScoreStoreError(
            message="No se pudo leer el estado de ofertas procesadas.",
            cause=cause,
        ) from cause

    pending: list[OfferFit] = []
    fit_threshold = criteria.limits.fit_threshold
    scored_this_run: set[str] = set()

    for offer in offers:
        linkedin_id = offer.linkedin_id
        if linkedin_id in known or linkedin_id in scored_this_run:
            continue
        scored_this_run.add(linkedin_id)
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
        ) = _explain_offer(
            offer,
            criteria=criteria,
            profile_text=profile_text,
            domain_score=breakdown.total,
            dimension_scores=breakdown.dimensions,
            dimension_statuses=breakdown.dimension_statuses,
            fit_explainer=fit_explainer,
        )

        fit = build_offer_fit(
            offer=offer,
            score=breakdown.total,
            dimension_scores=breakdown.dimensions,
            dimension_statuses=breakdown.dimension_statuses,
            scoring_reliability=breakdown.scoring_reliability,
            scoring_fingerprint=scoring_fingerprint,
            explanation=explanation,
            strengths=strengths,
            unmet_requirements=unmet,
            fit_threshold=fit_threshold,
            explanation_status=explanation_status,
            explanation_fields=explanation_fields,
        )
        pending.append(fit)

    batch = tuple(pending)
    if persist and batch:
        try:
            score_store.put_all(batch)
        except DomainError:
            raise
        except Exception as cause:
            raise OfferScoreStoreError(
                message="No se pudo guardar la puntuación de la oferta.",
                cause=cause,
            ) from cause
        remember_scored_offers(offer_memory, batch)

    above = _finalize_scored(pending, fit_threshold)
    return ScoreOffersResult(above_threshold=above, batch=batch)


def _finalize_scored(
    scored: list[OfferFit],
    fit_threshold: int,
) -> tuple[OfferFit, ...]:
    if not scored:
        return ()
    above_threshold = filter_by_fit_threshold(tuple(scored), fit_threshold)
    return sort_by_score_desc(above_threshold)


def explain_scored_offer(
    offer: JobOffer,
    *,
    criteria: Criteria,
    profile_text: str,
    domain_score: int,
    dimension_scores: OfferDimensionScores,
    dimension_statuses: OfferDimensionStatuses | None = None,
    fit_explainer: FitExplainer | None,
) -> tuple[
    str,
    tuple[str, ...],
    tuple[str, ...],
    ExplanationStatus,
    ExplanationFieldStatuses,
]:
    """Genera explicación Groq opcional para una oferta ya puntuada."""
    return _explain_offer(
        offer,
        criteria=criteria,
        profile_text=profile_text,
        domain_score=domain_score,
        dimension_scores=dimension_scores,
        dimension_statuses=dimension_statuses,
        fit_explainer=fit_explainer,
    )


def _explain_offer(
    offer: JobOffer,
    *,
    criteria: Criteria,
    profile_text: str,
    domain_score: int,
    dimension_scores: OfferDimensionScores,
    dimension_statuses: OfferDimensionStatuses | None = None,
    fit_explainer: FitExplainer | None,
) -> tuple[
    str,
    tuple[str, ...],
    tuple[str, ...],
    ExplanationStatus,
    ExplanationFieldStatuses,
]:
    if fit_explainer is None:
        fields = ExplanationFieldStatuses.uniform(ExplanationStatus.NOT_EVALUATED)
        return "", (), (), ExplanationStatus.NOT_EVALUATED, fields
    try:
        explained = fit_explainer.explain(
            offer,
            criteria=criteria,
            profile_text=profile_text,
            score=domain_score,
            dimension_scores=dimension_scores,
            dimension_statuses=dimension_statuses,
        )
    except DomainError:
        raise
    except Exception:
        fields = ExplanationFieldStatuses.uniform(ExplanationStatus.GENERATION_FAILED)
        return "", (), (), ExplanationStatus.GENERATION_FAILED, fields
    statuses = dimension_statuses or OfferDimensionStatuses.all_evaluated()
    safe = sanitize_fit_explanation(
        explained,
        offer_description=offer.description,
        prompt_offer_description=redact_contact_text(offer.description),
        offer=offer,
        profile_text=profile_text,
        domain_score=domain_score,
        dimension_scores=dimension_scores,
        dimension_statuses=statuses,
    )
    if (
        not safe.explanation.strip()
        and not safe.strengths
        and not safe.unmet_requirements
        and safe.status is ExplanationStatus.EVALUATED
    ):
        fallback = grounded_fit_explanation(
            FitExplanation(explanation="", strengths=(), unmet_requirements=()),
            offer=offer,
            profile_text=profile_text,
            domain_score=domain_score,
            dimension_scores=dimension_scores,
            dimension_statuses=statuses,
        )
        return (
            fallback.explanation,
            fallback.strengths,
            fallback.unmet_requirements,
            ExplanationStatus.EVALUATED,
            ExplanationFieldStatuses.uniform(ExplanationStatus.EVALUATED),
        )
    return (
        safe.explanation,
        safe.strengths,
        safe.unmet_requirements,
        safe.status,
        safe.field_statuses,
    )
