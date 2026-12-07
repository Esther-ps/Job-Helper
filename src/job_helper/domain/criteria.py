"""Criterios de búsqueda y puntuación (alineados con criteria.example.yaml)."""

from __future__ import annotations

from pydantic import field_validator, model_validator

from job_helper.domain.job_offer import WorkModality
from job_helper.domain.model import DomainModel
from job_helper.shared.errors import domain_error

HARD_MAX_SEARCHES = 3
HARD_MAX_OFFERS_OPENED = 30
HARD_MAX_PROFILES_VISITED = 3


def _coerce_tuple(value: object) -> tuple:
    if isinstance(value, tuple):
        return value
    if isinstance(value, list):
        return tuple(value)
    return (value,)


class SearchCriteria(DomainModel):
    roles: tuple[str, ...]
    locations: tuple[str, ...]
    modalities: tuple[WorkModality, ...]
    posted_within: str

    @field_validator("roles", "locations", "modalities", mode="before")
    @classmethod
    def _list_to_tuple(cls, value: object) -> tuple:
        return _coerce_tuple(value)


class ExecutionLimits(DomainModel):
    max_searches: int
    max_offers_opened: int
    max_profiles_visited: int
    fit_threshold: int

    @model_validator(mode="after")
    def _enforce_hard_caps(self) -> ExecutionLimits:
        checks = (
            ("max_searches", self.max_searches, HARD_MAX_SEARCHES),
            ("max_offers_opened", self.max_offers_opened, HARD_MAX_OFFERS_OPENED),
            (
                "max_profiles_visited",
                self.max_profiles_visited,
                HARD_MAX_PROFILES_VISITED,
            ),
        )
        for _name, value, hard_max in checks:
            if value < 0:
                raise domain_error("criteria.limits", "invalid")
            if value > hard_max:
                raise domain_error("criteria.limits", _name)
        if self.fit_threshold < 0 or self.fit_threshold > 100:
            raise domain_error("criteria.limits", "invalid")
        return self


class SalaryPreference(DomainModel):
    minimum: int
    desired: int


class CompanySizeRange(DomainModel):
    minimum: int
    maximum: int


class Preferences(DomainModel):
    locations: tuple[str, ...]
    salary: SalaryPreference
    primary_modality: WorkModality
    company_size: tuple[CompanySizeRange, ...]

    @field_validator(
        "locations",
        "company_size",
        mode="before",
    )
    @classmethod
    def _list_to_tuple(cls, value: object) -> tuple:
        if value == () or value is None:
            return ()
        return _coerce_tuple(value)


class Exclusions(DomainModel):
    title_words: tuple[str, ...]
    description_words: tuple[str, ...]
    technologies: tuple[str, ...]
    required_languages: tuple[str, ...]
    seniority: tuple[str, ...]
    companies: tuple[str, ...]
    sectors: tuple[str, ...]
    contract_types: tuple[str, ...]
    locations: tuple[str, ...] = ()

    @field_validator(
        "title_words",
        "description_words",
        "technologies",
        "required_languages",
        "seniority",
        "companies",
        "sectors",
        "contract_types",
        "locations",
        mode="before",
    )
    @classmethod
    def _list_to_tuple(cls, value: object) -> tuple:
        if value == () or value is None:
            return ()
        return _coerce_tuple(value)


class RubricWeights(DomainModel):
    stack_fit: int
    seniority: int
    modality_and_location: int
    salary: int
    company_trust: int
    company_size: int

    @model_validator(mode="after")
    def _validate_weights(self) -> RubricWeights:
        weights = (
            self.stack_fit,
            self.seniority,
            self.modality_and_location,
            self.salary,
            self.company_trust,
            self.company_size,
        )
        if any(weight < 0 for weight in weights):
            raise domain_error("criteria.rubric", "invalid")
        if sum(weights) != 100:
            raise domain_error("criteria.rubric", "sum")
        return self

    def total(self) -> int:
        return (
            self.stack_fit
            + self.seniority
            + self.modality_and_location
            + self.salary
            + self.company_trust
            + self.company_size
        )


class UnknownDimensionScores(DomainModel):
    """Puntuación 0–100 cuando la dimensión no tiene dato evaluable."""

    seniority: int = 50
    modality: int = 50
    location: int = 50
    company_trust: int = 50
    company_size: int = 50

    @model_validator(mode="after")
    def _validate_range(self) -> UnknownDimensionScores:
        for field_name, value in self.model_dump().items():
            if not isinstance(value, int) or value < 0 or value > 100:
                raise domain_error("criteria.rules.unknown_dimension_score", field_name)
        return self


class ScoringRules(DomainModel):
    missing_salary_does_not_penalize: bool
    unknown_dimension_score: UnknownDimensionScores = UnknownDimensionScores()


class Criteria(DomainModel):
    searches: tuple[SearchCriteria, ...]
    limits: ExecutionLimits
    company_trust_signals: tuple[str, ...]
    accepted_languages: tuple[str, ...] = ()
    preferences: Preferences
    exclusions: Exclusions
    rubric: RubricWeights
    rules: ScoringRules

    @field_validator(
        "searches",
        "company_trust_signals",
        "accepted_languages",
        mode="before",
    )
    @classmethod
    def _list_to_tuple(cls, value: object) -> tuple:
        return _coerce_tuple(value)


def validate_rubric_weights(rubric: RubricWeights) -> None:
    """Revalida una rúbrica (mismas reglas que en la construcción)."""
    RubricWeights.model_validate(rubric.model_dump())


def _normalize_search_entry(entry: dict) -> dict:
    normalized = dict(entry)
    if "modalities" in normalized:
        normalized.pop("modality", None)
    elif "modality" in normalized:
        legacy = normalized.pop("modality")
        normalized["modalities"] = (
            legacy if isinstance(legacy, list | tuple) else (legacy,)
        )
    return normalized


def _normalize_preferences_raw(preferences_raw: dict) -> dict:
    normalized = dict(preferences_raw)
    if "primary_modality" not in normalized:
        if "modalities" in normalized:
            modalities = normalized.get("modalities")
            if isinstance(modalities, list | tuple) and modalities:
                normalized["primary_modality"] = modalities[0]
        elif "modality" in normalized:
            normalized["primary_modality"] = normalized.get("modality")
    normalized.pop("accepted_languages", None)
    normalized.pop("modalities", None)
    normalized.pop("modality", None)
    return normalized


def criteria_from_mapping(data: dict) -> Criteria:
    """Construye Criteria desde un dict ya parseado (p. ej. YAML)."""
    searches_raw = data.get("searches", ())
    searches = [_normalize_search_entry(dict(item)) for item in searches_raw]

    preferences_dict = dict(data.get("preferences", {}))
    accepted_languages = data.get("accepted_languages")
    if accepted_languages is None:
        accepted_languages = preferences_dict.get("accepted_languages", ())
    preferences_raw = _normalize_preferences_raw(preferences_dict)

    if "company_trust_signals" in data:
        trust_signals = data["company_trust_signals"]
        preferences_raw.pop("company_trust_signals", None)
    else:
        trust_signals = preferences_raw.pop("company_trust_signals", ())

    rules_raw = dict(data.get("rules", {}))
    rules_raw.pop("company_trust_signals", None)

    payload = {
        "searches": tuple(searches),
        "limits": data["limits"],
        "company_trust_signals": trust_signals,
        "accepted_languages": accepted_languages,
        "preferences": preferences_raw,
        "exclusions": data["exclusions"],
        "rubric": data["rubric"],
        "rules": rules_raw,
    }
    return Criteria.model_validate(payload)
