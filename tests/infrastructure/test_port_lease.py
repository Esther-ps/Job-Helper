"""Pruebas del arrendamiento del puerto local con socket doble."""

from __future__ import annotations

import errno
from pathlib import Path

import pytest

from job_helper.infrastructure.browser import port_lease
from job_helper.infrastructure.browser.port_lease import LocalPortLease, PortLeaseError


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


def test_reserve_elige_puerto_libre_en_loopback_y_publica_tras_confirmar(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    socket = SocketDouble(43100)
    monkeypatch.setattr(port_lease.socket, "socket", lambda *_: socket)
    port_file = tmp_path / "data" / "chrome-port"
    lease = LocalPortLease(port_file)
    launch_calls: list[int] = []

    def launch(port: int) -> None:
        launch_calls.append(port)
        assert not port_file.exists()

    reserved_port = lease.reserve(launch)

    assert reserved_port == 43100
    assert launch_calls == [43100]
    assert socket.bind_calls == [("127.0.0.1", 0)]
    assert socket.exit_calls == 1
    assert port_file.read_text(encoding="utf-8").strip() == "43100"


def test_reserve_reintenta_con_otro_puerto_tras_eaddrinuse(tmp_path: Path) -> None:
    ports = iter([43101, 43102])
    picker_hosts: list[str] = []

    def pick_port(host: str) -> int:
        picker_hosts.append(host)
        return next(ports)

    launch_calls: list[int] = []

    def launch(port: int) -> None:
        launch_calls.append(port)
        if len(launch_calls) == 1:
            raise OSError(errno.EADDRINUSE, "Address already in use")

    port_file = tmp_path / "data" / "chrome-port"
    lease = LocalPortLease(port_file, port_picker=pick_port)

    reserved_port = lease.reserve(launch)

    assert reserved_port == 43102
    assert launch_calls == [43101, 43102]
    assert picker_hosts == ["127.0.0.1", "127.0.0.1"]
    assert port_file.read_text(encoding="utf-8").strip() == "43102"


def test_release_borra_el_fichero_de_puerto(tmp_path: Path) -> None:
    port_file = tmp_path / "data" / "chrome-port"
    lease = LocalPortLease(port_file, port_picker=lambda _: 43103)
    lease.reserve(lambda _: None)
    assert port_file.exists()

    lease.release()
    lease.release()

    assert not port_file.exists()


def test_reserve_agota_intentos_con_error_tecnico_y_sin_fichero(
    tmp_path: Path,
) -> None:
    causes = [
        OSError(errno.EADDRINUSE, "primer intento ocupado"),
        OSError(errno.EADDRINUSE, "último intento ocupado"),
    ]
    ports = iter([43104, 43105])
    launch_calls: list[int] = []

    def launch(port: int) -> None:
        launch_calls.append(port)
        raise causes[len(launch_calls) - 1]

    port_file = tmp_path / "data" / "chrome-port"
    port_file.parent.mkdir(parents=True)
    port_file.write_text("43999\n", encoding="utf-8")
    lease = LocalPortLease(
        port_file,
        port_picker=lambda _: next(ports),
        max_attempts=2,
    )

    with pytest.raises(PortLeaseError) as exc_info:
        lease.reserve(launch)

    assert launch_calls == [43104, 43105]
    assert exc_info.value.__cause__ is causes[-1]
    assert "último intento ocupado" not in str(exc_info.value)
    assert not port_file.exists()


def test_reserve_sobrescribe_un_fichero_obsoleto(tmp_path: Path) -> None:
    port_file = tmp_path / "data" / "chrome-port"
    port_file.parent.mkdir(parents=True)
    port_file.write_text("43999\n", encoding="utf-8")
    launch_calls: list[int] = []
    lease = LocalPortLease(port_file, port_picker=lambda _: 43106)

    reserved_port = lease.reserve(launch_calls.append)

    assert reserved_port == 43106
    assert launch_calls == [43106]
    assert port_file.read_text(encoding="utf-8").strip() == "43106"
