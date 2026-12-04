"""Adaptador OfferSource que lee listados y fichas desde ficheros locales."""

from __future__ import annotations

import json
from pathlib import Path

from job_helper.application.browser_session import BrowserSessionError
from job_helper.application.offer_source import OfferSource
from job_helper.domain.criteria import Criteria, SearchCriteria
from job_helper.domain.job_offer import JobOffer

_DETAILS_DIR = "details"
_LIST_JSON = "list.json"


def fixture_dir_name(search: SearchCriteria) -> str:
    role = search.roles[0].lower().replace(" ", "-") if search.roles else "any"
    location = (
        search.locations[0].lower().replace(" ", "-") if search.locations else "any"
    )
    return f"{role}-{location}"


def _load_json(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError as cause:
        raise BrowserSessionError(
            message=f"No se pudo leer el fixture {path.name}.",
        ) from cause
    except json.JSONDecodeError as cause:
        raise BrowserSessionError(
            message=f"El fixture {path.name} no es JSON válido.",
        ) from cause


def _job_offer_from_mapping(data: object) -> JobOffer:
    if not isinstance(data, dict):
        raise BrowserSessionError(message="El fixture de oferta no es un objeto JSON.")
    try:
        return JobOffer.model_validate(data)
    except Exception as cause:
        raise BrowserSessionError(
            message="El fixture de oferta no cumple el modelo JobOffer.",
        ) from cause


class FileOfferSource:
    """Importación manual sin red: un directorio por combinación roles/ubicación."""

    def __init__(self, root: Path) -> None:
        self._root = root
        self._last_search_dir: Path | None = None

    def _search_dir(self, search: SearchCriteria) -> Path:
        return self._root / fixture_dir_name(search)

    def list_cards(self, search: SearchCriteria) -> tuple[JobOffer, ...]:
        self._last_search_dir = self._search_dir(search)
        list_path = self._last_search_dir / _LIST_JSON
        if not list_path.is_file():
            raise BrowserSessionError(
                message=f"No hay fixture de listado para la búsqueda ({list_path}).",
            )
        payload = _load_json(list_path)
        if not isinstance(payload, dict):
            raise BrowserSessionError(message="list.json debe ser un objeto con cards.")
        cards = payload.get("cards")
        if not isinstance(cards, list):
            raise BrowserSessionError(message="list.json debe incluir la clave cards.")
        return tuple(_job_offer_from_mapping(item) for item in cards)

    def open_card(self, card: JobOffer, *, criteria: Criteria) -> JobOffer:
        del criteria
        if self._last_search_dir is None:
            raise BrowserSessionError(
                message="Primero hay que listar tarjetas para la búsqueda.",
            )
        detail_path = self._last_search_dir / _DETAILS_DIR / f"{card.linkedin_id}.json"
        if not detail_path.is_file():
            raise BrowserSessionError(
                message=f"No hay fixture de ficha para la oferta {card.linkedin_id}.",
            )
        detail = _job_offer_from_mapping(_load_json(detail_path))
        if not detail.description.strip():
            raise BrowserSessionError(
                message=f"La ficha de {card.linkedin_id} no tiene descripción."
            )
        if detail.linkedin_id != card.linkedin_id:
            raise BrowserSessionError(
                message=(
                    "El id de la ficha no coincide con el de la tarjeta: "
                    f"{card.linkedin_id} != {detail.linkedin_id}."
                ),
            )
        return detail


def build_file_offer_source(root: Path) -> OfferSource:
    return FileOfferSource(root)
