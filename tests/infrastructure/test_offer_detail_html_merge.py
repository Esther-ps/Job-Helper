"""Integración: encabezados de dominio antes del parser CSS/JSON en vivo."""

from __future__ import annotations

from pathlib import Path

from job_helper.domain.job_offer import JobOffer, WorkModality
from job_helper.infrastructure.browser.linkedin_live_parse import (
    extract_live_job_description,
)
from job_helper.infrastructure.browser.offer_page_parse import (
    extract_description_from_detail_html,
    parse_job_detail_merged,
)

_FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "linkedin"


def _card() -> JobOffer:
    return JobOffer(
        linkedin_id="4100000001",
        title="Ingeniero/a de datos",
        company="Fábrica Ficticia S.L.",
        location="Gijón",
        modality=WorkModality.UNKNOWN,
        description="",
        salary_annual_eur=None,
        seniority="",
        contract_type="",
        sector="",
        url="https://www.linkedin.com/jobs/view/4100000001",
    )


def test_heading_only_fixture_live_parser_empty_merged_succeeds() -> None:
    html = (_FIXTURES / "job_detail_heading.html").read_text(encoding="utf-8")
    assert not extract_live_job_description(html).strip()
    detail = parse_job_detail_merged(html, fallback=_card())
    assert "Python" in detail.description
    assert "Formación anual" not in detail.description


def test_acerca_empleo_fixture_merged_without_legacy_markup() -> None:
    html = (_FIXTURES / "job_detail_acerca_empleo.html").read_text(encoding="utf-8")
    assert not extract_live_job_description(html).strip()
    detail = parse_job_detail_merged(html, fallback=_card())
    assert "SQL" in detail.description
    assert "Python" in detail.description
    assert "Bono formación" not in detail.description
    assert "fabrica herramientas" not in detail.description.lower()


def test_merged_prefers_heading_sections_over_raw_markup_noise() -> None:
    html = (_FIXTURES / "job_detail_ventura.html").read_text(encoding="utf-8")
    text = extract_description_from_detail_html(html)
    assert "Airflow" in text
    assert "Beneficios" not in text
