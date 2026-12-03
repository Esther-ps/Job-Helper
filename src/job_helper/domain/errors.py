"""Reexporta el catálogo de errores desde shared."""

from job_helper.shared.errors import CriteriaLoadError, DomainError, domain_error, fail

__all__ = ["CriteriaLoadError", "DomainError", "domain_error", "fail"]
