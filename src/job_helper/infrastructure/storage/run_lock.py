"""Bloqueo de fichero para evitar ejecuciones diarias simultáneas."""

from __future__ import annotations

import json
import os
from pathlib import Path

from job_helper.application.run_lock import RunLockError

_LOCK_PAYLOAD_VERSION = 1


class FileRunLock:
    """Bloqueo exclusivo en un fichero bajo ``data/`` (solo un proceso activo)."""

    def __init__(self, path: str | Path) -> None:
        self._path = Path(path)
        self._handle: int | None = None

    def acquire(self) -> None:
        if self._handle is not None:
            raise RunLockError(
                "El bloqueo de ejecución ya está activo en este proceso."
            )
        self._path.parent.mkdir(parents=True, exist_ok=True)
        last_error: OSError | None = None
        for attempt in range(2):
            handle = os.open(str(self._path), os.O_CREAT | os.O_RDWR)
            locked = False
            try:
                _lock_file(handle)
                locked = True
                payload = json.dumps(
                    {"version": _LOCK_PAYLOAD_VERSION, "pid": os.getpid()},
                    ensure_ascii=False,
                ).encode("utf-8")
                os.ftruncate(handle, 0)
                os.lseek(handle, 0, os.SEEK_SET)
                os.write(handle, payload)
            except OSError as exc:
                if locked:
                    try:
                        _unlock_file(handle)
                    except OSError:
                        pass
                os.close(handle)
                last_error = exc
                if not locked and attempt == 0 and _lock_is_stale(self._path):
                    continue
                if not locked:
                    raise RunLockError(
                        "Hay otra ejecución diaria en curso sobre el mismo "
                        "almacén local."
                    ) from exc
                raise RunLockError(
                    "No se pudo activar el bloqueo de ejecución."
                ) from exc
            else:
                self._handle = handle
                return
        if last_error is not None:
            raise RunLockError(
                "Hay otra ejecución diaria en curso sobre el mismo almacén local."
            ) from last_error

    def release(self) -> None:
        if self._handle is None:
            return
        handle = self._handle
        self._handle = None
        try:
            _unlock_file(handle)
        except OSError:
            pass
        finally:
            os.close(handle)


def _lock_file(handle: int) -> None:
    os.lseek(handle, 0, os.SEEK_SET)
    if os.name == "nt":
        import msvcrt

        msvcrt.locking(handle, msvcrt.LK_NBLCK, 1)
        return
    import fcntl

    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)


def _unlock_file(handle: int) -> None:
    os.lseek(handle, 0, os.SEEK_SET)
    if os.name == "nt":
        import msvcrt

        msvcrt.locking(handle, msvcrt.LK_UNLCK, 1)
        return
    import fcntl

    fcntl.flock(handle, fcntl.LOCK_UN)


def _lock_is_stale(path: Path) -> bool:
    try:
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw)
    except (OSError, json.JSONDecodeError):
        return True
    if not isinstance(data, dict):
        return True
    pid = data.get("pid")
    if not isinstance(pid, int) or pid <= 0:
        return True
    return not _pid_alive(pid)


def _pid_alive(pid: int) -> bool:
    if os.name != "nt":
        try:
            os.kill(pid, 0)
        except OSError:
            return False
        return True
    import ctypes

    kernel32 = ctypes.windll.kernel32
    synchronize = 0x00100000
    handle = kernel32.OpenProcess(synchronize, False, pid)
    if not handle:
        return False
    kernel32.CloseHandle(handle)
    return True
