"""Presupuesto de volumen por ejecución."""

import pytest

from job_helper.domain.criteria import ExecutionLimits
from job_helper.domain.errors import DomainError
from job_helper.domain.volume_budget import VolumeBudget


def test_volume_budget_allows_up_to_limit() -> None:
    limits = ExecutionLimits(
        max_searches=2,
        max_offers_opened=1,
        max_profiles_visited=1,
        fit_threshold=70,
    )
    budget = VolumeBudget(limits=limits)
    budget.consume_search()
    budget.consume_search()


def test_volume_budget_raises_when_exceeded() -> None:
    limits = ExecutionLimits(
        max_searches=1,
        max_offers_opened=1,
        max_profiles_visited=1,
        fit_threshold=70,
    )
    budget = VolumeBudget(limits=limits)
    budget.consume_search()
    with pytest.raises(DomainError) as exc_info:
        budget.consume_search()
    assert exc_info.value.code == "volume_budget.searches.exceeded"
