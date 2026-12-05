"""Adaptador FileOfferSource con fixtures locales."""

from __future__ import annotations

import json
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


def test_fixture_dir_name_includes_all_search_fields() -> None:
    assert fixture_dir_name(_search()) == "backend__madrid__remote__f_tpr-r86400"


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


def test_empty_cards_list_returns_empty(tmp_path: Path) -> None:
    search_dir = tmp_path / "backend-madrid"
    search_dir.mkdir()
    (search_dir / "list.json").write_text('{"cards": []}', encoding="utf-8")
    assert FileOfferSource(tmp_path).list_cards(_search()) == ()


def _write_listing(tmp_path: Path, linkedin_id: str) -> Path:
    search_dir = tmp_path / "backend-madrid"
    search_dir.mkdir()
    card = {
        "linkedin_id": linkedin_id,
        "title": "Backend Developer",
        "company": "Acme",
        "location": "Madrid",
        "modality": "remote",
        "description": "",
        "salary_annual_eur": None,
        "seniority": "",
        "contract_type": "",
        "sector": "",
        "url": f"https://example.test/job/{linkedin_id}",
    }
    (search_dir / "list.json").write_text(
        json.dumps({"cards": [card]}),
        encoding="utf-8",
    )
    return search_dir


def _write_detail(search_dir: Path, linkedin_id: str, description: str) -> None:
    details = search_dir / "details"
    details.mkdir(exist_ok=True)
    (details / f"{linkedin_id}.json").write_text(
        json.dumps(
            {
                "linkedin_id": linkedin_id,
                "title": "Backend Developer",
                "company": "Acme",
                "location": "Madrid",
                "modality": "remote",
                "description": description,
                "salary_annual_eur": None,
                "seniority": "",
                "contract_type": "",
                "sector": "",
                "url": f"https://example.test/job/{linkedin_id}",
            },
        ),
        encoding="utf-8",
    )


def test_open_card_without_description_raises(tmp_path: Path) -> None:
    search_dir = _write_listing(tmp_path, "1")
    _write_detail(search_dir, "1", "")
    source = FileOfferSource(tmp_path)
    card = source.list_cards(_search())[0]
    with pytest.raises(BrowserSessionError):
        source.open_card(card, criteria=_criteria())


def test_open_card_with_different_id_raises(tmp_path: Path) -> None:
    search_dir = _write_listing(tmp_path, "1")
    _write_detail(search_dir, "otro", "Detalle de la oferta.")
    source = FileOfferSource(tmp_path)
    card = source.list_cards(_search())[0]
    with pytest.raises(BrowserSessionError):
        source.open_card(card, criteria=_criteria())


def test_distinct_searches_use_separate_fixture_directories(tmp_path: Path) -> None:
    remote_dir = tmp_path / "backend__madrid__remote__f_tpr-r86400"
    hybrid_dir = tmp_path / "backend__madrid__hybrid__f_tpr-r86400"
    for path, offer_id in ((remote_dir, "remote-1"), (hybrid_dir, "hybrid-1")):
        path.mkdir(parents=True)
        card = {
            "linkedin_id": offer_id,
            "title": "Backend",
            "company": "Acme",
            "location": "Madrid",
            "modality": "remote",
            "description": "",
            "salary_annual_eur": None,
            "seniority": "",
            "contract_type": "",
            "sector": "",
            "url": f"https://example.test/job/{offer_id}",
        }
        (path / "list.json").write_text(
            json.dumps({"cards": [card]}),
            encoding="utf-8",
        )

    source = FileOfferSource(tmp_path)
    remote_search = SearchCriteria(
        roles=("backend",),
        locations=("Madrid",),
        modalities=(WorkModality.REMOTE,),
        posted_within="f_TPR=r86400",
    )
    hybrid_search = SearchCriteria(
        roles=("backend",),
        locations=("Madrid",),
        modalities=(WorkModality.HYBRID,),
        posted_within="f_TPR=r86400",
    )
    remote_cards = source.list_cards(remote_search)
    hybrid_cards = source.list_cards(hybrid_search)
    assert [c.linkedin_id for c in remote_cards] == ["remote-1"]
    assert [c.linkedin_id for c in hybrid_cards] == ["hybrid-1"]


def test_open_card_rejects_unsafe_linkedin_id_path_segments(tmp_path: Path) -> None:
    search_dir = _write_listing(tmp_path, "1")
    _write_detail(search_dir, "1", "Detalle válido.")
    source = FileOfferSource(tmp_path)
    card = source.list_cards(_search())[0].model_copy(update={"linkedin_id": "../list"})
    with pytest.raises(BrowserSessionError):
        source.open_card(card, criteria=_criteria())


def test_invalid_card_mapping_raises(tmp_path: Path) -> None:
    search_dir = tmp_path / "backend-madrid"
    search_dir.mkdir()
    (search_dir / "list.json").write_text(
        '{"cards": [{"linkedin_id": "1"}]}',
        encoding="utf-8",
    )
    with pytest.raises(BrowserSessionError):
        FileOfferSource(tmp_path).list_cards(_search())
