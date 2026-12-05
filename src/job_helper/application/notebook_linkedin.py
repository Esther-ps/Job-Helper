"""Resultados de acciones manuales de LinkedIn en el notebook."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class NotebookLinkedInManualResult:
    """Resultado de abrir Chrome para iniciar sesión o revisar la sesión."""

    message: str
    execution_blocked: bool
    ok: bool = True
