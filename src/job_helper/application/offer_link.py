"""Validación de enlaces de ofertas antes de mostrarlos en HTML."""

from __future__ import annotations

from urllib.parse import urlparse

_ALLOWED_OFFER_HOSTS = frozenset(
    {
        "linkedin.com",
        "www.linkedin.com",
        "es.linkedin.com",
        "example.com",
        "www.example.com",
    }
)


def safe_offer_href(url: str) -> str | None:
    """Devuelve la URL si es HTTPS y el host está permitido; si no, ``None``."""
    cleaned = url.strip()
    if not cleaned:
        return None
    parsed = urlparse(cleaned)
    if parsed.scheme != "https":
        return None
    if parsed.username or parsed.password:
        return None
    host = (parsed.hostname or "").lower()
    if host not in _ALLOWED_OFFER_HOSTS:
        return None
    return cleaned
