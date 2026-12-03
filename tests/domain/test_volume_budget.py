"""Presupuesto de volumen por ejecución."""

import pydantic
import pytest

from job_helper.domain.criteria import ExecutionLimits
from job_helper.domain.volume_budget import VolumeBudget
from job_helper.shared.errors import DomainError


def _limits() -> ExecutionLimits:
    return ExecutionLimits(
        max_searches=1,
        max_offers_opened=1,
        max_profiles_visited=1,
        fit_threshold=70,
    )


def test_volume_budget_allows_up_to_limit() -> None:
    limits = ExecutionLimits(
        max_searches=2,
        max_offers_opened=1,
        max_profiles_visited=1,
        fit_threshold=70,
    )
    budget = VolumeBudget(limits=limits)
    budget = budget.consume_search()
    budget = budget.consume_search()
    assert budget.searches_used == 2


def test_volume_budget_consume_returns_new_instance() -> None:
    limits = ExecutionLimits(
        max_searches=2,
        max_offers_opened=1,
        max_profiles_visited=1,
        fit_threshold=70,
    )
    original = VolumeBudget(limits=limits)
    updated = original.consume_search()
    assert original.searches_used == 0
    assert updated.searches_used == 1
    with pytest.raises(pydantic.ValidationError):
        updated.searches_used = 9  # type: ignore[misc]


def test_volume_budget_raises_when_searches_exceeded() -> None:
    budget = VolumeBudget(limits=_limits()).consume_search()
    with pytest.raises(DomainError) as exc_info:
        budget.consume_search()
    assert exc_info.value.code == "volume_budget.searches.exceeded"


def test_volume_budget_raises_when_offers_opened_exceeded() -> None:
    budget = VolumeBudget(limits=_limits()).consume_offer_opened()
    with pytest.raises(DomainError) as exc_info:
        budget.consume_offer_opened()
    assert exc_info.value.code == "volume_budget.offers_opened.exceeded"


def test_volume_budget_raises_when_profiles_visited_exceeded() -> None:
    budget = VolumeBudget(limits=_limits()).consume_profile_visited()
    with pytest.raises(DomainError) as exc_info:
        budget.consume_profile_visited()
    assert exc_info.value.code == "volume_budget.profiles_visited.exceeded"
