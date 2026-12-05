"""Mensajes del notebook."""

from __future__ import annotations

from job_helper.application.browser_session import BrowserSessionError
from job_helper.application.notebook_errors import user_message_for_exception


def test_browser_session_error_includes_hint() -> None:
    exc = BrowserSessionError(
        message="No hay sesión de LinkedIn guardada.",
        hint="Inicia sesión a mano con el modo «primer login».",
    )
    text = user_message_for_exception(exc)
    assert "primer login" in text
