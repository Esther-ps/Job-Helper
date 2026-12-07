"""Integración de parse_job_detail_merged con HTML de LinkedIn en vivo."""

from __future__ import annotations

from pathlib import Path

from job_helper.domain.job_offer import JobOffer, WorkModality
from job_helper.infrastructure.browser.offer_page_parse import parse_job_detail_merged

_FIXTURES = (
    Path(__file__).resolve().parents[1] / "fixtures" / "linkedin" / "live-detail"
)


def _card(linkedin_id: str) -> JobOffer:
    return JobOffer(
        linkedin_id=linkedin_id,
        title="",
        company="",
        location="",
        modality=WorkModality.UNKNOWN,
        description="",
        salary_annual_eur=None,
        seniority="",
        contract_type="",
        sector="",
        url=f"https://www.linkedin.com/jobs/view/{linkedin_id}",
    )


def test_parse_job_detail_merged_reads_voyager_embedded_json() -> None:
    html = (_FIXTURES / "voyager-json-embedded.html").read_text(encoding="utf-8")
    detail = parse_job_detail_merged(html, fallback=_card("7001"))
    assert "Python" in detail.description
