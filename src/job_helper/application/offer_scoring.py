"""Caso de uso: puntuar ofertas recogidas y devolver las que superan el umbral."""

from __future__ import annotations

from job_helper.application.fit_explainer import FitExplainer
from job_helper.application.offer_memory import OfferMemory
from job_helper.application.offer_score_store import OfferScoreStore
from job_helper.domain.criteria import Criteria
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.offer_fit import (
    OfferFit,
    build_offer_fit,
    filter_by_fit_threshold,
    sort_by_score_desc,
)
from job_helper.domain.offer_scoring import score_offer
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
    known = score_store.seen_ids()
    try:
        known = known | offer_memory.known_ids()
    except Exception:
        pass
    pending = tuple(offer for offer in offers if offer.linkedin_id not in known)

    if not pending:
        return ()

    scored: list[OfferFit] = []
    fit_threshold = criteria.limits.fit_threshold

    for offer in pending:
        domain_score = score_offer(
            offer,
            criteria=criteria,
            profile_text=profile_text,
        )
        explanation, strengths, unmet = _explain_offer(
            offer,
            criteria=criteria,
            profile_text=profile_text,
            domain_score=domain_score,
            fit_explainer=fit_explainer,
        )

        fit = build_offer_fit(
            offer=offer,
            score=domain_score,
            explanation=explanation,
            strengths=strengths,
            unmet_requirements=unmet,
            fit_threshold=fit_threshold,
        )

        try:
            score_store.put(fit)
        except DomainError:
            raise
        except Exception as cause:
            raise OfferScoreStoreError(
                message="No se pudo guardar la puntuación de la oferta.",
                cause=cause,
            ) from cause

        try:
            offer_memory.remember(fit)
        except DomainError:
            raise
        except Exception:
            pass

        scored.append(fit)

    above_threshold = filter_by_fit_threshold(tuple(scored), fit_threshold)
    return sort_by_score_desc(above_threshold)


def _explain_offer(
    offer: JobOffer,
    *,
    criteria: Criteria,
    profile_text: str,
    domain_score: int,
    fit_explainer: FitExplainer | None,
) -> tuple[str, tuple[str, ...], tuple[str, ...]]:
    if fit_explainer is None:
        return "", (), ()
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
        return "", (), ()
    return (
        explained.explanation,
        explained.strengths,
        explained.unmet_requirements,
    )
