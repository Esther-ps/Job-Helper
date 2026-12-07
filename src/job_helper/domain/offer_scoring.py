"""Puntuación determinista de ofertas según criterios y perfil (RF-02 a RF-07)."""

from __future__ import annotations

from dataclasses import dataclass

from job_helper.domain.criteria import Criteria, Preferences, ScoringRules
from job_helper.domain.dimension_status import (
    DimensionValueStatus,
    OfferDimensionStatuses,
    ScoringReliability,
    assess_scoring_reliability,
)
from job_helper.domain.job_offer import JobOffer, WorkModality
from job_helper.domain.offer_fit import OfferDimensionScores, validate_fit_score
from job_helper.domain.profile_stack import parse_tech_stack_for_scoring
from job_helper.domain.text_matching import contains_whole_phrase

_MASTERED_TECH_WEIGHT = 100
_LEARNING_TECH_WEIGHT = 50


@dataclass(frozen=True, slots=True)
class DimensionScore:
    value: int
    status: DimensionValueStatus


class OfferScoreBreakdown:
    """Resultado del cálculo determinista: total, dimensiones y estados."""

    __slots__ = (
        "total",
        "dimensions",
        "dimension_statuses",
        "scoring_reliability",
    )

    def __init__(
        self,
        *,
        total: int,
        dimensions: OfferDimensionScores,
        dimension_statuses: OfferDimensionStatuses,
        scoring_reliability: ScoringReliability,
    ) -> None:
        self.total = total
        self.dimensions = dimensions
        self.dimension_statuses = dimension_statuses
        self.scoring_reliability = scoring_reliability


def score_offer(
    offer: JobOffer,
    *,
    criteria: Criteria,
    profile_text: str,
) -> OfferScoreBreakdown:
    """Devuelve la puntuación 0–100 de encaje según la rúbrica de ``criteria``."""
    rubric = criteria.rubric
    preferences = criteria.preferences
    rules = criteria.rules

    stack = dimension_stack_fit(offer, profile_text=profile_text)
    seniority = dimension_seniority(offer, profile_text=profile_text, rules=rules)
    modality_loc = dimension_modality_and_location(
        offer,
        preferences=preferences,
        rules=rules,
    )
    salary = dimension_salary(offer, preferences=preferences, rules=rules)
    trust = dimension_company_trust(offer, criteria=criteria, rules=rules)
    size = dimension_company_size(offer, preferences=preferences, rules=rules)

    dimensions = OfferDimensionScores(
        stack_fit=stack.value,
        seniority=seniority.value,
        modality_and_location=modality_loc.value,
        salary=salary.value,
        company_trust=trust.value,
        company_size=size.value,
    )
    dimension_statuses = OfferDimensionStatuses(
        stack_fit=stack.status,
        seniority=seniority.status,
        modality_and_location=modality_loc.status,
        salary=salary.status,
        company_trust=trust.status,
        company_size=size.status,
    )
    weights = (
        rubric.stack_fit,
        rubric.seniority,
        rubric.modality_and_location,
        rubric.salary,
        rubric.company_trust,
        rubric.company_size,
    )
    values = (
        dimensions.stack_fit,
        dimensions.seniority,
        dimensions.modality_and_location,
        dimensions.salary,
        dimensions.company_trust,
        dimensions.company_size,
    )
    weighted_sum = sum(
        weight * value for weight, value in zip(weights, values, strict=True)
    )
    total = (weighted_sum + 50) // 100
    score = max(0, min(100, total))
    validate_fit_score(score)
    reliability = assess_scoring_reliability(dimension_statuses)
    return OfferScoreBreakdown(
        total=score,
        dimensions=dimensions,
        dimension_statuses=dimension_statuses,
        scoring_reliability=reliability,
    )


def dimension_salary(
    offer: JobOffer,
    *,
    preferences: Preferences,
    rules: ScoringRules,
) -> DimensionScore:
    salary = offer.salary_annual_eur
    if salary is None:
        if rules.missing_salary_does_not_penalize:
            return DimensionScore(100, DimensionValueStatus.UNKNOWN)
        return DimensionScore(0, DimensionValueStatus.UNKNOWN)
    minimum = preferences.salary.minimum
    desired = preferences.salary.desired
    if minimum == desired:
        value = 100 if salary >= minimum else 0
        return DimensionScore(value, DimensionValueStatus.EVALUATED)
    if salary < minimum:
        return DimensionScore(0, DimensionValueStatus.EVALUATED)
    if salary >= desired:
        return DimensionScore(100, DimensionValueStatus.EVALUATED)
    span = desired - minimum
    value = (100 * (salary - minimum)) // span
    return DimensionScore(value, DimensionValueStatus.EVALUATED)


def dimension_modality_and_location(
    offer: JobOffer,
    *,
    preferences: Preferences,
    rules: ScoringRules,
) -> DimensionScore:
    unknown = rules.unknown_dimension_score
    modality_score, modality_status = _modality_half(
        offer.modality,
        primary=preferences.primary_modality,
        unknown_score=unknown.modality,
    )
    location_score, location_status = _location_half(
        offer.location,
        preferred=preferences.locations,
        unknown_score=unknown.location,
    )
    if (
        modality_status is DimensionValueStatus.UNKNOWN
        and location_status is DimensionValueStatus.UNKNOWN
    ):
        status = DimensionValueStatus.UNKNOWN
    elif (
        modality_status is DimensionValueStatus.UNKNOWN
        or location_status is DimensionValueStatus.UNKNOWN
    ):
        status = DimensionValueStatus.UNKNOWN
    else:
        status = DimensionValueStatus.EVALUATED
    return DimensionScore(
        (modality_score + location_score) // 2,
        status,
    )


def dimension_seniority(
    offer: JobOffer,
    *,
    profile_text: str,
    rules: ScoringRules,
) -> DimensionScore:
    seniority = offer.seniority.strip()
    if not seniority:
        return DimensionScore(
            rules.unknown_dimension_score.seniority,
            DimensionValueStatus.UNKNOWN,
        )
    if contains_whole_phrase(profile_text, seniority):
        return DimensionScore(100, DimensionValueStatus.EVALUATED)
    return DimensionScore(0, DimensionValueStatus.EVALUATED)


def dimension_stack_fit(offer: JobOffer, *, profile_text: str) -> DimensionScore:
    stack = parse_tech_stack_for_scoring(profile_text)
    weighted_entries: list[tuple[int, bool]] = []
    haystack = f"{offer.title}\n{offer.description}"
    for phrase in stack.mastered:
        weighted_entries.append(
            (_MASTERED_TECH_WEIGHT, contains_whole_phrase(haystack, phrase))
        )
    for phrase in stack.learning:
        weighted_entries.append(
            (_LEARNING_TECH_WEIGHT, contains_whole_phrase(haystack, phrase))
        )
    if not weighted_entries:
        return DimensionScore(0, DimensionValueStatus.EVALUATED)
    numerator = sum(weight for weight, hit in weighted_entries if hit)
    denominator = sum(weight for weight, _ in weighted_entries)
    value = (100 * numerator) // denominator
    return DimensionScore(value, DimensionValueStatus.EVALUATED)


def dimension_company_trust(
    offer: JobOffer,
    *,
    criteria: Criteria,
    rules: ScoringRules,
) -> DimensionScore:
    signals = offer.company_trust_signals
    if not signals:
        return DimensionScore(
            rules.unknown_dimension_score.company_trust,
            DimensionValueStatus.UNKNOWN,
        )
    value = _trust_score_from_signals(signals)
    return DimensionScore(value, DimensionValueStatus.EVALUATED)


def dimension_company_size(
    offer: JobOffer,
    *,
    preferences: Preferences,
    rules: ScoringRules,
) -> DimensionScore:
    size_range = offer.company_employee_range
    if size_range is None:
        return DimensionScore(
            rules.unknown_dimension_score.company_size,
            DimensionValueStatus.UNKNOWN,
        )
    low, high = size_range
    if not preferences.company_size:
        return DimensionScore(100, DimensionValueStatus.EVALUATED)
    for band in preferences.company_size:
        if low >= band.minimum and high <= band.maximum:
            return DimensionScore(100, DimensionValueStatus.EVALUATED)
    midpoint = (low + high) // 2
    for band in preferences.company_size:
        if band.minimum <= midpoint <= band.maximum:
            return DimensionScore(100, DimensionValueStatus.EVALUATED)
    return DimensionScore(0, DimensionValueStatus.EVALUATED)


def _trust_score_from_signals(signals: tuple[str, ...]) -> int:
    negatives = {"recruitment_agency_or_consultancy", "repost"}
    positives = {"verified_page", "employee_count", "company_age"}
    if any(signal in negatives for signal in signals):
        return 0
    positives_hit = sum(1 for signal in signals if signal in positives)
    if positives_hit >= 2:
        return 100
    if positives_hit == 1:
        return 60
    return 40


def _modality_half(
    modality: WorkModality,
    *,
    primary: WorkModality,
    unknown_score: int,
) -> tuple[int, DimensionValueStatus]:
    if modality == WorkModality.UNKNOWN:
        return unknown_score, DimensionValueStatus.UNKNOWN
    if modality == primary:
        return 100, DimensionValueStatus.EVALUATED
    return 0, DimensionValueStatus.EVALUATED


def _location_half(
    location: str,
    *,
    preferred: tuple[str, ...],
    unknown_score: int,
) -> tuple[int, DimensionValueStatus]:
    if not location.strip():
        return unknown_score, DimensionValueStatus.UNKNOWN
    for phrase in preferred:
        if contains_whole_phrase(location, phrase):
            return 100, DimensionValueStatus.EVALUATED
    return 0, DimensionValueStatus.EVALUATED
