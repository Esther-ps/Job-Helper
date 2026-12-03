"""Piezas transversales sin reglas de negocio (errores, modelos base)."""

from job_helper.shared.errors import DomainError, domain_error, fail
from job_helper.shared.model import DomainModel

__all__ = ["DomainError", "DomainModel", "domain_error", "fail"]
