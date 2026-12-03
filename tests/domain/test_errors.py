"""Catálogo de errores de dominio."""

import pytest

from job_helper.domain.errors import DomainError, domain_error, fail


def test_domain_error_has_stable_code_and_kind() -> None:
    err = domain_error("criteria.rubric", "sum")
    assert err.kind == "VALIDATION"
    assert err.code == "criteria.rubric.sum"
    assert err.entity == "criteria"
    assert err.field == "rubric"


def test_unknown_label_raises_value_error() -> None:
    with pytest.raises(ValueError):
        domain_error("unknown.label", "sum")


def test_domain_error_chains_cause() -> None:
    cause = ValueError("origen")
    err = domain_error("criteria.rubric", "sum", cause=cause)
    assert err.__cause__ is cause


def test_fail_chains_cause() -> None:
    cause = ValueError("origen")
    with pytest.raises(DomainError) as exc_info:
        fail("criteria.rubric", "sum", cause=cause)
    assert exc_info.value.code == "criteria.rubric.sum"
    assert exc_info.value.__cause__ is cause
