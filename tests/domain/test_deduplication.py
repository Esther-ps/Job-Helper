"""Deduplicación por identificador de LinkedIn."""

from job_helper.domain.deduplication import deduplicate_offers
from job_helper.domain.job_offer import JobOffer, WorkModality


def _offer(linkedin_id: str) -> JobOffer:
    return JobOffer(
        linkedin_id=linkedin_id,
        title="t",
        company="c",
        location="l",
        modality=WorkModality.UNKNOWN,
        description="d",
        salary_annual_eur=None,
        seniority="mid",
        contract_type="indefinido",
        sector="s",
        url="https://example.test",
    )


def test_deduplicate_keeps_first_and_order() -> None:
    offers = [_offer("1"), _offer("2"), _offer("1"), _offer("3")]
    assert deduplicate_offers(offers) == [_offer("1"), _offer("2"), _offer("3")]
