"""Inmutabilidad de modelos de valor del dominio."""

from dataclasses import FrozenInstanceError

import pytest

from job_helper.domain.criteria import RubricWeights
from job_helper.domain.job_offer import JobOffer, WorkModality


def _offer() -> JobOffer:
    return JobOffer(
        linkedin_id="1",
        title="t",
        company="c",
        location="l",
        modality=WorkModality.REMOTE,
        description="d",
        salary_annual_eur=None,
        seniority="mid",
        contract_type="indefinido",
        sector="s",
        url="https://example.test",
    )


def test_job_offer_is_frozen() -> None:
    offer = _offer()
    with pytest.raises(FrozenInstanceError):
        offer.title = "otro"  # type: ignore[misc]


def test_rubric_weights_is_frozen() -> None:
    rubric = RubricWeights(
        stack_fit=30,
        seniority=15,
        modality_and_location=15,
        salary=15,
        company_trust=15,
        company_size=10,
    )
    with pytest.raises(FrozenInstanceError):
        rubric.salary = 0  # type: ignore[misc]
