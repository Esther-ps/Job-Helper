"""Validación de criterios y rúbrica."""

import pytest

from job_helper.domain.criteria import RubricWeights, validate_rubric_weights
from job_helper.shared.errors import DomainError


def _valid_rubric() -> RubricWeights:
    return RubricWeights(
        stack_fit=30,
        seniority=15,
        modality_and_location=15,
        salary=15,
        company_trust=15,
        company_size=10,
    )


def test_rubric_weights_sum_to_100() -> None:
    validate_rubric_weights(_valid_rubric())


def test_rubric_invalid_sum_raises_on_construction() -> None:
    with pytest.raises(DomainError) as exc_info:
        RubricWeights(
            stack_fit=30,
            seniority=15,
            modality_and_location=15,
            salary=15,
            company_trust=15,
            company_size=9,
        )
    assert exc_info.value.code == "criteria.rubric.sum"


def test_rubric_negative_weight_raises_on_construction() -> None:
    with pytest.raises(DomainError) as exc_info:
        RubricWeights(
            stack_fit=-1,
            seniority=15,
            modality_and_location=15,
            salary=15,
            company_trust=15,
            company_size=61,
        )
    assert exc_info.value.code == "criteria.rubric.invalid"
