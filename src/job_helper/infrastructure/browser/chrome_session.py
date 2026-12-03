"""Adaptador de Chrome del puerto ``BrowserSession``, por CDP."""

from __future__ import annotations

import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from playwright.sync_api import sync_playwright

from job_helper.application.browser_session import BrowserSessionError
from job_helper.domain.session_policy import (
    LOCAL_BIND_HOST,
    SessionVerdict,
    decide_session,
)
from job_helper.infrastructure.browser.port_lease import (
    LocalPortLease,
    PortLeaseError,
)
from job_helper.infrastructure.browser.sleep import sleep

_STARTUP_CHECK_ATTEMPTS = 3
_STARTUP_CHECK_INTERVAL_SECONDS = 0.2

_CHROME_CANDIDATES: dict[str, tuple[str, ...]] = {
    "darwin": ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",),
    "linux": ("google-chrome", "google-chrome-stable", "chromium-browser", "chromium"),
    "win32": (
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ),
}


def _chrome_executable() -> str:
    """Devuelve el ejecutable de Chrome de la plataforma actual."""
    candidates = _CHROME_CANDIDATES.get(sys.platform, ())
    for candidate in candidates:
        if Path(candidate).is_absolute():
            if Path(candidate).is_file():
                return candidate
        elif shutil.which(candidate) is not None:
            return candidate
    return candidates[0] if candidates else "google-chrome"


def _start_playwright() -> Any:
    """Crea el Playwright síncrono, sin gestor de contexto."""
    return sync_playwright().start()


class ChromeSession:
    """Chrome con perfil dedicado, controlado por CDP.

    Adaptador que satisface el puerto ``BrowserSession`` de la
    aplicación de forma estructural y conserva solo lo específico de
    Chrome: el ejecutable por plataforma, las banderas, el lanzamiento
    con ``subprocess`` y la conexión ``connect_over_cdp`` con
    Playwright. El veredicto de sesión lo decide la política del
    dominio, el puerto local lo arrienda ``LocalPortLease`` y los
    fallos se entregan como ``BrowserSessionError``. No automatiza
    ninguna acción en LinkedIn.
    """

    def __init__(
        self,
        *,
        profile_dir: str | Path = ".job-helper/chrome-profile",
        port_file: str | Path = "data/chrome-port",
        launcher: Callable[[list[str]], Any] | None = None,
        port_picker: Callable[[str], int] | None = None,
        playwright_factory: Callable[[], Any] | None = None,
        sleeper: Callable[[float], None] = sleep,
    ) -> None:
        self._profile_dir = Path(profile_dir)
        self._launcher = launcher if launcher is not None else subprocess.Popen
        self._playwright_factory = (
            playwright_factory if playwright_factory is not None else _start_playwright
        )
        self._sleeper = sleeper
        self._lease = LocalPortLease(port_file, port_picker=port_picker)
        self._port: int | None = None
        self._process: Any = None
        self._playwright: Any = None
        self._browser: Any = None
        self._context: Any = None

    def start(self) -> None:
        """Arranca Chrome con el perfil dedicado y un puerto arrendado."""

        def launch(port: int) -> None:
            arguments = [
                f"--remote-debugging-port={port}",
                f"--user-data-dir={self._profile_dir}",
            ]
            process = self._launcher([_chrome_executable(), *arguments])
            if not self._startup_process_alive(process):
                raise BrowserSessionError(
                    message="El navegador terminó nada más arrancar.",
                )
            self._process = process

        try:
            self._port = self._lease.reserve(launch)
        except (OSError, PortLeaseError) as cause:
            raise BrowserSessionError(
                message="No se pudo arrancar el navegador.",
            ) from cause

    def connect(self) -> None:
        """Conecta por CDP y deja que la política decida la sesión."""
        if self._port is None:
            raise BrowserSessionError(message="No hay sesión de navegador arrancada.")
        try:
            self._playwright = self._playwright_factory()
            self._browser = self._playwright.chromium.connect_over_cdp(
                f"http://{LOCAL_BIND_HOST}:{self._port}",
            )
            self._context = self._browser.contexts[0]
            webdriver = self._context.pages[0].evaluate("navigator.webdriver")
            cookie_names = (cookie["name"] for cookie in self._context.cookies())
            verdict = decide_session(
                webdriver=webdriver is True,
                cookie_names=cookie_names,
            )
        except Exception as cause:
            raise BrowserSessionError(
                message="No se pudo conectar con el navegador.",
            ) from cause
        if verdict is SessionVerdict.AUTOMATION_DETECTED:
            raise BrowserSessionError(
                message="El navegador está en modo automatización."
            )
        if verdict is SessionVerdict.FIRST_LOGIN_REQUIRED:
            raise BrowserSessionError(
                message="No hay sesión de LinkedIn guardada.",
                hint="Inicia sesión a mano con el modo «primer login».",
            )

    def first_login(self) -> None:
        """Abre Chrome visible con el perfil para iniciar sesión a mano."""
        arguments = [f"--user-data-dir={self._profile_dir}"]
        process = self._launcher([_chrome_executable(), *arguments])
        process.wait()

    def close(self) -> None:
        """Cierra la conexión CDP, Chrome y libera el arrendamiento."""
        if self._browser is not None:
            self._browser.close()
            self._browser = None
        if self._context is not None:
            self._context = None
        if self._playwright is not None:
            self._playwright.stop()
            self._playwright = None
        if self._process is not None:
            self._process.terminate()
            self._process.wait()
            self._process = None
        self._port = None
        self._lease.release()

    def new_page(self) -> Any:
        """Abre una página nueva en la sesión conectada."""
        if self._context is None:
            raise BrowserSessionError(
                message="No hay sesión de navegador conectada.",
            )
        return self._context.new_page()

    def _startup_process_alive(self, process: Any) -> bool:
        """Comprueba, en un margen breve, que el proceso sigue vivo."""
        for check in range(_STARTUP_CHECK_ATTEMPTS):
            if process.poll() is not None:
                return False
            if check + 1 < _STARTUP_CHECK_ATTEMPTS:
                self._sleeper(_STARTUP_CHECK_INTERVAL_SECONDS)
        return True
