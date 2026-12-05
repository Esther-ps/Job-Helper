"""Puerto de exclusión mutua para una ejecución diaria."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


class RunLockError(Exception):
    """Otra ejecución diaria ya está en curso sobre el mismo almacén."""


@runtime_checkable
class RunLock(Protocol):
    def acquire(self) -> None: ...

    def release(self) -> None: ...
