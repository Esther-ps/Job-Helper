"""Validación de URLs de ficha de empleo de LinkedIn (solo adaptador de navegación)."""

from __future__ import annotations

import re
from urllib.parse import urlparse

from job_helper.application.browser_session import BrowserSessionError

_ALLOWED_HOSTS = frozenset({"www.linkedin.com", "linkedin.com"})
_JOB_VIEW_PATH = re.compile(r"^/jobs/view/(?P<id>[0-9]+)/?$")


def extract_linkedin_job_view_id(url: str) -> str:
    """Devuelve el id numérico de una URL HTTPS de ficha en LinkedIn."""
    parsed = urlparse(url)
    if parsed.scheme != "https":
        raise BrowserSessionError(
            message="La URL de la oferta debe usar HTTPS.",
        )
    host = parsed.netloc.lower()
    if host not in _ALLOWED_HOSTS:
        raise BrowserSessionError(
            message="La URL de la oferta no usa un host de LinkedIn autorizado.",
        )
    match = _JOB_VIEW_PATH.match(parsed.path)
    if match is None:
        raise BrowserSessionError(
            message="La URL de la oferta no es una ficha de empleo autorizada.",
        )
    return match.group("id")


def assert_job_view_url_matches_card(*, url: str, linkedin_id: str) -> None:
    """Comprueba esquema, host, ruta y coincidencia del id con la tarjeta."""
    extracted = extract_linkedin_job_view_id(url)
    if extracted != linkedin_id:
        raise BrowserSessionError(
            message=(
                "La URL de la oferta no corresponde al id de la tarjeta: "
                f"{linkedin_id} != {extracted}."
            ),
        )
