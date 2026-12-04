"""Adaptador OfferSource que lee listados y fichas desde ficheros locales."""

from __future__ import annotations

import json
import re
from pathlib import Path

from job_helper.application.browser_session import BrowserSessionError
from job_helper.application.offer_source import OfferSource
from job_helper.domain.criteria import Criteria, SearchCriteria
from job_helper.domain.job_offer import JobOffer

_DETAILS_DIR = "details"
_LIST_JSON = "list.json"
_SAFE_ID = re.compile(r"^[A-Za-z0-9_-]+$")
_UNSAFE_PATH_SEGMENT = re.compile(r"[^a-z0-9._-]+")


def _slug(value: str) -> str:
    lowered = value.strip().lower().replace(" ", "-")
    return _UNSAFE_PATH_SEGMENT.sub("-", lowered).strip("-") or "any"


def _posted_within_slug(posted_within: str) -> str:
    return _slug(posted_within.replace("=", "-"))


def fixture_dir_name(search: SearchCriteria) -> str:
    """Nombre de directorio que refleja todos los campos relevantes de la búsqueda."""
    roles = "-".join(_slug(role) for role in search.roles) or "any"
    locations = "-".join(_slug(location) for location in search.locations) or "any"
    modalities = "-".join(modality.value for modality in search.modalities) or "any"
    posted = _posted_within_slug(search.posted_within)
    return f"{roles}__{locations}__{modalities}__{posted}"


def legacy_fixture_dir_name(search: SearchCriteria) -> str:
    """Convención corta heredada de los fixtures iniciales (primer rol y ubicación)."""
    role = _slug(search.roles[0]) if search.roles else "any"
    location = _slug(search.locations[0]) if search.locations else "any"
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
        self._root = root.resolve()
        self._last_search_dir: Path | None = None

    def _candidate_dir_names(self, search: SearchCriteria) -> tuple[str, ...]:
        names: list[str] = []
        for name in (fixture_dir_name(search), legacy_fixture_dir_name(search)):
            if name not in names:
                names.append(name)
        return tuple(names)

    def _resolve_search_dir(self, search: SearchCriteria) -> Path:
        for name in self._candidate_dir_names(search):
            candidate = self._root / name
            self._ensure_path_under_root(candidate)
            if candidate.is_dir():
                return candidate
        preferred = self._root / fixture_dir_name(search)
        self._ensure_path_under_root(preferred)
        return preferred

    def _ensure_path_under_root(self, path: Path) -> Path:
        resolved = path.resolve()
        if not resolved.is_relative_to(self._root):
            raise BrowserSessionError(
                message="La ruta del fixture queda fuera del directorio configurado.",
            )
        return resolved

    def _safe_linkedin_id(self, linkedin_id: str) -> str:
        if not _SAFE_ID.fullmatch(linkedin_id):
            raise BrowserSessionError(
                message="El id de oferta del fixture tiene caracteres no permitidos.",
            )
        return linkedin_id

    def list_cards(self, search: SearchCriteria) -> tuple[JobOffer, ...]:
        self._last_search_dir = self._resolve_search_dir(search)
        list_path = self._ensure_path_under_root(self._last_search_dir / _LIST_JSON)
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
        safe_id = self._safe_linkedin_id(card.linkedin_id)
        detail_path = self._ensure_path_under_root(
            self._last_search_dir / _DETAILS_DIR / f"{safe_id}.json",
        )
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
