"""Orquestación de recogida de ofertas con exclusiones, dedup y cupo."""

from __future__ import annotations

import time
from collections.abc import Callable

from job_helper.application.browser_session import BrowserSessionError
from job_helper.application.offer_source import OfferSource
from job_helper.application.run_brake import RunBrake
from job_helper.domain.criteria import Criteria
from job_helper.domain.deduplication import deduplicate_offers
from job_helper.domain.exclusions import find_exclusion
from job_helper.domain.human_pacer import between_steps_delay
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.volume_budget import VolumeBudget


def collect_offers(
    *,
    criteria: Criteria,
    budget: VolumeBudget,
    seen_ids: frozenset[str],
    source: OfferSource,
    brake: RunBrake,
    between_steps: Callable[[], float] = between_steps_delay,
    sleep: Callable[[float], None] = time.sleep,
) -> tuple[tuple[JobOffer, ...], VolumeBudget]:
    """Ejecuta las búsquedas de ``criteria`` y devuelve ofertas enriquecidas."""
    assert brake is not None  # el llamador inicia el freno antes de navegar

    collected: list[JobOffer] = []
    known_ids = set(seen_ids)

    for search in criteria.searches:
        budget.ensure_search_available()
        cards = source.list_cards(search)
        budget = budget.consume_search()

        for card in deduplicate_offers(cards):
            if card.linkedin_id in known_ids:
                continue

            if find_exclusion(card, criteria) is not None:
                known_ids.add(card.linkedin_id)
                continue

            budget.ensure_offer_available()
            sleep(between_steps())
            enriched = source.open_card(card, criteria=criteria)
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
                continue

            collected.append(enriched)

    return (tuple(collected), budget)
