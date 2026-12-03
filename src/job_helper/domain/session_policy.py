"""Política de sesión de LinkedIn como regla pura."""

from __future__ import annotations

from collections.abc import Iterable
from enum import StrEnum

LINKEDIN_SESSION_COOKIE = "li_at"

LOCAL_BIND_HOST = "127.0.0.1"


class SessionVerdict(StrEnum):
    ACCEPTED = "accepted"
    AUTOMATION_DETECTED = "automation_detected"
    FIRST_LOGIN_REQUIRED = "first_login_required"


def decide_session(
    *,
    webdriver: bool,
    cookie_names: Iterable[str],
) -> SessionVerdict:
    """Decide el estado de la sesión con los valores recibidos.

    Es una regla pura: no toca el navegador ni hace entrada ni
    salida. El indicador de automatización gana sobre la cookie:
    con ``webdriver`` verdadero la sesión se rechaza aunque exista
    ``li_at``. Sin automatización, la sesión se acepta solo si
    ``li_at`` está entre los nombres de las cookies; si falta, pide
    primer login. Mira solo el nombre de la cookie, no su
    caducidad.
    """
    if webdriver:
        return SessionVerdict.AUTOMATION_DETECTED
    for name in cookie_names:
        if name == LINKEDIN_SESSION_COOKIE:
            return SessionVerdict.ACCEPTED
    return SessionVerdict.FIRST_LOGIN_REQUIRED
