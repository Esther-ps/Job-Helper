"""Carga de criteria.yaml desde el disco local."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import ValidationError

from job_helper.domain.criteria import Criteria, criteria_from_mapping
from job_helper.shared.errors import CriteriaLoadError, DomainError, domain_error


def load_criteria(path: Path | str) -> Criteria:
    target = Path(path)
    if not target.is_file():
        raise domain_error("criteria.load", "missing")

    try:
        raw = target.read_text(encoding="utf-8")
    except OSError as exc:
        raise domain_error("criteria.load", "unreadable", cause=exc) from exc

    try:
        data = yaml.safe_load(raw)
    except yaml.YAMLError as exc:
        raise domain_error("criteria.load", "invalid", cause=exc) from exc

    if not isinstance(data, dict):
        raise domain_error("criteria.load", "invalid")

    try:
        return criteria_from_mapping(data)
    except DomainError as exc:
        if isinstance(exc, CriteriaLoadError):
            raise
        raise domain_error("criteria.load", "invalid", cause=exc) from exc
    except (ValidationError, KeyError, TypeError, ValueError) as exc:
        raise domain_error("criteria.load", "invalid", cause=exc) from exc
