"""Pruebas de ChromeSession con proceso, socket y Playwright dobles."""

from __future__ import annotations

import errno
import sys
from collections.abc import Callable, Iterable
from itertools import count, repeat
from pathlib import Path
from typing import Any

import pytest

from job_helper.application.browser_session import BrowserSession, BrowserSessionError
from job_helper.infrastructure.browser import chrome_session, port_lease
from job_helper.infrastructure.browser.chrome_session import ChromeSession
from job_helper.infrastructure.browser.port_lease import PortLeaseError


class ProcessDouble:
    def __init__(self, returncode: int | None = None) -> None:
        self.returncode = returncode
        self.terminate_calls = 0
        self.wait_calls = 0
        self.poll_calls = 0

    def terminate(self) -> None:
        self.terminate_calls += 1
        if self.returncode is None:
            self.returncode = 0

    def wait(self, timeout: float | None = None) -> int | None:
        del timeout
        self.wait_calls += 1
        return self.returncode

    def poll(self) -> int | None:
        self.poll_calls += 1
        return self.returncode


class LauncherDouble:
    def __init__(
        self,
        outcomes: Iterable[ProcessDouble | BaseException],
    ) -> None:
        self._outcomes = iter(outcomes)
        self.calls: list[list[str]] = []

    def __call__(self, arguments: list[str]) -> ProcessDouble:
        self.calls.append(arguments)
        outcome = next(self._outcomes)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome


class SocketDouble:
    def __init__(self, port: int) -> None:
        self.port = port
        self.bind_calls: list[tuple[str, int]] = []
        self.exit_calls = 0

    def __enter__(self) -> SocketDouble:
        return self

    def __exit__(self, *args: object) -> None:
        del args
        self.exit_calls += 1

    def bind(self, address: tuple[str, int]) -> None:
        self.bind_calls.append(address)

    def getsockname(self) -> tuple[str, int]:
        return ("127.0.0.1", self.port)


class PageDouble:
    def __init__(self, webdriver: bool, context: ContextDouble | None = None) -> None:
        self.webdriver = webdriver
        self.context = context
        self.evaluate_calls: list[str] = []

    def evaluate(self, script: str) -> bool:
        self.evaluate_calls.append(script)
        return self.webdriver


class ContextDouble:
    def __init__(self, *, webdriver: bool, cookies: list[dict[str, Any]]) -> None:
        self.pages = [PageDouble(webdriver)]
        self._cookies = cookies
        self.cookies_calls = 0
        self.new_page_calls = 0
        self.created_pages: list[PageDouble] = []

    def cookies(self) -> list[dict[str, Any]]:
        self.cookies_calls += 1
        return self._cookies

    def new_page(self) -> PageDouble:
        self.new_page_calls += 1
        page = PageDouble(webdriver=False, context=self)
        self.created_pages.append(page)
        return page


class BrowserDouble:
    def __init__(
        self,
        context: ContextDouble | None,
        *,
        cookies: list[dict[str, Any]] | None = None,
    ) -> None:
        self.contexts = [context] if context is not None else []
        self._cookies = (
            cookies
            if cookies is not None
            else [
                {"name": "li_at", "value": "token", "expires": -1},
            ]
        )
        self.close_calls = 0
        self.new_page_calls = 0

    def close(self) -> None:
        self.close_calls += 1

    def new_page(self) -> PageDouble:
        self.new_page_calls += 1
        if not self.contexts:
            self.contexts.append(
                ContextDouble(webdriver=False, cookies=list(self._cookies)),
            )
        context = self.contexts[0]
        page = PageDouble(webdriver=False, context=context)
        context.created_pages.append(page)
        return page


class ChromiumDouble:
    def __init__(
        self,
        browser: BrowserDouble,
        connection_error: BaseException | None = None,
    ) -> None:
        self.browser = browser
        self.connection_error = connection_error
        self.connect_calls: list[str] = []

    def connect_over_cdp(self, endpoint_url: str) -> BrowserDouble:
        self.connect_calls.append(endpoint_url)
        if self.connection_error is not None:
            raise self.connection_error
        return self.browser


class PlaywrightDouble:
    def __init__(
        self,
        *,
        webdriver: bool = False,
        cookies: list[dict[str, Any]] | None = None,
        connection_error: BaseException | None = None,
    ) -> None:
        if cookies is None:
            cookies = [{"name": "li_at", "value": "token", "expires": -1}]
        self.context = ContextDouble(webdriver=webdriver, cookies=cookies)
        self.browser = BrowserDouble(self.context, cookies=cookies)
        self.chromium = ChromiumDouble(self.browser, connection_error)
        self.stop_calls = 0

    def stop(self) -> None:
        self.stop_calls += 1


@pytest.fixture(autouse=True)
def fake_chrome_executable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(chrome_session, "_chrome_executable", lambda: "chrome")


def _make_session(
    tmp_path: Path,
    *,
    launcher: LauncherDouble,
    playwright: PlaywrightDouble | None = None,
    port_picker: Callable[[str], int] | None = None,
    cdp_ready: Callable[[int], bool] | None = None,
) -> ChromeSession:
    if playwright is None:
        playwright = PlaywrightDouble()
    return ChromeSession(
        profile_dir=tmp_path / "chrome-profile",
        port_file=tmp_path / "data" / "chrome-port",
        launcher=launcher,
        port_picker=port_picker,
        playwright_factory=lambda: playwright,
        sleeper=lambda _: None,
        cdp_ready=cdp_ready if cdp_ready is not None else (lambda _port: True),
    )


def _assert_normal_chrome(arguments: list[str]) -> None:
    assert all("headless" not in argument for argument in arguments)
    assert all("automation" not in argument.lower() for argument in arguments)


def _expected_start_arguments(profile_dir: Path, port: int) -> list[str]:
    arguments = [
        "chrome",
        f"--remote-debugging-port={port}",
        f"--user-data-dir={profile_dir}",
    ]
    if sys.platform == "win32":
        arguments.append("--remote-debugging-address=127.0.0.1")
    return arguments


def _assert_closed(
    *,
    process: ProcessDouble,
    playwright: PlaywrightDouble,
    port_file: Path,
    browser_close_calls: int = 1,
) -> None:
    assert playwright.browser.close_calls == browser_close_calls
    assert playwright.stop_calls == 1
    assert process.terminate_calls == 1
    assert process.wait_calls == 1
    assert not port_file.exists()


def test_chrome_session_satisface_el_puerto_browser_session(tmp_path: Path) -> None:
    port_methods = {
        name
        for name, member in vars(BrowserSession).items()
        if callable(member) and not name.startswith("_")
    }
    session = ChromeSession(
        profile_dir=tmp_path / "chrome-profile",
        port_file=tmp_path / "data" / "chrome-port",
    )

    assert port_methods == {"start", "connect", "first_login", "close"}
    assert not hasattr(BrowserSession, "connect_over_cdp")
    assert isinstance(session, BrowserSession)
    assert not hasattr(chrome_session, "ChromeSessionError")


def test_start_lanza_chrome_con_perfil_dedicado_y_banderas_de_chrome(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    process = ProcessDouble()
    launcher = LauncherDouble([process])
    playwright = PlaywrightDouble()
    socket = SocketDouble(43100)
    monkeypatch.setattr(port_lease.socket, "socket", lambda *_: socket)
    session = _make_session(tmp_path, launcher=launcher, playwright=playwright)

    session.start()
    session.connect()

    port_file = tmp_path / "data" / "chrome-port"
    profile_dir = tmp_path / "chrome-profile"
    assert socket.bind_calls == [("127.0.0.1", 0)]
    assert socket.exit_calls == 1
    assert port_file.read_text(encoding="utf-8").strip() == "43100"
    assert launcher.calls == [_expected_start_arguments(profile_dir, 43100)]
    _assert_normal_chrome(launcher.calls[0])
    assert playwright.chromium.connect_calls == ["http://127.0.0.1:43100"]
    assert any(
        "navigator.webdriver" in script
        for script in playwright.context.pages[0].evaluate_calls
    )
    assert playwright.context.cookies_calls == 1
    session.close()


def test_connect_fallido_da_error_generico_con_causa_y_sin_detalles_internos(
    tmp_path: Path,
) -> None:
    process = ProcessDouble()
    launcher = LauncherDouble([process])
    cause = RuntimeError("detalle-interno-cdp-li_at")
    playwright = PlaywrightDouble(connection_error=cause)
    session = _make_session(
        tmp_path,
        launcher=launcher,
        playwright=playwright,
        port_picker=lambda _: 43101,
    )
    session.start()

    with pytest.raises(BrowserSessionError) as exc_info:
        try:
            session.connect()
        finally:
            session.close()

    message = str(exc_info.value)
    assert exc_info.value.__cause__ is cause
    assert "detalle-interno-cdp" not in message
    assert "li_at" not in message
    assert str(tmp_path / "chrome-profile") not in message
    _assert_closed(
        process=process,
        playwright=playwright,
        port_file=tmp_path / "data" / "chrome-port",
        browser_close_calls=0,
    )


def test_connect_sin_li_at_pide_primer_login_y_cierra_la_sesion(
    tmp_path: Path,
) -> None:
    process = ProcessDouble()
    launcher = LauncherDouble([process])
    playwright = PlaywrightDouble(cookies=[])
    session = _make_session(
        tmp_path,
        launcher=launcher,
        playwright=playwright,
        port_picker=lambda _: 43102,
    )
    session.start()

    with pytest.raises(BrowserSessionError) as exc_info:
        try:
            session.connect()
        finally:
            session.close()

    assert "primer login" in str(exc_info.value)
    assert "li_at" not in str(exc_info.value)
    assert str(tmp_path / "chrome-profile") not in str(exc_info.value)
    _assert_closed(
        process=process,
        playwright=playwright,
        port_file=tmp_path / "data" / "chrome-port",
    )


def test_close_es_idempotente_y_borra_el_fichero_de_puerto(tmp_path: Path) -> None:
    process = ProcessDouble()
    launcher = LauncherDouble([process])
    playwright = PlaywrightDouble()
    session = _make_session(
        tmp_path,
        launcher=launcher,
        playwright=playwright,
        port_picker=lambda _: 43103,
    )
    session.start()
    session.connect()

    session.close()
    session.close()

    _assert_closed(
        process=process,
        playwright=playwright,
        port_file=tmp_path / "data" / "chrome-port",
    )


def test_first_login_abre_chrome_visible_sin_automatizar_nada(
    tmp_path: Path,
) -> None:
    process = ProcessDouble(returncode=0)
    launcher = LauncherDouble([process])

    def unexpected_factory() -> None:
        raise AssertionError("El primer login no debe usar Playwright")

    session = ChromeSession(
        profile_dir=tmp_path / "chrome-profile",
        port_file=tmp_path / "data" / "chrome-port",
        launcher=launcher,
        port_picker=lambda _: 43104,
        playwright_factory=unexpected_factory,
        sleeper=lambda _: None,
    )

    session.first_login()

    assert len(launcher.calls) == 1
    arguments = launcher.calls[0]
    assert f"--user-data-dir={tmp_path / 'chrome-profile'}" in arguments
    assert not any(argument.startswith("http") for argument in arguments)
    assert not any(
        argument.startswith("--remote-debugging-port") for argument in arguments
    )
    _assert_normal_chrome(arguments)
    assert process.wait_calls == 1
    assert process.terminate_calls == 0
    assert not (tmp_path / "data" / "chrome-port").exists()


def test_start_sin_puerto_disponible_da_error_generico(tmp_path: Path) -> None:
    cause = OSError(errno.EADDRINUSE, "Address already in use")
    launcher = LauncherDouble(repeat(cause))
    ports = count(43105)
    session = _make_session(
        tmp_path,
        launcher=launcher,
        port_picker=lambda _: next(ports),
    )

    with pytest.raises(BrowserSessionError) as exc_info:
        session.start()

    lease_error = exc_info.value.__cause__
    assert isinstance(lease_error, PortLeaseError)
    assert lease_error.__cause__ is cause
    assert launcher.calls
    assert "Address already in use" not in str(exc_info.value)
    assert str(tmp_path / "chrome-profile") not in str(exc_info.value)
    assert not (tmp_path / "data" / "chrome-port").exists()


@pytest.mark.parametrize("failure", ["not-installed", "process-died"])
def test_start_sin_chrome_da_error_generico_sin_fichero_de_puerto(
    tmp_path: Path,
    failure: str,
) -> None:
    cause = FileNotFoundError("detalle-interno: Chrome no instalado")
    process = ProcessDouble(returncode=1)
    if failure == "not-installed":
        launcher = LauncherDouble([cause])
    else:
        launcher = LauncherDouble(repeat(process))
    cdp_ready = (lambda _port: False) if failure == "process-died" else None
    session = _make_session(
        tmp_path,
        launcher=launcher,
        port_picker=lambda _: 43106,
        cdp_ready=cdp_ready,
    )
    port_file = tmp_path / "data" / "chrome-port"
    port_file.parent.mkdir(parents=True)
    port_file.write_text("43999\n", encoding="utf-8")

    with pytest.raises(BrowserSessionError) as exc_info:
        session.start()

    if failure == "not-installed":
        assert exc_info.value.__cause__ is cause
    else:
        lease_error = exc_info.value.__cause__
        assert isinstance(lease_error, PortLeaseError)
    assert "detalle-interno" not in str(exc_info.value)
    assert str(tmp_path / "chrome-profile") not in str(exc_info.value)
    assert not port_file.exists()


def test_connect_rechaza_li_at_caducada_y_cierra(tmp_path: Path) -> None:
    process = ProcessDouble()
    launcher = LauncherDouble([process])
    playwright = PlaywrightDouble(
        cookies=[{"name": "li_at", "value": "caducada", "expires": 1}],
    )
    session = _make_session(
        tmp_path,
        launcher=launcher,
        playwright=playwright,
        port_picker=lambda _: 43107,
    )
    session.start()

    with pytest.raises(BrowserSessionError) as exc_info:
        session.connect()

    assert "primer login" in exc_info.value.hint.casefold()
    _assert_closed(
        process=process,
        playwright=playwright,
        port_file=tmp_path / "data" / "chrome-port",
    )


def test_connect_con_webdriver_true_da_error_generico_sin_aviso_de_primer_login(
    tmp_path: Path,
) -> None:
    process = ProcessDouble()
    launcher = LauncherDouble([process])
    playwright = PlaywrightDouble(webdriver=True)
    session = _make_session(
        tmp_path,
        launcher=launcher,
        playwright=playwright,
        port_picker=lambda _: 43108,
    )
    session.start()

    with pytest.raises(BrowserSessionError) as exc_info:
        try:
            session.connect()
        finally:
            session.close()

    assert "primer login" not in str(exc_info.value)
    assert exc_info.value.hint == ""
    _assert_closed(
        process=process,
        playwright=playwright,
        port_file=tmp_path / "data" / "chrome-port",
    )


def test_new_page_returns_playwright_page(tmp_path: Path) -> None:
    process = ProcessDouble()
    launcher = LauncherDouble([process])
    playwright = PlaywrightDouble()
    session = _make_session(
        tmp_path,
        launcher=launcher,
        playwright=playwright,
        port_picker=lambda _: 43109,
    )
    session.start()
    session.connect()
    port_file = tmp_path / "data" / "chrome-port"

    page = session.new_page()

    assert playwright.context.new_page_calls == 1
    assert page is playwright.context.created_pages[0]
    assert page is not playwright.context.pages[0]
    assert isinstance(session, BrowserSession)
    assert port_file.read_text(encoding="utf-8").strip() == "43109"
    session.close()
    assert not port_file.exists()


@pytest.mark.parametrize(
    "empty_target",
    ["empty_pages", "empty_contexts"],
)
def test_connect_con_contexto_o_pestanas_vacias_crea_una_para_webdriver(
    tmp_path: Path,
    empty_target: str,
) -> None:
    process = ProcessDouble()
    launcher = LauncherDouble([process])
    playwright = PlaywrightDouble()
    if empty_target == "empty_pages":
        playwright.context.pages.clear()
    else:
        playwright.browser.contexts.clear()
    session = _make_session(
        tmp_path,
        launcher=launcher,
        playwright=playwright,
        port_picker=lambda _: 43111,
    )

    session.start()
    session.connect()

    if empty_target == "empty_pages":
        assert playwright.context.new_page_calls == 1
        probe = playwright.context.created_pages[0]
    else:
        assert playwright.browser.new_page_calls == 1
        probe = playwright.browser.contexts[0].created_pages[0]
    assert probe.evaluate_calls == ["navigator.webdriver"]
    session.close()


def test_close_libera_arrendamiento_aunque_falle_el_cierre_del_navegador(
    tmp_path: Path,
) -> None:
    process = ProcessDouble()
    launcher = LauncherDouble([process])
    playwright = PlaywrightDouble()
    port_file = tmp_path / "data" / "chrome-port"

    def fail_close() -> None:
        raise RuntimeError("no se pudo cerrar")

    playwright.browser.close = fail_close  # type: ignore[method-assign]
    session = _make_session(
        tmp_path,
        launcher=launcher,
        playwright=playwright,
        port_picker=lambda _: 43112,
    )
    session.start()
    session.connect()
    assert port_file.exists()

    session.close()

    assert not port_file.exists()
    assert process.terminate_calls == 1


def test_new_page_sin_sesion_conectada_da_browser_session_error(
    tmp_path: Path,
) -> None:
    session = _make_session(
        tmp_path,
        launcher=LauncherDouble([ProcessDouble()]),
        port_picker=lambda _: 43110,
    )

    with pytest.raises(BrowserSessionError):
        session.new_page()

    session.start()
    session.connect()
    session.close()

    with pytest.raises(BrowserSessionError):
        session.new_page()
