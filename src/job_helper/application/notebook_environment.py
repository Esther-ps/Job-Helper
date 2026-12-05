"""Modelos de informe de entorno para la interfaz Jupyter."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class ComponentHealth(StrEnum):
    OK = "ok"
    MISSING = "missing"
    MISCONFIGURED = "misconfigured"
    BLOCKED = "blocked"
    OPTIONAL_OFF = "optional_off"
    OPTIONAL_READY = "optional_ready"


@dataclass(frozen=True, slots=True)
class ComponentStatus:
    """Estado legible de un componente del entorno."""

    name: str
    health: ComponentHealth
    detail: str


@dataclass(frozen=True, slots=True)
class EnvironmentReport:
    """Resumen de la comprobación previa a ejecutar desde el notebook."""

    ready: bool
    components: tuple[ComponentStatus, ...]
    messages: tuple[str, ...]
