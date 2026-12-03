"""Adaptador FileOfferSource con fixtures locales."""

from __future__ import annotations

from pathlib import Path

import pytest

from job_helper.application.browser_session import BrowserSessionError
from job_helper.domain.criteria import (
    CompanySizeRange,
    Criteria,
    Exclusions,
    ExecutionLimits,
    Preferences,
    RubricWeights,
    SalaryPreference,
    ScoringRules,
    SearchCriteria,
)
from job_helper.domain.job_offer import WorkModality
from job_helper.infrastructure.storage.file_offer_source import (
    FileOfferSource,
    fixture_dir_name,
)

_FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "linkedin"


def _search() -> SearchCriteria:
    return SearchCriteria(
        roles=("backend",),
        locations=("Madrid",),
        modalities=(WorkModality.REMOTE,),
        posted_within="f_TPR=r86400",
    )


def _criteria() -> Criteria:
    return Criteria(
        searches=(_search(),),
        limits=ExecutionLimits(
            max_searches=3,
            max_offers_opened=30,
            max_profiles_visited=3,
            fit_threshold=70,
        ),
        company_trust_signals=(),
        accepted_languages=("español",),
        preferences=Preferences(
            locations=("Madrid",),
            salary=SalaryPreference(minimum=36_000, desired=50_000),
            primary_modality=WorkModality.REMOTE,
            company_size=(CompanySizeRange(minimum=11, maximum=50),),
        ),
        exclusions=Exclusions(
            title_words=(),
            description_words=(),
            technologies=(),
            required_languages=(),
            seniority=(),
            companies=(),
            sectors=(),
            contract_types=(),
            locations=(),
        ),
        rubric=RubricWeights(
            stack_fit=30,
            seniority=15,
            modality_and_location=15,
            salary=15,
            company_trust=15,
            company_size=10,
        ),
        rules=ScoringRules(missing_salary_does_not_penalize=True),
    )


def test_fixture_dir_name_normalizes_roles_and_locations() -> None:
    assert fixture_dir_name(_search()) == "backend-madrid"


def test_list_cards_reads_json_fixture() -> None:
    source = FileOfferSource(_FIXTURES)
    cards = source.list_cards(_search())
    assert [card.linkedin_id for card in cards] == ["4321", "9876"]
    assert all(card.description == "" for card in cards)


def test_open_card_enriches_from_detail_json() -> None:
    source = FileOfferSource(_FIXTURES)
    cards = source.list_cards(_search())
    enriched = source.open_card(cards[0], criteria=_criteria())
    assert enriched.description == "APIs en Python y servicios cloud."
    assert enriched.salary_annual_eur == 52_000
    assert enriched.seniority == "mid"


def test_open_card_without_list_raises() -> None:
    source = FileOfferSource(_FIXTURES)
    card = source.list_cards(_search())[0]
    fresh = FileOfferSource(_FIXTURES)
    with pytest.raises(BrowserSessionError):
        fresh.open_card(card, criteria=_criteria())


def test_open_card_without_detail_fixture_raises() -> None:
    source = FileOfferSource(_FIXTURES)
    card = source.list_cards(_search())[0].model_copy(update={"linkedin_id": "9999"})
    with pytest.raises(BrowserSessionError):
        source.open_card(card, criteria=_criteria())


def test_invalid_list_json_raises(tmp_path: Path) -> None:
    search_dir = tmp_path / "backend-madrid"
    search_dir.mkdir()
    (search_dir / "list.json").write_text("{json inválido", encoding="utf-8")
    with pytest.raises(BrowserSessionError):
        FileOfferSource(tmp_path).list_cards(_search())


def test_invalid_card_mapping_raises(tmp_path: Path) -> None:
    search_dir = tmp_path / "backend-madrid"
    search_dir.mkdir()
    (search_dir / "list.json").write_text(
        '{"cards": [{"linkedin_id": "1"}]}',
        encoding="utf-8",
    )
    with pytest.raises(BrowserSessionError):
        FileOfferSource(tmp_path).list_cards(_search())
