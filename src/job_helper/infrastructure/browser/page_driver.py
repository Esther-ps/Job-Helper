"""Navegación con Playwright tras ``ChromeSession.connect`` (solo esta capa)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from job_helper.application.browser_session import BrowserSessionError
from job_helper.application.run_brake import RunBrake
from job_helper.infrastructure.browser.sleep import sleep

_NAVIGATION_TIMEOUT_MS = 60_000


class PageDriver:
    """Abre una página Playwright, navega y registra visitas en el freno."""

    def __init__(
        self,
        new_page: Callable[[], Any],
        *,
        sleeper: Callable[[float], None] = sleep,
        goto_impl: Callable[[Any, str], None] | None = None,
    ) -> None:
        self._new_page = new_page
        self._sleeper = sleeper
        self._goto_impl = goto_impl
        self._page: Any | None = None

    def _ensure_page(self) -> Any:
        if self._page is None:
            try:
                self._page = self._new_page()
            except Exception as cause:
                raise BrowserSessionError(
                    message="No se pudo abrir la página del navegador.",
                ) from cause
        return self._page

    def visit(
        self,
        url: str,
        *,
        brake: RunBrake,
        pause: Callable[[], float],
        wait_until: str = "domcontentloaded",
    ) -> None:
        brake.require_active()
        page = self._ensure_page()
        try:
            if self._goto_impl is not None:
                self._goto_impl(page, url)
            else:
                page.goto(
                    url,
                    wait_until=wait_until,
                    timeout=_NAVIGATION_TIMEOUT_MS,
                )
        except BrowserSessionError:
            raise
        except Exception as cause:
            raise BrowserSessionError(
                message="No se pudo cargar la página.",
            ) from cause
        self._sleeper(pause())
        current_url = getattr(page, "url", url)
        title_attr = getattr(page, "title", None)
        if callable(title_attr):
            try:
                title = title_attr()
            except Exception as cause:
                raise BrowserSessionError(
                    message="No se pudo leer el título de la página.",
                ) from cause
        else:
            title = ""
        brake.observe(url=current_url, title=title)

    def current_url(self) -> str:
        page = self._ensure_page()
        return str(getattr(page, "url", ""))

    def html(self) -> str:
        page = self._ensure_page()
        content = getattr(page, "content", None)
        if not callable(content):
            raise BrowserSessionError(
                message="No se pudo leer el contenido de la página.",
            )
        try:
            return content()
        except Exception as cause:
            raise BrowserSessionError(
                message="No se pudo leer el contenido de la página.",
            ) from cause

    def raw_page(self) -> Any:
        """Página Playwright subyacente (solo adaptadores de infraestructura)."""
        return self._ensure_page()

    def observe_current(self, *, brake: RunBrake) -> None:
        """Registra la URL y el título actuales en el freno."""
        page = self._ensure_page()
        current_url = str(getattr(page, "url", ""))
        title_attr = getattr(page, "title", None)
        if callable(title_attr):
            try:
                title = title_attr()
            except Exception as cause:
                raise BrowserSessionError(
                    message="No se pudo leer el título de la página.",
                ) from cause
        else:
            title = ""
        brake.observe(url=current_url, title=title)
