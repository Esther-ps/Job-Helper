"""Arrendamiento reutilizable de un puerto local de depuración."""

from __future__ import annotations

import errno
import socket
from collections.abc import Callable
from pathlib import Path

from job_helper.domain.session_policy import LOCAL_BIND_HOST

_MAX_ATTEMPTS = 5

_NO_PORT_MESSAGE = "No se pudo reservar un puerto local libre."


class PortLeaseError(Exception):
    """Error técnico del arrendamiento del puerto; conserva la causa."""


def _pick_free_port(host: str) -> int:
    """Elige un puerto libre que escucha solo en el host recibido."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.bind((host, 0))
        return int(server.getsockname()[1])


def _is_address_in_use(error: OSError) -> bool:
    """Dice si el error del arranque es que el puerto ya está en uso."""
    return error.errno == errno.EADDRINUSE


class LocalPortLease:
    """Arrendamiento de un puerto local con el arranque confirmado.

    ``reserve(launch)`` elige, por intento, un puerto libre en el host
    y arranca llamando a ``launch(port)``: reintenta con otro puerto si
    el arranque falla porque el elegido se ocupa y escribe el fichero
    solo cuando el arranque se confirma, sobrescribiendo uno obsoleto.
    ``release()`` borra el fichero y olvida el puerto; es idempotente.
    """

    def __init__(
        self,
        port_file: str | Path,
        *,
        host: str = LOCAL_BIND_HOST,
        port_picker: Callable[[str], int] | None = None,
        max_attempts: int = _MAX_ATTEMPTS,
    ) -> None:
        self._port_file = Path(port_file)
        self._host = host
        self._port_picker = port_picker if port_picker is not None else _pick_free_port
        self._max_attempts = max_attempts
        self._port: int | None = None

    def reserve(self, launch: Callable[[int], None]) -> int:
        """Reserva un puerto libre con el arranque confirmado.

        Por intento elige un puerto libre en el host y llama a
        ``launch(port)``. Si el arranque falla porque el puerto está
        ocupado y quedan intentos, reintenta con otro. Cualquier otro
        fallo propaga tras liberar: no queda fichero que anuncie una
        sesión viva, ni siquiera uno obsoleto. Agotados los intentos,
        libera y lanza ``PortLeaseError`` con la última causa.
        """
        last_error: OSError | None = None
        for _attempt in range(self._max_attempts):
            port = self._port_picker(self._host)
            try:
                launch(port)
            except OSError as error:
                if not _is_address_in_use(error):
                    self.release()
                    raise
                last_error = error
            except BaseException:
                self.release()
                raise
            else:
                self._port = port
                self._write_port_file(port)
                return port
        self.release()
        raise PortLeaseError(_NO_PORT_MESSAGE) from last_error

    def release(self) -> None:
        """Borra el fichero del puerto, si existe, y olvida el puerto."""
        self._port_file.unlink(missing_ok=True)
        self._port = None

    def _write_port_file(self, port: int) -> None:
        """Guarda el número del puerto del intento que arrancó."""
        self._port_file.parent.mkdir(parents=True, exist_ok=True)
        self._port_file.write_text(f"{port}\n", encoding="utf-8")
