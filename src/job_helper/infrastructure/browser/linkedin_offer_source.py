"""Adaptador OfferSource sobre LinkedIn con sesión de navegador autorizada."""

from __future__ import annotations

from collections.abc import Callable
from enum import StrEnum

from job_helper.application.browser_session import BrowserSessionError
from job_helper.application.offer_source import OfferSource
from job_helper.application.run_brake import RunBrake
from job_helper.domain.criteria import Criteria, SearchCriteria
from job_helper.domain.human_pacer import (
    between_steps_delay,
    reading_delay,
    startup_delay,
)
from job_helper.domain.job_offer import JobOffer
from job_helper.infrastructure.browser.linkedin_job_url import (
    assert_job_view_url_matches_card,
)
from job_helper.infrastructure.browser.linkedin_live_parse import (
    parse_search_cards_merged,
)
from job_helper.infrastructure.browser.linkedin_search_interaction import (
    perform_interactive_jobs_search,
)
from job_helper.infrastructure.browser.offer_page_parse import (
    parse_job_detail_merged,
)
from job_helper.infrastructure.browser.page_driver import PageDriver
from job_helper.infrastructure.browser.sleep import sleep


class LinkedInSearchMode(StrEnum):
    INTERACTIVE = "interactive"
    URL = "url"


class LinkedInOfferSource:
    """Lista tarjetas y abre fichas vía Playwright, con freno y pausas humanas."""

    def __init__(
        self,
        *,
        driver: PageDriver,
        brake: RunBrake,
        between_steps: Callable[[], float] = between_steps_delay,
        reading: Callable[[str], float] = reading_delay,
        on_startup: Callable[[], float] = startup_delay,
        sleeper: Callable[[float], None] = sleep,
        search_mode: LinkedInSearchMode | str = LinkedInSearchMode.INTERACTIVE,
    ) -> None:
        self._driver = driver
        self._brake = brake
        self._between_steps = between_steps
        self._reading = reading
        self._on_startup = on_startup
        self._sleep = sleeper
        self._first_navigation = True
        self._search_mode = (
            search_mode
            if isinstance(search_mode, LinkedInSearchMode)
            else LinkedInSearchMode(search_mode)
        )

    def list_cards(self, search: SearchCriteria) -> tuple[JobOffer, ...]:
        if self._first_navigation:
            self._sleep(self._on_startup())
            self._first_navigation = False
        if self._search_mode is LinkedInSearchMode.INTERACTIVE:
            perform_interactive_jobs_search(
                self._driver.raw_page(),
                search,
                brake=self._brake,
                sleeper=self._sleep,
                observe=lambda: self._driver.observe_current(brake=self._brake),
            )
        else:
            from job_helper.domain.search_url import build_linkedin_search_url

            url = build_linkedin_search_url(search)
            self._driver.visit(url, brake=self._brake, pause=self._between_steps)
        parsed = parse_search_cards_merged(self._driver.html())
        if parsed.status == "unrecognized":
            raise BrowserSessionError(
                message="La página de búsqueda no es reconocible."
            )
        return parsed.cards

    def open_card(self, card: JobOffer, *, criteria: Criteria) -> JobOffer:
        del criteria
        self._sleep(self._between_steps())
        assert_job_view_url_matches_card(url=card.url, linkedin_id=card.linkedin_id)
        self._driver.visit(card.url, brake=self._brake, pause=self._between_steps)
        assert_job_view_url_matches_card(
            url=self._driver.current_url(),
            linkedin_id=card.linkedin_id,
        )
        html = self._driver.html()
        detail = parse_job_detail_merged(html, fallback=card)
        self._sleep(self._reading(detail.description))
        return detail


def build_linkedin_offer_source(
    *,
    new_page: Callable[[], object],
    brake: RunBrake,
    sleeper: Callable[[float], None] = sleep,
    search_mode: LinkedInSearchMode | str = LinkedInSearchMode.INTERACTIVE,
) -> OfferSource:
    driver = PageDriver(new_page, sleeper=sleeper)
    return LinkedInOfferSource(
        driver=driver,
        brake=brake,
        sleeper=sleeper,
        search_mode=search_mode,
    )
