"""Deduplicación de ofertas por identificador de LinkedIn."""

from __future__ import annotations

from collections.abc import Iterable

from job_helper.domain.job_offer import JobOffer


def deduplicate_offers(offers: Iterable[JobOffer]) -> list[JobOffer]:
    seen: set[str] = set()
    result: list[JobOffer] = []
    for offer in offers:
        if offer.linkedin_id in seen:
            continue
        seen.add(offer.linkedin_id)
        result.append(offer)
    return result
