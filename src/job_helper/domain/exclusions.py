"""Filtros de exclusión de ofertas y motivo de descarte."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from job_helper.domain.criteria import Criteria
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.text_matching import (
    contains_whole_phrase,
    normalized_equals,
)


class ExclusionReason(StrEnum):
    TITLE_WORD = "title_word"
    DESCRIPTION_WORD = "description_word"
    TECHNOLOGY = "technology"
    REQUIRED_LANGUAGE = "required_language"
    SENIORITY = "seniority"
    COMPANY = "company"
    SECTOR = "sector"
    CONTRACT_TYPE = "contract_type"
    LOCATION = "location"
    SALARY = "salary"


@dataclass(frozen=True, slots=True)
class OfferExclusion:
    reason: ExclusionReason
    matched_term: str


def _first_match(
    items: tuple[str, ...],
    reason: ExclusionReason,
    predicate,
) -> OfferExclusion | None:
    for item in items:
        if predicate(item):
            return OfferExclusion(reason=reason, matched_term=item)
    return None


def find_exclusion(offer: JobOffer, criteria: Criteria) -> OfferExclusion | None:
    exclusions = criteria.exclusions

    if hit := _first_match(
        exclusions.title_words,
        ExclusionReason.TITLE_WORD,
        lambda term: contains_whole_phrase(offer.title, term),
    ):
        return hit

    if hit := _first_match(
        exclusions.description_words,
        ExclusionReason.DESCRIPTION_WORD,
        lambda term: contains_whole_phrase(offer.description, term),
    ):
        return hit

    text_for_stack = f"{offer.title}\n{offer.description}"
    if hit := _first_match(
        exclusions.technologies,
        ExclusionReason.TECHNOLOGY,
        lambda term: contains_whole_phrase(text_for_stack, term),
    ):
        return hit

    text_for_languages = text_for_stack
    if hit := _first_match(
        exclusions.required_languages,
        ExclusionReason.REQUIRED_LANGUAGE,
        lambda term: contains_whole_phrase(text_for_languages, term),
    ):
        return hit

    if hit := _first_match(
        exclusions.seniority,
        ExclusionReason.SENIORITY,
        lambda term: (
            normalized_equals(offer.seniority, term)
            or contains_whole_phrase(offer.seniority, term)
        ),
    ):
        return hit

    if hit := _first_match(
        exclusions.companies,
        ExclusionReason.COMPANY,
        lambda term: normalized_equals(offer.company, term),
    ):
        return hit

    if hit := _first_match(
        exclusions.sectors,
        ExclusionReason.SECTOR,
        lambda term: (
            normalized_equals(offer.sector, term)
            or contains_whole_phrase(offer.sector, term)
        ),
    ):
        return hit

    if hit := _first_match(
        exclusions.contract_types,
        ExclusionReason.CONTRACT_TYPE,
        lambda term: (
            normalized_equals(offer.contract_type, term)
            or contains_whole_phrase(offer.contract_type, term)
        ),
    ):
        return hit

    if hit := _first_match(
        exclusions.locations,
        ExclusionReason.LOCATION,
        lambda term: contains_whole_phrase(offer.location, term),
    ):
        return hit

    minimum_salary = criteria.preferences.salary.minimum
    if offer.salary_annual_eur is not None and offer.salary_annual_eur < minimum_salary:
        return OfferExclusion(
            reason=ExclusionReason.SALARY,
            matched_term=str(minimum_salary),
        )

    return None
