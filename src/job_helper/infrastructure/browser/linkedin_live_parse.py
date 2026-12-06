"""Extracción de ofertas desde HTML de LinkedIn en vivo (sin data-* de fixtures)."""

from __future__ import annotations

import re
from html.parser import HTMLParser

from job_helper.domain.job_offer import JobOffer, WorkModality
from job_helper.infrastructure.browser.offer_page_parse import (
    ParsedSearchCards,
)
from job_helper.infrastructure.browser.offer_page_parse import (
    parse_search_cards as parse_fixture_search_cards,
)

_JOB_VIEW_URL = re.compile(
    r"https?://(?:www\.)?linkedin\.com/jobs/view/(?P<id>[0-9]+)",
    re.IGNORECASE,
)
_JOB_VIEW_PATH = re.compile(r"/jobs/view/(?P<id>[0-9]+)", re.IGNORECASE)
_DATA_JOB_ID = re.compile(r'data-job-id="(?P<id>[0-9]+)"', re.IGNORECASE)
_URN_JOB_POSTING = re.compile(r"urn:li:jobPosting:(?P<id>[0-9]+)", re.IGNORECASE)
_EMPTY_MARKERS = ("no hay resultados", "no results found")


def _collect_job_ids(html: str) -> tuple[str, ...]:
    seen: set[str] = set()
    ordered: list[str] = []
    for pattern in (_DATA_JOB_ID, _JOB_VIEW_URL, _JOB_VIEW_PATH, _URN_JOB_POSTING):
        for match in pattern.finditer(html):
            job_id = match.group("id")
            if job_id in seen:
                continue
            seen.add(job_id)
            ordered.append(job_id)
    return tuple(ordered)


def _partial_offer(linkedin_id: str) -> JobOffer:
    return JobOffer(
        linkedin_id=linkedin_id,
        title="",
        company="",
        location="",
        modality=WorkModality.UNKNOWN,
        description="",
        salary_annual_eur=None,
        seniority="",
        contract_type="",
        sector="",
        url=f"https://www.linkedin.com/jobs/view/{linkedin_id}",
    )


def parse_live_search_cards(html: str) -> ParsedSearchCards:
    """Lista tarjetas a partir de ids y URLs presentes en el HTML de LinkedIn."""
    ids = _collect_job_ids(html)
    if ids:
        return ParsedSearchCards(
            cards=tuple(_partial_offer(job_id) for job_id in ids),
            status="cards",
        )
    lowered = html.lower()
    if any(marker in lowered for marker in _EMPTY_MARKERS):
        return ParsedSearchCards(status="empty")
    return ParsedSearchCards(status="unrecognized")


def parse_search_cards_merged(html: str) -> ParsedSearchCards:
    """Prueba fixtures data-* y, si no hay tarjetas, el parser de DOM vivo."""
    fixture = parse_fixture_search_cards(html)
    if fixture.status == "cards":
        return fixture
    live = parse_live_search_cards(html)
    if live.status == "cards":
        return live
    if fixture.status == "empty" or live.status == "empty":
        return ParsedSearchCards(status="empty")
    return ParsedSearchCards(status="unrecognized")


_DESCRIPTION_CAPTURE_CLASSES = frozenset(
    {
        "jobs-description__content",
        "show-more-less-html__markup",
        "jobs-description-content__text",
        "jobs-box__html-content",
    }
)


class _DescriptionParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._capture_depth = 0
        self._chunks: list[str] = []

    def _classes(self, attrs: list[tuple[str, str | None]]) -> frozenset[str]:
        for name, value in attrs:
            if name == "class" and value:
                return frozenset(value.split())
        return frozenset()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        del tag
        if self._classes(attrs) & _DESCRIPTION_CAPTURE_CLASSES:
            self._capture_depth += 1

    def handle_endtag(self, tag: str) -> None:
        del tag
        if self._capture_depth:
            self._capture_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._capture_depth > 0 and data.strip():
            self._chunks.append(data.strip())

    def text(self) -> str:
        return "\n".join(self._chunks).strip()


def extract_live_job_description(html: str) -> str:
    parser = _DescriptionParser()
    parser.feed(html)
    text = parser.text()
    if text:
        return text
    patterns = (
        r'"description"\s*:\s*\{\s*"text"\s*:\s*"(?P<body>(?:\\.|[^"\\])*)"',
        r'"jobDescription"\s*:\s*"(?P<body>(?:\\.|[^"\\])*)"',
        r'"description_text"\s*:\s*"(?P<body>(?:\\.|[^"\\])*)"',
    )
    for pattern in patterns:
        script_match = re.search(pattern, html, re.DOTALL)
        if script_match is None:
            continue
        raw = script_match.group("body")
        text = bytes(raw, "utf-8").decode("unicode_escape").strip()
        if text:
            return text
    return ""
