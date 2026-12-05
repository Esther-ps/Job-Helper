"""Umbral, orden y validación de puntuación de OfferFit."""

from __future__ import annotations

import pytest
from tests.uniform_dimension_scores import uniform_dimension_scores

from job_helper.domain.job_offer import JobOffer, WorkModality
from job_helper.domain.offer_fit import (
    OfferScoreStatus,
    build_offer_fit,
    filter_by_fit_threshold,
    resolve_offer_score_status,
    sort_by_score_desc,
    validate_fit_score,
)
from job_helper.shared.errors import DomainError


def _offer(linkedin_id: str) -> JobOffer:
    return JobOffer(
        linkedin_id=linkedin_id,
        title="Backend Developer",
        company="Acme",
        location="Madrid",
        modality=WorkModality.REMOTE,
        description="",
        salary_annual_eur=None,
        seniority="mid",
        contract_type="indefinido",
        sector="software",
        url=f"https://example.test/job/{linkedin_id}",
    )


def _fit(offer: JobOffer, score: int, *, fit_threshold: int = 70):
    return build_offer_fit(
        offer=offer,
        score=score,
        dimension_scores=uniform_dimension_scores(),
        explanation="Encaje razonable",
        strengths=("Python",),
        unmet_requirements=("kubernetes",),
        fit_threshold=fit_threshold,
    )


def test_filter_below_threshold() -> None:
    threshold = 70
    below = _fit(_offer("low"), 50, fit_threshold=threshold)
    above = _fit(_offer("high"), 80, fit_threshold=threshold)

    result = filter_by_fit_threshold((below, above), threshold)

    assert result == (above,)


def test_sort_by_score_desc_then_linkedin_id() -> None:
    tie_b = _fit(_offer("b"), 80)
    tie_a = _fit(_offer("a"), 80)
    top = _fit(_offer("c"), 90)

    result = sort_by_score_desc((tie_b, tie_a, top))

    assert [fit.offer.linkedin_id for fit in result] == ["c", "a", "b"]


def test_score_out_of_range_is_domain_error() -> None:
    for invalid_score in (-1, 101):
        with pytest.raises(DomainError) as exc_info:
            validate_fit_score(invalid_score)
        assert exc_info.value.code == "offer_fit.invalid"

    with pytest.raises(DomainError) as exc_info:
        build_offer_fit(
            offer=_offer("x"),
            score=150,
            dimension_scores=uniform_dimension_scores(),
            explanation="x",
            strengths=(),
            unmet_requirements=(),
            fit_threshold=70,
        )
    assert exc_info.value.code == "offer_fit.invalid"


def test_threshold_zero_and_hundred() -> None:
    assert resolve_offer_score_status(0, fit_threshold=0) == OfferScoreStatus.SEEN
    assert resolve_offer_score_status(50, fit_threshold=0) == OfferScoreStatus.SEEN
    assert (
        resolve_offer_score_status(99, fit_threshold=100) == OfferScoreStatus.DISCARDED
    )
    assert resolve_offer_score_status(100, fit_threshold=100) == OfferScoreStatus.SEEN

    all_scores = (
        _fit(_offer("zero"), 0, fit_threshold=0),
        _fit(_offer("mid"), 55, fit_threshold=0),
    )
    assert filter_by_fit_threshold(all_scores, 0) == all_scores

    mixed = (
        _fit(_offer("almost"), 99, fit_threshold=100),
        _fit(_offer("perfect"), 100, fit_threshold=100),
    )
    only_perfect = filter_by_fit_threshold(mixed, 100)
    assert len(only_perfect) == 1
    assert only_perfect[0].offer.linkedin_id == "perfect"


def test_limit_daily_selection_caps_without_padding() -> None:
    from job_helper.domain.offer_fit import limit_daily_selection

    fits = tuple(_fit(_offer(str(index)), 80, fit_threshold=70) for index in range(7))
    capped = limit_daily_selection(fits)
    assert len(capped) == 5
    assert [fit.offer.linkedin_id for fit in capped] == [
        "0",
        "1",
        "2",
        "3",
        "4",
    ]
