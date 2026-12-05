"""Caso de uso: ejecutar recogida, puntuación y selección diaria de ofertas."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass

from job_helper.application.fit_explainer import FitExplainer
from job_helper.application.offer_collection import (
    OfferCollectionQuotaExceeded,
    collect_offers,
)
from job_helper.application.offer_memory import OfferMemory
from job_helper.application.offer_score_store import OfferScoreStore
from job_helper.application.offer_scoring import OfferScoreStoreError, score_offers
from job_helper.application.offer_source import OfferSource
from job_helper.application.run_brake import (
    RiskDetectedError,
    RunBlockedError,
    RunBrake,
)
from job_helper.domain.criteria import Criteria
from job_helper.domain.human_pacer import between_steps_delay, startup_delay
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.offer_fit import OfferFit, limit_daily_selection
from job_helper.domain.volume_budget import VolumeBudget
from job_helper.shared.errors import DomainError

RUN_RESULT_FAILED = "failed"
RUN_RESULT_COMPLETED = "completed"
RUN_RESULT_COMPLETED_EMPTY = "completed_empty"
RUN_RESULT_COMPLETED_PARTIAL = "completed_partial"


@dataclass(frozen=True, slots=True)
class DailySelectionResult:
    """Selección diaria (0–5 ofertas) y mensaje cuando no hay candidatas."""

    offers: tuple[OfferFit, ...]
    empty_message: str

    @property
    def has_offers(self) -> bool:
        return bool(self.offers)


@dataclass(frozen=True, slots=True)
class DailySelectionRun:
    """Resultado de selección y estado de ejecución antes del cierre de recursos."""

    selection: DailySelectionResult
    run_result: str


def empty_selection_message(*, fit_threshold: int) -> str:
    return f"Ninguna oferta alcanza el umbral mínimo de encaje ({fit_threshold})."


def resolve_run_result(
    *,
    selection: tuple[OfferFit, ...],
    quota_partial: bool,
) -> str:
    if quota_partial:
        return RUN_RESULT_COMPLETED_PARTIAL
    if selection:
        return RUN_RESULT_COMPLETED
    return RUN_RESULT_COMPLETED_EMPTY


def run_daily_offer_selection(
    *,
    criteria: Criteria,
    profile_text: str,
    source: OfferSource,
    score_store: OfferScoreStore,
    offer_memory: OfferMemory,
    brake: RunBrake,
    fit_explainer: FitExplainer | None = None,
    startup_sleep: Callable[[float], None] = time.sleep,
    between_steps: Callable[[], float] = between_steps_delay,
    step_sleep: Callable[[float], None] = time.sleep,
    finalize_run: bool = True,
) -> DailySelectionResult | DailySelectionRun:
    """Orquesta recogida y puntuación; persiste y devuelve hasta cinco ofertas."""
    startup_sleep(startup_delay())
    try:
        brake.start(limits=criteria.limits)
    except RunBlockedError:
        raise

    run_result = RUN_RESULT_FAILED
    should_finish = True
    try:
        try:
            seen_ids = score_store.seen_ids()
        except DomainError:
            raise
        except Exception as cause:
            raise OfferScoreStoreError(
                message="No se pudo leer el estado de ofertas procesadas.",
                cause=cause,
            ) from cause
        offers, quota_partial = _collect_with_quota_recovery(
            criteria=criteria,
            budget=VolumeBudget(limits=criteria.limits),
            seen_ids=seen_ids,
            source=source,
            brake=brake,
            between_steps=between_steps,
            step_sleep=step_sleep,
        )
        fits = score_offers(
            offers=offers,
            criteria=criteria,
            profile_text=profile_text,
            score_store=score_store,
            offer_memory=offer_memory,
            fit_explainer=fit_explainer,
        )
        selection = limit_daily_selection(fits)
        run_result = resolve_run_result(
            selection=selection,
            quota_partial=quota_partial,
        )
        empty_message = (
            ""
            if selection
            else empty_selection_message(fit_threshold=criteria.limits.fit_threshold)
        )
        selection_result = DailySelectionResult(
            offers=selection,
            empty_message=empty_message,
        )
        if finalize_run:
            return selection_result
        return DailySelectionRun(selection=selection_result, run_result=run_result)
    except RiskDetectedError:
        should_finish = False
        raise
    finally:
        if should_finish and finalize_run:
            _finish_run(brake, result=run_result)


def _collect_with_quota_recovery(
    *,
    criteria: Criteria,
    budget: VolumeBudget,
    seen_ids: frozenset[str],
    source: OfferSource,
    brake: RunBrake,
    between_steps: Callable[[], float],
    step_sleep: Callable[[float], None],
) -> tuple[tuple[JobOffer, ...], bool]:
    try:
        collected, _budget = collect_offers(
            criteria=criteria,
            budget=budget,
            seen_ids=seen_ids,
            source=source,
            brake=brake,
            between_steps=between_steps,
            sleep=step_sleep,
        )
        return collected, False
    except OfferCollectionQuotaExceeded as exc:
        return exc.partial_offers, True


def _finish_run(brake: RunBrake, *, result: str) -> None:
    try:
        brake.finish(result=result)
    except RuntimeError:
        return


def format_daily_selection(fit: OfferFit) -> str:
    """Texto legible con los campos exigidos para una oferta de la selección."""
    offer = fit.offer
    dims = fit.dimension_scores
    if not fit.explanation_evaluated:
        strength_lines = "  (sin evaluar)"
        gap_lines = "  (sin evaluar)"
        explanation = "(sin evaluar)"
    else:
        strength_lines = (
            "\n".join(f"  - {item}" for item in fit.strengths)
            if fit.strengths
            else "  (ninguno)"
        )
        gap_lines = (
            "\n".join(f"  - {item}" for item in fit.unmet_requirements)
            if fit.unmet_requirements
            else "  (ninguno)"
        )
        explanation = fit.explanation.strip() or "(sin explicación)"
    return (
        f"{offer.title}\n"
        f"  Empresa: {offer.company}\n"
        f"  Ubicación: {offer.location}\n"
        f"  Modalidad: {offer.modality.value}\n"
        f"  Enlace: {offer.url}\n"
        f"  Puntuación total: {fit.score}\n"
        f"  Por dimensión: stack_fit={dims.stack_fit}, seniority={dims.seniority}, "
        f"modality_and_location={dims.modality_and_location}, salary={dims.salary}, "
        f"company_trust={dims.company_trust}, company_size={dims.company_size}\n"
        f"  Explicación: {explanation}\n"
        f"  Fortalezas:\n{strength_lines}\n"
        f"  Requisitos no cubiertos:\n{gap_lines}"
    )


def format_daily_selection_report(result: DailySelectionResult) -> str:
    """Informe completo de la selección diaria para mostrar en consola."""
    if not result.has_offers:
        return result.empty_message
    blocks = [format_daily_selection(fit) for fit in result.offers]
    return "\n\n".join(blocks)
