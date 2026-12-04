"""Caso de uso: puntuar ofertas recogidas y devolver las que superan el umbral."""

from __future__ import annotations

from job_helper.application.fit_model import FitModel
from job_helper.application.offer_memory import OfferMemory
from job_helper.application.offer_score_store import OfferScoreStore
from job_helper.domain.criteria import Criteria
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.offer_fit import (
    OfferFit,
    filter_by_fit_threshold,
    finalize_model_fit,
    sort_by_score_desc,
)
from job_helper.shared.errors import DomainError


class FitModelError(Exception):
    """Fallo técnico del modelo de puntuación."""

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
    fit_model: FitModel,
    score_store: OfferScoreStore,
    offer_memory: OfferMemory,
) -> tuple[OfferFit, ...]:
    """Puntúa ofertas nuevas, persiste y devuelve las que pasan el umbral."""
    known = score_store.seen_ids() | offer_memory.known_ids()
    pending = tuple(offer for offer in offers if offer.linkedin_id not in known)

    if not pending:
        return ()

    scored: list[OfferFit] = []
    fit_threshold = criteria.limits.fit_threshold

    for offer in pending:
        try:
            raw = fit_model.score(
                offer,
                criteria=criteria,
                profile_text=profile_text,
            )
        except DomainError:
            raise
        except Exception as cause:
            raise FitModelError(
                message="No se pudo puntuar la oferta con el modelo.",
                cause=cause,
            ) from cause

        fit = finalize_model_fit(raw, fit_threshold=fit_threshold)

        try:
            score_store.put(fit)
            offer_memory.remember(fit)
        except DomainError:
            raise
        except Exception as cause:
            raise OfferScoreStoreError(
                message="No se pudo guardar la puntuación de la oferta.",
                cause=cause,
            ) from cause

        scored.append(fit)

    above_threshold = filter_by_fit_threshold(tuple(scored), fit_threshold)
    return sort_by_score_desc(above_threshold)
