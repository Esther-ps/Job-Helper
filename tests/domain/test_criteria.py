"""Validación de criterios y rúbrica."""

import pytest

from job_helper.domain.criteria import RubricWeights, validate_rubric_weights
from job_helper.domain.errors import DomainError


def test_rubric_weights_sum_to_100() -> None:
    rubric = RubricWeights(
        stack_fit=30,
        seniority=15,
        modality_and_location=15,
        salary=15,
        company_trust=15,
        company_size=10,
    )
    validate_rubric_weights(rubric)


def test_rubric_invalid_sum_raises() -> None:
    rubric = RubricWeights(
        stack_fit=30,
        seniority=15,
        modality_and_location=15,
        salary=15,
        company_trust=15,
        company_size=9,
    )
    with pytest.raises(DomainError) as exc_info:
        validate_rubric_weights(rubric)
    assert exc_info.value.code == "criteria.rubric.sum"
