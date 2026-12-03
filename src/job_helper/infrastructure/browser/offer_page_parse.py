"""Extracción de JobOffer desde HTML ficticio (atributos data-* estables)."""

from __future__ import annotations

from html.parser import HTMLParser

from job_helper.domain.job_offer import JobOffer, WorkModality


def _attrs_dict(raw: list[tuple[str, str | None]]) -> dict[str, str]:
    return {name: value for name, value in raw if value is not None}


def _modality(raw: str) -> WorkModality:
    try:
        return WorkModality(raw.lower())
    except ValueError:
        return WorkModality.UNKNOWN


def _salary(raw: str | None) -> int | None:
    if not raw or not raw.isdigit():
        return None
    return int(raw)


def _job_offer_from_data(attrs: dict[str, str], *, partial: bool) -> JobOffer:
    linkedin_id = attrs.get("data-linkedin-id", "")
    description = "" if partial else attrs.get("data-description", "")
    return JobOffer(
        linkedin_id=linkedin_id,
        title=attrs.get("data-title", ""),
        company=attrs.get("data-company", ""),
        location=attrs.get("data-location", ""),
        modality=_modality(attrs.get("data-modality", "unknown")),
        description=description,
        salary_annual_eur=_salary(attrs.get("data-salary-annual-eur")),
        seniority=attrs.get("data-seniority", "") if not partial else "",
        contract_type=attrs.get("data-contract-type", "") if not partial else "",
        sector=attrs.get("data-sector", "") if not partial else "",
        url=attrs.get("data-url", ""),
    )


class _SearchResultsParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.cards: list[JobOffer] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        del tag
        att = _attrs_dict(attrs)
        if "data-linkedin-id" not in att:
            return
        self.cards.append(_job_offer_from_data(att, partial=True))


class _JobDetailParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.detail: JobOffer | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        del tag
        att = _attrs_dict(attrs)
        if "data-linkedin-id" not in att:
            return
        self.detail = _job_offer_from_data(att, partial=False)


def parse_search_cards(html: str) -> tuple[JobOffer, ...]:
    parser = _SearchResultsParser()
    parser.feed(html)
    return tuple(parser.cards)


def parse_job_detail(html: str, *, fallback: JobOffer) -> JobOffer:
    parser = _JobDetailParser()
    parser.feed(html)
    if parser.detail is None:
        return fallback
    detail = parser.detail
    return detail.model_copy(
        update={
            "url": detail.url or fallback.url,
            "title": detail.title or fallback.title,
            "company": detail.company or fallback.company,
            "location": detail.location or fallback.location,
        }
    )
