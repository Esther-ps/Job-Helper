"""Puerto del bloqueo persistente de ejecuciones."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol, runtime_checkable


@runtime_checkable
class RunBlocker(Protocol):
    """Consulta y activa el bloqueo; su levantamiento es manual."""

    def blocked(self) -> bool: ...

    def block(self, *, signal: str, when: datetime) -> None: ...
