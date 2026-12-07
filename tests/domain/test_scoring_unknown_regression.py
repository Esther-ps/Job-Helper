"""Regresión: datos desconocidos no inflan la puntuación total."""

from __future__ import annotations

from job_helper.domain.criteria import Criteria
from job_helper.domain.job_offer import JobOffer, WorkModality
from job_helper.domain.offer_scoring import score_offer


def _sparse_offer(linkedin_id: str) -> JobOffer:
    return JobOffer(
        linkedin_id=linkedin_id,
        title="Legacy backend role",
        company="",
        location="",
        modality=WorkModality.UNKNOWN,
        description="Mainframe COBOL maintenance.",
        salary_annual_eur=None,
        seniority="",
        contract_type="",
        sector="",
        url=f"https://example.test/job/{linkedin_id}",
    )


def test_zero_stack_and_unknown_fields_scores_below_legacy_floor(
    example_criteria: Criteria,
) -> None:
    profile = """## Stack

### En aprendizaje

Python
"""
    breakdown = score_offer(
        _sparse_offer("regression"),
        criteria=example_criteria,
        profile_text=profile,
    )
    assert breakdown.dimensions.stack_fit == 0
    assert breakdown.total < 70
