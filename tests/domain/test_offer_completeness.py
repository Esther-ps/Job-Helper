"""Campos mínimos para puntuar una oferta."""

from __future__ import annotations

from job_helper.domain.job_offer import JobOffer, WorkModality
from job_helper.domain.offer_completeness import is_scorable, missing_scoring_fields


def _offer(**updates: object) -> JobOffer:
    base = JobOffer(
        linkedin_id="1",
        title="Dev",
        company="Co",
        location="Madrid",
        modality=WorkModality.REMOTE,
        description="Python",
        salary_annual_eur=None,
        seniority="",
        contract_type="",
        sector="",
        url="https://www.linkedin.com/jobs/view/1",
    )
    return base.model_copy(update=updates)


def test_is_scorable_requires_description() -> None:
    assert is_scorable(_offer()) is True
    assert is_scorable(_offer(description="")) is False


def test_missing_scoring_fields_lists_empty_parts() -> None:
    assert missing_scoring_fields(_offer(title="")) == ("title",)
    assert missing_scoring_fields(_offer(description="")) == ("description",)
