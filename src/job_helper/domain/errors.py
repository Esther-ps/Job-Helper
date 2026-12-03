"""Catálogo de errores de dominio (excepciones Python)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, Literal

Kind = Literal["VALIDATION", "NOT_FOUND", "CONFLICT"]

_LABELS: Final = frozenset(
    {
        "criteria",
        "criteria.rubric",
        "volume_budget",
        "volume_budget.searches",
        "volume_budget.offers_opened",
        "volume_budget.profiles_visited",
    }
)

_REASONS: Final = {
    "invalid": {"kind": "VALIDATION"},
    "sum": {"kind": "VALIDATION"},
    "exceeded": {"kind": "VALIDATION"},
}

_MESSAGES: Final = {
    "criteria.rubric.invalid": "Los pesos de la rúbrica deben ser no negativos",
    "criteria.rubric.sum": "Los pesos de la rúbrica deben sumar 100",
    "volume_budget.searches.exceeded": (
        "Se alcanzó el límite de búsquedas de la ejecución"
    ),
    "volume_budget.offers_opened.exceeded": (
        "Se alcanzó el límite de ofertas abiertas de la ejecución"
    ),
    "volume_budget.profiles_visited.exceeded": (
        "Se alcanzó el límite de perfiles visitados de la ejecución"
    ),
}


@dataclass(frozen=True, slots=True)
class DomainError(Exception):
    kind: Kind
    code: str
    message: str
    entity: str | None = None
    field: str | None = None

    def __str__(self) -> str:
        return self.message


def domain_error(
    label: str, reason: str, *, cause: BaseException | None = None
) -> DomainError:
    if label not in _LABELS:
        msg = f"Etiqueta de error de dominio desconocida: {label}"
        raise ValueError(msg)
    if reason not in _REASONS:
        msg = f"Razón de error de dominio desconocida: {reason}"
        raise ValueError(msg)

    code = f"{label}.{reason}"
    message = _MESSAGES.get(code, f"Error de dominio: {code}")
    entity, _, field = label.partition(".")
    err = DomainError(
        kind=_REASONS[reason]["kind"],  # type: ignore[typeddict-item]
        code=code,
        message=message,
        entity=entity,
        field=field or None,
    )
    if cause is not None:
        object.__setattr__(err, "__cause__", cause)
    return err


def fail(label: str, reason: str, *, cause: BaseException | None = None) -> None:
    if cause is not None:
        raise domain_error(label, reason) from cause
    raise domain_error(label, reason)
