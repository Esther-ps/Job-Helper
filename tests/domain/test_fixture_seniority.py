"""Seniority de ofertas ficticias con profile.example.md."""

from __future__ import annotations

import json
from pathlib import Path

from job_helper.domain.dimension_status import DimensionValueStatus
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.offer_scoring import dimension_seniority
from job_helper.infrastructure.storage.criteria import load_criteria
from job_helper.infrastructure.storage.profile import load_profile

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests" / "fixtures" / "linkedin" / "backend-madrid" / "details"
CRITERIA_FIXTURE = ROOT / "tests" / "fixtures" / "criteria-backend-madrid.yaml"


def test_python_engineer_seniority_is_zero_with_profile_example() -> None:
    profile = load_profile(ROOT / "profile.example.md")
    criteria = load_criteria(CRITERIA_FIXTURE)
    offer = JobOffer.model_validate(
        json.loads((FIXTURES / "9876.json").read_text(encoding="utf-8"))
    )
    seniority = dimension_seniority(
        offer,
        profile_text=profile,
        rules=criteria.rules,
    )
    assert seniority.value == 0
    assert seniority.status is DimensionValueStatus.EVALUATED


def test_backend_developer_seniority_is_hundred_with_profile_example() -> None:
    profile = load_profile(ROOT / "profile.example.md")
    criteria = load_criteria(CRITERIA_FIXTURE)
    offer = JobOffer.model_validate(
        json.loads((FIXTURES / "4321.json").read_text(encoding="utf-8"))
    )
    seniority = dimension_seniority(
        offer,
        profile_text=profile,
        rules=criteria.rules,
    )
    assert seniority.value == 100
    assert seniority.status is DimensionValueStatus.EVALUATED
