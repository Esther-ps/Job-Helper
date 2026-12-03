"""Política de sesión de LinkedIn como regla pura."""

from __future__ import annotations

import time
from collections.abc import Iterable, Mapping
from enum import StrEnum

LINKEDIN_SESSION_COOKIE = "li_at"

LOCAL_BIND_HOST = "127.0.0.1"


class SessionVerdict(StrEnum):
    ACCEPTED = "accepted"
    AUTOMATION_DETECTED = "automation_detected"
    FIRST_LOGIN_REQUIRED = "first_login_required"


def _linkedin_session_valid(
    cookies: Iterable[Mapping[str, object]],
    *,
    now: float,
) -> bool:
    for cookie in cookies:
        if cookie.get("name") != LINKEDIN_SESSION_COOKIE:
            continue
        value = cookie.get("value", "")
        if not isinstance(value, str) or not value.strip():
            return False
        expires = cookie.get("expires", -1)
        if isinstance(expires, (int, float)) and expires > 0 and expires < now:
            return False
        return True
    return False


def decide_session(
    *,
    webdriver: bool,
    cookies: Iterable[Mapping[str, object]] | None = None,
    cookie_names: Iterable[str] | None = None,
    now: float | None = None,
) -> SessionVerdict:
    """Decide el estado de la sesión con los valores recibidos.

    Es una regla pura: no toca el navegador ni hace entrada ni
    salida. El indicador de automatización gana sobre la cookie.
    Con ``cookies``, exige ``li_at`` con valor no vacío y sin caducar.
    Con solo ``cookie_names`` (tests legacy), basta el nombre.
    """
    if webdriver:
        return SessionVerdict.AUTOMATION_DETECTED
    instant = time.time() if now is None else now
    if cookies is not None:
        if _linkedin_session_valid(cookies, now=instant):
            return SessionVerdict.ACCEPTED
        return SessionVerdict.FIRST_LOGIN_REQUIRED
    if cookie_names is not None:
        for name in cookie_names:
            if name == LINKEDIN_SESSION_COOKIE:
                return SessionVerdict.ACCEPTED
    return SessionVerdict.FIRST_LOGIN_REQUIRED
