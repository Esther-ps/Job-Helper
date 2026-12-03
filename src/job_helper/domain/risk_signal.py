"""Detección de señales de riesgo en páginas de LinkedIn."""

from __future__ import annotations

import re
from enum import StrEnum

CAPTCHA_URL_MARKERS = ("/checkpoint",)
CAPTCHA_TITLE_MARKERS = (
    "captcha",
    "checkpoint",
    "verificación",
    "verificacion",
    "comprueba que eres",
)
UNUSUAL_ACTIVITY_TITLE_MARKERS = (
    "unusual activity",
    "restricted",
    "suspicious activity",
    "actividad inusual",
    "restringida",
    "actividad sospechosa",
    "cuenta restringida",
)
SESSION_CLOSED_URL_MARKERS = ("/login", "/authwall")
SESSION_CLOSED_TITLE_MARKERS = (
    "sign in",
    "inicia sesión",
    "inicia sesion",
    "entrar",
)


class RiskSignal(StrEnum):
    CAPTCHA = "captcha"
    UNUSUAL_ACTIVITY = "unusual_activity"
    SESSION_CLOSED = "session_closed"


def _contains_any(markers: tuple[str, ...], text: str) -> bool:
    return any(
        re.search(rf"\b{re.escape(marker)}\b", text) is not None for marker in markers
    )


def detect_risk(*, url: str, title: str) -> RiskSignal | None:
    """Clasifica la página por la primera señal de riesgo que coincida."""
    normalized_url = url.casefold()
    normalized_title = title.casefold()

    if _contains_any(CAPTCHA_URL_MARKERS, normalized_url) or _contains_any(
        CAPTCHA_TITLE_MARKERS, normalized_title
    ):
        return RiskSignal.CAPTCHA

    if _contains_any(UNUSUAL_ACTIVITY_TITLE_MARKERS, normalized_title):
        return RiskSignal.UNUSUAL_ACTIVITY

    if _contains_any(SESSION_CLOSED_URL_MARKERS, normalized_url) or _contains_any(
        SESSION_CLOSED_TITLE_MARKERS, normalized_title
    ):
        return RiskSignal.SESSION_CLOSED

    return None
