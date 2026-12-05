"""Validación de criterios y rúbrica."""

import importlib.util

import pytest

from job_helper.domain.criteria import (
    HARD_MAX_OFFERS_OPENED,
    HARD_MAX_PROFILES_VISITED,
    HARD_MAX_SEARCHES,
    ExecutionLimits,
    RubricWeights,
    SearchCriteria,
    criteria_from_mapping,
    validate_rubric_weights,
)
from job_helper.domain.job_offer import WorkModality
from job_helper.shared.errors import DomainError


def _valid_rubric() -> RubricWeights:
    return RubricWeights(
        stack_fit=30,
        seniority=15,
        modality_and_location=15,
        salary=15,
        company_trust=15,
        company_size=10,
    )


def test_rubric_weights_sum_to_100() -> None:
    validate_rubric_weights(_valid_rubric())


def test_rubric_invalid_sum_raises_on_construction() -> None:
    with pytest.raises(DomainError) as exc_info:
        RubricWeights(
            stack_fit=30,
            seniority=15,
            modality_and_location=15,
            salary=15,
            company_trust=15,
            company_size=9,
        )
    assert exc_info.value.code == "criteria.rubric.sum"


def test_rubric_negative_weight_raises_on_construction() -> None:
    with pytest.raises(DomainError) as exc_info:
        RubricWeights(
            stack_fit=-1,
            seniority=15,
            modality_and_location=15,
            salary=15,
            company_trust=15,
            company_size=61,
        )
    assert exc_info.value.code == "criteria.rubric.invalid"


def test_execution_limits_accepts_hard_max_values() -> None:
    ExecutionLimits(
        max_searches=HARD_MAX_SEARCHES,
        max_offers_opened=HARD_MAX_OFFERS_OPENED,
        max_profiles_visited=HARD_MAX_PROFILES_VISITED,
        fit_threshold=70,
    )


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("max_searches", HARD_MAX_SEARCHES + 1),
        ("max_offers_opened", HARD_MAX_OFFERS_OPENED + 1),
        ("max_profiles_visited", HARD_MAX_PROFILES_VISITED + 1),
    ],
)
def test_execution_limits_reject_above_hard_cap(field: str, value: int) -> None:
    data = {
        "max_searches": 1,
        "max_offers_opened": 1,
        "max_profiles_visited": 1,
        "fit_threshold": 70,
        field: value,
    }
    with pytest.raises(DomainError) as exc_info:
        ExecutionLimits(**data)  # type: ignore[arg-type]
    assert exc_info.value.code == f"criteria.limits.{field}"


@pytest.mark.parametrize(
    "field",
    ["max_searches", "max_offers_opened", "max_profiles_visited"],
)
def test_execution_limits_reject_negative_volume_fields(field: str) -> None:
    data = {
        "max_searches": 1,
        "max_offers_opened": 1,
        "max_profiles_visited": 1,
        "fit_threshold": 70,
        field: -1,
    }
    with pytest.raises(DomainError) as exc_info:
        ExecutionLimits(**data)  # type: ignore[arg-type]
    assert exc_info.value.code == "criteria.limits.invalid"


def test_execution_limits_reject_negative_fit_threshold() -> None:
    with pytest.raises(DomainError) as exc_info:
        ExecutionLimits(
            max_searches=1,
            max_offers_opened=1,
            max_profiles_visited=1,
            fit_threshold=-1,
        )
    assert exc_info.value.code == "criteria.limits.invalid"


@pytest.mark.parametrize("fit_threshold", [101, 1000])
def test_execution_limits_reject_fit_threshold_above_100(fit_threshold: int) -> None:
    with pytest.raises(DomainError) as exc_info:
        ExecutionLimits(
            max_searches=1,
            max_offers_opened=1,
            max_profiles_visited=1,
            fit_threshold=fit_threshold,
        )
    assert exc_info.value.code == "criteria.limits.invalid"


def test_search_criteria_accepts_multiple_modalities() -> None:
    search = SearchCriteria(
        roles=("backend",),
        locations=("Madrid",),
        modalities=(WorkModality.REMOTE, WorkModality.HYBRID, WorkModality.ONSITE),
        posted_within="f_TPR=r86400",
    )
    assert len(search.modalities) == 3


def _minimal_criteria_payload() -> dict:
    return {
        "searches": [
            {
                "roles": ["dev"],
                "locations": ["Madrid"],
                "modalities": ["remote"],
                "posted_within": "f_TPR=r86400",
            }
        ],
        "limits": {
            "max_searches": 1,
            "max_offers_opened": 1,
            "max_profiles_visited": 1,
            "fit_threshold": 70,
        },
        "company_trust_signals": [],
        "accepted_languages": ["español"],
        "preferences": {
            "locations": ["Madrid"],
            "salary": {"minimum": 30_000, "desired": 40_000},
            "primary_modality": "remote",
            "company_size": [],
        },
        "exclusions": {
            "title_words": [],
            "description_words": [],
            "technologies": [],
            "required_languages": [],
            "seniority": [],
            "companies": [],
            "sectors": [],
            "contract_types": [],
        },
        "rubric": {
            "stack_fit": 30,
            "seniority": 15,
            "modality_and_location": 15,
            "salary": 15,
            "company_trust": 15,
            "company_size": 10,
        },
        "rules": {"missing_salary_does_not_penalize": True},
    }


def test_criteria_from_mapping_legacy_search_modality() -> None:
    payload = _minimal_criteria_payload()
    entry = dict(payload["searches"][0])
    del entry["modalities"]
    entry["modality"] = "hybrid"
    payload["searches"] = [entry]
    criteria = criteria_from_mapping(payload)
    assert criteria.searches[0].modalities == (WorkModality.HYBRID,)


def test_criteria_from_mapping_legacy_preferences_modalities() -> None:
    payload = _minimal_criteria_payload()
    prefs = dict(payload["preferences"])
    del prefs["primary_modality"]
    prefs["modalities"] = ["hybrid", "remote"]
    payload["preferences"] = prefs
    criteria = criteria_from_mapping(payload)
    assert criteria.preferences.primary_modality is WorkModality.HYBRID


def test_criteria_from_mapping_accepts_languages_at_root() -> None:
    payload = _minimal_criteria_payload()
    criteria = criteria_from_mapping(payload)
    assert criteria.accepted_languages == ("español",)


def test_criteria_from_mapping_transitional_coexisting_legacy_and_new_fields() -> None:
    payload = _minimal_criteria_payload()
    payload["accepted_languages"] = ["español", "inglés"]
    prefs = dict(payload["preferences"])
    prefs["accepted_languages"] = ["alemán"]
    prefs["primary_modality"] = "remote"
    prefs["modalities"] = ["hybrid"]
    prefs["modality"] = "onsite"
    payload["preferences"] = prefs
    entry = dict(payload["searches"][0])
    entry["modalities"] = ["remote", "hybrid"]
    entry["modality"] = "onsite"
    payload["searches"] = [entry]
    criteria = criteria_from_mapping(payload)
    assert criteria.accepted_languages == ("español", "inglés")
    assert criteria.preferences.primary_modality is WorkModality.REMOTE
    assert criteria.searches[0].modalities == (
        WorkModality.REMOTE,
        WorkModality.HYBRID,
    )


def test_domain_model_lives_in_domain_not_shared() -> None:
    from job_helper.domain.model import DomainModel

    assert DomainModel.__module__ == "job_helper.domain.model"
    assert importlib.util.find_spec("job_helper.shared.model") is None
