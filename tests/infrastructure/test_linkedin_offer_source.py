"""Adaptador LinkedInOfferSource con página Playwright doble."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import pytest

from job_helper.application.browser_session import BrowserSessionError
from job_helper.application.run_brake import RiskDetectedError, build_run_brake
from job_helper.application.run_log_writer import RunLogEntry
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
from job_helper.domain.human_pacer import between_steps_delay
from job_helper.domain.job_offer import WorkModality
from job_helper.domain.risk_signal import RiskSignal
from job_helper.infrastructure.browser.linkedin_offer_source import (
    LinkedInOfferSource,
    LinkedInSearchMode,
)
from job_helper.infrastructure.browser.page_driver import PageDriver

_FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "linkedin"
_SEARCH_HTML = (_FIXTURES / "backend-madrid" / "search.html").read_text(
    encoding="utf-8"
)
_DETAIL_HTML = (_FIXTURES / "backend-madrid" / "details" / "4321.html").read_text(
    encoding="utf-8"
)
_EMPTY_HTML = (_FIXTURES / "backend-madrid" / "empty.html").read_text(encoding="utf-8")
_STARTED = datetime(2026, 12, 3, 10, 0, tzinfo=timezone.utc)


class FakeRunBlocker:
    def __init__(self) -> None:
        self.blocks: list[str] = []

    def blocked(self) -> bool:
        return False

    def block(self, *, signal: str, when: datetime) -> None:
        del when
        self.blocks.append(signal)


class FakeRunLog:
    def __init__(self) -> None:
        self.entries: list[RunLogEntry] = []

    def write(self, entry: RunLogEntry) -> None:
        self.entries.append(entry)


@dataclass
class PlaywrightPageDouble:
    url: str = ""
    _html: str = ""
    goto_calls: list[str] = field(default_factory=list)
    custom_title: str | None = None
    custom_html: str | None = None
    title_error: Exception | None = None

    def goto(self, url: str, **kwargs: object) -> None:
        del kwargs
        self.goto_calls.append(url)
        self.url = url
        if "jobs/search" in url:
            self._html = _SEARCH_HTML
        elif "/jobs/view/" in url:
            self._html = _DETAIL_HTML
        else:
            raise RuntimeError(f"URL inesperada en doble: {url}")
        if self.custom_html is not None:
            self._html = self.custom_html

    def title(self) -> str:
        if self.title_error is not None:
            raise self.title_error
        if self.custom_title is not None:
            return self.custom_title
        if "jobs/search" in self.url:
            return "Empleos Backend Madrid | LinkedIn"
        return "Backend Developer | Acme Corp | LinkedIn"

    def content(self) -> str:
        if not self._html:
            raise RuntimeError("sin HTML cargado")
        return self._html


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


def _source(
    page: PlaywrightPageDouble,
    *,
    reading: Callable[[str], float] = lambda _text: 0.0,
    log: FakeRunLog | None = None,
    blocker: FakeRunBlocker | None = None,
) -> LinkedInOfferSource:
    brake = build_run_brake(
        blocker or FakeRunBlocker(),
        log or FakeRunLog(),
        clock=lambda: _STARTED,
    )
    brake.start(limits=_criteria().limits)
    driver = PageDriver(lambda: page, sleeper=lambda _: None)
    return LinkedInOfferSource(
        driver=driver,
        brake=brake,
        between_steps=between_steps_delay,
        reading=reading,
        on_startup=lambda: 0.0,
        sleeper=lambda _: None,
        search_mode=LinkedInSearchMode.URL,
    )


def test_list_cards_parses_search_fixture() -> None:
    page = PlaywrightPageDouble()
    source = _source(page)
    cards = source.list_cards(_search())
    assert [card.linkedin_id for card in cards] == ["4321", "9876"]
    assert "keywords=backend" in page.goto_calls[0]
    assert "www.linkedin.com" in page.goto_calls[0]


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://www.linkedin.com/jobs/view/4321",
        "https://evil.example/jobs/view/4321",
        "https://www.linkedin.com/in/me",
    ],
)
def test_open_card_rejects_unauthorized_card_url(bad_url: str) -> None:
    page = PlaywrightPageDouble()
    source = _source(page)
    cards = source.list_cards(_search())
    card = cards[0].model_copy(update={"url": bad_url})
    with pytest.raises(BrowserSessionError):
        source.open_card(card, criteria=_criteria())
    assert len(page.goto_calls) == 1


def test_open_card_rejects_redirect_to_other_job_id() -> None:
    page = PlaywrightPageDouble()
    original_goto = page.goto

    def goto_with_redirect(url: str, **kwargs: object) -> None:
        original_goto(url, **kwargs)
        page.url = "https://www.linkedin.com/jobs/view/9999"

    page.goto = goto_with_redirect  # type: ignore[method-assign]
    source = _source(page)
    cards = source.list_cards(_search())
    with pytest.raises(BrowserSessionError):
        source.open_card(cards[0], criteria=_criteria())


def test_open_card_parses_detail_fixture() -> None:
    page = PlaywrightPageDouble()
    source = _source(page)
    cards = source.list_cards(_search())
    enriched = source.open_card(cards[0], criteria=_criteria())
    assert enriched.salary_annual_eur == 52_000
    assert "Python" in enriched.description
    assert page.goto_calls[1] == cards[0].url


def test_navigation_failure_becomes_browser_session_error() -> None:
    page = PlaywrightPageDouble()

    def failing_goto(page_obj: object, url: str) -> None:
        del page_obj, url
        raise TimeoutError("fallo de red")

    brake = build_run_brake(
        FakeRunBlocker(),
        FakeRunLog(),
        clock=lambda: _STARTED,
    )
    brake.start(limits=_criteria().limits)
    driver = PageDriver(
        lambda: page,
        sleeper=lambda _: None,
        goto_impl=failing_goto,
    )
    source = LinkedInOfferSource(
        driver=driver,
        brake=brake,
        on_startup=lambda: 0.0,
        sleeper=lambda _: None,
        search_mode=LinkedInSearchMode.URL,
    )
    with pytest.raises(BrowserSessionError) as exc_info:
        source.list_cards(_search())
    assert isinstance(exc_info.value.__cause__, TimeoutError)


def test_new_page_failure_becomes_browser_session_error() -> None:
    brake = build_run_brake(
        FakeRunBlocker(),
        FakeRunLog(),
        clock=lambda: _STARTED,
    )
    brake.start(limits=_criteria().limits)

    def failing_new_page() -> object:
        raise TimeoutError("sin página")

    source = LinkedInOfferSource(
        driver=PageDriver(failing_new_page, sleeper=lambda _: None),
        brake=brake,
        on_startup=lambda: 0.0,
        sleeper=lambda _: None,
        search_mode=LinkedInSearchMode.URL,
    )
    with pytest.raises(BrowserSessionError) as exc_info:
        source.list_cards(_search())
    assert isinstance(exc_info.value.__cause__, TimeoutError)


def test_risk_signal_propagates_and_is_logged() -> None:
    page = PlaywrightPageDouble(custom_title="Verificación de seguridad")
    blocker = FakeRunBlocker()
    log = FakeRunLog()
    brake = build_run_brake(blocker, log, clock=lambda: _STARTED)
    brake.start(limits=_criteria().limits)
    driver = PageDriver(lambda: page, sleeper=lambda _: None)
    source = LinkedInOfferSource(
        driver=driver,
        brake=brake,
        on_startup=lambda: 0.0,
        sleeper=lambda _: None,
        search_mode=LinkedInSearchMode.URL,
    )
    with pytest.raises(RiskDetectedError) as exc_info:
        source.list_cards(_search())
    assert exc_info.value.signal is RiskSignal.CAPTCHA
    assert blocker.blocks == [RiskSignal.CAPTCHA.value]
    assert log.entries[0].signal is RiskSignal.CAPTCHA
    assert log.entries[0].result == "stopped_by_risk"


def test_contact_in_detail_is_not_copied_into_offer() -> None:
    page = PlaywrightPageDouble()
    log = FakeRunLog()
    source = _source(page, log=log)
    cards = source.list_cards(_search())
    enriched = source.open_card(cards[0], criteria=_criteria())
    dumped = str(enriched.model_dump())
    assert "hidden@example.com" not in dumped
    assert "contact" not in dumped
    assert "hidden@example.com" not in str(log.entries)


@pytest.mark.parametrize("finished", [False, True])
def test_inactive_brake_prevents_navigation(finished: bool) -> None:
    page = PlaywrightPageDouble()
    brake = build_run_brake(FakeRunBlocker(), FakeRunLog(), clock=lambda: _STARTED)
    if finished:
        brake.start(limits=_criteria().limits)
        brake.finish(result="ok")
    source = LinkedInOfferSource(
        driver=PageDriver(lambda: page, sleeper=lambda _: None),
        brake=brake,
        on_startup=lambda: 0.0,
        sleeper=lambda _: None,
        search_mode=LinkedInSearchMode.URL,
    )
    with pytest.raises(RuntimeError):
        source.list_cards(_search())
    assert page.goto_calls == []


def test_unrecognized_search_html_raises() -> None:
    page = PlaywrightPageDouble(custom_html="<html><body><p>Hola</p></body></html>")
    source = _source(page)
    with pytest.raises(BrowserSessionError):
        source.list_cards(_search())
    assert len(page.goto_calls) == 1


def test_empty_search_marker_returns_no_cards() -> None:
    page = PlaywrightPageDouble(custom_html=_EMPTY_HTML)
    source = _source(page)
    assert source.list_cards(_search()) == ()
    assert len(page.goto_calls) == 1


def test_detail_without_description_raises() -> None:
    page = PlaywrightPageDouble()
    source = _source(page)
    cards = source.list_cards(_search())
    page.custom_html = _DETAIL_HTML.replace(
        'data-description="APIs en Python y servicios cloud."',
        'data-description=""',
    )
    with pytest.raises(BrowserSessionError) as exc_info:
        source.open_card(cards[0], criteria=_criteria())
    assert exc_info.value.discard_reason is not None


def test_detail_with_different_id_raises() -> None:
    page = PlaywrightPageDouble()
    source = _source(page)
    cards = source.list_cards(_search())
    page.custom_html = _DETAIL_HTML.replace(
        'data-linkedin-id="4321"', 'data-linkedin-id="9999"'
    )
    with pytest.raises(BrowserSessionError):
        source.open_card(cards[0], criteria=_criteria())


def test_failing_title_becomes_browser_session_error() -> None:
    failure = RuntimeError("título no disponible")
    page = PlaywrightPageDouble(title_error=failure)
    source = _source(page)
    with pytest.raises(BrowserSessionError) as exc_info:
        source.list_cards(_search())
    assert exc_info.value.__cause__ is failure
    assert len(page.goto_calls) == 1


def test_failed_navigation_does_not_record_visit() -> None:
    page = PlaywrightPageDouble()
    log = FakeRunLog()

    def failing_goto(page_obj: object, url: str) -> None:
        del page_obj, url
        raise TimeoutError("fallo de red")

    brake = build_run_brake(FakeRunBlocker(), log, clock=lambda: _STARTED)
    brake.start(limits=_criteria().limits)
    source = LinkedInOfferSource(
        driver=PageDriver(
            lambda: page,
            sleeper=lambda _: None,
            goto_impl=failing_goto,
        ),
        brake=brake,
        on_startup=lambda: 0.0,
        sleeper=lambda _: None,
        search_mode=LinkedInSearchMode.URL,
    )
    with pytest.raises(BrowserSessionError):
        source.list_cards(_search())
    assert log.entries == []


def test_open_card_extracts_live_markup_without_data_attributes() -> None:
    markup_html = (
        Path(__file__).resolve().parents[1]
        / "fixtures"
        / "linkedin"
        / "live-detail"
        / "markup-description.html"
    ).read_text(encoding="utf-8")
    page = PlaywrightPageDouble()
    page.custom_html = markup_html
    source = _source(page)
    from job_helper.domain.job_offer import JobOffer, WorkModality

    card = JobOffer(
        linkedin_id="5678",
        title="",
        company="",
        location="",
        modality=WorkModality.UNKNOWN,
        description="",
        salary_annual_eur=None,
        seniority="",
        contract_type="",
        sector="",
        url="https://www.linkedin.com/jobs/view/5678",
    )
    enriched = source.open_card(card, criteria=_criteria())
    assert "Python" in enriched.description
    assert enriched.title in ("", "Analista de datos")
