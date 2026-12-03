"""Filtros de exclusión."""

from __future__ import annotations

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
    criteria = example_criteria.model_copy(
        update={
            "exclusions": example_criteria.exclusions.model_copy(
                update={"locations": ("Barcelona",)}
            )
        }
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


def test_description_word_exclusion(example_criteria) -> None:
    offer = _base_offer(description="Puesto sin remunerar en verano")
    result = find_exclusion(offer, example_criteria)
    assert result is not None
    assert result.reason is ExclusionReason.DESCRIPTION_WORD


def test_seniority_exclusion(example_criteria) -> None:
    offer = _base_offer(seniority="Director of Engineering")
    result = find_exclusion(offer, example_criteria)
    assert result is not None
    assert result.reason is ExclusionReason.SENIORITY


def test_sector_exclusion(example_criteria) -> None:
    offer = _base_offer(sector="Empresa de juego de azar online")
    result = find_exclusion(offer, example_criteria)
    assert result is not None
    assert result.reason is ExclusionReason.SECTOR


def test_contract_type_exclusion(example_criteria) -> None:
    offer = _base_offer(contract_type="Contrato autónomo")
    result = find_exclusion(offer, example_criteria)
    assert result is not None
    assert result.reason is ExclusionReason.CONTRACT_TYPE


def test_required_language_english_alias(example_criteria) -> None:
    offer = _base_offer(title="Fluent English required for the role")
    result = find_exclusion(offer, example_criteria)
    assert result is None

    criteria = example_criteria.model_copy(
        update={
            "exclusions": example_criteria.exclusions.model_copy(
                update={"required_languages": ("inglés",)}
            )
        }
    )
    result = find_exclusion(offer, criteria)
    assert result is not None
    assert result.reason is ExclusionReason.REQUIRED_LANGUAGE


def test_technology_csharp_in_title(example_criteria) -> None:
    criteria = example_criteria.model_copy(
        update={
            "exclusions": example_criteria.exclusions.model_copy(
                update={"technologies": ("C#",)}
            )
        }
    )
    offer = _base_offer(title="Backend C#", description="APIs")
    result = find_exclusion(offer, criteria)
    assert result is not None
    assert result.reason is ExclusionReason.TECHNOLOGY


def test_preferred_modality_exclusion(example_criteria) -> None:
    offer = _base_offer(modality=WorkModality.ONSITE)
    result = find_exclusion(offer, example_criteria)
    assert result is not None
    assert result.reason is ExclusionReason.PREFERRED_MODALITY


def test_preferred_location_exclusion_non_remote(example_criteria) -> None:
    criteria = example_criteria.model_copy(
        update={
            "preferences": example_criteria.preferences.model_copy(
                update={"modalities": (WorkModality.HYBRID,)}
            )
        }
    )
    offer = _base_offer(modality=WorkModality.HYBRID, location="Valencia")
    result = find_exclusion(offer, criteria)
    assert result is not None
    assert result.reason is ExclusionReason.PREFERRED_LOCATION


def test_remote_offer_kept_despite_other_location(example_criteria) -> None:
    offer = _base_offer(modality=WorkModality.REMOTE, location="Valencia")
    assert find_exclusion(offer, example_criteria) is None


def test_unknown_modality_skips_preferred_modality_check(example_criteria) -> None:
    offer = _base_offer(modality=WorkModality.UNKNOWN, location="Madrid")
    assert find_exclusion(offer, example_criteria) is None


def test_unaccepted_language_exclusion(example_criteria) -> None:
    offer = _base_offer(description="Se requiere francés nativo para el puesto")
    result = find_exclusion(offer, example_criteria)
    assert result is not None
    from job_helper.domain.exclusions import ExclusionReason

    assert result.reason is ExclusionReason.UNACCEPTED_LANGUAGE


def test_multiple_preferred_modalities_accepts_hybrid(example_criteria) -> None:
    criteria = example_criteria.model_copy(
        update={
            "preferences": example_criteria.preferences.model_copy(
                update={"modalities": (WorkModality.REMOTE, WorkModality.HYBRID)}
            )
        }
    )
    offer = _base_offer(modality=WorkModality.HYBRID, location="Madrid")
    assert find_exclusion(offer, criteria) is None
