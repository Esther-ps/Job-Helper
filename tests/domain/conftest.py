"""Fixtures de dominio para pruebas."""

from __future__ import annotations

import pytest

from job_helper.domain.criteria import (
    CompanySizeRange,
    Criteria,
    Exclusions,
    ExecutionLimits,
    Preferences,
    RubricWeights,
    SalaryPreference,
    ScoringRules,
    SearchCriteria,
)
from job_helper.domain.job_offer import WorkModality


@pytest.fixture
def example_criteria() -> Criteria:
    return Criteria(
        searches=(
            SearchCriteria(
                roles=("desarrollador backend",),
                locations=("Madrid",),
                modalities=(WorkModality.REMOTE,),
                posted_within="f_TPR=r86400",
            ),
        ),
        limits=ExecutionLimits(
            max_searches=3,
            max_offers_opened=30,
            max_profiles_visited=3,
            fit_threshold=70,
        ),
        company_trust_signals=(
            "verified_page",
            "employee_count",
            "company_age",
            "recruitment_agency_or_consultancy",
            "repost",
        ),
        preferences=Preferences(
            locations=("Madrid",),
            salary=SalaryPreference(minimum=36_000, desired=50_000),
            modalities=(WorkModality.REMOTE,),
            company_size=(
                CompanySizeRange(minimum=11, maximum=50),
                CompanySizeRange(minimum=51, maximum=200),
            ),
            accepted_languages=("español", "inglés"),
        ),
        exclusions=Exclusions(
            title_words=("prácticas",),
            description_words=("sin remunerar",),
            technologies=("cobol",),
            required_languages=("alemán",),
            seniority=("director",),
            companies=("Ejemplo Selección S.A.",),
            sectors=("juego de azar",),
            contract_types=("autónomo",),
            locations=(),
        ),
        rubric=RubricWeights(
            stack_fit=30,
            seniority=15,
            modality_and_location=15,
            salary=15,
            company_trust=15,
            company_size=10,
        ),
        rules=ScoringRules(missing_salary_does_not_penalize=True),
    )
