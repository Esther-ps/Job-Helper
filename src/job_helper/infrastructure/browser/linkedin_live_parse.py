"""Extracción de ofertas desde HTML de LinkedIn en vivo (sin data-* de fixtures)."""

from __future__ import annotations

import json
import re
from html.parser import HTMLParser

from job_helper.domain.job_offer import JobOffer, WorkModality
from job_helper.infrastructure.browser.linkedin_json_description import (
    description_from_html_script_blobs,
    strip_html_tags,
)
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

_DESCRIPTION_JSON_PATTERNS = (
    r'"description"\s*:\s*\{\s*"text"\s*:\s*"(?P<body>(?:\\.|[^"\\])*)"',
    r'"description"\s*:\s*\{\s*"localized"\s*:\s*\{\s*"text"\s*:\s*"(?P<body>(?:\\.|[^"\\])*)"',
    r'"jobDescription"\s*:\s*"(?P<body>(?:\\.|[^"\\])*)"',
    r'"description_text"\s*:\s*"(?P<body>(?:\\.|[^"\\])*)"',
    r'"description"\s*:\s*"(?P<body>(?:\\.|[^"\\])*)"',
)

_LD_JSON_SCRIPT = re.compile(
    r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(?P<body>.*?)</script>',
    re.IGNORECASE | re.DOTALL,
)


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
        "jobs-description-content__text--stretch",
        "jobs-box__html-content",
    }
)

_DESCRIPTION_CAPTURE_CLASS_FRAGMENTS = (
    "show-more-less-html__markup",
    "jobs-description-content",
    "jobs-box__html-content",
    "jobs-description__content",
    "jobs-description__text",
)


class _DescriptionParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._capture_depth = 0
        self._capture_opens: list[bool] = []
        self._chunks: list[str] = []

    def _classes(self, attrs: list[tuple[str, str | None]]) -> frozenset[str]:
        for name, value in attrs:
            if name == "class" and value:
                return frozenset(value.split())
        return frozenset()

    def _opens_capture(self, attrs: list[tuple[str, str | None]]) -> bool:
        classes = self._classes(attrs)
        if classes & _DESCRIPTION_CAPTURE_CLASSES:
            return True
        return any(
            any(fragment in token for fragment in _DESCRIPTION_CAPTURE_CLASS_FRAGMENTS)
            for token in classes
        )

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        del tag
        opens_capture = self._opens_capture(attrs)
        self._capture_opens.append(opens_capture)
        if opens_capture:
            self._capture_depth += 1

    def handle_endtag(self, tag: str) -> None:
        del tag
        if not self._capture_opens:
            return
        if self._capture_opens.pop() and self._capture_depth > 0:
            self._capture_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._capture_depth > 0 and data.strip():
            self._chunks.append(data.strip())

    def text(self) -> str:
        return "\n".join(self._chunks).strip()


def _unescape_embedded_json_string(raw: str) -> str:
    try:
        return json.loads(f'"{raw}"')
    except json.JSONDecodeError:
        return bytes(raw, "utf-8").decode("unicode_escape")


def _description_from_json_ld(html: str) -> str:
    for match in _LD_JSON_SCRIPT.finditer(html):
        try:
            payload = json.loads(match.group("body"))
        except json.JSONDecodeError:
            continue
        text = _job_posting_description_from_ld(payload)
        if text.strip():
            return text.strip()
    return ""


def _job_posting_description_from_ld(payload: object) -> str:
    if isinstance(payload, list):
        for item in payload:
            text = _job_posting_description_from_ld(item)
            if text:
                return text
        return ""
    if not isinstance(payload, dict):
        return ""
    at_type = payload.get("@type")
    if at_type == "JobPosting":
        description = payload.get("description")
        if isinstance(description, str):
            return strip_html_tags(description)
    for value in payload.values():
        if isinstance(value, (dict, list)):
            text = _job_posting_description_from_ld(value)
            if text:
                return text
    return ""


def _description_from_embedded_json(html: str) -> str:
    for pattern in _DESCRIPTION_JSON_PATTERNS:
        match = re.search(pattern, html, re.DOTALL)
        if match is None:
            continue
        text = _unescape_embedded_json_string(match.group("body")).strip()
        if text:
            return text
    return ""


def extract_live_job_description(html: str) -> str:
    parser = _DescriptionParser()
    parser.feed(html)
    text = parser.text()
    if text:
        return text
    text = _description_from_json_ld(html)
    if text:
        return text
    text = description_from_html_script_blobs(html)
    if text:
        return text
    text = _description_from_embedded_json(html)
    if text:
        return text
    return ""
