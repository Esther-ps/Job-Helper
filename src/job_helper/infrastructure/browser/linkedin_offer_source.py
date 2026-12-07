"""Adaptador OfferSource sobre LinkedIn con sesión de navegador autorizada."""

from __future__ import annotations

from collections.abc import Callable
from enum import StrEnum
from pathlib import Path

from job_helper.application.browser_session import BrowserSessionError
from job_helper.application.offer_source import OfferSource
from job_helper.application.run_brake import RunBrake
from job_helper.domain.criteria import Criteria, SearchCriteria
from job_helper.domain.human_pacer import (
    between_steps_delay,
    offer_detail_retry_wait_ms,
    offer_detail_wait_budget_ms,
    offer_reading_delay,
    offer_step_delay,
    reading_delay,
    startup_delay,
)
from job_helper.domain.job_detail_discard import (
    JobDetailDiscardReason,
    discard_reason_label,
)
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.offer_detail import extract_offer_detail
from job_helper.domain.work_modality_inference import enrich_offer_modality
from job_helper.infrastructure.browser.linkedin_detail_debug import (
    save_job_detail_html,
)
from job_helper.infrastructure.browser.linkedin_job_detail_interaction import (
    prepare_job_detail_page,
    read_description_from_page,
    read_job_header_from_page,
    scroll_job_detail_into_view,
)
from job_helper.infrastructure.browser.linkedin_job_detail_page import (
    classify_empty_job_detail,
)
from job_helper.infrastructure.browser.linkedin_job_url import (
    assert_job_view_url_matches_card,
)
from job_helper.infrastructure.browser.linkedin_list_cards import (
    collect_job_cards_from_page,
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


def _merge_search_cards(
    primary: tuple[JobOffer, ...],
    secondary: tuple[JobOffer, ...],
) -> tuple[JobOffer, ...]:
    ordered_ids: list[str] = []
    by_id: dict[str, JobOffer] = {}

    def add(card: JobOffer) -> None:
        existing = by_id.get(card.linkedin_id)
        if existing is None:
            by_id[card.linkedin_id] = card
            ordered_ids.append(card.linkedin_id)
            return
        updates: dict[str, str] = {}
        for field in ("title", "company", "location", "url"):
            value = getattr(card, field)
            if value and not getattr(existing, field):
                updates[field] = value
        if updates:
            by_id[card.linkedin_id] = existing.model_copy(update=updates)

    for card in primary:
        add(card)
    for card in secondary:
        add(card)
    return tuple(by_id[job_id] for job_id in ordered_ids if job_id in by_id)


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
        data_dir: Path | str | None = None,
    ) -> None:
        self._driver = driver
        self._brake = brake
        self._data_dir = Path(data_dir) if data_dir is not None else None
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
        page = self._driver.raw_page()
        dom_cards = collect_job_cards_from_page(page, sleeper=self._sleep)
        parsed = parse_search_cards_merged(self._driver.html())
        merged = _merge_search_cards(dom_cards, parsed.cards)
        if merged:
            return merged
        if parsed.status == "unrecognized":
            raise BrowserSessionError(
                message="La página de búsqueda no es reconocible."
            )
        return ()

    def _raise_detail_discard(
        self,
        *,
        card: JobOffer,
        html: str,
        reason: JobDetailDiscardReason | None = None,
        cause: BaseException | None = None,
    ) -> None:
        if reason is None:
            reason = classify_empty_job_detail(
                html,
                url=self._driver.current_url(),
                linkedin_id=card.linkedin_id,
            )
        if self._data_dir is not None:
            save_job_detail_html(
                linkedin_id=card.linkedin_id,
                html=html,
                data_root=self._data_dir,
            )
        raise BrowserSessionError(
            message=discard_reason_label(reason),
            discard_reason=reason.value,
            cause=cause,
        )

    def open_card(self, card: JobOffer, *, criteria: Criteria) -> JobOffer:
        del criteria
        self._sleep(offer_step_delay())
        assert_job_view_url_matches_card(url=card.url, linkedin_id=card.linkedin_id)
        self._driver.visit(
            card.url,
            brake=self._brake,
            pause=offer_step_delay,
            wait_until="load",
        )
        assert_job_view_url_matches_card(
            url=self._driver.current_url(),
            linkedin_id=card.linkedin_id,
        )
        page = self._driver.raw_page()
        prepare_job_detail_page(
            page,
            sleeper=self._sleep,
            between_steps=offer_step_delay,
            max_wait_ms=offer_detail_wait_budget_ms(),
        )
        self._driver.observe_current(brake=self._brake)
        header = read_job_header_from_page(page)
        live_description = read_description_from_page(page)
        if not live_description.strip():
            scroll_job_detail_into_view(page)
            prepare_job_detail_page(
                page,
                sleeper=self._sleep,
                between_steps=offer_step_delay,
                max_wait_ms=offer_detail_retry_wait_ms(),
            )
            live_description = read_description_from_page(page)
        updates = dict(header)
        if live_description.strip():
            updates["description"] = live_description
        if updates.get("description", "").strip():
            detail = card.model_copy(update=updates)
        else:
            html = self._driver.html()
            try:
                detail = parse_job_detail_merged(html, fallback=card)
                if header:
                    detail = detail.model_copy(update=header)
            except BrowserSessionError as exc:
                self._raise_detail_discard(card=card, html=html, cause=exc)
            if not detail.description.strip():
                self._raise_detail_discard(card=card, html=html)
        self._sleep(offer_reading_delay(detail.description))
        html = self._driver.html()
        return _apply_detail_metadata(detail, html=html)


def _apply_detail_metadata(detail: JobOffer, *, html: str) -> JobOffer:
    """Añade señales de empresa y modalidad inferida sin inventar texto visible."""
    extracted = extract_offer_detail(html)
    updates: dict[str, object] = {}
    if extracted.company_trust_signals:
        updates["company_trust_signals"] = tuple(
            str(signal) for signal in extracted.company_trust_signals
        )
    if extracted.company_size is not None:
        updates["company_employee_range"] = extracted.company_size
    updates["modality"] = enrich_offer_modality(
        modality=detail.modality,
        title=detail.title,
        description=detail.description,
    )
    return detail.model_copy(update=updates)


def build_linkedin_offer_source(
    *,
    new_page: Callable[[], object],
    brake: RunBrake,
    sleeper: Callable[[float], None] = sleep,
    search_mode: LinkedInSearchMode | str = LinkedInSearchMode.INTERACTIVE,
    data_dir: Path | str | None = None,
) -> OfferSource:
    driver = PageDriver(new_page, sleeper=sleeper)
    return LinkedInOfferSource(
        driver=driver,
        brake=brake,
        sleeper=sleeper,
        search_mode=search_mode,
        data_dir=data_dir,
    )
