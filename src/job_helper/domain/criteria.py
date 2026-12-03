"""Criterios de búsqueda y puntuación (alineados con criteria.example.yaml)."""

from __future__ import annotations

from dataclasses import dataclass

from job_helper.domain.errors import domain_error
from job_helper.domain.job_offer import WorkModality


@dataclass(frozen=True, slots=True)
class SearchCriteria:
    roles: tuple[str, ...]
    locations: tuple[str, ...]
    modality: WorkModality
    posted_within: str


@dataclass(frozen=True, slots=True)
class ExecutionLimits:
    max_searches: int
    max_offers_opened: int
    max_profiles_visited: int
    fit_threshold: int


@dataclass(frozen=True, slots=True)
class SalaryPreference:
    minimum: int
    desired: int


@dataclass(frozen=True, slots=True)
class CompanySizeRange:
    minimum: int
    maximum: int


@dataclass(frozen=True, slots=True)
class Preferences:
    locations: tuple[str, ...]
    salary: SalaryPreference
    modality: WorkModality
    company_size: tuple[CompanySizeRange, ...]


@dataclass(frozen=True, slots=True)
class Exclusions:
    title_words: tuple[str, ...]
    description_words: tuple[str, ...]
    technologies: tuple[str, ...]
    required_languages: tuple[str, ...]
    seniority: tuple[str, ...]
    companies: tuple[str, ...]
    sectors: tuple[str, ...]
    contract_types: tuple[str, ...]
    locations: tuple[str, ...] = ()


def _assert_rubric_valid(rubric: RubricWeights) -> None:
    weights = (
        rubric.stack_fit,
        rubric.seniority,
        rubric.modality_and_location,
        rubric.salary,
        rubric.company_trust,
        rubric.company_size,
    )
    if any(weight < 0 for weight in weights):
        raise domain_error("criteria.rubric", "invalid")
    if rubric.total() != 100:
        raise domain_error("criteria.rubric", "sum")


@dataclass(frozen=True, slots=True)
class RubricWeights:
    stack_fit: int
    seniority: int
    modality_and_location: int
    salary: int
    company_trust: int
    company_size: int

    def __post_init__(self) -> None:
        _assert_rubric_valid(self)

    def total(self) -> int:
        return (
            self.stack_fit
            + self.seniority
            + self.modality_and_location
            + self.salary
            + self.company_trust
            + self.company_size
        )


@dataclass(frozen=True, slots=True)
class ScoringRules:
    missing_salary_does_not_penalize: bool


@dataclass(frozen=True, slots=True)
class Criteria:
    searches: tuple[SearchCriteria, ...]
    limits: ExecutionLimits
    company_trust_signals: tuple[str, ...]
    preferences: Preferences
    exclusions: Exclusions
    rubric: RubricWeights
    rules: ScoringRules


def validate_rubric_weights(rubric: RubricWeights) -> None:
    """Revalida una rúbrica (mismas reglas que en la construcción)."""
    _assert_rubric_valid(rubric)
