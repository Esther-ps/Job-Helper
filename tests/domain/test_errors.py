"""Catálogo de errores de dominio."""

import pytest

from job_helper.domain.errors import domain_error


def test_domain_error_has_stable_code_and_kind() -> None:
    err = domain_error("criteria.rubric", "sum")
    assert err.kind == "VALIDATION"
    assert err.code == "criteria.rubric.sum"
    assert err.entity == "criteria"
    assert err.field == "rubric"


def test_unknown_label_raises_value_error() -> None:
    with pytest.raises(ValueError):
        domain_error("unknown.label", "sum")
