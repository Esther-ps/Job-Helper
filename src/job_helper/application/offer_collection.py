"""Orquestación de recogida de ofertas con exclusiones, dedup y cupo."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass

from job_helper.application.browser_session import BrowserSessionError
from job_helper.application.collection_skip import CollectionSkipPlan
from job_helper.application.offer_source import OfferSource
from job_helper.application.run_brake import RunBrake
from job_helper.application.selection_diagnostics import (
    CollectionDiagnostics,
    CollectionDiagnosticsBuilder,
)
from job_helper.domain.criteria import Criteria
from job_helper.domain.deduplication import deduplicate_offers
from job_helper.domain.exclusions import find_exclusion
from job_helper.domain.human_pacer import between_steps_delay
from job_helper.domain.job_detail_discard import JobDetailDiscardReason
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.offer_completeness import is_scorable
from job_helper.domain.volume_budget import VolumeBudget
from job_helper.shared.errors import DomainError


class OfferCollectionQuotaExceeded(DomainError):
    """Cupo de volumen agotado tras haber acumulado progreso en la misma ejecución."""

    def __init__(
        self,
        *,
        exhausted: DomainError,
        partial_offers: tuple[JobOffer, ...],
        partial_budget: VolumeBudget,
    ) -> None:
        super().__init__(
            kind=exhausted.kind,
            code=exhausted.code,
            message=exhausted.message,
            entity=exhausted.entity,
            field=exhausted.field,
            cause=exhausted.__cause__,
        )
        self.partial_offers = partial_offers
        self.partial_budget = partial_budget


def _raise_quota_with_progress(
    exc: DomainError,
    *,
    collected: list[JobOffer],
    budget: VolumeBudget,
) -> None:
    raise OfferCollectionQuotaExceeded(
        exhausted=exc,
        partial_offers=tuple(collected),
        partial_budget=budget,
    ) from exc


def _has_offer_progress(
    *,
    collected: list[JobOffer],
    budget: VolumeBudget,
    initial_budget: VolumeBudget,
) -> bool:
    return bool(collected) or budget.offers_opened > initial_budget.offers_opened


def _has_search_progress(
    *,
    budget: VolumeBudget,
    initial_budget: VolumeBudget,
) -> bool:
    return budget.searches_used > initial_budget.searches_used


def _skippable_open_card_error(exc: BrowserSessionError) -> bool:
    return exc.discard_reason is not None


def _offer_limit_recovery(
    exc: DomainError,
    *,
    collected: list[JobOffer],
    budget: VolumeBudget,
    initial_budget: VolumeBudget,
) -> bool:
    if exc.code != "volume_budget.offers_opened.exceeded":
        return _has_offer_progress(
            collected=collected,
            budget=budget,
            initial_budget=initial_budget,
        )
    if _has_offer_progress(
        collected=collected,
        budget=budget,
        initial_budget=initial_budget,
    ):
        return True
    return _has_search_progress(budget=budget, initial_budget=initial_budget)


@dataclass(frozen=True, slots=True)
class CollectOffersResult:
    offers: tuple[JobOffer, ...]
    budget: VolumeBudget
    diagnostics: CollectionDiagnostics


def collect_offers(
    *,
    criteria: Criteria,
    budget: VolumeBudget,
    skip_plan: CollectionSkipPlan,
    source: OfferSource,
    brake: RunBrake,
    record_exclusion: Callable[[str], None] | None = None,
    between_steps: Callable[[], float] = between_steps_delay,
    sleep: Callable[[float], None] = time.sleep,
) -> CollectOffersResult:
    """Ejecuta las búsquedas de ``criteria`` y devuelve ofertas enriquecidas."""
    assert brake is not None  # el llamador inicia el freno antes de navegar

    collected: list[JobOffer] = []
    skip_ids = skip_plan.all_ids()
    known_ids = set(skip_ids)
    initial_budget = budget
    stats = CollectionDiagnosticsBuilder()

    for search in criteria.searches:
        try:
            budget.ensure_search_available()
        except DomainError as exc:
            if _has_offer_progress(
                collected=collected,
                budget=budget,
                initial_budget=initial_budget,
            ) or _has_search_progress(
                budget=budget,
                initial_budget=initial_budget,
            ):
                _raise_quota_with_progress(exc, collected=collected, budget=budget)
            raise

        cards = source.list_cards(search)
        stats.note_listed_cards(cards)
        budget = budget.consume_search()

        for card in deduplicate_offers(cards):
            if card.linkedin_id in known_ids:
                if card.linkedin_id in skip_plan.scored:
                    stats.skipped_already_scored += 1
                elif card.linkedin_id in skip_plan.excluded:
                    stats.skipped_excluded_criteria += 1
                continue

            if find_exclusion(card, criteria) is not None:
                if record_exclusion is not None:
                    record_exclusion(card.linkedin_id)
                known_ids.add(card.linkedin_id)
                stats.excluded_on_card += 1
                continue

            try:
                budget.ensure_offer_available()
            except DomainError as exc:
                if _offer_limit_recovery(
                    exc,
                    collected=collected,
                    budget=budget,
                    initial_budget=initial_budget,
                ):
                    _raise_quota_with_progress(exc, collected=collected, budget=budget)
                raise

            sleep(between_steps())
            try:
                enriched = source.open_card(card, criteria=criteria)
            except BrowserSessionError as exc:
                if not _skippable_open_card_error(exc):
                    raise
                budget = budget.consume_offer_opened()
                known_ids.add(card.linkedin_id)
                reason = (
                    exc.discard_reason or JobDetailDiscardReason.EXTRACTION_FAILED.value
                )
                stats.note_incomplete_detail(card.linkedin_id, reason=reason)
                continue
            if enriched.linkedin_id != card.linkedin_id:
                raise BrowserSessionError(
                    message=(
                        "La ficha abierta no corresponde a la tarjeta solicitada: "
                        f"{card.linkedin_id} != {enriched.linkedin_id}."
                    ),
                )
            budget = budget.consume_offer_opened()
            known_ids.add(card.linkedin_id)

            if find_exclusion(enriched, criteria) is not None:
                if record_exclusion is not None:
                    record_exclusion(enriched.linkedin_id)
                stats.excluded_after_enrich += 1
                continue

            if not is_scorable(enriched):
                stats.note_incomplete_detail(
                    enriched.linkedin_id,
                    reason=JobDetailDiscardReason.NO_DESCRIPTION.value,
                )
                known_ids.add(enriched.linkedin_id)
                continue

            collected.append(enriched)
            stats.collected += 1

    return CollectOffersResult(
        offers=tuple(collected),
        budget=budget,
        diagnostics=stats.build(),
    )
