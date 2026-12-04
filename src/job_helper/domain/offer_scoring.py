"""Puntuación determinista de ofertas según criterios y perfil (RF-02 a RF-07)."""

from __future__ import annotations

from job_helper.domain.criteria import Criteria, Preferences, ScoringRules
from job_helper.domain.job_offer import JobOffer, WorkModality
from job_helper.domain.offer_fit import OfferDimensionScores, validate_fit_score
from job_helper.domain.profile_stack import parse_stack_technologies
from job_helper.domain.text_matching import contains_whole_phrase

_LEARNING_STACK_WEIGHT = 50


class OfferScoreBreakdown:
    """Resultado del cálculo determinista: total y dimensiones."""

    __slots__ = ("total", "dimensions")

    def __init__(self, *, total: int, dimensions: OfferDimensionScores) -> None:
        self.total = total
        self.dimensions = dimensions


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

    dimensions = OfferDimensionScores(
        stack_fit=dimension_stack_fit(offer, profile_text=profile_text),
        seniority=dimension_seniority(offer, profile_text=profile_text),
        modality_and_location=dimension_modality_and_location(
            offer, preferences=preferences
        ),
        salary=dimension_salary(offer, preferences=preferences, rules=rules),
        company_trust=dimension_company_trust(),
        company_size=dimension_company_size(),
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
    return OfferScoreBreakdown(total=score, dimensions=dimensions)


def dimension_salary(
    offer: JobOffer,
    *,
    preferences: Preferences,
    rules: ScoringRules,
) -> int:
    salary = offer.salary_annual_eur
    if salary is None:
        return 100 if rules.missing_salary_does_not_penalize else 0
    minimum = preferences.salary.minimum
    desired = preferences.salary.desired
    if minimum == desired:
        return 100 if salary >= minimum else 0
    if salary < minimum:
        return 0
    if salary >= desired:
        return 100
    span = desired - minimum
    return (100 * (salary - minimum)) // span


def dimension_modality_and_location(
    offer: JobOffer,
    *,
    preferences: Preferences,
) -> int:
    modality_score = _modality_half(
        offer.modality, primary=preferences.primary_modality
    )
    location_score = _location_half(offer.location, preferred=preferences.locations)
    return (modality_score + location_score) // 2


def dimension_seniority(offer: JobOffer, *, profile_text: str) -> int:
    seniority = offer.seniority.strip()
    if not seniority:
        return 100
    if contains_whole_phrase(profile_text, seniority):
        return 100
    return 0


def dimension_stack_fit(offer: JobOffer, *, profile_text: str) -> int:
    stack = parse_stack_technologies(profile_text)
    if not stack.mastered and not stack.learning:
        return 100
    haystack = f"{offer.title}\n{offer.description}"
    if stack.mastered:
        mastered_hits = sum(
            1 for phrase in stack.mastered if contains_whole_phrase(haystack, phrase)
        )
        score = (100 * mastered_hits) // len(stack.mastered)
    elif stack.learning:
        learning_hits = sum(
            1 for phrase in stack.learning if contains_whole_phrase(haystack, phrase)
        )
        return (_LEARNING_STACK_WEIGHT * learning_hits) // len(stack.learning)
    else:
        score = 100
    if stack.learning and stack.mastered:
        learning_hits = sum(
            1 for phrase in stack.learning if contains_whole_phrase(haystack, phrase)
        )
        if learning_hits:
            bonus = (_LEARNING_STACK_WEIGHT * learning_hits) // len(stack.learning)
            score = min(100, score + bonus)
    return score


def dimension_company_trust() -> int:
    return 100


def dimension_company_size() -> int:
    return 100


def _modality_half(modality: WorkModality, *, primary: WorkModality) -> int:
    if modality == WorkModality.UNKNOWN or modality == primary:
        return 100
    return 0


def _location_half(location: str, *, preferred: tuple[str, ...]) -> int:
    if not location.strip():
        return 100
    for phrase in preferred:
        if contains_whole_phrase(location, phrase):
            return 100
    return 0
