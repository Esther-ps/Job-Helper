"""Puntuación determinista de ofertas (RF-02 a RF-07)."""

from __future__ import annotations

import pytest

from job_helper.domain.criteria import Criteria, Preferences, ScoringRules
from job_helper.domain.dimension_status import DimensionValueStatus
from job_helper.domain.job_offer import JobOffer, WorkModality
from job_helper.domain.offer_scoring import (
    dimension_company_size,
    dimension_company_trust,
    dimension_modality_and_location,
    dimension_salary,
    dimension_seniority,
    dimension_stack_fit,
    score_offer,
)


def _offer(
    linkedin_id: str,
    *,
    location: str = "Madrid",
    modality: WorkModality = WorkModality.REMOTE,
    description: str = "Stack Python.",
    salary_annual_eur: int | None = None,
    seniority: str = "",
    title: str = "Backend Developer",
) -> JobOffer:
    return JobOffer(
        linkedin_id=linkedin_id,
        title=title,
        company="Acme",
        location=location,
        modality=modality,
        description=description,
        salary_annual_eur=salary_annual_eur,
        seniority=seniority,
        contract_type="indefinido",
        sector="software",
        url=f"https://example.test/job/{linkedin_id}",
    )


def test_same_inputs_same_score(example_criteria: Criteria) -> None:
    offer = _offer("deterministic")
    profile = "Python mid desarrollo remoto"

    first = score_offer(offer, criteria=example_criteria, profile_text=profile)
    second = score_offer(offer, criteria=example_criteria, profile_text=profile)

    assert first.total == second.total
    assert 0 <= first.total <= 100


def test_missing_salary_does_not_penalize_when_configured(
    example_criteria: Criteria,
) -> None:
    offer = _offer("no-salary", salary_annual_eur=None)
    preferences = example_criteria.preferences
    rules = example_criteria.rules

    salary = dimension_salary(offer, preferences=preferences, rules=rules)
    assert salary.value == 100
    assert salary.status is DimensionValueStatus.UNKNOWN

    trust = dimension_company_trust(offer, criteria=example_criteria, rules=rules)
    assert trust.value == 50
    assert trust.status is DimensionValueStatus.UNKNOWN

    size = dimension_company_size(
        offer,
        preferences=preferences,
        rules=rules,
    )
    assert size.value == 50
    assert size.status is DimensionValueStatus.UNKNOWN

    penalized_rules = ScoringRules(missing_salary_does_not_penalize=False)
    penalized = dimension_salary(
        offer,
        preferences=preferences,
        rules=penalized_rules,
    )
    assert penalized.value == 0

    with_salary_bad = _offer("low-salary", salary_annual_eur=20_000)
    without_dimensions_penalty = score_offer(
        offer,
        criteria=example_criteria,
        profile_text="Python mid",
    )
    with_low_salary = score_offer(
        with_salary_bad,
        criteria=example_criteria,
        profile_text="Python mid",
    )
    assert without_dimensions_penalty.total >= with_low_salary.total


def test_dimension_modality_unknown_uses_configured_default(
    example_criteria: Criteria,
) -> None:
    offer = _offer("unknown-mod", modality=WorkModality.UNKNOWN, location="")
    rules = example_criteria.rules

    modality_loc = dimension_modality_and_location(
        offer,
        preferences=example_criteria.preferences,
        rules=rules,
    )
    assert modality_loc.value == 50
    assert modality_loc.status is DimensionValueStatus.UNKNOWN


def test_dimension_seniority_empty_uses_unknown_score(
    example_criteria: Criteria,
) -> None:
    offer = _offer("no-seniority", seniority="")
    seniority = dimension_seniority(
        offer,
        profile_text="cualquier perfil",
        rules=example_criteria.rules,
    )
    assert seniority.value == 50
    assert seniority.status is DimensionValueStatus.UNKNOWN


def test_dimension_stack_fit_empty_profile_scores_zero() -> None:
    offer = _offer("stack")
    stack = dimension_stack_fit(offer, profile_text="   ")
    assert stack.value == 0
    assert stack.status is DimensionValueStatus.EVALUATED


def test_dimension_stack_fit_mastered_vs_learning() -> None:
    offer_python = _offer("py", description="APIs con Python y Django.")
    offer_go = _offer("go", description="Servicios en Go.")
    profile = """## Stack

### En aprendizaje

Python

Go
"""
    assert dimension_stack_fit(offer_python, profile_text=profile).value == 50
    assert dimension_stack_fit(offer_go, profile_text=profile).value == 50
    assert (
        dimension_stack_fit(
            _offer("none", description="Java solamente."),
            profile_text=profile,
        ).value
        == 0
    )


def test_dimension_stack_fit_matches_asp_net_core_phrase() -> None:
    offer = _offer(
        "dotnet",
        description="Desarrollo con ASP.NET Core y despliegue en Azure.",
    )
    profile = """## Stack

### En aprendizaje

ASP.NET Core
"""
    assert dimension_stack_fit(offer, profile_text=profile).value == 100


def test_dimension_stack_fit_ignores_words_outside_stack_section() -> None:
    offer = _offer("py", description="Python backend.")
    profile = """## Resumen

Python es mi lenguaje principal.

## Stack

### En aprendizaje

PostgreSQL
"""
    assert dimension_stack_fit(offer, profile_text=profile).value == 0


@pytest.mark.parametrize(
    ("salary", "expected"),
    [
        (None, 100),
        (36_000, 0),
        (50_000, 100),
        (43_000, 50),
        (30_000, 0),
    ],
)
def test_dimension_salary_interpolation(
    example_criteria: Criteria,
    salary: int | None,
    expected: int,
) -> None:
    if salary is None:
        offer = _offer("sal", salary_annual_eur=None)
    else:
        offer = _offer("sal", salary_annual_eur=salary)
    preferences = example_criteria.preferences
    rules = example_criteria.rules
    assert (
        dimension_salary(offer, preferences=preferences, rules=rules).value == expected
    )


def test_dimension_salary_equal_min_and_desired(example_criteria: Criteria) -> None:
    preferences = Preferences.model_validate(
        {
            **example_criteria.preferences.model_dump(),
            "salary": {"minimum": 40_000, "desired": 40_000},
        }
    )
    rules = example_criteria.rules
    above = _offer("ok", salary_annual_eur=40_000)
    below = _offer("low", salary_annual_eur=39_999)
    assert dimension_salary(above, preferences=preferences, rules=rules).value == 100
    assert dimension_salary(below, preferences=preferences, rules=rules).value == 0
