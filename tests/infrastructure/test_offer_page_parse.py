"""Límites del parser HTML de ofertas (fixtures ficticios, no DOM real de LinkedIn)."""

from __future__ import annotations

import pytest

from job_helper.application.browser_session import BrowserSessionError
from job_helper.domain.job_offer import JobOffer, WorkModality
from job_helper.infrastructure.browser.offer_page_parse import (
    parse_job_detail,
    parse_search_cards,
)

_DETAIL_4321 = """<!DOCTYPE html><html><body>
<section
  data-linkedin-id="4321"
  data-title="Backend Developer"
  data-company="Acme Corp"
  data-location="Madrid"
  data-modality="remote"
  data-description="APIs en Python."
  data-url="https://www.linkedin.com/jobs/view/4321"
></section>
<aside
  data-linkedin-id="9999"
  data-title="Recomendada"
  data-company="Otra"
  data-location="Lejos"
  data-modality="onsite"
  data-description="No debe sustituir la ficha principal."
  data-url="https://www.linkedin.com/jobs/view/9999"
></aside>
</body></html>"""


def _card(linkedin_id: str) -> JobOffer:
    return JobOffer(
        linkedin_id=linkedin_id,
        title="Backend Developer",
        company="Acme",
        location="Madrid",
        modality=WorkModality.REMOTE,
        description="",
        salary_annual_eur=None,
        seniority="",
        contract_type="",
        sector="",
        url=f"https://www.linkedin.com/jobs/view/{linkedin_id}",
    )


def test_parse_job_detail_ignores_later_recommendation_with_other_id() -> None:
    detail = parse_job_detail(_DETAIL_4321, fallback=_card("4321"))
    assert detail.linkedin_id == "4321"
    assert "Python" in detail.description
    assert "No debe sustituir" not in detail.description


def test_parse_job_detail_requires_matching_id_in_html() -> None:
    with pytest.raises(BrowserSessionError):
        parse_job_detail(_DETAIL_4321, fallback=_card("5555"))


def test_parse_search_cards_expects_data_linkedin_id_attributes() -> None:
    html = """<html><body>
    <div data-linkedin-id="1" data-title="T" data-modality="remote"></div>
    </body></html>"""
    parsed = parse_search_cards(html)
    assert parsed.status == "cards"
    assert parsed.cards[0].linkedin_id == "1"
    assert parsed.cards[0].description == ""


def test_unrecognized_html_is_not_treated_as_empty_listing() -> None:
    parsed = parse_search_cards(
        "<html><body><p>Sin estructura esperada</p></body></html>"
    )
    assert parsed.status == "unrecognized"
    assert parsed.cards == ()
