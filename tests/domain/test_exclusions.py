"""Filtros de exclusión."""

from __future__ import annotations

from dataclasses import replace

from job_helper.domain.exclusions import ExclusionReason, find_exclusion
from job_helper.domain.job_offer import JobOffer, WorkModality


def _base_offer(**overrides: object) -> JobOffer:
    data = {
        "linkedin_id": "123",
        "title": "Backend Developer",
        "company": "Acme",
        "location": "Madrid",
        "modality": WorkModality.REMOTE,
        "description": "Python y APIs",
        "salary_annual_eur": 45_000,
        "seniority": "mid",
        "contract_type": "indefinido",
        "sector": "software",
        "url": "https://example.test/job/123",
    }
    data.update(overrides)
    return JobOffer(**data)  # type: ignore[arg-type]


def test_title_word_exclusion(example_criteria) -> None:
    offer = _base_offer(title="Oferta de prácticas en backend")
    result = find_exclusion(offer, example_criteria)
    assert result is not None
    assert result.reason is ExclusionReason.TITLE_WORD
    assert result.matched_term == "prácticas"


def test_technology_in_description(example_criteria) -> None:
    offer = _base_offer(description="Experiencia con COBOL legacy")
    result = find_exclusion(offer, example_criteria)
    assert result is not None
    assert result.reason is ExclusionReason.TECHNOLOGY


def test_required_language_in_title(example_criteria) -> None:
    offer = _base_offer(title="Se requiere alemán fluido")
    result = find_exclusion(offer, example_criteria)
    assert result is not None
    assert result.reason is ExclusionReason.REQUIRED_LANGUAGE


def test_salary_below_minimum(example_criteria) -> None:
    offer = _base_offer(salary_annual_eur=30_000)
    result = find_exclusion(offer, example_criteria)
    assert result is not None
    assert result.reason is ExclusionReason.SALARY


def test_missing_salary_not_excluded_by_salary(example_criteria) -> None:
    offer = _base_offer(salary_annual_eur=None)
    assert find_exclusion(offer, example_criteria) is None


def test_location_exclusion(example_criteria) -> None:
    criteria = replace(
        example_criteria,
        exclusions=replace(example_criteria.exclusions, locations=("Barcelona",)),
    )
    offer = _base_offer(location="Híbrido en Barcelona centro")
    result = find_exclusion(offer, criteria)
    assert result is not None
    assert result.reason is ExclusionReason.LOCATION


def test_company_exact_match_normalized(example_criteria) -> None:
    offer = _base_offer(company="ejemplo selección s.a.")
    result = find_exclusion(offer, example_criteria)
    assert result is not None
    assert result.reason is ExclusionReason.COMPANY


def test_first_exclusion_wins_title_before_description(example_criteria) -> None:
    offer = _base_offer(
        title="prácticas disponibles",
        description="sin remunerar",
    )
    result = find_exclusion(offer, example_criteria)
    assert result is not None
    assert result.reason is ExclusionReason.TITLE_WORD
