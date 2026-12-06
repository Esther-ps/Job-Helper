"""Extracción de ``JobOffer`` desde HTML con atributos ``data-*`` (fixtures y pruebas).

Limitaciones actuales
---------------------

Estructura esperada (fixtures en ``tests/fixtures/linkedin/``):

- **Listado:** elementos con atributo ``data-linkedin-id`` y, en tarjetas parciales,
  ``data-title``, ``data-company``, ``data-location``, ``data-url``, ``data-modality``
  (valores ``remote`` | ``hybrid`` | ``onsite`` | ``unknown``). Vacío reconocible con
  clase CSS ``no-results`` o texto ``no hay resultados`` / ``no results found``.
- **Ficha:** el mismo esquema ``data-*`` más ``data-description`` obligatoria en ficha
  completa; ``data-salary-annual-eur`` opcional (solo dígitos).

El parser selecciona la ficha cuyo ``data-linkedin-id`` coincide con el id pedido;
bloques posteriores con otro id (p. ej. recomendaciones) no sustituyen el detalle.

**No validado con LinkedIn real:** no hay muestra autorizada del DOM en producción ni
pruebas contra ``linkedin.com``. Compatibilidad con el HTML vivo de LinkedIn no está
demostrada; los fixtures son HTML ficticio con convención ``data-*`` estable para tests.
"""

from __future__ import annotations

from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Literal

from job_helper.application.browser_session import BrowserSessionError
from job_helper.domain.job_offer import JobOffer, WorkModality

SearchCardsStatus = Literal["cards", "empty", "unrecognized"]

_EMPTY_MARKERS = ("no hay resultados", "no results found")


@dataclass(frozen=True)
class ParsedSearchCards:
    """Resultado del listado: tarjetas y estado de reconocimiento de la página."""

    cards: tuple[JobOffer, ...] = ()
    status: SearchCardsStatus = "unrecognized"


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
        self.has_empty_marker = False
        self._text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        del tag
        att = _attrs_dict(attrs)
        classes = frozenset(att.get("class", "").split())
        if "no-results" in classes:
            self.has_empty_marker = True
        if "data-linkedin-id" not in att:
            return
        self.cards.append(_job_offer_from_data(att, partial=True))

    def handle_data(self, data: str) -> None:
        self._text.append(data)

    @property
    def status(self) -> SearchCardsStatus:
        text = " ".join(self._text).lower()
        if self.cards:
            return "cards"
        if self.has_empty_marker or any(mark in text for mark in _EMPTY_MARKERS):
            return "empty"
        # Sin tarjetas ni marcador explícito no damos el listado por vacío:
        # confundir un DOM cambiante con un listado vacío ocultaría un fallo.
        return "unrecognized"


class _JobDetailParser(HTMLParser):
    def __init__(self, linkedin_id: str) -> None:
        super().__init__()
        self._linkedin_id = linkedin_id
        self.detail: JobOffer | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        del tag
        att = _attrs_dict(attrs)
        if att.get("data-linkedin-id") != self._linkedin_id:
            return
        self.detail = _job_offer_from_data(att, partial=False)


def parse_search_cards(html: str) -> ParsedSearchCards:
    parser = _SearchResultsParser()
    parser.feed(html)
    return ParsedSearchCards(cards=tuple(parser.cards), status=parser.status)


def parse_job_detail(html: str, *, fallback: JobOffer) -> JobOffer:
    parser = _JobDetailParser(fallback.linkedin_id)
    parser.feed(html)
    detail = parser.detail
    if detail is None:
        raise BrowserSessionError(message="No se encontró la ficha de la oferta.")
    if not detail.description.strip():
        raise BrowserSessionError(message="La ficha de la oferta no tiene descripción.")
    if detail.linkedin_id != fallback.linkedin_id:
        raise BrowserSessionError(
            message="El id de la ficha no coincide con el de la tarjeta."
        )
    return detail.model_copy(
        update={
            "url": detail.url or fallback.url,
            "title": detail.title or fallback.title,
            "company": detail.company or fallback.company,
            "location": detail.location or fallback.location,
        }
    )


def extract_description_from_detail_html(html: str) -> str:
    """Descripción por encabezados de sección; si no, parser de DOM/JSON en vivo."""
    from job_helper.domain.offer_detail import extract_offer_detail
    from job_helper.infrastructure.browser.linkedin_live_parse import (
        extract_live_job_description,
    )

    heading = extract_offer_detail(html).description
    if heading and heading.strip():
        return heading.strip()
    return extract_live_job_description(html)


def parse_job_detail_merged(html: str, *, fallback: JobOffer) -> JobOffer:
    """Fixture data-*; si falla, encabezados y parser de LinkedIn en vivo."""
    try:
        return parse_job_detail(html, fallback=fallback)
    except BrowserSessionError:
        pass

    description = extract_description_from_detail_html(html)
    if not description.strip():
        raise BrowserSessionError(message="La ficha de la oferta no tiene descripción.")
    return fallback.model_copy(update={"description": description})
