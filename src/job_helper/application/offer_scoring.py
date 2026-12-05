"""Caso de uso: puntuar ofertas recogidas y devolver las que superan el umbral."""

from __future__ import annotations

from job_helper.application.fit_explainer import FitExplainer
from job_helper.application.fit_explanation_sanitizer import sanitize_fit_explanation
from job_helper.application.offer_memory import OfferMemory
from job_helper.application.offer_score_store import OfferScoreStore
from job_helper.domain.criteria import Criteria
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.offer_fit import (
    ExplanationStatus,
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


def score_offers(
    *,
    offers: tuple[JobOffer, ...],
    criteria: Criteria,
    profile_text: str,
    score_store: OfferScoreStore,
    offer_memory: OfferMemory,
    fit_explainer: FitExplainer | None = None,
) -> tuple[OfferFit, ...]:
    """Puntúa con reglas de dominio, persiste y devuelve las que pasan el umbral."""
    try:
        known = score_store.seen_ids()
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
        explanation, strengths, unmet, explanation_status = _explain_offer(
            offer,
            criteria=criteria,
            profile_text=profile_text,
            domain_score=breakdown.total,
            fit_explainer=fit_explainer,
        )

        fit = build_offer_fit(
            offer=offer,
            score=breakdown.total,
            dimension_scores=breakdown.dimensions,
            explanation=explanation,
            strengths=strengths,
            unmet_requirements=unmet,
            fit_threshold=fit_threshold,
            explanation_status=explanation_status,
        )
        pending.append(fit)

    try:
        score_store.put_all(tuple(pending))
    except DomainError:
        raise
    except Exception as cause:
        raise OfferScoreStoreError(
            message="No se pudo guardar la puntuación de la oferta.",
            cause=cause,
        ) from cause

    for fit in pending:
        try:
            offer_memory.remember(fit)
        except DomainError:
            raise
        except Exception:
            pass

    return _finalize_scored(pending, fit_threshold)


def _finalize_scored(
    scored: list[OfferFit],
    fit_threshold: int,
) -> tuple[OfferFit, ...]:
    if not scored:
        return ()
    above_threshold = filter_by_fit_threshold(tuple(scored), fit_threshold)
    return sort_by_score_desc(above_threshold)


def _explain_offer(
    offer: JobOffer,
    *,
    criteria: Criteria,
    profile_text: str,
    domain_score: int,
    fit_explainer: FitExplainer | None,
) -> tuple[str, tuple[str, ...], tuple[str, ...], ExplanationStatus]:
    if fit_explainer is None:
        return "", (), (), ExplanationStatus.NOT_EVALUATED
    try:
        explained = fit_explainer.explain(
            offer,
            criteria=criteria,
            profile_text=profile_text,
            score=domain_score,
        )
    except DomainError:
        raise
    except Exception:
        return "", (), (), ExplanationStatus.NOT_EVALUATED
    safe = sanitize_fit_explanation(
        explained,
        offer_description=offer.description,
        prompt_offer_description=redact_contact_text(offer.description),
    )
    return (
        safe.explanation,
        safe.strengths,
        safe.unmet_requirements,
        safe.status,
    )
