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
        if self._path.is_file():
            if not self._stale_lock():
                raise RunLockError(
                    "Hay otra ejecución diaria en curso sobre el mismo almacén local."
                )
            self._path.unlink(missing_ok=True)
        payload = json.dumps(
            {"version": _LOCK_PAYLOAD_VERSION, "pid": os.getpid()},
            ensure_ascii=False,
        )
        flags = os.O_CREAT | os.O_EXCL | os.O_RDWR
        try:
            handle = os.open(str(self._path), flags)
        except FileExistsError as cause:
            raise RunLockError(
                "Hay otra ejecución diaria en curso sobre el mismo almacén local."
            ) from cause
        try:
            os.write(handle, payload.encode("utf-8"))
        except OSError:
            os.close(handle)
            self._path.unlink(missing_ok=True)
            raise
        self._handle = handle

    def release(self) -> None:
        if self._handle is None:
            return
        try:
            os.close(self._handle)
        finally:
            self._handle = None
            self._path.unlink(missing_ok=True)

    def _stale_lock(self) -> bool:
        try:
            raw = self._path.read_text(encoding="utf-8")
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
