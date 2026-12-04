"""Catálogo centralizado de errores de dominio."""

from __future__ import annotations

from typing import Final, Literal

Kind = Literal["VALIDATION", "NOT_FOUND", "CONFLICT"]

_LABELS: Final = frozenset(
    {
        "criteria",
        "criteria.load",
        "criteria.limits",
        "criteria.rubric",
        "offer_fit",
        "profile.load",
        "volume_budget",
        "volume_budget.searches",
        "volume_budget.offers_opened",
        "volume_budget.profiles_visited",
    }
)

_REASONS: Final = {
    "invalid": {"kind": "VALIDATION"},
    "missing": {"kind": "NOT_FOUND"},
    "sum": {"kind": "VALIDATION"},
    "exceeded": {"kind": "VALIDATION"},
    "unreadable": {"kind": "VALIDATION"},
    "max_searches": {"kind": "VALIDATION"},
    "max_offers_opened": {"kind": "VALIDATION"},
    "max_profiles_visited": {"kind": "VALIDATION"},
}

_MESSAGES: Final = {
    "criteria.rubric.invalid": "Los pesos de la rúbrica deben ser no negativos",
    "criteria.rubric.sum": "Los pesos de la rúbrica deben sumar 100",
    "criteria.load.invalid": "El fichero de criterios no es válido",
    "criteria.load.missing": "No se encontró el fichero de criterios",
    "criteria.load.unreadable": "No se pudo leer el fichero de criterios",
    "criteria.limits.max_searches": (
        "El límite de búsquedas no puede superar el tope duro de la ejecución"
    ),
    "criteria.limits.max_offers_opened": (
        "El límite de ofertas abiertas no puede superar el tope duro de la ejecución"
    ),
    "criteria.limits.max_profiles_visited": (
        "El límite de perfiles visitados no puede superar el tope duro de la ejecución"
    ),
    "criteria.limits.invalid": (
        "Los límites de ejecución deben ser no negativos "
        "y el umbral de encaje debe estar entre 0 y 100"
    ),
    "volume_budget.searches.exceeded": (
        "Se alcanzó el límite de búsquedas de la ejecución"
    ),
    "volume_budget.offers_opened.exceeded": (
        "Se alcanzó el límite de ofertas abiertas de la ejecución"
    ),
    "volume_budget.profiles_visited.exceeded": (
        "Se alcanzó el límite de perfiles visitados de la ejecución"
    ),
    "offer_fit.invalid": ("La puntuación de encaje debe ser un entero entre 0 y 100"),
    "profile.load.invalid": "El fichero de perfil no es válido",
    "profile.load.missing": "No se encontró el fichero de perfil",
    "profile.load.unreadable": "No se pudo leer el fichero de perfil",
}


class DomainError(Exception):
    kind: Kind
    code: str
    message: str
    entity: str | None
    field: str | None

    def __init__(
        self,
        *,
        kind: Kind,
        code: str,
        message: str,
        entity: str | None = None,
        field: str | None = None,
        cause: BaseException | None = None,
    ) -> None:
        super().__init__(message)
        self.kind = kind
        self.code = code
        self.message = message
        self.entity = entity
        self.field = field
        if cause is not None:
            self.__cause__ = cause

    def __str__(self) -> str:
        return self.message


class CriteriaLoadError(DomainError):
    """Fallo al cargar o validar criteria.yaml."""


class ProfileLoadError(DomainError):
    """Fallo al cargar o validar profile.md."""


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
    if label == "criteria.load":
        err_cls = CriteriaLoadError
    elif label == "profile.load":
        err_cls = ProfileLoadError
    else:
        err_cls = DomainError
    return err_cls(
        kind=_REASONS[reason]["kind"],  # type: ignore[typeddict-item]
        code=code,
        message=message,
        entity=entity,
        field=field or None,
        cause=cause,
    )


def fail(label: str, reason: str, *, cause: BaseException | None = None) -> None:
    if cause is not None:
        raise domain_error(label, reason, cause=cause) from cause
    raise domain_error(label, reason)
