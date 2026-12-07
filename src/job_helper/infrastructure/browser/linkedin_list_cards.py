"""Tarjetas de empleo visibles en el listado de LinkedIn (DOM en vivo)."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any
from urllib.parse import urljoin, urlparse

from job_helper.domain.job_offer import JobOffer, WorkModality
from job_helper.infrastructure.browser.linkedin_job_url import (
    extract_linkedin_job_view_id,
)

_JOB_LINK_SELECTOR = 'a[href*="/jobs/view/"]'
_RESULTS_LIST_SELECTORS = (
    "div.scaffold-layout__list",
    "ul.jobs-search__results-list",
    "motion.div[data-testid='results-list']",
)

_VIEW_PATH = re.compile(r"/jobs/view/(?P<id>[0-9]+)")


def _absolute_job_url(href: str) -> str:
    if href.startswith("http"):
        return href.split("?", 1)[0].rstrip("/")
    return urljoin("https://www.linkedin.com", href.split("?", 1)[0].rstrip("/"))


def _card_from_link(*, linkedin_id: str, title: str, href: str) -> JobOffer:
    cleaned_title = " ".join(title.split())
    return JobOffer(
        linkedin_id=linkedin_id,
        title=cleaned_title,
        company="",
        location="",
        modality=WorkModality.UNKNOWN,
        description="",
        salary_annual_eur=None,
        seniority="",
        contract_type="",
        sector="",
        url=_absolute_job_url(href),
    )


def _scroll_results_list(page: Any) -> None:
    evaluate = getattr(page, "evaluate", None)
    if not callable(evaluate):
        return
    for selector in _RESULTS_LIST_SELECTORS:
        try:
            evaluate(
                """(sel) => {
                    const node = document.querySelector(sel);
                    if (node) {
                        node.scrollBy(0, Math.max(320, node.clientHeight * 0.8));
                    }
                }""",
                selector,
            )
            return
        except Exception:
            continue


def collect_job_cards_from_page(
    page: Any,
    *,
    sleeper: Callable[[float], None],
    max_cards: int = 20,
    list_passes: int = 4,
    pause_seconds: float = 0.8,
) -> tuple[JobOffer, ...]:
    """Recoge enlaces de ficha visibles en el panel de resultados."""
    locate = getattr(page, "locator", None)
    if not callable(locate):
        return ()

    ordered_ids: list[str] = []
    by_id: dict[str, JobOffer] = {}

    for _ in range(list_passes):
        links = locate(_JOB_LINK_SELECTOR)
        try:
            count = links.count()
        except Exception:
            count = 0
        for index in range(count):
            if len(ordered_ids) >= max_cards:
                break
            try:
                link = links.nth(index)
                href = link.get_attribute("href") or ""
                if not href or "/jobs/view/" not in href:
                    continue
                path = urlparse(href).path
                match = _VIEW_PATH.search(path)
                if match is None:
                    try:
                        linkedin_id = extract_linkedin_job_view_id(
                            _absolute_job_url(href)
                        )
                    except Exception:
                        continue
                else:
                    linkedin_id = match.group("id")
                if linkedin_id in by_id:
                    continue
                title = ""
                inner_text = getattr(link, "inner_text", None)
                if callable(inner_text):
                    try:
                        title = inner_text(timeout=2_000) or ""
                    except Exception:
                        title = ""
                card = _card_from_link(
                    linkedin_id=linkedin_id,
                    title=title,
                    href=href,
                )
                by_id[linkedin_id] = card
                ordered_ids.append(linkedin_id)
            except Exception:
                continue
        if len(ordered_ids) >= max_cards:
            break
        _scroll_results_list(page)
        sleeper(pause_seconds)

    return tuple(by_id[job_id] for job_id in ordered_ids if job_id in by_id)
