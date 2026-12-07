"""Caso de uso: ejecutar recogida, puntuación y selección diaria de ofertas."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from job_helper.application.collection_skip import CollectionSkipPlan
from job_helper.application.daily_selection_recovery import (
    mirror_recovery_json_from_store,
)
from job_helper.application.explanation_backfill import backfill_pending_explanations
from job_helper.application.fit_explainer import FitExplainer
from job_helper.application.offer_collection import (
    OfferCollectionQuotaExceeded,
    collect_offers,
)
from job_helper.application.offer_memory import OfferMemory
from job_helper.application.offer_score_store import OfferScoreStore
from job_helper.application.offer_scoring import (
    OfferScoreStoreError,
    remember_scored_offers,
    score_offers,
)
from job_helper.application.offer_snapshot_backfill import (
    backfill_missing_offer_snapshots,
)
from job_helper.application.offer_source import OfferSource
from job_helper.application.recovery_snapshot import RECOVERY_KEEP
from job_helper.application.recovery_sync import persist_recovery_snapshot
from job_helper.application.run_brake import (
    RiskDetectedError,
    RunBlockedError,
    RunBrake,
)
from job_helper.application.selection_diagnostics import (
    CollectionDiagnostics,
    SelectionDiagnostics,
    build_scoring_diagnostics,
    empty_collection_diagnostics,
    empty_selection_diagnostics,
    resolve_empty_message,
)
from job_helper.application.stale_offer_rescore import rescore_stale_offers
from job_helper.domain.criteria import Criteria
from job_helper.domain.criteria_fingerprint import (
    exclusion_criteria_fingerprint,
    scoring_criteria_fingerprint,
)
from job_helper.domain.human_pacer import between_steps_delay, startup_delay
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.offer_fit import (
    ExplanationStatus,
    OfferFit,
    limit_daily_selection,
)
from job_helper.domain.volume_budget import VolumeBudget
from job_helper.shared.errors import DomainError

RUN_RESULT_FAILED = "failed"
RUN_RESULT_COMPLETED = "completed"
RUN_RESULT_COMPLETED_EMPTY = "completed_empty"
RUN_RESULT_COMPLETED_PARTIAL = "completed_partial"


class DailySelectionIncompleteError(Exception):
    """Selección calculada, pero la ejecución no terminó por completo."""

    def __init__(
        self,
        *,
        selection: DailySelectionResult,
        message: str,
        cause: BaseException | None = None,
    ) -> None:
        self.selection = selection
        self.message = message
        super().__init__(message)
        if cause is not None:
            self.__cause__ = cause


@dataclass(frozen=True, slots=True)
class DailySelectionResult:
    """Selección diaria (0–5 ofertas) y mensaje cuando no hay candidatas."""

    offers: tuple[OfferFit, ...]
    empty_message: str
    diagnostics: SelectionDiagnostics = empty_selection_diagnostics()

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
    recovery_path: Path | None = None,
) -> DailySelectionResult | DailySelectionRun:
    """Orquesta recogida y puntuación; persiste y devuelve hasta cinco ofertas."""
    startup_sleep(startup_delay())
    try:
        brake.start(limits=criteria.limits)
    except RunBlockedError:
        raise

    run_result = RUN_RESULT_FAILED
    should_finish = True
    rescored_count = 0
    try:
        try:
            criteria_fingerprint = exclusion_criteria_fingerprint(criteria)
            scoring_fingerprint = scoring_criteria_fingerprint(
                criteria,
                profile_text=profile_text,
            )
            recovery_snap = score_store.load_recovery_snapshot()
            backfill_missing_offer_snapshots(
                score_store,
                recovery=recovery_snap,
                fit_threshold=criteria.limits.fit_threshold,
            )
            rescored_batch = rescore_stale_offers(
                score_store=score_store,
                criteria=criteria,
                profile_text=profile_text,
                fit_explainer=fit_explainer,
            )
            rescored_count = len(rescored_batch)
            if rescored_batch:
                score_store.put_all(rescored_batch, recovery=RECOVERY_KEEP)
                remember_scored_offers(offer_memory, rescored_batch)
            skip_plan = score_store.collection_skip_plan(
                criteria_fingerprint=criteria_fingerprint,
                scoring_fingerprint=scoring_fingerprint,
            )
        except DomainError:
            raise
        except Exception as cause:
            raise OfferScoreStoreError(
                message="No se pudo leer el estado de ofertas procesadas.",
                cause=cause,
            ) from cause

        def record_exclusion(linkedin_id: str) -> None:
            score_store.record_exclusion(
                linkedin_id,
                criteria_fingerprint=criteria_fingerprint,
            )

        offers, quota_partial, collection_diagnostics = _collect_with_quota_recovery(
            criteria=criteria,
            budget=VolumeBudget(limits=criteria.limits),
            skip_plan=skip_plan,
            source=source,
            brake=brake,
            record_exclusion=record_exclusion,
            between_steps=between_steps,
            step_sleep=step_sleep,
        )
        scored = score_offers(
            offers=offers,
            criteria=criteria,
            profile_text=profile_text,
            score_store=score_store,
            offer_memory=offer_memory,
            fit_explainer=fit_explainer,
            persist=False,
        )
        selection = limit_daily_selection(scored.above_threshold)
        scoring_diag = build_scoring_diagnostics(
            scored.batch,
            fit_threshold=criteria.limits.fit_threshold,
            selected_count=len(selection),
        )
        if rescored_count:
            scoring_diag = replace(
                scoring_diag,
                rescored_from_store=rescored_count,
            )
        diagnostics = SelectionDiagnostics(
            collection=collection_diagnostics,
            scoring=scoring_diag,
        )
        empty_message = (
            ""
            if selection
            else resolve_empty_message(
                diagnostics,
                fit_threshold=criteria.limits.fit_threshold,
            )
        )
        selection_result = DailySelectionResult(
            offers=selection,
            empty_message=empty_message,
            diagnostics=diagnostics,
        )
        try:
            if scored.batch:
                score_store.put_all(scored.batch, recovery=RECOVERY_KEEP)
            explained_batch = backfill_pending_explanations(
                score_store=score_store,
                criteria=criteria,
                profile_text=profile_text,
                fit_explainer=fit_explainer,
            )
            if explained_batch:
                score_store.put_all(explained_batch, recovery=RECOVERY_KEEP)
            persist_recovery_snapshot(
                score_store,
                criteria=criteria,
                profile_text=profile_text,
                selection=selection_result.offers,
            )
        except DomainError:
            raise
        except Exception as cause:
            raise OfferScoreStoreError(
                message="No se pudo guardar la puntuación de la oferta.",
                cause=cause,
            ) from cause
        remember_scored_offers(offer_memory, scored.batch)
        run_result = resolve_run_result(
            selection=selection,
            quota_partial=quota_partial,
        )
        if recovery_path is not None:
            try:
                mirror_recovery_json_from_store(score_store, recovery_path)
            except OSError:
                pass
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
    skip_plan: CollectionSkipPlan,
    source: OfferSource,
    brake: RunBrake,
    record_exclusion: Callable[[str], None] | None,
    between_steps: Callable[[], float],
    step_sleep: Callable[[float], None],
) -> tuple[tuple[JobOffer, ...], bool, CollectionDiagnostics]:
    try:
        outcome = collect_offers(
            criteria=criteria,
            budget=budget,
            skip_plan=skip_plan,
            source=source,
            brake=brake,
            record_exclusion=record_exclusion,
            between_steps=between_steps,
            sleep=step_sleep,
        )
        return outcome.offers, False, outcome.diagnostics
    except OfferCollectionQuotaExceeded as exc:
        return exc.partial_offers, True, empty_collection_diagnostics()


def _finish_run(brake: RunBrake, *, result: str) -> None:
    if not brake.is_run_active():
        return
    brake.finish(result=result)


def format_daily_selection(fit: OfferFit) -> str:
    """Texto legible con los campos exigidos para una oferta de la selección."""
    offer = fit.offer
    dims = fit.dimension_scores
    strength_lines, gap_lines, explanation = _format_explanation_fields(fit)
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


def _format_explanation_fields(
    fit: OfferFit,
) -> tuple[str, str, str]:
    fields = fit.explanation_fields
    explanation = _format_text_field(
        fit.explanation,
        status=fields.explanation,
    )
    strength_lines = _format_list_field(fit.strengths, status=fields.strengths)
    gap_lines = _format_list_field(
        fit.unmet_requirements,
        status=fields.unmet_requirements,
    )
    return strength_lines, gap_lines, explanation


def _format_list_field(
    items: tuple[str, ...],
    *,
    status: ExplanationStatus,
) -> str:
    if status is ExplanationStatus.NOT_EVALUATED:
        return "  (sin evaluar)"
    if status is ExplanationStatus.GENERATION_FAILED:
        return "  (error al generar con Groq)"
    if status is ExplanationStatus.REJECTED:
        return "  (descartada por validación)"
    if items:
        return "\n".join(f"  - {item}" for item in items)
    if status is ExplanationStatus.PARTIALLY_REJECTED:
        return "  (descartada por validación)"
    return "  (ninguno)"


def _format_text_field(value: str, *, status: ExplanationStatus) -> str:
    if status is ExplanationStatus.NOT_EVALUATED:
        return "(sin evaluar)"
    if status is ExplanationStatus.GENERATION_FAILED:
        return "(error al generar con Groq)"
    if status is ExplanationStatus.REJECTED:
        return "(descartada por validación)"
    cleaned = value.strip()
    if cleaned:
        return cleaned
    if status is ExplanationStatus.PARTIALLY_REJECTED:
        return "(descartada por validación)"
    return "(sin explicación)"


def format_daily_selection_report(result: DailySelectionResult) -> str:
    """Informe completo de la selección diaria para mostrar en consola."""
    if not result.has_offers:
        return result.empty_message
    blocks = [format_daily_selection(fit) for fit in result.offers]
    return "\n\n".join(blocks)
