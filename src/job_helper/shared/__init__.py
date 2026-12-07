"""Utilidades transversales (errores); sin tipos de dominio."""

from job_helper.shared.errors import (
    CriteriaLoadError,
    DomainError,
    ProfileLoadError,
    domain_error,
    fail,
)

__all__ = [
    "CriteriaLoadError",
    "DomainError",
    "ProfileLoadError",
    "domain_error",
    "fail",
]
